"""Bound the change in a Reel's displayed view counter after broader sharing."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

UTC = timezone.utc
DIRECT = 'account,reel,captured_at,stage,scope,views'.split(',')
LOG = 'trial,posted_at,hours,due_utc,captured_at,stage,scope,views,shares,follows'.split(',')
STAGES = ['trial', 'handoff', 'everyone']


def instant(value):
    if not re.fullmatch(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', value):
        raise ValueError('Use a timestamp including a UTC offset.')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(UTC)


def read(path, selected, confirm, now):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,29}', selected):
        raise ValueError('Use a short anonymous Reel ID.')
    snapshots, skipped, accounts = [], [], set()
    posted, targets = None, set()
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        log = reader.fieldnames == LOG
        if not log and reader.fieldnames != DIRECT:
            raise ValueError('Use snapshots.csv or the Trial Checkpoints log header.')
        if log and not confirm:
            raise ValueError('Confirm the log covers a single account.')
        for raw in reader:
            line = reader.line_num
            if None in raw or None in raw.values():
                raise ValueError(f'Check the column count on line {line}.')
            row = {k:v.strip() for k,v in raw.items()}
            if row['trial' if log else 'reel'] != selected:
                continue
            if log:
                start, hours = instant(row['posted_at']), int(row['hours'])
                if (not 1 <= hours <= 8760 or hours in targets or
                        (posted is not None and start != posted) or
                        instant(row['due_utc']) != start + timedelta(hours=hours)):
                    raise ValueError('Inconsistent checkpoint schedule.')
                posted = start
                targets.add(hours)
                if not any(row[k] for k in ('captured_at','stage','scope','views','shares','follows')):
                    skipped.append(line)
                    continue
            else:
                accounts.add(row['account'])
                if len(accounts) != 1 or '' in accounts:
                    raise ValueError('Check account identity for the selected Reel.')
            when = instant(row['captured_at'])
            if when > now or (posted is not None and when < posted):
                raise ValueError(f'Impossible observation time on line {line}.')
            if row['scope'] != 'instagram' or not re.fullmatch(r'[0-9]{1,15}', row['views']):
                raise ValueError(f'Need exact Instagram-only cumulative views on line {line}.')
            if row['stage'] not in STAGES or (log and row['stage'] == 'handoff'):
                raise ValueError(f'Confirm the observed distribution stage on line {line}.')
            snapshots.append(dict(at=when.isoformat(), stage=row['stage'], views=int(row['views'])))
    if not snapshots:
        raise ValueError('No populated observations for the selected Reel.')
    snapshots.sort(key=lambda s:instant(s['at']))
    if sum(s['stage']=='handoff' for s in snapshots) > 1:
        raise ValueError('Use at most one verified handoff.')
    for x, y in zip(snapshots, snapshots[1:]):
        if instant(x['at']) == instant(y['at']):
            raise ValueError('Use one snapshot per instant.')
        if STAGES.index(y['stage']) < STAGES.index(x['stage']):
            raise ValueError('The stage went backwards. Check the Reel identity and timestamps.')
        if y['views'] < x['views']:
            raise ValueError('The counter decreased. Check corrections, scope and post identity.')
    return snapshots, skipped


def calculate(rows):
    before = [s for s in rows if s['stage']=='trial']
    after = [s for s in rows if s['stage']=='everyone']
    boundary = next((s for s in rows if s['stage']=='handoff'), None)
    if not after:
        return dict(status='Need a confirmed observation after sharing.')
    if not before and not boundary:
        return dict(status='Missing the last trial or handoff reading.',
                    subsequent_change=after[-1]['views']-after[0]['views'] if len(after)>1 else None)
    left = boundary or before[-1]
    right = boundary or after[0]
    end = after[-1]
    lower = end['views'] - right['views']
    upper = end['views'] - left['views']
    gap = upper - lower
    return dict(status='Counter change after sharing', lower=lower, upper=upper,
                unassigned=gap, verified_handoff=bool(boundary),
                window_start=left['at'], confirmed_from=right['at'], latest=end['at'],
                gap_seconds=(instant(right['at'])-instant(left['at'])).total_seconds(),
                observed_seconds=(instant(end['at'])-instant(right['at'])).total_seconds(),
                latest_views=end['views'])


def report(path, selected, confirm=False, now=None):
    rows, skipped = read(path, selected, confirm, now or datetime.now(UTC))
    return dict(reel=selected, observations=rows, blank_log_lines=skipped, **calculate(rows))


def render(data):
    body = ''
    if data.get('subsequent_change') is not None:
        body = (f'<section><small>SINCE FIRST EVERYONE READING</small>'
                f'<strong>+{data["subsequent_change"]:,}</strong>'
                '<p>The change before that reading is unknown.</p></section>')
    if 'lower' in data:
        lo, hi, gap = data['lower'], data['upper'], data['unassigned']
        amount = f'{lo:,}' if lo == hi else f'{lo:,} to {hi:,}'
        width = 100*lo/hi if hi else 0
        bar = f'<div class="bar"><div style="width:{width:.6f}%"></div></div>' if hi else ''
        explanation = ('Recorded at the switch.' if data['verified_handoff'] else
                       'The switch happened between two observations.')
        caution = ('<p class="notice">Only one reading after sharing. Take another reading to measure subsequent change.</p>'
                   if data['observed_seconds']==0 else '')
        body = f"""<section><small>ADDITIONAL DISPLAYED VIEWS</small><strong>{amount}</strong>
