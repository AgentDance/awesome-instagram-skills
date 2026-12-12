"""Review opening changes and accidental differences between local Reel exports."""
import argparse
from array import array
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

RATE = 16000
SIZE = (108, 192)
FRAME = SIZE[0]*SIZE[1]*3


def run(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=True, timeout=300).stdout


def probe(path):
    if not path.is_file() or path.suffix.lower() not in ('.mp4', '.mov'):
        raise ValueError('Use local MOV or MP4 files.')
    args = ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file', '-f', 'mov',
            '-of', 'json']
    info = json.loads(run(args + ['-show_streams', '-show_format', str(path)]))
    streams = info['streams']
    videos = [s for s in streams if s['codec_type'] == 'video']
    audio = [s for s in streams if s['codec_type'] == 'audio']
    if len(videos) != 1 or len(audio) > 1 or len(streams) != 1+len(audio):
        raise ValueError('Export one picture track and at most one audio track.')
    v = videos[0]
    if (v.get('sample_aspect_ratio', '1:1') not in ('1:1', 'N/A') or
            any(side.get('rotation', 0) for side in v.get('side_data_list', [])) or
            v.get('color_transfer') in ('smpte2084', 'arib-std-b67')):
        raise ValueError('Use upright, square-pixel SDR exports.')
    duration = float(v['duration'])
    channels = audio[0]['channels'] if audio else 0
    if channels not in (0, 1, 2) or (audio and not channels):
        raise ValueError('Use mono or stereo audio.')
    if abs(v['width']/v['height'] - 9/16) > .01:
        raise ValueError('Use 9:16 portrait exports for this review.')
    if not 0 < duration <= 180 or not 0 < float(info['format']['duration']) <= 181:
        raise ValueError('Use a Reel of up to 180 seconds.')
    if abs(float(v['start_time'])) > .001 or abs(float(info['format']['start_time'])) > .001:
        raise ValueError('Export on a timeline starting at zero.')
    frames = json.loads(run(args + ['-select_streams', 'v:0', '-show_frames',
                                    '-show_entries', 'frame=best_effort_timestamp_time',
                                    str(path)]))['frames']
    times = [float(f['best_effort_timestamp_time']) for f in frames]
    if len(times) > 10800:
        raise ValueError('Choose a shorter section with at most 10,800 frames.')
    if (not times or abs(times[0]) > .001 or times[-1] >= duration or
            any(b <= a for a, b in zip(times, times[1:]))):
        raise ValueError('Check the video timeline.')
    return dict(width=v['width'], height=v['height'], channels=channels,
                duration=duration, times=times)


def decode(path, folder, sound):
    video, audio = folder/'pictures.rgb', folder/'sound.pcm'
    args = ['ffmpeg', '-v', 'error', '-nostdin', '-xerror', '-protocol_whitelist', 'file',
            '-f', 'mov', '-i', str(path), '-map', '0:v:0', '-vf', 'scale=108:192:flags=area',
            '-pix_fmt', 'rgb24', '-fps_mode', 'passthrough', '-f', 'rawvideo', str(video)]
    if sound:
        args.extend(['-map', '0:a:0', '-af', f'aresample={RATE}:async=1:first_pts=0',
                     '-f', 's16le', str(audio)])
    run(args)
    return video, audio


def picture_change(a, b):
    if a == b:
        return None
    left, right = (Image.frombytes('RGB', SIZE, raw) for raw in (a, b))
    diff = ImageChops.difference(left, right)
    r, g, b = diff.split()
    histogram = ImageChops.lighter(ImageChops.lighter(r, g), b).histogram()
    area = sum(histogram[32:]) / sum(histogram)
    mean = sum(i*n for i, n in enumerate(histogram)) / sum(histogram)
    if area < .0015 and mean < 4:
        return None
    return left, right, diff.point(lambda c: min(255, c*4))


def preview(images):
    strip = Image.new('RGB', (3*SIZE[0], SIZE[1]))
    for i, img in enumerate(images):
        strip.paste(img, (i*SIZE[0], 0))
    out = BytesIO()
    strip.save(out, 'PNG')
    return b64encode(out.getvalue()).decode('ascii')


def record(events, start, end, kind, example=None):
    if events and events[-1]['kind'] == kind and abs(start-events[-1]['end']) < .000001:
        events[-1]['end'] = end
        return
    events.append(dict(start=start, end=end, kind=kind))
    if example and len(events) <= 8:
        events[-1]['image'] = preview(example)


def compare_video(paths, times, duration, cut):
    if any(p.stat().st_size != len(times)*FRAME for p in paths):
        raise ValueError('Decoded frame count differs from timestamps.')
    events = []
    with paths[0].open('rb') as a, paths[1].open('rb') as b:
        for start, end in zip(times, times[1:]+[duration]):
            image = picture_change(a.read(FRAME), b.read(FRAME))
            if image:
                record(events, start, end, 'opening' if end <= cut+.000001 else 'review', image)
    return events


def samples(block):
    values = array('h', block)
    if sys.byteorder != 'little':
        values.byteswap()
    return values


