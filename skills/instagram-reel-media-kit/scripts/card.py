"""Generate a local aggregate card and a separate, private eligibility audit."""
import argparse
import csv
import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from html import escape
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
RELEASES = ('regular', 'trial', 'graduated')
PARTNERS = ('independent', 'sponsored')


def read(path, template):
    fields = (ROOT/'assets'/template).read_text(encoding='utf-8').strip().split(',')
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if sorted(reader.fieldnames or []) != sorted(fields):
            raise ValueError(f'Use the header from {template}.')
        rows = []
        for raw in reader:
            if None in raw or None in raw.values():
                raise ValueError(f'Check the column count on line {reader.line_num}.')
            rows.append({k:v.strip() for k,v in raw.items()})
    if not rows:
        raise ValueError('No input rows.')
    return rows


def timestamp(value):
    if not re.fullmatch(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', value):
        raise ValueError('Expected time zone.')
    return dt.datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(dt.timezone.utc)


def stats(views):
    if not views:
        return None
    ordered = sorted(views)
    n, total = len(views),sum(views)

    def quartile(k):
        index, rem = divmod((n-1)*k,4)
        return ordered[index] + (ordered[min(index+1,n-1)] - ordered[index])*rem/4

    return dict(n=n, median=quartile(2), mean=total/n, q1=quartile(1), q3=quartile(3),
                top_share=100*ordered[-1]/total if total else None)


def evaluate(rows, first, last, hours, tolerance, release, partnership, now):
    if first>last or hours<=0 or not 0<=tolerance<hours*60:
        raise ValueError('Check the date range and checkpoint tolerance.')
    if release not in RELEASES or partnership not in PARTNERS:
        raise ValueError('Specify the release and partnership.')
    accounts = {r['account'] for r in rows}
    if len(accounts)!=1 or '' in accounts:
        raise ValueError('Use one nonempty account alias.')
    ledger, seen, eligible = [],set(),[]
    for r in rows:
        if not r['reel'] or r['reel'] in seen:
            raise ValueError('Missing or duplicate Reel ID. Supply one snapshot per Reel.')
        seen.add(r['reel'])
        issues = []
        item = dict(reel=r['reel'],reasons=issues)
        ledger.append(item)
        for field,expected in [('scope','instagram'),('boosted','no'),('release',release),
                               ('partnership',partnership)]:
            if r[field]!=expected:
                issues.append(f'{field} must be {expected}')
        if not re.fullmatch('[0-9]{1,15}',r['views']):
            issues.append('missing or imprecise views')
        try:
            start, stop = timestamp(r['published_at']),timestamp(r['measured_at'])
        except (ValueError,OverflowError):
            issues.append('missing or ambiguous timestamp')
            continue
        if not first<=start.date()<=last:
            issues.append('outside publication window')
        if stop<start or stop>now:
            issues.append('impossible measurement time')
        seconds = (stop-start).total_seconds()
        item['age_seconds'] = seconds
        if abs(seconds-hours*3600)>tolerance*60:
            issues.append('outside checkpoint tolerance')
        if not issues:
            item['views'] = int(r['views'])
            eligible.append(item['views'])
    return dict(first=str(first),last=str(last),hours=hours,tolerance_minutes=tolerance,
                release=release,partnership=partnership,excluded=len(rows)-len(eligible),
                summary=stats(eligible),ledger=ledger)


def quote_lines(path, currency):
    if path is None and currency is None:
        return ''
    if not path or not re.fullmatch('[A-Z]{3}',currency or ''):
        raise ValueError('Use a quote CSV and a three-letter uppercase currency together.')
    total = Decimal('0')
    lines = []
    for row in read(path,'quote.csv'):
        label, qty, fee = row['deliverable'],row['quantity'],row['unit_fee']
        if (not label or not re.fullmatch(r'[1-9][0-9]{0,4}',qty)
                or not re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,2})?',fee)):
            raise ValueError('Check the item, quantity and explicit unit fee on each line.')
        price = Decimal(fee)
        amount = price * int(qty)
        total += amount
        lines.append(f'<tr><th scope="row">{escape(label)}</th><td>{qty} × {price:,.2f}</td><td>{amount:,.2f}</td></tr>')
    return f"""<section><h2>Proposed deliverables · {currency}</h2>
<table><thead><tr><th>Scope</th><th>Qty × unit fee</th><th>Subtotal</th></tr></thead>
<tbody>{''.join(lines)}</tbody><tfoot><tr><th colspan="2">Total · {currency}</th>
<td>{total:,.2f}</td></tr></tfoot></table></section>"""


