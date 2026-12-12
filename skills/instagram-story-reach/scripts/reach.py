"""Local Story reach review. All input figures are aggregate counts."""
import argparse
import csv
import html
import json
from pathlib import Path
import re

HEADER = 'account,sequence,frame,label,age_hours,accounts_reached'.split(',')


def number(value):
    if not re.fullmatch(r'[0-9]{1,12}', value):
        raise ValueError('Use nonnegative whole numbers with up to 12 digits.')
    return int(value)


def read_frames(path):
    frames = []
    series = None
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, []) != HEADER:
            raise ValueError('Use the columns in assets/frames.csv in order.')
        for row in reader:
            if len(row) != len(HEADER):
                raise ValueError(f'Incomplete row at line {reader.line_num}.')
            account, seq, index, label, age, count = (cell.strip() for cell in row)
            if any(not re.fullmatch(r'[A-Za-z0-9_-]{1,60}', alias) for alias in (account, seq)):
                raise ValueError('Use simple account and sequence aliases.')
            key = (account, seq, number(age))
            if not key[2] or (series is not None and key != series):
                raise ValueError('Use one account and sequence at the same positive age.')
            series = key
            if number(index) != len(frames) + 1:
                raise ValueError('Supply consecutive frames from 1 in posting order.')
            if not label.isprintable() or not 1 <= len(label) <= 60:
                raise ValueError('Use a short printable label for every frame.')
            frames.append(dict(frame=int(index), label=label, reach=number(count)))
    if len(frames) < 2:
        raise ValueError('Supply at least two frames.')
    return frames, series[2]


def bounds(counts, unique=None):
    total, n = sum(counts), len(counts)
    if unique is None:
        return [max(counts), total], [0, min(counts)]
    if not max(counts) <= unique <= total:
        raise ValueError('Sequence total is incompatible with these frames. Recheck scope.')
    low = max(0, total - (n - 1) * unique)
    high = min(min(counts), (total - unique) // (n - 1))
    return [unique, unique], [low, high]


def analyze(frames, age, unique):
    counts = [f['reach'] for f in frames]
    union, common = bounds(counts, unique)
    annotated = []
    for i, row in enumerate(frames):
        step = counts[i] - counts[i - 1] if i else None
        annotated.append(dict(row, change_vs_previous=step))
    ratio = None if not counts[0] else round(100 * counts[-1] / counts[0], 2)
    return dict(frames=annotated, age_hours=age, supplied_union=unique,
                distinct_accounts=union, reached_on_every_frame=common,
                final_vs_opening_percent=ratio,
                minimum_final_absent_from_opening=max(0, counts[-1] - counts[0]))


def span(pair):
    a, b = pair
    return f'{a:,}' if a == b else f'{a:,} to {b:,}'


def brief(data):
    rows = data['frames']
    extra = data['minimum_final_absent_from_opening']
    line = (f"At {data['age_hours']} hours per frame, the opener reached {rows[0]['reach']:,} "
            f"accounts and the final frame reached {rows[-1]['reach']:,}. ")
    if extra:
        line += f"At least {extra:,} accounts on the final frame were absent from the opener. "
    return (line + f"Across {len(rows)} frames, distinct reach is {span(data['distinct_accounts'])}. "
            f"The number reached on every frame is {span(data['reached_on_every_frame'])}. "
            "These bounds assume exact counts. Reach alone cannot establish completion or viewing order.")


def page(d):
    rows = d['frames']
    peak = max(1, max(r['reach'] for r in rows))
    ratio = d['final_vs_opening_percent']
    label = 'Undefined · opener reached zero' if ratio is None else f'{ratio:,.2f}%'
    scope = 'Frame counts only' if d['supplied_union'] is None else 'Includes supplied distinct total'
    difference = d['minimum_final_absent_from_opening']
    if difference:
        takeaway = (f"With exact counts, at least {difference:,} accounts reached on the last frame "
                    "missed the opener. Try repeating the offer there.")
    elif not any(r['reach'] for r in rows):
        takeaway = "Check that reporting has finished and that the readings cover these frames."
    else:
        drop = min(rows[1:], key=lambda row: row['change_vs_previous'])
        i = drop['frame']
        if drop['change_vs_previous'] < 0:
            takeaway = (f"The largest decrease is between frames {i - 1} and {i}. "
                        "Test a clearer transition without assuming viewers exited.")
        else:
            takeaway = "Reach stayed level across frames. Test one change to the opening next time."
    body = []
    for r in rows:
        change = r['change_vs_previous']
        delta = '—' if change is None else f'{change:+,}'
        body.append(f"""<li><div><b>{r['frame']:02} &nbsp; {html.escape(r['label'])}</b>
<strong>{r['reach']:,}</strong><span>{delta}</span></div>
<meter min="0" max="{peak}" value="{r['reach']}" aria-label="Accounts reached"></meter></li>""")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Story reach review</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f7f5eb;color:#222039;font:16px/1.5 system-ui}}
main{{max-width:720px;margin:auto;padding:clamp(16px,5vw,38px);overflow-wrap:anywhere}}
h1{{font:normal clamp(32px,6vw,46px)/1.05 Georgia;margin:8px 0 22px}}
header{{background:#30265b;color:white;padding:20px;border-radius:16px}}
h2{{font-size:16px;margin:0}}em{{display:block;font:500 32px system-ui;color:#c5ffac;margin:6px 0}}
p{{margin:8px 0}}.takeaway{{margin:18px 0;font-weight:550}}small{{font-weight:650;letter-spacing:.05em}}ol{{list-style:none;padding:0}}
div{{display:grid;grid-template-columns:1.5fr 1fr 1fr;text-align:right;gap:6px;font-variant-numeric:tabular-nums}}
b{{text-align:left}}li{{margin:18px 0}}meter{{width:100%;height:18px;display:block}}
meter::-webkit-meter-bar{{background:#e4dfed;border:none}}meter::-webkit-meter-optimum-value{{background:#7359be}}
section{{padding:16px 0;border-top:1px solid #c6bfd4}}section strong{{display:block;font-size:23px}}
@media(max-width:400px){{div{{font-size:14px}}}}@media print{{header{{background:white;color:black}}em{{color:black}}}}
</style><main><small>STORY REVIEW · {d['age_hours']} H PER FRAME</small><h1>Story reach by frame</h1>
<header><h2>Final reach ÷ opening reach</h2><em>{label}</em>
<p>This compares two audience sizes. It cannot measure completion.</p></header>
<p class="takeaway">{takeaway}</p>
<ol><li><div><b>Frame</b><span>Reach</span><span>Change</span></div></li>{''.join(body)}</ol>
<section>Distinct accounts across the sequence<strong>{span(d['distinct_accounts'])}</strong>
<small>{scope}</small></section><section>Accounts reached on every frame
<strong>{span(d['reached_on_every_frame'])}</strong></section>
<section><h2>Reporting note</h2><p>{brief(d)}</p></section></main></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--unique', type=number)
    p.add_argument('--confirm-same-set', action='store_true')
    args = p.parse_args()
    if (args.unique is not None) != args.confirm_same_set:
        p.error('Use --unique with --confirm-same-set only for an exact matched sequence total.')
    try:
        d = analyze(*read_frames(args.csv), args.unique)
        outputs = {'report.json': json.dumps(d, indent=2, ensure_ascii=False),
                   'report.html': page(d), 'brief.txt': brief(d)}
        args.out.mkdir(mode=0o700)
        for name, content in outputs.items():
            (args.out / name).write_text(content + '\n', encoding='utf-8')
    except (OSError, ValueError, csv.Error) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
