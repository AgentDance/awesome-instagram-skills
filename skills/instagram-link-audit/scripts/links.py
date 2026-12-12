"""Build Instagram placement links and check manual campaign labels offline."""
import argparse
import csv
import datetime
import html
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

PLACEMENTS = ['placement', 'destination', 'published', 'landing', 'taps']
GA = ['Session manual source', 'Session manual medium', 'Session manual campaign name',
      'Session manual ad content', 'Sessions']
FIELDS = ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content')
SLUG = r'[a-z0-9][a-z0-9_-]{0,79}'
TAG = r'[^\W_][\w. ~+-]{0,99}'


def rows(path, fields):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != fields:
            raise ValueError('Expected columns in order: ' + ', '.join(fields))
        data = list(reader)
    if not data:
        raise ValueError('Supply at least one data row.')
    for i, row in enumerate(data, 2):
        if len(row) != len(fields) or any(v != v.strip() for v in row):
            raise ValueError(f'Check columns and whitespace on row {i} of {fields[0]}.')
    return data


def count(s):
    if not re.fullmatch('[0-9]{1,12}', s):
        raise ValueError('Use whole counts without separators.')
    return int(s)


def parse(url):
    if (len(url) > 8192 or not re.fullmatch(r'https://[!-~]+', url)
            or re.search(r'[%](?![0-9a-fA-F]{2})|[\\<>"`]|&amp;', url)):
        raise ValueError('Use a public HTTPS URL with correctly encoded parameters.')
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if not host or parts.port not in (443, None) or '@' in parts.netloc or ':' in host:
            raise ValueError
        if ('.' not in host or not host.split('.')[-1].isalpha()
                or any(not re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part)
                       for part in host.split('.'))):
            raise ValueError
        pairs = parse_qsl(parts.query, keep_blank_values=True, errors='strict', max_num_fields=100)
    except ValueError:
        raise ValueError('Check the host and URL encoding.') from None
    return parts, pairs


def build(base, key):
    parts, pairs = parse(base)
    if any(k not in {'lang', 'locale', 'page', 'variant', 'color', 'size', 'sku', 'v'}
           or not re.fullmatch('[a-zA-Z0-9_.-]{1,80}', v) for k, v in pairs):
        raise ValueError('Supply a clean destination without tracking, private or unsupported fields.')
    if len({k for k, v in pairs}) != len(pairs) or re.search('utm_|[?=&%]', parts.fragment, re.I):
        raise ValueError('Check repeated destination keys or the section anchor.')
    query = (parts.query + '&' if parts.query else '') + urlencode(dict(zip(FIELDS, key)))
    result = parts._replace(query=query).geturl()
    parse(result)
    return result


def inspect_url(url, label, notes):
    """Return a usable four-field tuple or preserve uncertainty."""
    parts, pairs = parse(url)
    if 'utm_' in parts.fragment.lower():
        notes.append(label + ' has tags after #. Move them into the query.')
    found = defaultdict(list)
    for name, value in pairs:
        if name.lower() in FIELDS:
            found[name.lower()].append((name, value))
    result = []
    for field in FIELDS:
        candidates = found[field]
        if not candidates:
            notes.append(f'{label} missing {field}.')
        elif len(candidates) > 1:
            notes.append(f'{label} repeats {field}.')
        elif candidates[0][0] != field:
            notes.append(f'{label} uses different case for the key {field}.')
        elif not re.fullmatch(TAG, candidates[0][1]) or candidates[0][1].endswith(' '):
            notes.append(f'{label} has empty or unsupported {field}.')
        else:
            result.append(candidates[0][1])
    return tuple(result) if len(result) == 4 else None


def sessions(path):
    totals = {}
    for i, row in enumerate(rows(path, GA), 2):
        key = tuple(row[:4])
        if not all(re.fullmatch(TAG, v) or v in ('', '(not set)', '(other)') for v in key):
            raise ValueError(f'Check the GA4 campaign labels on row {i}.')
        if key in totals:
            raise ValueError(f'Duplicate GA4 key on row {i}. Use one aggregate per set of labels.')
        totals[key] = count(row[4])
    return totals


