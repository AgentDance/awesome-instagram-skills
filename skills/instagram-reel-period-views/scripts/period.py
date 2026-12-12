"""Compare two snapshots of cumulative Instagram Reel views."""
import argparse
import csv
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re

FIELDS = ('account', 'reel', 'published_at', 'scope', 'basis', 'views')


def instant(value):
    if not re.fullmatch(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-]\d\d:\d\d)', value):
        raise ValueError('Use ISO timestamps with an explicit UTC offset.')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)


def snapshot(path):
    rows = {}
    accounts = set()
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if sorted(reader.fieldnames or []) != sorted(FIELDS):
            raise ValueError('Use the exact six columns in assets/snapshot.csv.')
        for raw in reader:
            if None in raw or None in raw.values():
                raise ValueError(f'Check CSV fields on row {reader.line_num}.')
            row = {k: v.strip() for k,v in raw.items()}
            rid = row['reel']
            if not row['account'] or not rid or rid in rows:
                raise ValueError(f'Blank identifier or repeated Reel on row {reader.line_num}.')
            accounts.add(row['account'])
            rows[rid] = row
    if len(accounts) != 1:
        raise ValueError('Expected observations for one account per file.')
    return accounts.pop(), rows


def delta(before, after, start, end):
    if after is None:
        return {'reason': 'missing closing observation'}
    dates = set()
    for row, boundary in ((before, start), (after, end)):
        if row is None:
            continue
        if row['scope'] != 'instagram':
            return {'reason': 'Instagram scope unconfirmed'}
        if row['basis'] != 'lifetime':
            return {'reason': 'lifetime basis unconfirmed'}
        if not re.fullmatch('[0-9]{1,20}', row['views']):
            return {'reason': 'missing or imprecise count'}
        if row['published_at']:
            try:
                date = instant(row['published_at'])
            except ValueError:
                return {'reason': 'ambiguous publication time'}
            if date > boundary:
                return {'reason': 'published after observation'}
            dates.add(date)
    if len(dates) > 1:
        return {'reason': 'publication times disagree'}
    if before is None:
        if not dates or min(dates) <= start:
            return {'reason': 'missing baseline for existing or undated Reel'}
        return {'group': 'new', 'gain': int(after['views'])}
    if dates and min(dates) > start:
        return {'reason': 'published after opening observation'}
    gain = int(after['views']) - int(before['views'])
    if gain < 0:
        return {'reason': 'counter decreased', 'change': gain}
    return {'group': 'existing', 'gain': gain}


def compare(first, last, start, end):
    if start >= end:
        raise ValueError('Closing time must follow opening time.')
    account, opening = snapshot(first)
    other, closing = snapshot(last)
    if account != other:
        raise ValueError('Account aliases differ.')
    ledger = []
    for rid in sorted(opening.keys() | closing.keys()):
        a, b = opening.get(rid), closing.get(rid)
        result = delta(a, b, start, end)
        ledger.append(dict(reel=rid, opening=a and a['views'], closing=b and b['views'], **result))
    groups = {}
    for name in ('existing', 'new'):
        gains = [item['gain'] for item in ledger if item.get('group') == name]
        groups[name] = {'count':len(gains), 'views':sum(gains) if gains else None}
    included = sum(item['count'] for item in groups.values())
    total = sum(item.get('gain', 0) for item in ledger) if included else None
    return dict(start=start.isoformat(),end=end.isoformat(),included=included,
                excluded=len(ledger)-included,observed_gain=total,groups=groups,ledger=ledger)


def count(value):
    return '—' if value is None else f'{value:,}'


def render(report):
    cards = [('Observed gains', report['observed_gain']),
             ('Existing Reels', report['groups']['existing']['views']),
             ('New Reels', report['groups']['new']['views'])]
    summary = ''.join(f'<div>{label}<strong>{count(n)}</strong></div>' for label,n in cards)
    def short_time(value):
        return datetime.fromisoformat(value).strftime('%d %b %Y, %H:%M:%S UTC')
    lines = []
    for item in sorted(report['ledger'], key=lambda row: -row.get('gain', -1)):
        note = item.get('reason', item.get('group'))
        def display(value):
            return count(int(value)) if value and re.fullmatch('[0-9]{1,20}', value) else '—'
        cells = (item['reel'], display(item['opening']), display(item['closing']), count(item.get('gain')), note)
        lines.append('<tr>'+''.join('<td>'+escape(str(v if v is not None else '—'))+'</td>' for v in cells)+'</tr>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Reel view changes</title>
<style>
body{{max-width:980px;margin:5vw auto;padding:0 20px;color:#162638;font:16px/1.55 system-ui}}
h1{{letter-spacing:-.04em;margin-bottom:0}}p{{color:#44576d}}
section{{display:flex;flex-wrap:wrap;gap:12px;margin:28px 0}}
section div{{flex:1 1 170px;background:#ecf4f1;padding:20px;border-radius:12px}}
section div:first-child{{background:#123a38;color:white}}strong{{overflow-wrap:anywhere}}strong{{display:block;font-size:2rem}}
article{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
td,th{{text-align:right;border-bottom:1px solid #d6dfe3;padding:10px}}
td:first-child,th:first-child,td:last-child,th:last-child{{text-align:left;overflow-wrap:anywhere}}
time{{display:inline-block}}td:first-child{{font-weight:600}}td:nth-child(4){{color:#137158;font-weight:700}}
@media screen and (max-width:680px){{
h1{{font-size:28px}}section{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:20px 0}}
section div{{padding:15px;min-width:0;font-size:14px}}section div:first-child{{grid-column:1/-1}}
strong{{font-size:1.7rem}}p{{font-size:14px}}time{{display:block}}.arrow{{display:none}}
thead{{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}}
table,tbody{{display:block}}tr{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid #cfd9d8;padding:14px 0;gap:6px}}
td{{border:0;padding:0;text-align:left;overflow-wrap:anywhere}}
td:first-child,td:last-child{{grid-column:1/-1}}td:last-child{{font-size:14px;color:#44576d}}
td:nth-child(2)::before{{content:"Opening"}}td:nth-child(3)::before{{content:"Closing"}}td:nth-child(4)::before{{content:"Gain"}}
td::before{{display:block;font-size:12px;font-weight:400;color:#44576d}}
}}
@media print{{article{{overflow:visible}}tr{{break-inside:avoid}}}}
</style><main><h1>Reel view changes</h1><p><time>From {short_time(report['start'])}</time> <span class="arrow">·</span> <time>To {short_time(report['end'])}</time></p>
<section>{summary}</section>
<b>{report['included']} included · {report['excluded']} excluded</b>
<p>Observed changes in lifetime views on eligible Instagram Reels. Missing baselines count as zero only for confirmed new posts. A dash indicates unavailable data. Excluded rows and unique reach are outside the subtotal.</p>
<article><table><thead><tr><th>Reel</th><th>Opening</th><th>Closing</th><th>Gain</th><th>Assessment</th></tr></thead>
<tbody>{''.join(lines)}</tbody></table></article></main></html>"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path)
    parser.add_argument('last', type=Path)
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    try:
        report = compare(args.first, args.last, instant(args.start), instant(args.end))
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out/'report.json').write_text(json.dumps(report, indent=2)+'\n',encoding='utf-8')
        (args.out/'report.html').write_text(render(report),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k!='ledger'}))
    except (OSError, ValueError, OverflowError, csv.Error) as error:
        parser.error(str(error))
