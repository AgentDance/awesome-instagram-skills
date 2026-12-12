"""Compare Instagram Collab evidence and reporting coverage without contacting any service."""
import argparse
from collections import defaultdict
import csv
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
FIELDS = 'post owner partner partner_post invitation response byline'.split()
SNAPSHOT = 'post source captured_at scope delivery views reach saves follow_scope follows'.split()
PROVIDERS = {'metricool': 'Metricool', 'later': 'Later', 'sprout': 'Sprout Social', 'other': 'Other'}
STATES = {
    'different': 'The two permalinks identify different posts. Verify both originals.',
    'conflict': 'The accounts disagree. Check the current byline and invitation on the same post together.',
    'blocked_view': 'The recipient could not open the post. Verify the target account and direct link.',
    'declined': 'The recipient declined. Leave them out of this collaboration.',
    'pending': 'An invitation is still pending. Check the recipient’s review screen.',
    'tag': 'Only a tag is reported. Check for a separate collaborator invitation.',
    'check': 'Verify the same link, acceptance and current joint byline.',
    'confirmed': 'The link, acceptance and joint byline agree for this partner.',
}


def code(value):
    if value.lower() in ('unknown', 'unavailable', 'missing', 'none', 'pending'):
        raise ValueError('Replace the placeholder with a direct link.')
    if re.fullmatch('[A-Za-z0-9_-]{5,32}', value):
        return value
    if any(ord(c) < 33 for c in value):
        raise ValueError('Invalid link.')
    url = urlsplit(value)
    match = re.fullmatch(r'/(?:[A-Za-z0-9_.]{1,30}/)?(?:p|reel|reels)/([a-zA-Z0-9_-]{5,32})/?', url.path)
    if (url.scheme != 'https' or url.netloc.lower() not in ('instagram.com','www.instagram.com','m.instagram.com')
            or not match or url.path.lower().startswith('/share/')):
        raise ValueError('Use a direct post URL or exact shortcode.')
    return match[1]


def alias(value):
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,29}', value):
        raise ValueError('Use short, anonymous profile IDs.')
    return value.casefold()


def records(path, fields, exact=False):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        data = csv.DictReader(f, strict=True)
        names = data.fieldnames or []
        if (len(names) != len(set(names)) or not set(fields) <= set(names)
                or (exact and names != fields)):
            raise ValueError('Check CSV headers. Use the exact template or the specified report column.')
        for i, row in enumerate(data, 2):
            if None in row or None in row.values():
                raise ValueError(f'Check field count at record {i}.')
            yield i, [row[k].strip() for k in fields]


def classify(key, partner_link, invite, response, byline):
    if (invite not in ('pending','accepted','tag','unknown') or
            response not in ('pending','accepted','declined','unavailable','unknown') or
            byline not in ('joint','absent','unknown')):
        raise ValueError('Check invitation, response and byline labels.')
    if partner_link and code(partner_link) != key:
        return 'different'
    accepted = 'accepted' in (invite, response)
    if ((accepted or byline == 'joint') and (invite in ('pending','tag') or
            response in ('declined','pending','unavailable') or byline == 'absent')):
        return 'conflict'
    if response == 'unavailable':
        return 'blocked_view'
    if response == 'declined':
        return 'declined'
    if 'pending' in (invite, response):
        return 'pending'
    if invite == 'tag':
        return 'tag'
    if accepted and partner_link and byline == 'joint':
        return 'confirmed'
    return 'check'


def coverage(provider, role, hits, confirmed):
    if hits:
        if len(hits) > 1 and provider == 'sprout':
            return 'Filter Post Performance to one source profile. Verify duplicate breakdowns before counting.'
        if len(hits) > 1:
            return 'Repeated rows. Check the source and breakdowns before counting this post once.'
        return 'Link present. A report entry alone cannot confirm current co-authorship.'
    if role == 'partner' and not confirmed:
        return 'Resolve the invitation evidence before expecting a partner report entry.'
    if role == 'partner' and provider in ('later','metricool'):
        return 'Joined posts can be missing here. Request the original author’s post-level snapshot.'
    if provider == 'sprout':
        view = 'Joined Collaborations' if role == 'partner' else 'Authored Collaborations'
        return f'Check {view}, source filters and sync timing in Post Performance.'
    return 'Review the account, date range, filters and export coverage. Leave missing metrics blank.'


