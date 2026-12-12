"""Reconcile creator and brand snapshots for a single Instagram Collab campaign."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

FIELDS = 'post source captured_at scope delivery views reach saves follow_scope follows'.split()
METRICS = ('views', 'reach', 'saves', 'follows')
LABELS = ('Views', 'Accounts reached', 'Saves', 'Follows to target')


def post_id(value):
    if re.fullmatch(r'[A-Za-z0-9_-]{5,32}', value):
        return value
    url = urlsplit(value)
    match = re.fullmatch(r'/(?:[a-zA-Z0-9_.]{1,30}/)?(?:p|reel|reels)/([a-zA-Z0-9_-]{5,32})/?', url.path)
    if (url.scheme != 'https' or url.netloc.lower() not in
            ('www.instagram.com','instagram.com','m.instagram.com') or not match
            or url.path.startswith('/share/')):
        raise ValueError('Use the direct Instagram post permalink or its case-sensitive shortcode.')
    return match[1]


def instant(value):
    t = datetime.fromisoformat(value.replace('Z','+00:00'))
    if t.tzinfo is None or 'T' not in value:
        raise ValueError('Use timestamps with T and a UTC offset.')
    return t.astimezone(timezone.utc)


def count(value):
    if not re.fullmatch('[0-9]{1,15}', value):
        raise ValueError('Counts must be whole numbers without suffixes or separators.')
    return int(value)


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = csv.DictReader(stream, strict=True)
        if rows.fieldnames != FIELDS:
            raise ValueError('Expected header: '+', '.join(FIELDS))
        for n, row in enumerate(rows, 2):
            if None in row or None in row.values():
                raise ValueError(f'Check column count on row {n}.')
            yield {k:v.strip() for k,v in row.items()}


def audit(rows, cutoff, minutes, delivery, expected, before=None, after=None, since=None):
    if cutoff > datetime.now(timezone.utc) or not 0 <= minutes <= 1440:
        raise ValueError('Choose a past cutoff and a capture window of 0 to 1440 minutes.')
    if delivery not in ('organic','total') or expected < 1:
        raise ValueError('Choose organic or total and a positive number of unique posts.')
    start = cutoff - timedelta(minutes=minutes)
    if sum(v is not None for v in (before,after,since)) not in (0,3):
        raise ValueError('Supply the start timestamp and both target follower counts together.')
    if since is not None and instant(since) >= start:
        raise ValueError('The account baseline must precede the snapshot window.')
    groups = {}
    for n,row in enumerate(rows, 2):
        try:
            key = post_id(row['post'])
            if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,29}',row['source']):
                raise ValueError('Provide a short anonymous source label.')
            captured = instant(row['captured_at']) if row['captured_at'] else None
            values = {k: count(row[k]) if row[k] else None for k in METRICS}
        except (ValueError, OverflowError) as exc:
            raise ValueError(f'Row {n} — {exc}') from exc
        issues = []
        if captured is None or not start <= captured <= cutoff:
            issues.append('missing capture time or outside the window')
        if row['delivery'] != delivery:
            issues.append('different or unknown distribution')
        if row['scope'] != 'ig-post':
            issues.append('shared Instagram post totals unconfirmed')
        if row['follow_scope'] != 'target-post' and values['follows'] is not None:
            issues.append('target account attribution unconfirmed for follows')
            values['follows'] = None
        entry = dict(row=n, source=row['source'], captured=row['captured_at'], issues=issues)
        group = groups.setdefault(key, dict(records=[], candidates={k:[] for k in METRICS}))
        group['records'].append(entry)
        if captured and start <= captured <= cutoff and row['delivery'] == delivery and row['scope'] == 'ig-post':
            for k,v in values.items():
                if v is not None:
                    group['candidates'][k].append(dict(row=n, value=v))

    if len(groups) != expected:
        raise ValueError(f'Found {len(groups)} unique posts, expected {expected}. Check missing links and aliases.')
    totals = {}
    coverage = {}
    for i,group in enumerate(groups.values(),1):
        group.update(number=i, resolved={}, checks={})
        for k,observations in group['candidates'].items():
            values = {o['value'] for o in observations}
            group['resolved'][k] = next(iter(values)) if len(values)==1 else None
            if not values:
                group['checks'][k]='missing'
            elif len(values)>1:
                group['checks'][k]='conflict'
    for k in METRICS:
        numbers = [g['resolved'][k] for g in groups.values() if g['resolved'][k] is not None]
        coverage[k] = len(numbers)
        totals[k] = None
        if len(numbers) == expected:
            totals[k] = [max(numbers),sum(numbers)] if k == 'reach' else sum(numbers)
    return dict(start=start.isoformat(), cutoff=cutoff.isoformat(), delivery=delivery,
                posts=groups, observations=sum(len(g['records']) for g in groups.values()),
                coverage=coverage, totals=totals,
                baseline=instant(since).isoformat() if since else None,
                net_change=None if before is None else count(after)-count(before))


def display(value):
    if value is None:
        return 'Pending'
    if isinstance(value,list):
        a,b = value
        return f'{a:,}–{b:,}' if a!=b else f'{a:,}'
    return f'{value:,}'


def render(data):
    posts = data['posts']
    size = len(posts)
    cards = []
    for k,label in zip(METRICS,LABELS):
        if k=='reach' and size>1:
            label='Possible combined reach'
        cards.append(f"""<section><span>{label}</span><strong>{display(data['totals'][k])}</strong>
            <small>{data['coverage'][k]} of {size} posts resolved</small></section>""")
    detail = []
    for p in posts.values():
        cells = ''.join(f'<div><span>{label}</span><b>{p["checks"].get(k,display(p["resolved"][k]))}</b></div>'
                        for k,label in zip(METRICS,LABELS))
        detail.append(f'<article><h3>Post {p["number"]:02}</h3><div class="grid">{cells}</div></article>')
    net = data['net_change']
    def stamp(k):
        return datetime.fromisoformat(data[k]).strftime('%d %b %Y, %H:%M:%S')
    note = '' if net is None else f"""<aside><b>Target account &nbsp; · &nbsp; {net:+,} net followers</b>
        <p>{stamp('baseline')} – {stamp('cutoff')} UTC</p>
        <p>This includes other activity and unfollows. Keep it separate from post-level follows.</p></aside>"""
    fields = dict(cards=''.join(cards), detail=''.join(detail), note=note,
                  scope=escape(data['delivery'].title()), count=str(size), rows=str(data['observations']),
                  period=stamp('start')+' – '+stamp('cutoff')+' UTC')
    html = (Path(__file__).resolve().parents[1]/'assets/report.html').read_text(encoding='utf-8')
    for k,v in fields.items():
        html = html.replace('@@'+k+'@@',v)
    return html


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--cutoff', required=True)
    parser.add_argument('--minutes', type=int, default=30)
    parser.add_argument('--posts', type=int, required=True)
    parser.add_argument('--delivery', choices=('organic','total'), required=True)
    parser.add_argument('--since')
    parser.add_argument('--before')
    parser.add_argument('--after')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    try:
        result=audit(read(args.input),instant(args.cutoff),args.minutes,args.delivery,args.posts,args.before,args.after,args.since)
        page=render(result)
        args.out.mkdir(mode=0o700)
        (args.out/'private-audit.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
        (args.out/'summary.html').write_text(page,encoding='utf-8')
        print(f"{result['observations']} observations across {len(result['posts'])} distinct posts. Review the private audit before sharing.")
    except (ValueError, OSError, csv.Error, OverflowError) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