def analyze(data, campaign, medium, totals=None):
    if not all(re.fullmatch(SLUG, v) for v in (campaign, medium)):
        raise ValueError('Use lowercase campaign and medium slugs.')
    items = {}
    owners = defaultdict(set)
    for i, (slot, base, posted, landing, taps) in enumerate(data, 2):
        if not re.fullmatch(SLUG, slot) or slot in items:
            raise ValueError(f'Use a unique lowercase placement on row {i}.')
        if not posted and (landing or taps):
            raise ValueError(f'Add the published URL for row {i} before recording results.')
        planned = ('instagram', medium, campaign, slot)
        notes = []
        try:
            link = build(base, planned)
            original = inspect_url(posted, 'Published URL', notes) if posted else None
            final = inspect_url(landing, 'Landing URL', notes) if landing else None
            if posted and parse(posted)[0].netloc.lower() != parse(base)[0].netloc.lower():
                notes.append('Published host differs from destination. Check the intermediary.')
            if landing:
                a, b = parse(base)[0], parse(landing)[0]
                if (a.hostname, a.path or '/') != (b.hostname, b.path or '/'):
                    notes.append('Landing host or path differs from destination. Verify the route.')
        except ValueError as exc:
            raise ValueError(f'Placement row {i}. {exc}') from None
        if not posted:
            notes.append('Draft only. No published URL supplied.')
        elif not landing:
            notes.append('Landing URL not checked.')
        if original:
            for name, old, expected in zip(FIELDS, original, planned):
                if old != expected:
                    notes.append(f'Published {name} differs from the proposal.')
        if original and final:
            for name, old, new in zip(FIELDS, original, final):
                if old != new:
                    notes.append(f'{name} changed on arrival. Check redirects.')
        for key in (original, final):
            if key:
                owners[key].add(slot)
        items[slot] = dict(placement=slot, proposed=link, taps=count(taps) if taps else None,
                           published_tags=original, landing_tags=final, notes=notes)
    groups = []
    for key in sorted(set(owners) | set(totals or {})):
        slots = sorted(owners.get(key, set()))
        if not slots:
            status = 'Unmatched GA4 row'
        elif len(slots) > 1:
            status = 'Shared tags. Do not split sessions.'
            for slot in slots:
                items[slot]['notes'].append('Shared tags with ' + ', '.join(x for x in slots if x != slot) + '.')
        elif items[slots[0]]['published_tags'] != items[slots[0]]['landing_tags']:
            status = 'One placement. Route unverified.'
        else:
            status = 'One placement. Tags agree.'
        groups.append(dict(tags=key, placements=slots, status=status,
                           sessions=None if totals is None else totals.get(key)))
    return dict(placements=list(items.values()), groups=groups)


def brief(result):
    """Summarize supplied measurements without joining tap and session counts."""
    lines = ['Instagram placement review', result['period'], '', 'Recorded link taps']
    for place in result['placements']:
        value = place['taps']
        reading = 'no reading' if value is None else str(value)
        lines.append(f"- {place['placement']} · {reading}")
    lines.extend(['', 'GA4 sessions by source / medium / campaign / content'])
    if not result['groups']:
        lines.append('No complete campaign labels to compare.')
    for group in result['groups']:
        tags = ' / '.join(tag or '∅' for tag in group['tags'])
        placements = ', '.join(group['placements']) or 'no matching placement'
        value = group['sessions']
        reading = 'no reading' if value is None else str(value)
        lines.append(f"- {tags} · {reading} · {placements}. {group['status']}")
    lines.extend(['', 'Taps and sessions count different actions. No visitor loss or sales can be inferred.'])
    if any(len(g['placements']) > 1 for g in result['groups']):
        lines.append('Use a different utm_content for each placement next time and retest the final URLs.')
    elif any(not p['published_tags'] or p['published_tags'] != p['landing_tags']
             or any('host' in note for note in p['notes']) for p in result['placements']):
        lines.append('Check the final address and tag capture for each placement in the in-app browser.')
    elif any(not g['placements'] for g in result['groups']):
        lines.append('Check the unmatched campaign labels against other placements and campaign dates.')
    else:
        lines.append('Check the session dimensions, tag firing, consent and filters with the analytics owner.')
    return '\n'.join(lines) + '\n'


def report(result):
    esc = html.escape
    def figure(value):
        return '—' if value is None else f'{value:,}'
    cards = []
    for p in result['placements']:
        details = ''.join(f'<li>{esc(msg)}</li>' for msg in p['notes'])
        cards.append(f"""<article><div><b>{esc(p['placement'])}</b>
        <span>{figure(p['taps'])} taps</span></div>
        <ul>{details or '<li>All four labels match the proposal on both supplied URLs.</li>'}</ul>
        <label>Proposed link<textarea readonly rows="4" onclick="this.select()">{esc(p['proposed'])}</textarea></label>
        <button type="button">Copy link</button><small role="status"></small></article>""")
    groups = []
    for group in result['groups']:
        slots = ', '.join(group['placements']) or '—'
        tags = ' / '.join(esc(tag or '∅') for tag in group['tags'])
        groups.append(f"""<article><div><b>{esc(slots)}</b>
        <span>{figure(group['sessions'])} sessions</span></div>
        <p>{tags}</p><strong class="{'ok' if group['status'].endswith('agree.') else 'review'}">{esc(group['status'])}</strong></article>""")
    scope = esc(result['period'])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Instagram · Link review</title>