def compare_audio(paths, channels, cut, allow_intro):
    if not channels:
        return []
    events = []
    stride = channels*2
    pos, split = 0, round(cut*RATE)
    with paths[0].open('rb') as a, paths[1].open('rb') as b:
        while True:
            count = min(RATE//10, split-pos) if pos < split else RATE//10
            x, y = a.read(count*stride), b.read(count*stride)
            if not x and not y:
                break
            end = pos + max(len(x), len(y))//stride
            if len(x) != len(y):
                record(events, pos/RATE, end/RATE, 'length')
            elif x != y:
                left, right = samples(x), samples(y)
                err = sum((i-j)**2 for i,j in zip(left, right))
                power = max(sum(i*i for i in left), sum(j*j for j in right))
                if err >= len(left)*180**2 and err >= .01*power:
                    kind = 'opening' if allow_intro and end <= split else 'review'
                    record(events, pos/RATE, end/RATE, kind)
            pos = end
    return events


def analyze(left, right, cut, allow_intro=False):
    paths = [p.resolve() for p in (left, right)]
    a, b = [probe(p) for p in paths]
    if not 0 < cut < min(a['duration'], b['duration']):
        raise ValueError('Select an opening boundary inside both videos.')
    if any(a[k] != b[k] for k in ('channels', 'width', 'height')):
        raise ValueError('Frame dimensions or audio channels differ. Review export settings.')
    if (abs(a['duration']-b['duration']) > .001 or len(a['times']) != len(b['times']) or
            any(abs(x-y) > .001 for x,y in zip(a['times'], b['times']))):
        raise ValueError('Frame timelines differ. Align frame rate, duration and edit points first.')
    with TemporaryDirectory() as tmp:
        media = []
        for i, path in enumerate(paths):
            folder = Path(tmp)/str(i)
            folder.mkdir()
            media.append(decode(path, folder, a['channels']))
        pictures, sound = zip(*media)
        video = compare_video(pictures, a['times'], a['duration'], cut)
        audio = compare_audio(sound, a['channels'], cut, allow_intro)
    action = 'Review differences' if any(i['kind'] != 'opening' for i in video+audio) else (
        'Opening changes only at these thresholds' if video or audio else 'No change detected at these thresholds')
    return dict(status=action, seconds=a['duration'], frames=len(a['times']),
                cut=cut, intro_audio=allow_intro, channels=a['channels'], video=video, audio=audio)


def render(result):
    def rows(kind):
        items = []
        for event in result[kind]:
            image = ''
            if 'image' in event:
                image = (f'<img alt="First flagged frame, original, variant and amplified difference" '
                         f'src="data:image/png;base64,{event["image"]}">')
            label = {'review':'Review', 'opening':'Opening', 'length':'Check audio length'}[event['kind']]
            items.append(f'<article class="{event["kind"]}"><div><b>{label}</b><br>'
                         f'{event["start"]:.4f}–{event["end"]:.4f} s</div>{image}</article>')
        return ''.join(items) or '<p>No changes above the review thresholds.</p>'

    audio = rows('audio') if result['channels'] else '<p>Both files are silent exports without audio tracks.</p>'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';img-src data:;style-src 'unsafe-inline'">
<title>Reel comparison</title>
<style>
*{{box-sizing:border-box}}body{{background:#11151d;color:#f1f4fc;margin:0;font:16px/1.5 system-ui}}
main{{max-width:780px;margin:auto;padding:clamp(16px,5vw,42px)}}h1{{font-size:clamp(29px,5vw,44px);
line-height:1.1;letter-spacing:-.04em;margin:12px 0}}h2{{margin:28px 0 4px}}
p{{color:#bec7da;margin:6px 0 15px}}small{{letter-spacing:.12em;color:#a5ddff;font-weight:bold}}
article{{display:flex;flex-wrap:wrap;gap:16px;align-items:center;justify-content:space-between;
padding:16px;background:#222936;border-radius:12px;margin:10px 0;font-variant-numeric:tabular-nums}}
img{{width:324px;max-width:100%;border-radius:6px}}b{{color:#ffb28a}}.opening b{{color:#89e7c1}}
</style><main><small>REELTRIALS / EDIT REVIEW</small><h1>{result['status']}</h1>
<p>{result['frames']} frames · {result['seconds']:.3f} s · Opening ends at {result['cut']} s</p>
<h2>Picture</h2><p>Original, variant and 4× difference. First frame of up to eight changed intervals.</p>
{rows('video')}
<h2>Audio</h2><p>{'Opening changes allowed.' if result['intro_audio'] else 'Check the full track for changes.'}</p>
{audio}
<p>Inspect these time ranges on the original timeline. Compression can trigger differences and subtle edits may be missed.</p>
</main></html>"""


def write(report, out):
    if out.exists() or out.is_symlink():
        raise FileExistsError('Choose a new output folder.')
    out.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)/'review'
        folder.mkdir(mode=0o700)
        (folder/'review.html').write_text(render(report), encoding='utf-8')
        compact = dict(report, video=[{k:v for k,v in i.items() if k != 'image'} for i in report['video']])
        (folder/'intervals.json').write_text(json.dumps(compact, indent=2)+'\n', encoding='utf-8')
        if out.exists() or out.is_symlink():
            raise FileExistsError('Choose a new output folder.')
        folder.rename(out)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('original', type=Path)
    p.add_argument('variant', type=Path)
    p.add_argument('--cut', type=float, required=True, help='End of opening, in seconds.')
    p.add_argument('--allow-intro-audio', action='store_true')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    try:
        report = analyze(args.original, args.variant, args.cut, args.allow_intro_audio)
        write(report, args.out)
        print(report['status'])
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as e:
        p.error(str(e))
