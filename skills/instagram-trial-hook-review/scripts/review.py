"""Pair Instagram Trial Reel openings at the same age without estimating completion."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone, timedelta
from decimal import Decimal as D
from html import escape
import json
from pathlib import Path
import re

HOOK = 'pair arm trial length_s average_watch_s skip_pct'.split()
SNAPSHOT = 'posted_at captured_at stage scope views'.split()
LOG = 'trial posted_at hours due_utc captured_at stage scope views shares follows'.split()


def read(path, fields):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader=csv.DictReader(stream, strict=True)
        if reader.fieldnames != fields:
            raise ValueError('Expected these columns in order: '+', '.join(fields))
        rows=[]
        for i,row in enumerate(reader,2):
            if None in row or None in row.values():
                raise ValueError(f'Check column count on row {i}.')
            rows.append({k:v.strip() for k,v in row.items()})
    if not rows:
        raise ValueError('Add at least one pair of observations.')
    return rows


def instant(value):
    t=datetime.fromisoformat(value.replace('Z','+00:00'))
    if t.tzinfo is None:
        raise ValueError('Every timestamp needs a UTC offset.')
    return t.astimezone(timezone.utc)


def attach(data, log, hours):
    seen={}
    posted={}
    for r in log:
        key=r['trial'],int(r['hours'])
        t=instant(r['posted_at'])
        if (key in seen or not 1<=key[1]<=8760 or posted.setdefault(key[0],t)!=t
                or instant(r['due_utc'])!=t+timedelta(hours=key[1])):
            raise ValueError('Check the schedule for duplicate or inconsistent Trial Checkpoints rows.')
        seen[key]=r
    result=[]
    for r in data:
        snap=seen.get((r['trial'],hours))
        if snap is None:
            raise ValueError('A listed trial is missing the requested checkpoint.')
        result.append({**r, **{k:snap[k] for k in SNAPSHOT}})
    return result


def number(label, value):
    if not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,3})?',value):
        raise ValueError('Use nonnegative decimals with up to three places for '+label+'.')
    if (label=='skip_pct' and D(value)>100) or (label=='length_s' and not D(value)):
        raise ValueError('Check '+label+' range.')
    return D(value)


def interval(value, maximum=None):
    # Sensitivity scenario only: rounding to the last displayed place.
    step=D(1).scaleb(value.as_tuple().exponent)/2
    return max(D(0),value-step),min(maximum,value+step) if maximum is not None else value+step


def change(a,b,skip):
    lo_a,hi_a=interval(a,100 if skip else None)
    lo_b,hi_b=interval(b,100 if skip else None)
    low,high=lo_b-hi_a,hi_b-lo_a
    if low>0:
        advantage='A' if skip else 'B'
    elif high<0:
        advantage='B' if skip else 'A'
    else:
        advantage='overlap'
    return dict(delta=str(b-a),low=str(low),high=str(high),advantage=advantage)


def verify(r,now,hours,minimum,tolerance):
    reasons=[]
    x={k:r[k] for k in ['arm','trial','length_s','average_watch_s','skip_pct']}
    for key in ('length_s','average_watch_s','skip_pct'):
        if r[key]:
            number(key,r[key])
        else:
            reasons.append('missing '+key)
    if r['length_s'] and r['average_watch_s']:
        ratio=D(r['average_watch_s'])/D(r['length_s'])
        x['relative_watch_pct']=str(round(100*ratio,2))
        x['over_runtime']=ratio>1
    if r['stage']!='trial':
        reasons.append('not confirmed in trial distribution')
    if r['scope']!='instagram':
        reasons.append('scope must be Instagram only')
    if not r['views']:
        reasons.append('missing views')
        x['views']=None
    else:
        if not re.fullmatch(r'[0-9]{1,15}',r['views']):
            raise ValueError('Use exact whole views or leave blank.')
        x['views']=int(r['views'])
        if x['views']<minimum:
            reasons.append('below the chosen views floor')
    age=None
    if r['posted_at'] and r['captured_at']:
        posted=instant(r['posted_at'])
        captured=instant(r['captured_at'])
        age=(captured-posted).total_seconds()
        if captured>now or age<0:
            reasons.append('invalid snapshot chronology')
        elif abs(age-hours*3600)>tolerance*60:
            reasons.append('outside target age')
    else:
        reasons.append('missing timestamp')
    x['age_seconds']=age
    return x,reasons


def result_for(watch,skip):
    if 'overlap' in (watch,skip):
        return 'unclear'
    return watch if watch==skip else 'trade-off'


def next_step(signal):
    return {
        'blocked':'Resolve the listed checks before comparing. Never backfill earlier results with current totals.',
        'unclear':'The display precision could change at least one comparison. Seek finer readings or repeat the same two openings.',
        'trade-off':'Inspect the transition into the body. Retest the lower-skip opening with a clearer handoff, keeping the runtime fixed.',
        'A':'Retest opening A on another matched topic and alternate posting order.',
        'B':'Retest opening B on another matched topic and alternate posting order.',
        'mixed':'Review each topic separately. Repeat the pairs with the posting order reversed.'
    }[signal]


def review(rows,hours,minimum,tolerance,confirmed,now):
    if not (1<=hours<=8760 and minimum>=1 and 0<=tolerance<hours*60):
        raise ValueError('Choose a positive target age and views floor, with a smaller nonnegative tolerance.')
    grouped=defaultdict(dict)
    seen=set()
    for r in rows:
        if not all(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,29}',r[k]) for k in ('trial','pair')):
            raise ValueError('Use short anonymous IDs starting with a letter or number.')
        if r['arm'] not in ('A','B') or r['arm'] in grouped[r['pair']] or r['trial'] in seen:
            raise ValueError('Each trial must be unique. Use A and B once per pair.')
        seen.add(r['trial'])
        grouped[r['pair']][r['arm']]=r
    if not grouped:
        raise ValueError('Supply at least one pair.')
    pairs=[]
    for name,group in sorted(grouped.items()):
        issues=[]
        items={}
        if not confirmed:
            issues.append('matched account, organic scope, metric definitions and hook-only changes unconfirmed')
        for arm in 'AB':
            if arm not in group:
                issues.append(f'missing version {arm}')
                continue
            item,reasons=verify(group[arm],now,hours,minimum,tolerance)
            items[arm]=item
            issues.extend(f'{arm} · {reason}' for reason in reasons)
        if len(items)==2:
            a,b=items['A'],items['B']
            if all(i['length_s'] for i in (a,b)) and D(a['length_s'])!=D(b['length_s']):
                issues.append('different runtimes')
            if None not in (a['age_seconds'],b['age_seconds']) and abs(a['age_seconds']-b['age_seconds'])>tolerance*60:
                issues.append('observation ages too far apart')
        pair=dict(pair=name,versions=items,issues=issues,signal='blocked')
        if not issues:
            watch=change(D(a['average_watch_s']),D(b['average_watch_s']),False)
            skip=change(D(a['skip_pct']),D(b['skip_pct']),True)
            pair.update(watch=watch,skip=skip,signal=result_for(watch['advantage'],skip['advantage']))
        pair['next']=next_step(pair['signal'])
        pairs.append(pair)
    signals={p['signal'] for p in pairs}
    signal='blocked' if 'blocked' in signals else next(iter(signals)) if len(signals)==1 else 'mixed'
    return dict(hours=hours,min_views=minimum,tolerance_minutes=tolerance,confirmed=confirmed,
                signal=signal,next=next_step(signal),pairs=pairs)


def title(signal):
    return {'blocked':'Check the inputs','unclear':'Too close at this precision','trade-off':'The metrics disagree',
            'mixed':'No consistent direction','A':'Retest A','B':'Retest B'}[signal]


def signed(value):
    return format(D(value),'+f') if D(value) else '0'


def settings_for(data):
    return f"{data['hours']} h checkpoint · {data['tolerance_minutes']} min tolerance · {data['min_views']:,} views minimum per version"


def brief(data):
    lines=[title(data['signal']),settings_for(data)]
    if len(data['pairs'])>1:
        lines.append(data['next'])
    lines.append('')
    for p in data['pairs']:
        lines.append(p['pair']+' · '+title(p['signal']))
        if p['issues']:
            lines.extend('- '+e for e in p['issues'])
        else:
            lines.append('B minus A · watch '+signed(p['watch']['delta'])+' s · skip '+signed(p['skip']['delta'])+' pp')
        lines.append(p['next'])
        lines.append('')
    lines.append('Watch time divided by length cannot establish completion or replay counts. '
                 'Displayed precision is a sensitivity check only. Distribution is not randomized by this report.')
    return '\n'.join(lines)+'\n'


def metric(row, label, unit):
    who=row['advantage']
    detail='Ranges touch or overlap' if who=='overlap' else 'Favors '+who
    return f"""<div class="metric"><span>{label}</span><b>{signed(row['delta'])} {unit}</b>
    <small>{signed(row['low'])} to {signed(row['high'])} {unit}</small><strong>{detail}</strong></div>"""


def card(pair):
    versions=[]
    for arm,v in pair['versions'].items():
        age='—' if v['age_seconds'] is None else f"{v['age_seconds']/3600:.2f} h"
        views='—' if v['views'] is None else f"{v['views']:,}"
        relative=v.get('relative_watch_pct')
        note=f"{relative}% of runtime" if relative else 'Unavailable'
        if v.get('over_runtime'):
            note+=' · Check replays and units'
        def unit(k,u):
            return escape(v[k])+u if v[k] else '—'
        versions.append(f"""<div class="version"><div class="row"><b>{arm} · {escape(v['trial'])}</b>
        <span>{views} views · {age}</span></div>
        <dl><dt>Average watch</dt><dd>{unit('average_watch_s',' s')}</dd>
        <dt>Runtime</dt><dd>{unit('length_s',' s')}</dd>
        <dt>Skip rate</dt><dd>{unit('skip_pct','%')}</dd></dl><small>{note}</small></div>""")
    if pair['issues']:
        details='<ul>'+''.join('<li>'+escape(issue)+'</li>' for issue in pair['issues'])+'</ul>'
    else:
        details='<h3>B minus A</h3><div class="grid">'+metric(pair['watch'],'Watch time','s')+metric(pair['skip'],'Skip rate','pp')+'</div>'
    return f"""<article><div class="row"><h2>{escape(pair['pair'])}</h2><strong>{title(pair['signal'])}</strong></div>
    <div class="grid">{''.join(versions)}</div>{details}<p>{pair['next']}</p></article>"""


def page(data):
    template=(Path(__file__).resolve().parents[1]/'assets/report.html').read_text(encoding='utf-8')
    settings=settings_for(data)
    return (template.replace('@@SETTINGS@@',settings).replace('@@TITLE@@',title(data['signal']))
            .replace('@@NEXT@@',data['next']).replace('@@CARDS@@',''.join(card(p) for p in data['pairs'])))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('--log',type=Path)
    p.add_argument('--hours',type=int,required=True)
    p.add_argument('--min-views',type=int,required=True)
    p.add_argument('--tolerance-minutes',type=int,default=30)
    p.add_argument('--confirm-paired',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    try:
        rows=read(args.input,HOOK if args.log else HOOK+SNAPSHOT)
        if args.log:
            rows=attach(rows,read(args.log,LOG),args.hours)
        data=review(rows,args.hours,args.min_views,args.tolerance_minutes,
                    args.confirm_paired,datetime.now(timezone.utc))
        files={'review.html':page(data),'brief.txt':brief(data),
               'report.json':json.dumps(data,indent=2,ensure_ascii=False)+'\n'}
        args.out.mkdir(mode=0o700)
        for name,content in files.items():
            (args.out/name).write_text(content,encoding='utf-8')
        count=len(data['pairs'])
        print(f"{count} {'pair' if count==1 else 'pairs'} · {title(data['signal'])}. See review.html.")
    except (OSError,ValueError,OverflowError,csv.Error) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
