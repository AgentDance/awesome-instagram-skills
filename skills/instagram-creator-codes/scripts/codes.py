"""Compare Instagram keyword requests with distinct orders using creator codes, offline."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
import json
from pathlib import Path
import re
import unicodedata

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
STATES = ('paid', 'partial_refund', 'refunded', 'canceled', 'unsettled', 'check_status')
REASONS = {
    'outside': 'Outside the order window',
    'time': 'Missing or invalid creation time',
    'conflict': 'Conflicting order details',
    'no_code': 'No code shown',
    'other': 'Unmapped code',
    'multiple': 'Check combined or unrecognized code format',
    'check_status': 'Check payment and refund fields',
    'unknown_post': 'Post outside mapping',
    'unmatched': 'Comment text differs from the keyword',
    'repeat': 'Another request by the same author for this creator',
}


def read(path, kind):
    expected = (ASSETS / (kind + '.csv')).read_text(encoding='utf-8').strip().split(',')
    with path.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file, strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)) or not set(expected).issubset(headers):
            raise ValueError('Check unique columns in ' + kind + '. Required fields include ' + ', '.join(expected))
        keep = expected + (['Id'] if kind == 'orders' and 'Id' in headers else [])
        for index, row in enumerate(reader, 2):
            if None in row or None in row.values():
                raise ValueError(f'Check column count in {kind} record {index}.')
            yield index, {k: row[k].strip() for k in keep}


def alias(value):
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,63}', value):
        raise ValueError('Use short anonymous IDs made of letters, digits, hyphens and underscores.')
    return value


def keyword(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def instant(value):
    value = re.sub(r' ([+-]\d\d)(\d\d)$', r'\1:\2', value)
    if value.endswith('-00:00') or not re.fullmatch(
            r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', value):
        raise ValueError('Use exact timestamps with known offsets.')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)


def mapping(path):
    routes, codes = {}, {}
    for i, row in read(path, 'campaign'):
        owner = alias(row['creator'])
        route = (alias(row['post']), keyword(row['keyword']))
        code = alias(row['code']).casefold()
        if not route[1] or route in routes:
            raise ValueError(f'Check empty or repeated post and keyword pair on record {i}.')
        if codes.setdefault(code, owner) != owner:
            raise ValueError(f'A code maps to two creators on record {i}.')
        routes[route] = owner
    if not routes:
        raise ValueError('Map at least one creator.')
    return routes, codes


def requests(path, routes):
    counts, unique = Counter(), Counter()
    posts = {k[0] for k in routes}
    seen, authors, flags = set(), set(), defaultdict(list)
    for i, row in read(path, 'comments'):
        post, author = alias(row['post']), alias(row['author'])
        stamp = (post, alias(row['id']))
        if stamp in seen:
            raise ValueError(f'Repeated comment ID on this post at record {i}.')
        seen.add(stamp)
        creator = routes.get((post, keyword(row['text'])))
        if creator is None:
            flags['unmatched' if post in posts else 'unknown_post'].append(i)
            continue
        counts[creator] += 1
        if (creator, author) in authors:
            flags['repeat'].append(i)
        else:
            unique[creator] += 1
            authors.add((creator, author))
    if not seen:
        raise ValueError('Empty comments file. Omit --comments if there is no comment evidence.')
    return counts, unique, dict(flags)


def state(status, refund, canceled):
    if canceled:
        return 'canceled'
    status = re.sub(r'[\s-]+', '_', status.casefold())
    if status == 'refunded':
        return 'refunded'
    if status == 'partially_refunded':
        return 'partial_refund'
    if status in ('pending', 'authorized', 'partially_paid', 'voided', 'expired', 'unpaid'):
        return 'unsettled'
    if status == 'paid' and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', refund) and Decimal(refund) == 0:
        return 'paid'
    return 'check_status'


def orders(path, codes, start, end):
    if end <= start:
        raise ValueError('Choose an exclusive end after the start.')
    groups, names = defaultdict(list), {}
    for i, row in read(path, 'orders'):
        name = row['Name']
        if not name:
            raise ValueError(f'Order record {i} lacks Name. Verify its parent before grouping.')
        uid = row.get('Id')
        if uid and names.setdefault(uid, name) != name:
            raise ValueError(f'One order ID has multiple names. Check record {i}.')
        groups[name].append((i, row))
    if not groups:
        raise ValueError('Supply a nonempty orders export.')
    results = []
    for group in groups.values():
        facts = defaultdict(set)
        for _, row in group:
            for key, value in row.items():
                if value and key != 'Name':
                    facts[key].add(value.casefold() if value.isascii() and key in ('Discount Code', 'Financial Status') else value)
        entry = dict(records=[i for i, _ in group], creator=None)
        results.append(entry)
        if any(len(values) > 1 for values in facts.values()):
            entry['status'] = 'conflict'
            continue
        fields = {k: next(iter(v)) for k, v in facts.items()}
        try:
            created = instant(fields.get('Created at', ''))
        except (ValueError, OverflowError):
            entry['status'] = 'time'
            continue
        if not start <= created < end:
            entry['status'] = 'outside'
            continue
        code = fields.get('Discount Code', '')
        if not code:
            entry['status'] = 'no_code'
        elif not re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}', code):
            entry['status'] = 'multiple'
        elif code not in codes:
            entry['status'] = 'other'
        else:
            entry['creator'] = codes[code]
            entry['status'] = state(fields.get('Financial Status', ''), fields.get('Refunded Amount', ''),
                                    fields.get('Canceled at', ''))
    return results


def analyze(campaign, order_path, start, end, comments=None):
    routes, codes = mapping(campaign)
    counts, unique, flags = requests(comments, routes) if comments else ({}, {}, {})
    ledger = orders(order_path, codes, start, end)
    states = defaultdict(Counter)
    for row in ledger:
        states[row['creator']][row['status']] += 1
    people = []
    for name in sorted(set(codes.values())):
        tally = states[name]
        people.append(dict(creator=name, requests=counts[name] if comments else None,
                           requesters=unique[name] if comments else None, matched=sum(tally.values()),
                           **{k: tally[k] for k in STATES}))
    return dict(start=start.isoformat(), end=end.isoformat(), creators=people,
                comment_flags=flags, order_count=len(ledger),
                source_rows=sum(len(row['records']) for row in ledger),
                unassigned=dict(states[None]), orders=ledger)


def display_time(value):
    return value.replace('T', ' ').removesuffix('+00:00').removesuffix(':00')


def render(data):
    cards, notes = [], []
    peak = max(p['paid'] for p in data['creators']) or 1
    for p in data['creators']:
        owner = escape(p['creator'])
        activity = ('Comments not supplied' if p['requests'] is None else
                    f"{p['requests']:,} matching comments · {p['requesters']:,} distinct author IDs")
        cards.append(f"""<article><div class="line"><h2>{owner}</h2><b>{p['matched']:,} with code</b></div>
        <p>{activity}</p><div class="line"><strong>{p['paid']:,}</strong><span>Paid · no refund recorded</span></div>
        <div class="track"><div style="width:{p['paid'] * 100 / peak:.4f}%"></div></div>
        <dl><dt>Partially refunded</dt><dd>{p['partial_refund']:,}</dd>
        <dt>Fully refunded</dt><dd>{p['refunded']:,}</dd><dt>Canceled</dt><dd>{p['canceled']:,}</dd>
        <dt>Other payment states</dt><dd>{p['unsettled']:,}</dd><dt>Check status</dt><dd>{p['check_status']:,}</dd></dl></article>""")
    grouped = defaultdict(list)
    for row in data['orders']:
        if row['status'] in REASONS:
            grouped[row['status']].append(row['records'])
    for label, issues in [('Orders', grouped), ('Comments', data['comment_flags'])]:
        for key, records in sorted(issues.items()):
            examples = ', '.join(str(r[0] if isinstance(r, list) else r) for r in records[:12])
            notes.append(f'<li><b>{label} · {REASONS[key]} ({len(records):,})</b><br>Source records, up to 12 shown · {examples}</li>')
    template = (ASSETS / 'review.html').read_text(encoding='utf-8')
    values = dict(cards=''.join(cards), rows=f"{data['source_rows']:,}", count=f"{data['order_count']:,}",
                  mapped=f"{sum(p['matched'] for p in data['creators']):,}",
                  start=display_time(data['start']), end=display_time(data['end']), notes=''.join(notes) or '<li>No exceptions listed.</li>')
    return re.sub(r'@@([a-z]+)@@', lambda m: values[m[1]], template)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('campaign', type=Path)
    p.add_argument('orders', type=Path)
    p.add_argument('--comments', type=Path)
    p.add_argument('--start', required=True)
    p.add_argument('--end', required=True)
    p.add_argument('--out', required=True, type=Path)
    args = p.parse_args()
    try:
        data = analyze(args.campaign, args.orders, instant(args.start), instant(args.end), args.comments)
        page = render(data)
        args.out.mkdir(mode=0o700)
        (args.out / 'review.html').write_text(page, encoding='utf-8')
        (args.out / 'ledger.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
        print('Review the local order groups and exceptions before reporting.')
    except UnicodeError:
        p.error('Use UTF-8 CSV files.')
    except (OSError, csv.Error, ValueError, OverflowError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