def review(path, reports):
    groups = {}
    for i, values in records(path, FIELDS, True):
        post, owner, partner, other, invite, response, byline = values
        try:
            key, owner, partner = code(post), alias(owner), alias(partner)
            route = 'reel' if re.search(r'/reels?/', urlsplit(post).path) else 'p'
            group = groups.setdefault(key, dict(owner=owner, route=route, partners={}, reports=[]))
            if group['owner'] != owner or partner == owner or partner in group['partners']:
                raise ValueError('Check author identity and duplicate partner rows.')
            state = classify(key, other, invite, response, byline)
            group['partners'][partner] = dict(record=i, state=state)
        except ValueError as exc:
            raise ValueError(f'Check evidence record {i}. {exc}') from exc
    if not groups:
        raise ValueError('Enter at least one post and partner.')
    exports = []
    seen = set()
    for n, (provider, profile, source, column) in enumerate(reports, 1):
        profile = alias(profile)
        if provider not in PROVIDERS or (provider, profile) in seen:
            raise ValueError('Use one file per provider and profile. Check the provider label.')
        seen.add((provider, profile))
        targets = {k:g for k,g in groups.items() if profile == g['owner'] or profile in g['partners']}
        if not targets:
            raise ValueError(f'No matching profile for export {n}.')
        entries, invalid, outside = defaultdict(list), [], []
        for i, (link,) in records(source, [column]):
            try:
                key = code(link)
            except ValueError:
                invalid.append(i)
                continue
            if key not in targets:
                outside.append(i)
                continue
            entries[key].append(i)
        if not entries and not outside:
            raise ValueError(f'Export {n} has no usable links. Check the column or omit the file.')
        exports.append(dict(number=n, provider=provider, invalid=invalid, outside=outside))
        for key, group in targets.items():
            partner = group['partners'].get(profile)
            role = 'partner' if partner else 'author'
            hits = entries[key]
            group['reports'].append(dict(export=n, role=role, records=hits,
                partner_record=partner['record'] if partner else None,
                note=coverage(provider, role, hits, partner is not None and partner['state']=='confirmed')))
    posts, seeds = [], []
    for n, (key, group) in enumerate(groups.items(), 1):
        partners = list(group['partners'].values())
        confirmed = sum(p['state']=='confirmed' for p in partners)
        if confirmed:
            seeds.append([f"https://www.instagram.com/{group['route']}/{key}/", f'Source{n}', '', 'unknown','unknown','','','','unknown',''])
        hits = sum(len(r['records']) for r in group['reports'])
        posts.append(dict(number=n, partners=partners, confirmed=confirmed, reports=group['reports'], hits=hits))
    return dict(exports=exports, posts=posts, eligible=len(seeds)), seeds


def refs(numbers):
    return ', '.join(map(str, numbers[:8])) + (' …' if len(numbers)>8 else '')


def render(data):
    cards, files = [], []
    for p in data['posts']:
        people = []
        for person in p['partners']:
            state = person['state']
            people.append(f'<li><b>Record {person["record"]}</b> · {STATES[state]}</li>')
        details = []
        for row in p['reports']:
            provider = PROVIDERS[data['exports'][row['export']-1]['provider']]
            role = 'Original author' if row['role']=='author' else f'Partner from record {row["partner_record"]}'
            label = 'Record ' if len(row['records']) == 1 else 'Records '
            hits = label + refs(row['records']) if row['records'] else 'No matching link'
            details.append(f'<p><b>File {row["export"]} · {provider} · {role}</b><br>{hits}. {escape(row["note"])}</p>')
        if not details:
            details.append('<p>No report supplied for these profiles.</p>')
        badge = 'Include once' if p['confirmed'] else 'Hold for review'
        note = '<p>Multiple report entries refer to one post. Keep the original metrics separate.</p>' if p['hits'] > 1 else ''
        cards.append(f"""<article><header><h2>Post {p['number']}</h2><span>{badge}</span></header>
          <strong>{p['confirmed']} of {len(people)} partners confirmed</strong>
          <ul>{''.join(people)}</ul><aside>{note}{''.join(details)}</aside></article>""")
    for row in data['exports']:
        bad = refs(row['invalid']) or 'none'
        files.append(f'<p>File {row["number"]} · Unreadable records {bad} · Outside this list {len(row["outside"])}</p>')
    values = dict(cards=''.join(cards), files=''.join(files), total=str(len(cards)), eligible=str(data['eligible']))
    return re.sub(r'@@(\w+)@@', lambda m: values[m[1]], (ASSETS/'review.html').read_text(encoding='utf-8'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('checks', type=Path)
    p.add_argument('--report', nargs=4, action='append', default=[],
                   metavar=('PROVIDER','PROFILE','FILE','COLUMN'))
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    try:
        data, seeds = review(args.checks, args.report)
        page = render(data)
        args.out.mkdir(mode=0o700)
        (args.out/'review.html').write_text(page, encoding='utf-8')
        (args.out/'review.json').write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
        if seeds:
            with (args.out/'collabs.csv').open('w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(SNAPSHOT)
                writer.writerows(seeds)
        print('Inspect review.html before preparing post-level snapshots.')
    except UnicodeError:
        p.error('Use UTF-8 CSV files.')
    except (OSError, ValueError, csv.Error) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
