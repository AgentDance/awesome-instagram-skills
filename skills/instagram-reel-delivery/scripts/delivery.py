"""Plan, inspect and package local Instagram Reel variants."""
import argparse
from base64 import b64encode
import csv
from hashlib import sha256
from html import escape
from io import StringIO
from itertools import product
import json
import math
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

SLOT = re.compile(r'H[0-9]{2}-B[0-9]{2}-C[0-9]{2}-(clean|captioned|final)')
HEADER = ['slot', 'source']
MAX_FILES = 120


def plan(args):
    axes = [args.hooks, args.bodies, args.endings]
    if min(axes) < 1 or max(axes) > 99 or math.prod(axes)*len(args.editions) > MAX_FILES:
        raise ValueError('Use 1 to 99 on each axis and up to 120 exports per batch.')
    if len(set(args.editions)) != len(args.editions):
        raise ValueError('List each edition once.')
    slots = [f'H{h:02}-B{b:02}-C{c:02}-{e}'
             for h, b, c, e in product(*(range(1, n+1) for n in axes), args.editions)]
    args.out.mkdir(mode=0o700)
    (args.out/'scope.json').write_text(json.dumps(slots, indent=2)+'\n')
    with (args.out/'files.csv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADER)
        writer.writerows((slot, '') for slot in slots)
    print(f'{len(slots)} planned exports. Fill files.csv after checking scope.json.')


def mapping(folder):
    slots = json.loads((folder/'scope.json').read_text(encoding='utf-8-sig'))
    if (not isinstance(slots, list) or not 1 <= len(slots) <= MAX_FILES or
            any(not isinstance(s, str) or not SLOT.fullmatch(s) for s in slots) or
            len(slots) != len(set(slots))):
        raise ValueError('Review scope.json for invalid or repeated slots.')
    files = {}
    with (folder/'files.csv').open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, []) != HEADER:
            raise ValueError('Restore the files.csv header.')
        for row in reader:
            if len(row) != 2 or row[0] not in slots or row[0] in files:
                raise ValueError(f'Unexpected or repeated slot on line {reader.line_num}.')
            files[row[0]] = row[1]
    return {slot: files.get(slot, '') for slot in slots}


def local(root, name):
    if not name:
        raise ValueError('Missing export')
    if ('/' in name or chr(92) in name or ':' in name or not name.isprintable() or
            name.startswith('.') or Path(name).suffix.lower() not in {'.mp4', '.mov'}):
        raise ValueError('Choose a plain MP4 or MOV filename')
    path = root/name
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing or linked file')
    return path


def digest(path, dest=None):
    h = sha256()
    with path.open('rb') as f:
        while chunk := f.read(1024*1024):
            h.update(chunk)
            if dest is not None:
                dest.write(chunk)
    return h.hexdigest()


def run(args):
    return subprocess.run(args, check=True, timeout=90, capture_output=True).stdout


def inspect_clip(path):
    common = ['-v', 'error', '-protocol_whitelist', 'file', '-f', 'mov']
    probe = json.loads(run(['ffprobe', *common, '-of', 'json', '-show_streams', str(path)]))
    streams = probe['streams']
    video = [s for s in streams if s['codec_type'] == 'video']
    if len(video) != 1 or video[0].get('disposition', {}).get('attached_pic'):
        raise ValueError('Need one video stream')
    v = video[0]
    duration = float(v.get('duration', 'nan'))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('Unknown duration')
    pictures = []
    for frac in (.08, .5, .92):
        frame = run(['ffmpeg', '-nostdin', *common, '-ss', str(duration*frac), '-i', str(path),
                     '-map', '0:v:0', '-frames:v', '1', '-vf',
                     'scale=144:256:force_original_aspect_ratio=decrease,pad=144:256:(ow-iw)/2:(oh-ih)/2',
                     '-f', 'image2pipe', '-c:v', 'mjpeg', 'pipe:1'])
        if not frame:
            raise ValueError('Could not sample the timeline')
        pictures.append(b64encode(frame).decode())
    return dict(seconds=round(duration, 3), encoded_width=v['width'], encoded_height=v['height'],
                audio_tracks=sum(s['codec_type']=='audio' for s in streams)), pictures


def filename(slot, name):
    return slot + Path(name).suffix.lower()