<style>
*{{box-sizing:border-box}}body{{background:#f5f4ee;color:#172f32;font:16px/1.5 system-ui;margin:0}}
main{{max-width:1060px;margin:auto;padding:clamp(16px,4vw,48px)}}header{{border-bottom:2px solid;padding-bottom:16px}}
h1{{font:normal clamp(38px,6vw,68px)/1 Georgia;margin:16px 0}}h2{{margin:30px 0 6px;letter-spacing:-.035em}}
p{{max-width:72ch}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:12px}}
article{{background:white;border-radius:14px;padding:18px;border:1px solid #dde2da;overflow-wrap:anywhere;break-inside:avoid}}
article div{{display:flex;gap:8px;justify-content:space-between;align-items:baseline;flex-wrap:wrap}}
b{{font-size:19px}}span{{background:#e0f5ee;border-radius:6px;padding:2px 8px;font-weight:600}}
ul{{padding-left:18px;font-size:15px}}strong{{color:#96472b}}.ok{{color:#145c52}}label,header b{{font-size:13px;text-transform:uppercase;letter-spacing:.08em}}
textarea{{display:block;margin:6px 0 12px;width:100%;border:1px solid #b9ccc6;font:14px/1.5 monospace;padding:7px;border-radius:6px;background:#fafbf7;resize:vertical}}
button{{border:none;border-radius:8px;padding:12px;background:#145c52;color:white;font-weight:bold;cursor:pointer}}
small{{margin-left:8px}}@media print{{button{{display:none}}section{{display:block}}}}
</style><main>
<header><b>Instagram / link review</b><h1>Where did the visit start?</h1>{scope}</header>
<h2>Campaign labels</h2>
<p>Source / medium / campaign / content. Each GA4 row appears once. A dash means no reading.
An exact label match cannot identify a visitor or prove which tap started a session.</p>
<section>{''.join(groups) or '<p>No complete published or landing labels to compare.</p>'}</section>
<h2>Placements</h2><p>Use proposed links for the next test. No URLs were opened or changed.</p>
<section>{''.join(cards)}</section>
<h2>Before reporting</h2>
<p>Check every placement and the final address in the in-app browser. Confirm the page records
the intended campaign with your analytics setup. An address can change after a tag fires.
Compare the same dates, time zone and scope. Keep taps and sessions separate.
Do not treat their difference as lost visitors.</p></main>
<script>
for(const b of document.querySelectorAll('button')) b.onclick=async()=>{{
 const box=b.parentElement.querySelector('textarea'), status=b.nextElementSibling;
 box.select();
 try{{await navigator.clipboard.writeText(box.value);status.textContent='Copied'}}
 catch{{status.textContent='Selected for manual copy'}}
}}
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('placements', type=Path)
    parser.add_argument('--campaign', required=True)
    parser.add_argument('--medium', default='social')
    parser.add_argument('--sessions', type=Path)
    parser.add_argument('--dates', nargs=2, metavar=('START', 'END'))
    parser.add_argument('--zone')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        data = rows(args.placements, PLACEMENTS)
        window = 'Planning and URL review only'
        if args.sessions or args.dates or args.zone or any(row[4] for row in data):
            if not args.dates or not args.zone:
                raise ValueError('Supply --dates START END and --zone for all readings.')
            start, end = map(datetime.date.fromisoformat, args.dates)
            if end < start:
                raise ValueError('End date precedes start date.')
            window = f'{start} to {end} · {ZoneInfo(args.zone).key}'
        totals = sessions(args.sessions) if args.sessions else None
        result = analyze(data, args.campaign, args.medium, totals)
        result['period'] = window
        page = report(result)
        args.out.mkdir(mode=0o700)
        (args.out/'brief.txt').write_text(brief(result), encoding='utf-8')
        (args.out/'report.html').write_text(page, encoding='utf-8')
        (args.out/'report.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
        with (args.out/'proposals.csv').open('w', newline='', encoding='utf-8') as stream:
            writer = csv.writer(stream)
            writer.writerow(['placement','proposed_url'])
            writer.writerows((p['placement'],p['proposed']) for p in result['placements'])
        print(f"{len(data)} placements reviewed. Check report.html before using proposed links.")
    except ZoneInfoNotFoundError:
        parser.error('Use an installed IANA time zone such as UTC.')
    except (ValueError, csv.Error, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