def number(value):
    decimal = Decimal(str(value)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    return f'{decimal:,.2f}'.rstrip('0').rstrip('.')


def card(report, name, quote):
    data = report['summary']
    n = data['n']
    share = 'Undefined at zero total views' if data['top_share'] is None else number(data['top_share'])+'%'
    caution = '<p class="note">Small sample. Individual posts can strongly affect these figures.</p>' if n<5 else ''
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Instagram Reels · Performance summary</title>
<style>
*{{box-sizing:border-box}}body{{background:#f1eee7;color:#193833;margin:0;font:16px/1.45 system-ui}}
main{{max-width:810px;padding:clamp(20px,5vw,54px);margin:auto;background:#fffefa;overflow-wrap:anywhere}}
header{{display:flex;justify-content:space-between;gap:16px;font-size:13px;letter-spacing:.06em;font-weight:650}}
h1{{font:normal clamp(34px,6vw,54px)/1.08 Georgia,serif;letter-spacing:-.04em;margin:1em 0 .4em}}
h2{{font-size:18px;margin:0 0 10px}}p{{color:#48645b}}section{{margin:26px 0}}
.hero{{background:#123831;color:white;padding:24px;border-radius:16px}}
.hero strong{{display:block;font-size:clamp(42px,8vw,66px);letter-spacing:-.05em;color:#d5f68b}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px}}
.grid div{{padding:16px;background:#eef3ed;border-radius:12px;font-size:14px}}
.grid b{{display:block;font-size:clamp(18px,3vw,24px)}}.note{{color:#833a0a}}
table{{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}}
th,td{{border-bottom:1px solid #cad5cc;text-align:right;padding:10px 2px}}
th:first-child{{text-align:left;max-width:17em}}tfoot{{font-weight:700}}tr,.hero,.grid{{break-inside:avoid}}
footer{{border-top:1px solid #cad5cc;padding-top:14px;font-size:13px;color:#48645b}}
@media print{{body,main{{background:white}}main{{padding:0}}.hero,.grid div{{background:white;border:1px solid #bbb;color:#123831}}
.hero strong{{color:#123831}}}}
</style><main><header><span>INSTAGRAM REELS</span><span>{escape(name)}</span></header>
<h1>Views at {report['hours']}&nbsp;hours</h1>
<p>{report['first']} – {report['last']} · UTC<br>
{report['release'].title()} · {report['partnership'].title()} · No boosts</p>
<section><div class="hero">Median views per Reel<strong>{number(data['median'])}</strong>
{n} included · {report['excluded']} excluded</div>
<div class="grid">
<div>Mean views<b>{number(data['mean'])}</b></div>
<div>Top Reel’s share<b>{share}</b></div></div></section>
<h2>Middle 50% of observations</h2>
<p>{number(data['q1'])} to {number(data['q3'])} views · Interpolated quartiles</p>{caution}
{quote}
<footer>Creator-supplied Instagram views only. Each observation is within {report['tolerance_minutes']}
minutes of the checkpoint. The sample keeps both unusually high and zero view counts.
Historical results do not guarantee future views.</footer></main></html>"""


def build(args):
    if args.out.exists() or args.out.is_symlink():
        raise FileExistsError('Choose a new output folder.')
    quote = quote_lines(args.quote,args.currency)
    audit = evaluate(read(args.csv,'reels.csv'),args.from_date,args.to_date,args.hours,
                     args.tolerance_minutes,args.release,args.partnership,dt.datetime.now(dt.timezone.utc))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as temp:
        folder = Path(temp)/'draft'
        folder.mkdir(mode=0o700)
        (folder/'private-audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        if audit['summary']:
            output = card(audit,args.display_name,quote)
            (folder/'card.html').write_text(output,encoding='utf-8')
        if args.out.exists() or args.out.is_symlink():
            raise FileExistsError('The destination already exists.')
        folder.rename(args.out)
    return {'summary':audit['summary'],'excluded':audit['excluded'],'card_created':bool(audit['summary'])}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv',type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--from-date',required=True,type=dt.date.fromisoformat)
    p.add_argument('--to-date',required=True,type=dt.date.fromisoformat)
    p.add_argument('--hours',required=True,type=int)
    p.add_argument('--tolerance-minutes',type=int,default=30)
    p.add_argument('--release',choices=RELEASES,required=True)
    p.add_argument('--partnership',choices=PARTNERS,required=True)
    p.add_argument('--quote',type=Path)
    p.add_argument('--currency')
    p.add_argument('--display-name',default='')
    try:
        print(json.dumps(build(p.parse_args())))
    except (ValueError,OSError,csv.Error) as error:
        p.error(str(error))