def card(slot, name, record, frames, issue):
    status = escape(issue) if issue else 'Ready for review'
    heading = f'<h2>{slot}</h2><p>{escape(name or "No file assigned")}</p>'
    shots = ''.join(f'<img alt="Sample at {pc}%" src="data:image/jpeg;base64,{s}">'
                    for pc, s in zip((8, 50, 92), frames))
    meta = ''
    if record:
        meta = (f"<p>{record['seconds']:.2f} s · {record['encoded_width']} × {record['encoded_height']} "
                f"encoded · Audio tracks {record['audio_tracks']}</p>")
    if not shots:
        shots = '<aside>Assign a readable export and check again.</aside>'
    return (f'<article class="{"issue" if issue else "ok"}"><strong>{status}</strong>'
            f'{heading}<div>{shots}</div>{meta}</article>')


def check(args):
    selected = mapping(args.plan)
    records, frames, seen, issues = {}, {}, {}, {}
    for slot, name in selected.items():
        try:
            path = local(args.media.resolve(), name)
            hashcode = digest(path)
            if hashcode in seen:
                first = seen[hashcode]
                frames[slot] = frames[first]
                records[slot] = dict(records[first], file=filename(slot, name))
                issues[slot] = 'Identical to ' + first
                issues[first] = 'Repeated file'
                continue
            meta, frames[slot] = inspect_clip(path)
            seen[hashcode] = slot
            records[slot] = dict(file=filename(slot, name), sha256=hashcode, **meta)
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            issues[slot] = str(e) if isinstance(e, ValueError) else 'Check file access and FFmpeg decoding'
    cards = ''.join(card(k, name, records.get(k), frames.get(k, []), issues.get(k))
                    for k, name in selected.items())
    title = f'{len(issues)} of {len(selected)} need attention' if issues else f'{len(selected)} exports to review'
    layout = (Path(__file__).resolve().parents[1]/'assets/review.html').read_text(encoding='utf-8')
    args.out.mkdir(mode=0o700)
    (args.out/'review.html').write_text(layout.replace('@title', title).replace('@cards', cards),
                                         encoding='utf-8')
    (args.out/'report.json').write_text(json.dumps(dict(issues=issues, records=records), indent=2)+'\n')
    print(title)
    if issues:
        raise SystemExit(1)


def pack(args):
    selected = mapping(args.plan)
    report = json.loads(args.report.read_text())
    if not isinstance(report, dict) or report.get('issues') != {} or not isinstance(report.get('records'), dict):
        raise ValueError('Resolve all issues before packaging.')
    records = report['records']
    if list(records) != list(selected):
        raise ValueError('Scope changed. Review again.')
    if args.out.suffix.lower() != '.zip':
        raise ValueError('Choose a new ZIP file.')
    manifest = StringIO(newline='')
    writer = csv.writer(manifest)
    writer.writerow(['file','seconds','encoded_width','encoded_height','audio_tracks','sha256'])
    # Use only generated entry names and report fields checked against current media.
    seen = set()
    with args.out.open('xb') as target:
        try:
            with ZipFile(target, 'w') as archive:
                for slot, name in selected.items():
                    row = records[slot]
                    path = local(args.media.resolve(), name)
                    output = filename(slot, name)
                    with archive.open(output, 'w', force_zip64=path.stat().st_size >= 2**31) as stream:
                        h = digest(path, stream)
                    if (not isinstance(row, dict) or row.get('sha256') != h or h in seen or
                            row.get('file') != output):
                        raise ValueError(f'{slot} changed. Review again.')
                    seen.add(h)
                    numbers = [row.get(k) for k in ('seconds','encoded_width','encoded_height','audio_tracks')]
                    if any(type(n) not in (int, float) or not math.isfinite(n) or n < 0 for n in numbers):
                        raise ValueError('Invalid media details. Review again.')
                    writer.writerow([output, *numbers, h])
                archive.writestr('manifest.csv', manifest.getvalue())
        except BaseException:
            target.close()
            args.out.unlink(missing_ok=True)
            raise
    print(f'Packed {len(selected)} videos and manifest.csv. No upload performed.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmds = p.add_subparsers(required=True)
    a = cmds.add_parser('plan')
    for axis in ('hooks','bodies','endings'):
        a.add_argument('--'+axis, type=int, default=1)
    a.add_argument('--editions', nargs='+', choices=['clean','captioned','final'], default=['final'])
    a.set_defaults(action=plan)
    b = cmds.add_parser('check')
    b.set_defaults(action=check)
    c = cmds.add_parser('pack')
    c.set_defaults(action=pack)
    c.add_argument('--report', type=Path, required=True)
    for cmd in (a,b,c):
        cmd.add_argument('--out', required=True, type=Path)
    for cmd in (b,c):
        cmd.add_argument('--plan', required=True, type=Path)
        cmd.add_argument('--media', required=True, type=Path)
    args = p.parse_args()
    try:
        args.action(args)
    except (OSError, ValueError, csv.Error, OverflowError) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
