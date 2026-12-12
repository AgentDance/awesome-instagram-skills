"""Compare two Reel retention traces at the handoff and a later point."""
import argparse
from base64 import b64encode
import csv
from decimal import Decimal
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
HEADER = 'video_id second pct_remaining spoken on_screen'.split()
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,39}')


def numeric(value, maximum):
    if not re.fullmatch(r'[0-9]{1,5}(?:\.[0-9]{1,3})?', value) or Decimal(value) > maximum:
        raise ValueError(f'Use a number from 0 to {maximum} with up to three decimal places.')
    return Decimal(value)


def fmt(value):
    return format(value.normalize(), 'f') if value else '0'


def read(path, ids, duration):
    if len(set(ids)) != 2 or any(not ID.fullmatch(key) for key in ids):
        raise ValueError('Choose two distinct short video IDs.')
    curves = {key: {} for key in ids}
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != HEADER:
            raise ValueError('Use the header in assets/curve.csv.')
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'Check column count at line {reader.line_num}.')
            key = row['video_id'].strip()
            if key not in curves:
                raise ValueError('Keep only the two selected videos in this working copy.')
            t = numeric(row['second'].strip(), duration)
            if t in curves[key]:
                raise ValueError(f'Duplicate timestamp at line {reader.line_num}.')
            pct = row['pct_remaining'].strip()
            if pct:
                numeric(pct, 100)
            notes = [row[k].strip() for k in ('spoken', 'on_screen')]
            if any(len(v) > 300 or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]', v)
                   for v in notes):
                raise ValueError('Use short, plain notes of up to 300 characters per field.')
            curves[key][t] = dict(pct=pct or None, spoken=notes[0], on_screen=notes[1])
            if len(curves[key]) > 600:
                raise ValueError('Use up to 600 sampled points per cut.')
    if any(not any(p['pct'] for p in curve.values()) for curve in curves.values()):
        raise ValueError('Each cut needs at least one observed percentage.')
    return tuple(curves.values())


def bounds(text):
    value = Decimal(text)
    half = Decimal(1).scaleb(value.as_tuple().exponent) / 2
    return value, max(0, value - half), min(100, value + half)


def difference(b, a):
    value, low, high = b[0] - a[0], b[1] - a[2], b[2] - a[1]
    direction = 'positive' if low > 0 else 'negative' if high < 0 else 'unclear'
    return dict(pp=fmt(value), low=fmt(low), high=fmt(high), direction=direction)


def triple(diff):
    return [Decimal(diff[k]) for k in ('pp', 'low', 'high')]


def analyze(a, b, duration, handoff, later, confirmed):
    if not 0 < handoff < later <= duration:
        raise ValueError('The handoff must follow the start and precede a later point within the cut.')
    rows = []
    checks = {}
    for t in sorted(set(a) | set(b) | {handoff, later}):
        x, y = a.get(t), b.get(t)
        delta = None
        if confirmed and x and y and x['pct'] and y['pct']:
            delta = difference(bounds(y['pct']), bounds(x['pct']))
        label = 'Handoff' if t == handoff else 'Later' if t == later else ''
        if label:
            checks[label] = delta
        rows.append(dict(second=fmt(t), label=label, a=x, b=y, gap=delta))
    early, late = checks.values()
    shift = None
    if not confirmed:
        result = 'Verify that these cuts are comparable'
        action = 'Check account, age, stage, audience scope and metric labels before comparing.'
    elif early is None or late is None:
        result = 'A checkpoint is missing'
        action = 'Read both curves at the two marked times. Keep unavailable readings blank.'
    else:
        shift = difference(triple(late), triple(early))
        first, last = early['direction'], late['direction']
        if first == 'unclear':
            result = 'No clear lead at the handoff'
            action = 'Check the source precision before changing the opening.'
        elif last == 'unclear':
            result = 'The early lead is unclear later'
            action = 'Review the transition and repeat the test with the same checkpoints.'
        elif first != last:
            result = 'The lead switches between checkpoints'
            action = 'Inspect the return to the main footage. Try one change to the transition.'
        else:
            leader = 'B' if first == 'positive' else 'A'
            result = f'{leader} leads at both checkpoints'
            action = 'Retest the opening on another matched pair before adopting it.'
    return dict(duration=fmt(duration), confirmed=confirmed, rows=rows, checks=checks,
                gap_change=shift, headline=result, action=action)


def signed(value):
    return ('+' if Decimal(value) > 0 else '') + value


def gap_text(delta):
    if not delta:
        return '—'
    return f"{signed(delta['pp'])} pp"


def render(data):
    rows = data['rows']
    total = float(data['duration'])
    dots, lines, cards, buttons = [], [], [], []
    for i, r in enumerate(rows):
        sec = r['second']
        x = 39 + 540 * float(sec) / total
        if r['label']:
            lines.append(f'<path d="M{x:.2f},10 v200" stroke="#8b928f" stroke-dasharray="4 5"/>')
            cards.append(f'<div>{r["label"]} · {sec}s<strong>{gap_text(r["gap"])}</strong></div>')
        cells = []
        for key in ('a', 'b'):
            p = r[key]
            pct = p['pct'] if p else None
            if pct:
                y = 210 - 2 * float(pct)
                dots.append(f'<circle class="{key}" cx="{x:.2f}" cy="{y:.2f}" r="5"/>')
            notes = ''
            if p:
                for field, title in [('spoken', 'Voice'), ('on_screen', 'Screen')]:
                    if p[field]:
                        notes += f'<small>{title} · {escape(p[field])}</small>'
            cells.append(f'<span><b class="{key}">{pct+"%" if pct else "—"}</b>{notes}</span>')
        detail = ''
        if r['gap']:
            d = r['gap']
            detail = f'<small>{d["low"]} to {d["high"]} pp</small>'
        buttons.append(f'<button type="button" data-sec="{sec}" data-x="{x:.2f}" aria-pressed="false">'
                       f'<span>{sec}s<small>{r["label"]}</small></span>{"".join(cells)}'
                       f'<span>{gap_text(r["gap"])}{detail}</span></button>')
    change = data['gap_change']
    if change:
        cards.append(f'<div>Change in gap<strong>{gap_text(change)}</strong>'
                     f'<small>{change["low"]} to {change["high"]} pp</small></div>')
    script = (ASSETS/'preview.js').read_text(encoding='utf-8')
    values = dict(headline=data['headline'], action=data['action'], dots=''.join(dots),
                  lines=''.join(lines), cards=''.join(cards), rows=''.join(buttons),
                  duration=data['duration'], script=script,
                  digest=b64encode(sha256(script.encode()).digest()).decode('ascii'))
    template = (ASSETS/'review.html').read_text(encoding='utf-8')
    return re.sub(r'@@([a-z]+)@@', lambda m: values[m[1]], template)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', type=Path)
    for key in ('a', 'b', 'duration', 'handoff', 'later'):
        p.add_argument('--' + key, required=True)
    p.add_argument('--confirm-pair', action='store_true')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    try:
        duration = numeric(args.duration, 7200)
        curves = read(args.file, (args.a, args.b), duration)
        data = analyze(*curves, duration, numeric(args.handoff, duration),
                       numeric(args.later, duration), args.confirm_pair)
        html = render(data)
        args.out.mkdir(mode=0o700)
        (args.out/'review.html').write_text(html, encoding='utf-8')
        (args.out/'report.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(data['headline'] + '. Review the local notes and footage in review.html.')
    except (ValueError, OSError, csv.Error) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