<p>{explanation}</p>{bar}<div class="legend"><b>{lo:,} confirmed after</b>
<b>{gap:,} across the switch</b></div></section>{caution}"""
    rows = ''.join(f"""<tr><td>{s['at'][:-6].replace('T',' ')}</td>
<td>{s['stage'].title()}</td><td>{s['views']:,}</td></tr>""" for s in data['observations'])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>Trial Reel · Share review</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f7f5ed;color:#193735;font:16px/1.46 system-ui}}
main{{max-width:750px;margin:auto;padding:clamp(16px,5vw,48px);overflow-wrap:anywhere}}
small{{font-weight:700;letter-spacing:.08em}}h1{{font:normal clamp(32px,6vw,50px)/1.06 Georgia,serif;
letter-spacing:-.035em;margin:12px 0 25px}}section{{background:#123833;color:white;padding:24px;border-radius:18px}}
strong{{display:block;font-size:clamp(31px,7vw,54px);letter-spacing:-.035em}}
.bar{{margin:20px 0 10px;height:12px;border-radius:8px;background:#ffc18a;overflow:hidden}}
.bar div{{height:100%;background:#9fe6be}}.legend{{display:flex;gap:12px;justify-content:space-between;font-size:14px}}
b:first-child{{color:#9fe6be}}b:last-child{{color:#ffc18a;text-align:right}}.notice{{color:#853608}}
table{{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;border-bottom:1px solid #c2cec7;padding:12px 5px}}td:last-child,th:last-child{{text-align:right}}
footer{{font-size:14px;margin:24px 0}}h2{{font-size:18px;margin:26px 0 5px}}
</style><main><small>TRIAL REELS / {data['reel']}</small><h1>{data['status']}</h1>{body}
<h2>Instagram view history</h2><table><thead><tr><th>Recorded UTC</th><th>Stage</th><th>Views</th></tr></thead>
<tbody>{rows}</tbody></table><footer>Assumes a consistent cumulative counter with no resets.
Delayed reporting is possible. These readings cannot identify followers or isolate the effect of sharing.
Skipped empty log rows: {len(data['blank_log_lines'])}.</footer></main></html>"""


def write(data, out):
    if out.exists() or out.is_symlink():
        raise FileExistsError('Use a new folder.')
    out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        folder = Path(temp)/'result'
        folder.mkdir(mode=0o700)
        (folder/'review.html').write_text(render(data),encoding='utf-8')
        (folder/'review.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
        if out.exists() or out.is_symlink():
            raise FileExistsError('Use a new folder.')
        folder.rename(out)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv',type=Path)
    p.add_argument('--reel',required=True)
    p.add_argument('--confirm-single-account',action='store_true')
    p.add_argument('--out',required=True,type=Path)
    args = p.parse_args()
    try:
        result = report(args.csv,args.reel,args.confirm_single_account)
        write(result,args.out)
        print(json.dumps({k:result[k] for k in ('status','lower','upper','unassigned','subsequent_change') if k in result}))
    except (ValueError,OverflowError,OSError,csv.Error) as ex:
        p.error(str(ex))
