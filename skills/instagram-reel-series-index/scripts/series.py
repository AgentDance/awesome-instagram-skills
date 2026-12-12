"""Prepare a private checklist and a standalone viewer index of approved Instagram Reels."""
import argparse
from base64 import b64encode
import csv
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
EPISODES = 'episode title status permalink approved'.split()
PLAN = 'series episode slot topic spoken_hook formula score change'.split()
STATES = ('public', 'draft', 'trial', 'scheduled', 'archived', 'unknown')


def records(path, fields):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader=csv.DictReader(f, strict=True)
        if reader.fieldnames!=fields:
            raise ValueError('Use the exact header '+', '.join(fields))
        for n,row in enumerate(reader,2):
            if None in row or None in row.values():
                raise ValueError(f'Check column count on record {n}.')
            yield {k:v.strip() for k,v in row.items()}


def number(text):
    if not re.fullmatch('[0-9]{1,4}',text) or not int(text):
        raise ValueError('Use episode numbers 1–9999.')
    return int(text)


def label(text, limit):
    text=text.strip()
    if not text or len(text)>limit or re.search(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]',text):
        raise ValueError(f'Use a single line of 1–{limit} characters without control codes.')
    return text


def permalink(value):
    if not value.isascii() or re.search(r'[\x00-\x20\x7f\\]',value):
        raise ValueError('Use a direct Instagram Reel permalink.')
    parsed=urlsplit(value)
    match=re.fullmatch(r'/(?:([a-zA-Z0-9_.]{1,30})/)?reels?/([a-zA-Z0-9_-]{5,32})/?',parsed.path)
    if (parsed.scheme!='https' or parsed.netloc.lower() not in
            ('www.instagram.com','instagram.com','m.instagram.com') or not match or
            (match[1] or '').lower() in ('share','.','..')):
        raise ValueError('Use a verified https Instagram Reel permalink, without share redirects.')
    return 'https://www.instagram.com/reel/'+match[2]+'/'


def prepare(plan, series, target):
    draft={}
    for row in records(plan,PLAN):
        if row['series']!=series:
            continue
        n=number(row['episode'])
        if n in draft:
            raise ValueError('Duplicate episode number in this series.')
        topic=label(row['topic'],100)
        if topic[0] in '=+-@':
            raise ValueError('Use plain topic labels without formula prefixes.')
        draft[n]=topic
    if not draft:
        raise ValueError('No matching series. Choose the exact name from the plan.')
    with target.open('x',newline='',encoding='utf-8') as f:
        writer=csv.writer(f)
        writer.writerow(EPISODES)
        for n,topic in sorted(draft.items()):
            writer.writerow([n,topic,'draft','','no'])
    return len(draft)


def inspect(rows, allow_gaps):
    seen=set()
    excluded=[]
    by_url={}
    visible=[]
    for i,row in enumerate(rows,2):
        n=number(row['episode'])
        if n in seen:
            raise ValueError(f'Record {i} repeats episode {n}.')
        seen.add(n)
        state=row['status']
        if state not in STATES or row['approved'] not in ('yes','no',''):
            raise ValueError(f'Check status and approval on record {i}.')
        approved=row['approved']=='yes' and state=='public'
        try:
            url=permalink(row['permalink'])
        except ValueError:
            if approved:
                raise ValueError(f'Check the verified Reel permalink on record {i}.') from None
            url=None
        if url:
            if url in by_url:
                raise ValueError(f'Records {by_url[url]} and {i} use the same Reel. Resolve the conflict.')
            by_url[url]=i
        if not approved:
            excluded.append(dict(record=i,episode=n,reason=state if state!='public' else 'unapproved'))
            continue
        visible.append(dict(episode=n,title=label(row['title'],100),url=url))
    visible.sort(key=lambda v:v['episode'])
    numbers=[v['episode'] for v in visible]
    gaps=sorted(set(range(1,max(numbers,default=0)+1))-set(numbers))
    blocked=not numbers or (bool(gaps) and not allow_gaps)
    audit=dict(included=numbers,excluded=excluded,gaps=gaps,allow_gaps=allow_gaps,blocked=blocked)
    return visible,audit


def render(items,title,creator):
    if not items:
        raise ValueError('No approved episodes.')
    title=escape(label(title,80))
    creator=escape(label(creator,60))
    cards=[]
    for item in items:
        n=item['episode']
        text=escape(item['title'])
        cards.append(f"""<li data-part="{n}"><a href="{item['url']}" target="_blank" rel="noopener noreferrer">
            <span class="num"><span class="sr">Part </span>{n:02d}</span>
            <b dir="auto">{text}</b><span aria-hidden="true">↗</span></a></li>""")
    template=(ASSETS/'index.html').read_text(encoding='utf-8')
    script=(ASSETS/'viewer.js').read_text(encoding='utf-8')
    digest=b64encode(sha256(script.encode()).digest()).decode('ascii')
    count=len(items)
    values=dict(title=title,creator=creator,cards=''.join(cards),total=f"{count} episode"+('s' if count!=1 else ''),
                script=script,digest=digest)
    return re.sub('@@([a-z]+)@@',lambda m:values[m[1]],template)


def build(args):
    items, audit=inspect(records(args.file,EPISODES),args.allow_gaps)
    html=None if audit['blocked'] else render(items,args.title,args.creator)
    args.out.mkdir(mode=0o700)
    (args.out/'private-audit.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    if html is None:
        return False
    folder=args.out/'public'
    folder.mkdir()
    (folder/'index.html').write_text(html,encoding='utf-8')
    return True


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='mode',required=True)
    draft=sub.add_parser('prepare')
    draft.add_argument('plan',type=Path)
    draft.add_argument('--series',required=True)
    draft.add_argument('--out',type=Path,required=True)
    make=sub.add_parser('build')
    make.add_argument('file',type=Path)
    make.add_argument('--title',required=True)
    make.add_argument('--creator',required=True)
    make.add_argument('--allow-gaps',action='store_true')
    make.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    try:
        if args.mode=='prepare':
            n=prepare(args.plan,args.series,args.out)
            print(f'Prepared {n} drafts. Verify titles and Reel links before approval.')
        elif build(args):
            print('Preview public/index.html. Keep the CSV and private-audit.json private. Nothing was uploaded.')
        else:
            p.exit(1,'No page generated. Check for missing parts or approvals in private-audit.json.\n')
    except (ValueError,OSError,csv.Error) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
