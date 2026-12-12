"""Make one bilingual SRT and a local timing preview from two timed tracks."""
import argparse
from html import escape
import json
from pathlib import Path
import re

STAMP = r'([0-9]{2,4}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})'
TIMES = re.compile(STAMP + r'[ \t]+-->[ \t]+' + STAMP)


def millis(parts):
    h, m, s, ms = map(int, parts)
    return ((60*h + m)*60 + s)*1000 + ms


def stamp(n):
    h, n = divmod(n, 3600000)
    m, n = divmod(n, 60000)
    s, ms = divmod(n, 1000)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'


def parse(text):
    text = text.replace('\r\n','\n').replace('\r','\n').strip('\n')
    cues = {}
    last = 0
    for part in re.split(r'\n(?:[ \t]*\n)+', text):
        lines = part.split('\n')
        if len(lines) < 3 or not re.fullmatch(r'[0-9]{1,9}', lines[0]):
            raise ValueError('Expected plain numbered SRT cues with blank separators.')
        key = int(lines[0])
        match = TIMES.fullmatch(lines[1].strip())
        body = '\n'.join(lines[2:])
        if key in cues or not match or '-->' in body:
            raise ValueError(f'Check the ID, timing and cue separator near {key}.')
        if not body.strip() or len(body)>4096 or re.search(r'<[!/?a-zA-Z]|\{\\|[\x00-\x08\x0b-\x1f]',body):
            raise ValueError(f'Use plain caption text without markup near {key}.')
        a, b = millis(match.groups()[:4]), millis(match.groups()[4:])
        if b <= a or a < last:
            raise ValueError(f'Check cue {key} for overlap, reversed order or empty duration.')
        cues[key] = (a, b, body)
        last = b
    return cues


def merge(top, bottom, shift=0, threshold=300):
    events = {}
    for track, cues in enumerate((top, bottom)):
        delta = shift if track else 0
        for key, (a, b, body) in cues.items():
            if a+delta < 0 or b+delta >= 36000000000:
                raise ValueError('Offset would move a cue outside the supported timeline.')
            events.setdefault(a+delta, []).append((track, (key, body)))
            events.setdefault(b+delta, []).append((track, None))
    active = [None, None]
    rows = []
    times = sorted(events)
    for start, end in zip(times, times[1:]):
        # Same-track end events precede starts because each file is chronological.
        for track, cue in events[start]:
            active[track] = cue
        if not any(active):
            continue
        ids = [c[0] if c else None for c in active]
        texts = [c[1] if c else '' for c in active]
        if rows and rows[-1]['end'] == start and rows[-1]['texts'] == texts:
            prev = rows[-1]
            prev['end'] = end
            for seq, key in zip(prev['ids'], ids):
                if key is not None and key != seq[-1]:
                    seq.append(key)
        else:
            rows.append(dict(start=start, end=end, texts=texts,
                             ids=[[] if key is None else [key] for key in ids]))
    summary = dict(both_ms=0, top_only_ms=0, bottom_only_ms=0, short_segments=0)
    for row in rows:
        duration = row['end'] - row['start']
        a, b = row['texts']
        state = 'both' if a and b else ('top_only' if a else 'bottom_only')
        summary[state+'_ms'] += duration
        row['state'] = state
        row['short'] = duration < threshold
        summary['short_segments'] += int(row['short'])
    speeds = {}
    for name, track in [('top',top), ('bottom',bottom)]:
        speeds[name] = {str(key): round(1000*len(' '.join(body.split()))/(b-a), 2)
                        for key, (a,b,body) in track.items()}
    return dict(shift_ms=shift, threshold_ms=threshold, summary=summary,
                original_cps=speeds, segments=rows)


def srt(rows):
    blocks = []
    for i, row in enumerate(rows, 1):
        lines = [str(i), stamp(row['start']) + ' --> ' + stamp(row['end'])]
        blocks.append('\n'.join(lines+[t for t in row['texts'] if t]))
    return '\n\n'.join(blocks)+'\n'


def page(report):
    template = (Path(__file__).resolve().parents[1]/'assets/preview.html').read_text(encoding='utf-8')
    buttons = []
    for i, row in enumerate(report['segments'], 1):
        a, b = row['start'], row['end']
        flags = {'both':'', 'top_only':'Top only', 'bottom_only':'Bottom only'}[row['state']]
        if row['short']:
            flags += f' · {b-a} ms' if flags else f'{b-a} ms'
        ids = []
        for name, seq in zip(('top','bottom'), row['ids']):
            speeds = report['original_cps'][name]
            ids.append(' + '.join(f'{key} ({speeds[str(key)]:g}/s)' for key in seq) or '–')
        lines = ''.join(f'<span dir="auto">{escape(t)}</span>' for t in row['texts'])
        buttons.append(f'<button data-start="{a}" data-end="{b}" data-alert="{int(bool(flags))}">'
                       f'<small>#{i} · {stamp(a)} → {stamp(b)}</small>'
                       f'<small>Top {ids[0]} / Bottom {ids[1]}</small>{lines}'
                       f'<b>{flags}</b></button>')
    stats = report['summary']
    return (template.replace('@shift', f"{report['shift_ms']:+d}")
            .replace('@short', str(stats['short_segments']))
            .replace('@solo', f"{(stats['top_only_ms']+stats['bottom_only_ms'])/1000:.3f}")
            .replace('@threshold', str(report['threshold_ms']))
            .replace('@rows', ''.join(buttons)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('top', type=Path)
    p.add_argument('bottom', type=Path)
    shift = p.add_mutually_exclusive_group()
    shift.add_argument('--anchor', nargs=2, type=int, metavar=('TOP_ID','BOTTOM_ID'))
    shift.add_argument('--shift-ms', type=int, default=0)
    p.add_argument('--short-ms', type=int, default=300)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if args.short_ms <= 0:
        p.error('Use a positive short-segment threshold.')
    try:
        tracks = []
        for path in (args.top, args.bottom):
            try:
                tracks.append(parse(path.read_text(encoding='utf-8-sig')))
            except ValueError as e:
                raise ValueError(f'{path.name}: {e}') from e
        top, bottom = tracks
        delta = args.shift_ms
        if args.anchor:
            a, b = args.anchor
            if a not in top or b not in bottom:
                raise ValueError('Choose existing cue IDs for the anchor.')
            delta = top[a][0] - bottom[b][0]
        result = merge(top, bottom, delta, args.short_ms)
        files = {'bilingual.srt': srt(result['segments']),
                 'report.json': json.dumps(result, ensure_ascii=False, indent=2)+'\n',
                 'preview.html': page(result)}
        args.out.mkdir(mode=0o700)
        for name, text in files.items():
            (args.out/name).write_text(text, encoding='utf-8')
        print(f"Bottom shift {delta:+d} ms. Review {len(result['segments'])} segments in preview.html.")
    except (OSError, ValueError) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
