"""Compare Instagram keyword requests with resource-message records or check dashboard totals."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import unicodedata

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
ACTIONS = {
    'wrong': ('Different resource', 'Compare the actual destination to the promise on this post. Check the copied rule before making changes.'),
    'conflict': ('Conflicting status', 'Check the original log for the same message marked failed despite delivery or click evidence.'),
    'multiple': ('Multiple resource messages', 'Check retries and follow-ups by message ID. Multiple records do not prove duplicate delivery.'),
    'failed': ('Failure recorded', 'Inspect the provider error and verify the destination. Avoid automatic resends.'),
    'unknown': ('Destination missing', 'Check the actual resource destination before assigning credit.'),
    'missing': ('No linked event', 'Check export coverage, comment IDs, rule scope and exclusions. A missing row cannot prove failure.'),
    'opening': ('Opening only', 'Look for a required button tap or another pending step before the resource.'),
    'sent': ('Send recorded', 'The expected resource has a send record. Delivery remains unconfirmed.'),
    'delivered': ('Delivery recorded', 'A delivery event alone does not establish that someone used the resource.'),
    'clicked': ('Link click recorded', 'Check the destination separately. A click cannot confirm a download.'),
    'changed': ('Split this window', 'Separate periods with and without an opening DM before comparing counts.'),
    'mismatch': ('Check the count definitions', 'Verify the automation, dates, time zone, reporting delays and whether the opening setting changed.'),
    'gap': ('Check the opening step', 'Check interaction with the opening button and other required steps. The gap cannot identify people who missed a DM.'),
    'equal': ('Matching counts', 'Counts agree. Individual delivery and the actual resource remain unverified.'),
    'empty': ('No activity reported', 'Check date filters, automation status and which posts are included.'),
}


def read(path, kind):
    expected = (ASSETS / (kind+'.csv')).read_text(encoding='utf-8').strip().split(',')
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != expected:
            raise ValueError(f'Expected {kind} header: '+', '.join(expected))
        for n,row in enumerate(reader,2):
            if None in row or None in row.values():
                raise ValueError(f'Check {kind} record {n} for missing or extra cells.')
            yield {k:v.strip() for k,v in row.items()}


def alias(value):
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,63}', value):
        raise ValueError('Use nonempty anonymous IDs with 1–64 letters, digits, underscores or hyphens.')
    return value


def key(text):
    return ' '.join(unicodedata.normalize('NFKC',text).casefold().split())


def number(value):
    if not re.fullmatch('[0-9]{1,15}',value):
        raise ValueError('Enter whole counts without separators. Never substitute zero for missing data.')
    return int(value)


def totals(rows):
    seen = set()
    items = []
    for n,row in enumerate(rows,2):
        post = alias(row['post'])
        opening = row['opening']
        if post in seen or opening not in ('on','off','changed','unknown'):
            raise ValueError(f'Use one row per post and check opening mode on record {n}.')
        seen.add(post)
        runs,sends = number(row['runs']),number(row['sends'])
        if opening in ('changed','unknown'):
            state = 'changed'
        elif sends>runs or (opening=='off' and sends!=runs):
            state = 'mismatch'
        elif sends<runs:
            state = 'gap'
        else:
            state = 'equal' if runs else 'empty'
        items.append(dict(record=n, opening=opening, runs=runs, sends=sends, state=state,
                          difference=runs-sends if state in ('equal','gap','empty') else None))
    if not items:
        raise ValueError('Provide at least one dashboard row.')
    return dict(mode='totals',items=items)


def classify(messages, expected):
    resources = [m for m in messages if m['step']=='resource']
    flags = []
    if any(m['asset'] and m['asset']!=expected for m in resources):
        flags.append('wrong')
    if any('failed' in m['states'] and set(m['states']) & {'delivered','clicked'} for m in messages):
        flags.append('conflict')
    if len(resources)>1:
        flags.append('multiple')
    if any('failed' in m['states'] for m in messages):
        flags.append('failed')
    if any(not m['asset'] for m in resources):
        flags.append('unknown')
    if flags:
        return flags
    if not resources:
        return ['opening' if messages else 'missing']
    return [next(s for s in ('clicked','delivered','sent') if s in resources[0]['states'])]


def reconcile(promises, comments, events):
    routes = defaultdict(dict)
    for n,row in enumerate(promises,2):
        post,word,asset = alias(row['post']),key(row['keyword']),alias(row['asset'])
        if not word or word in routes[post]:
            raise ValueError(f'Check missing or duplicated keyword on promises record {n}.')
        routes[post][word] = (asset,n)
    if not routes:
        raise ValueError('Map at least one keyword to a resource.')
    index,requests,skipped = {},{},defaultdict(list)
    for n,row in enumerate(comments,2):
        post,cid,author = (alias(row[k]) for k in ('post','id','author'))
        text = key(row['text'])
        if (post,cid) in index:
            if index[post,cid][:2] != (author,text):
                raise ValueError(f'Conflicting comment identity on record {n}.')
            skipped['duplicate'].append(n)
            continue
        index[post,cid] = (author,text,None)
        if post not in routes:
            skipped['unmapped'].append(n)
        elif text not in routes[post]:
            if not text:
                skipped['blank'].append(n)
            elif any(word in text for word in routes[post]):
                skipped['partial'].append(n)
            else:
                skipped['other'].append(n)
        else:
            asset,route = routes[post][text]
            group = (post,author,asset)
            index[post,cid] = (author,text,group)
            req = requests.setdefault(group,dict(comments=[],promises=[],messages=[]))
            req['comments'].append(n)
            if route not in req['promises']:
                req['promises'].append(route)
    if not index:
        raise ValueError('Provide at least one comment record.')

    logs = {}
    unmatched = defaultdict(list)
    for n,row in enumerate(events,2):
        mid,post,cid,author = (alias(row[k]) for k in ('message','post','comment','author'))
        step,asset,state = (row[k] for k in ('step','asset','status'))
        if step not in ('opening','resource') or state not in ('sent','delivered','clicked','failed'):
            raise ValueError(f'Check event step and status on record {n}.')
        if asset:
            alias(asset)
            if step=='opening':
                raise ValueError(f'An opening cannot claim a resource on event record {n}.')
        identity = (post,cid,author,step)
        if mid not in logs:
            logs[mid] = (identity,dict(step=step,asset=asset,states=[],events=[]))
        old,m = logs[mid]
        if old!=identity or (asset and m['asset'] and m['asset']!=asset):
            raise ValueError(f'Inconsistent message ID on event record {n}.')
        m['asset'] = asset or m['asset']
        if state not in m['states']:
            m['states'].append(state)
        m['events'].append(n)
    for (post,cid,author,_),m in logs.values():
        linked = index.get((post,cid))
        if not linked:
            unmatched['absent'].extend(m['events'])
        elif linked[0]!=author:
            unmatched['author'].extend(m['events'])
        elif linked[2] is None:
            unmatched['excluded'].extend(m['events'])
        else:
            requests[linked[2]]['messages'].append(m)

    items = []
    for (_,_,expected),req in requests.items():
        states = classify(req['messages'], expected)
        for m in req['messages']:
            m['destination'] = ('n/a' if m['step']=='opening' else 'unknown' if not m['asset']
                                else 'match' if m['asset']==expected else 'different')
            del m['asset']
        items.append(dict(req,state=states[0],flags=states))
    return dict(mode='records',items=items,skipped=dict(skipped),unmatched=dict(unmatched),
                matches=sum(len(i['comments']) for i in items),
                repeated=sum(len(i['comments'])-1 for i in items))


REASONS = {'duplicate':'Repeated comment ID','blank':'Empty text','partial':'Keyword within longer text',
           'other':'Other comments','unmapped':'Post without a promise','absent':'Cannot find this post and comment',
           'author':'Different author on comment','excluded':'Outside exact matches'}


def refs(rows):
    return ', '.join(map(str,rows)) or '—'


def detail(item):
    if 'record' in item:
        gap = '' if item['difference'] is None else ' · Difference '+str(item['difference'])
        return (f"<li><b>Totals #{item['record']} · Opening {item['opening']}</b>"
                f"<br>{item['runs']:,} runs · {item['sends']:,} sends{gap}</li>")
    notes = ' · '.join(ACTIONS[s][0] for s in item['flags'][1:])
    parts = [f"<li><b>Comments #{refs(item['comments'])}</b> · Promises #{refs(item['promises'])}"]
    if notes:
        parts.append('<br>'+notes)
    for m in item['messages']:
        dest = '' if m['step']=='opening' else ' · Destination '+m['destination']
        parts.append(f"<br>Events #{refs(m['events'])} · {m['step'].title()} · {', '.join(m['states'])}{dest}")
    return ''.join(parts)+'</li>'


def render(data):
    items = data['items']
    if data['mode']=='records':
        heading = 'Keyword requests'
        metrics = [(data['matches'],'Exact comments'),(len(items),'Request groups'),
                   (data['repeated'],'Repeat requests'),(sum(map(len,data['unmatched'].values())),'Unlinked event rows')]
        note = ('One group per post, author and promised resource. Repeats stay together. '
                'Only exact keyword matches enter the review. Check all labels on flagged groups.')
    else:
        heading = 'Automation totals'
        counts = Counter(i['state'] for i in items)
        metrics = [(len(items),'Post rows'),(counts['gap'],'Opening gaps'),(counts['mismatch'],'Check counts'),(counts['changed'],'Check settings')]
        note = ('Compare a single fixed automation per post over the same reporting window. '
                'Runs and Sends cannot establish individual delivery, link destination or downloads.')
    cards = ''.join(f'<div><b>{v:,}</b>{label}</div>' for v,label in metrics)
    groups = defaultdict(list)
    for item in items:
        groups[item['state']].append(detail(item))
    sections = []
    for state,(title,action) in ACTIONS.items():
        if state in groups:
            html = ''.join(groups[state])
            sections.append(f'<details><summary>{title} · {len(groups[state])}</summary><p>{action}</p><ul>{html}</ul></details>')
    if not items:
        sections.append('<p>No exact requests. Check the post mapping, keyword spelling and excluded comments.</p>')
    for key_name,label in [('unmatched','Unlinked events'),('skipped','Excluded comments')]:
        for reason,rows in data.get(key_name,{}).items():
            sections.append(f'<details><summary>{label} · {len(rows)} · {REASONS[reason]}</summary><p>Records #{refs(sorted(rows))}</p></details>')
    return (ASSETS/'report.html').read_text(encoding='utf-8').replace('@@TITLE@@',heading).replace(
        '@@CARDS@@',cards).replace('@@NOTE@@',note).replace('@@BODY@@',''.join(sections))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(dest='mode', required=True)
    for mode,fields in [('records',('promises','comments','events')),('totals',('totals',))]:
        parser = modes.add_parser(mode)
        for field in fields:
            parser.add_argument(field,type=Path)
        parser.add_argument('--out',required=True,type=Path)
    args = p.parse_args()
    try:
        if args.mode=='totals':
            data = totals(read(args.totals,'totals'))
        else:
            data = reconcile(read(args.promises,'promises'),read(args.comments,'comments'),read(args.events,'events'))
        page = render(data)
        args.out.mkdir(mode=0o700)
        (args.out/'review.html').write_text(page,encoding='utf-8')
        (args.out/'review.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
        print('Open review.html locally. No messages sent.')
    except (OSError,ValueError,csv.Error) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
