"""Compare typical Reel views before and after a publication without counting its variants."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from html import escape
import json
from pathlib import Path
import re
from statistics import median

UTC = timezone.utc
TEMPLATES = Path(__file__).resolve().parents[1] / 'assets'
LOG = 'trial posted_at hours due_utc captured_at stage scope views shares follows'.split()


def fields(name):
    return (TEMPLATES / name).read_text(encoding='utf-8').strip().split(',')


def instant(value):
    if not re.fullmatch(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)',value):
        raise ValueError('Use a timestamp with a UTC offset.')
    return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(UTC)


def alias(value):
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,29}',value):
        raise ValueError('Use anonymous IDs of up to 30 letters, numbers, underscores or hyphens.')
    return value


def rows(path, headers):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream,strict=True)
        if reader.fieldnames not in headers:
            raise ValueError('Check the CSV header and column order.')
        for n,row in enumerate(reader,2):
            if None in row or None in row.values():
                raise ValueError(f'Check column count on record {n}.')
            yield {k:v.strip() for k,v in row.items()}


def load(path, hours, stage, confirmed):
    account=None
    selected=[]
    known={}
    seen=set()
    for r in rows(path,[LOG,fields('history.csv')]):
        if 'trial' in r:
            if not confirmed or stage!='trial':
                raise ValueError('Trial logs need trial mode and one confirmed organic account.')
            rid=alias(r['trial'])
            h=int(r['hours'])
            t=instant(r['posted_at'])
            if (not 1<=h<=8760 or known.setdefault(rid,t)!=t or
                    instant(r['due_utc'])!=t+timedelta(hours=h) or (rid,h) in seen):
                raise ValueError('Inconsistent checkpoint schedule.')
            seen.add((rid,h))
            if h!=hours:
                continue
            r.update(reel=rid,boosted='no')
        else:
            current=alias(r['account'])
            if account is not None and account!=current:
                raise ValueError('Use one account at a time.')
            account=current
        selected.append(r)
    if known and known.keys()!={r['reel'] for r in selected}:
        raise ValueError('Every trial must have the requested checkpoint row, even if empty.')
    return selected


def source_map(path):
    result={}
    for row in rows(path,[fields('sources.csv')]):
        rid=alias(row['reel'])
        if rid in result:
            raise ValueError('Assign each Reel to one source.')
        result[rid]=alias(row['source'])
    return result


def inspect(r, posted, stage, hours, minutes, now):
    reasons=[]
    for k,want in [('stage',stage),('scope','instagram'),('boosted','no')]:
        if r[k]!=want:
            reasons.append(f'{k} must be {want}')
    views=int(r['views']) if re.fullmatch('[0-9]{1,15}',r['views']) else None
    if views is None:
        reasons.append('missing or rounded views')
    age=None
    try:
        captured=instant(r['captured_at'])
        age=(captured-posted).total_seconds()
        if captured>now or age<0:
            reasons.append('invalid chronology')
        elif abs(age-hours*3600)>minutes*60:
            reasons.append('outside checkpoint tolerance')
    except (ValueError,OverflowError):
        reasons.append('missing or invalid capture time')
    return dict(reel=r['reel'],posted=posted.isoformat(),age_seconds=age,views=views,issues=reasons)


def summary(items):
    counts=sorted(x['views'] for x in items)
    # The lowest and highest possible medians follow from dropping a max or min.
    mid=median(counts)
    best=min(abs(x-mid) for x in counts)
    return dict(median=mid, low=median(counts[:-1]), high=median(counts[1:]),
                typical=[x['reel'] for x in items if abs(x['views']-mid)==best])


def compare(records, anchor, sources, hours, minutes, size, stage, now):
    if not 1<=hours<=8760 or not 0<=minutes<hours*60 or size<3 or stage not in ('regular','trial'):
        raise ValueError('Check stage, target hours, tolerance and window size (at least 3).')
    dates={}
    for r in records:
        rid=alias(r['reel'])
        when=instant(r['posted_at'])
        if rid in dates or when>now:
            raise ValueError('Duplicate ID or future publication.')
        dates[rid]=when
    if anchor not in dates:
        raise ValueError('Include the anchor Reel in this account history.')
    if sources is None:
        sources={i:i for i in dates}
    if dates.keys()!=sources.keys():
        raise ValueError('Source mapping must cover exactly the supplied Reels.')
    pivot=dates[anchor]
    limit=pivot-timedelta(hours=hours,minutes=minutes)
    groups={'before':[], 'after':[]}
    excluded=[]
    problems=[]
    first={}
    for r in sorted(records,key=lambda x:(dates[x['reel']],x['reel'])):
        rid=r['reel']
        posted=dates[rid]
        src=sources[rid]
        if src==sources[anchor]:
            reason='anchor family'
        elif src in first:
            if first[src]==posted:
                problems.append('Tied first publication times within a source. Check timestamp precision.')
            reason='later version of one source'
        else:
            first[src]=posted
            if limit<=posted<=pivot:
                reason='observation window overlaps anchor'
            else:
                side='before' if posted<pivot else 'after'
                groups[side].append(r)
                continue
        excluded.append(dict(reel=rid,reason=reason))
    chosen={}
    for side,group in groups.items():
        if side=='before':
            group.reverse()
        if len(group)<size:
            problems.append(f'Need {size-len(group)} more distinct originals {side} the anchor.')
        if len(group)>size and dates[group[size-1]['reel']]==dates[group[size]['reel']]:
            problems.append(f'Tied publication times at the {side} selection boundary.')
        excluded.extend(dict(reel=r['reel'],reason='outside fixed window') for r in group[size:])
        window=sorted(group[:size],key=lambda x:(dates[x['reel']],x['reel']))
        chosen[side]=[inspect(r,dates[r['reel']],stage,hours,minutes,now) for r in window]
    chosen_rows=chosen['before']+chosen['after']
    if any(x['issues'] for x in chosen_rows):
        problems.append('Resolve the flagged snapshots. No other Reel has been substituted.')
    elif chosen_rows:
        ages=[x['age_seconds'] for x in chosen_rows]
        if max(ages)-min(ages)>minutes*60:
            problems.append('Selected observation ages are too far apart.')
    data=dict(anchor=anchor,posted=pivot.isoformat(),hours=hours,minutes=minutes,size=size,stage=stage,
              groups=chosen,excluded=excluded,problems=list(dict.fromkeys(problems)),direction='blocked')
    if problems:
        return data
    before,after=map(summary,[chosen['before'],chosen['after']])
    base=before['median']
    delta=after['median']-base
    lower=after['low']-before['high']
    upper=after['high']-before['low']
    direction='higher' if lower>0 else 'lower' if upper<0 else 'level' if lower==upper==0 else 'sensitive'
    pct=None if not base else format(Decimal(str(delta))*100/Decimal(str(base)),'.2f')
    data.update(before=before,after=after,change=delta,percent=pct,low=lower,high=upper,
                direction=direction,above=sum(x['views']>base for x in chosen['after']))
    return data


def number(x):
    return f'{x:,.1f}'.removesuffix('.0')


def signed(x):
    return ('+' if x>0 else '')+number(x)


HEADINGS={
    'higher':('Higher typical views','Check which later originals beat the earlier median. Test one shared feature on a fresh topic.'),
    'lower':('Lower typical views','Inspect the later topics, audience and distribution before changing the opening.'),
    'level':('Same median','The middle stayed level. Inspect the spread before planning another test.'),
    'sensitive':('Direction is sensitive','Dropping one original from each side can erase or change the direction. Collect another fixed window before deciding.'),
    'blocked':('Check the comparison','Keep the selected rows. Verify missing evidence or plan a new comparison if a snapshot cannot be recovered.')
}


def render(data):
    title,advice=HEADINGS[data['direction']]
    blocked=data['direction']=='blocked'
    meta=f"{data['stage'].title()} · {data['hours']} h · ±{data['minutes']} min · {data['size']} originals per side"
    labels=Counter(x['reason'] for x in data['excluded'])
    notes=' · '.join(f'{label.capitalize()} ({n})' for label,n in labels.items())
    if blocked:
        headline='<ul>'+''.join(f'<li>{escape(s)}</li>' for s in data['problems'])+'</ul>'
    else:
        pct=data['percent']
        relative='No percentage from a zero baseline' if pct is None else f'{pct}% change'
        headline=f"""<div class="stat">{signed(data['change'])} views</div>
        <p>{relative} · {data['above']} of {data['size']} later originals above the earlier median</p>
        <p>Drop one original from each side and the median difference ranges from
        {signed(data['low'])} to {signed(data['high'])} views.</p>"""
    high=max((x['views'] or 0 for group in data['groups'].values() for x in group),default=0) or 1
    panels=[]
    for side,items in data['groups'].items():
        heading='Review pending' if blocked else number(data[side]['median'])+' median views'
        lines=[]
        typical=set() if blocked else set(data[side]["typical"])
        for x in items:
            count='—' if x['views'] is None else number(x['views'])
            bar='' if blocked else f'<div class="track"><i style="width:{100*x["views"]/high:.4f}%"></i></div>'
            issues=' · '.join(x['issues'])
            tag='<small class="typical">Closest to median</small>' if not blocked and x['reel'] in typical else ''
            lines.append(f"""<li><span>{escape(x['reel'])}{tag} <small>{x['posted'][:10]}</small></span>
                <b>{count}</b>{bar}<em>{escape(issues)}</em></li>""")
        panels.append(f'<section><h2>{side.title()}</h2><strong>{heading}</strong><ol>{"".join(lines)}</ol></section>')
    page=(TEMPLATES/'report.html').read_text(encoding='utf-8')
    for k,v in dict(title=title,advice=advice,meta=meta,headline=headline,panels=''.join(panels),
                    anchor=escape(data['anchor']),when=data['posted'][:10],notes=notes).items():
        page=page.replace('@@'+k+'@@',v)
    return page


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',type=Path)
    p.add_argument('--anchor',required=True)
    p.add_argument('--stage',required=True,choices=('regular','trial'))
    p.add_argument('--hours',required=True,type=int)
    p.add_argument('--size',required=True,type=int)
    p.add_argument('--tolerance-minutes',type=int,default=30)
    p.add_argument('--confirm-one-organic-account',action='store_true')
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--sources',type=Path)
    mode.add_argument('--distinct',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    try:
        records=load(args.file,args.hours,args.stage,args.confirm_one_organic_account)
        sources=source_map(args.sources) if args.sources else None
        data=compare(records,args.anchor,sources,args.hours,args.tolerance_minutes,args.size,args.stage,datetime.now(UTC))
        html=render(data)
        args.out.mkdir(mode=0o700)
        (args.out/'report.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
        (args.out/'review.html').write_text(html,encoding='utf-8')
        print(HEADINGS[data['direction']][0]+'. Open review.html locally.')
    except (ValueError,OSError,OverflowError,csv.Error) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
