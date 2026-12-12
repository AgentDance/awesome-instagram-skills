"""Build a private Instagram usage review list and all-day calendar from confirmed dates."""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from html import escape
from pathlib import Path
import re

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
PLACES = {'repost': 'Organic repost', 'brand_ad': 'Brand ad', 'partner_ad': 'Partnership ad'}
TRIGGERS = {'delivery': 'Delivery', 'post': 'First post', 'ad': 'First ad', 'fixed': 'Fixed date',
            'unknown': 'Unconfirmed start'}
DAY = timedelta(days=1)


def parsed(s):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', s):
        raise ValueError('Expected YYYY-MM-DD.')
    d = date.fromisoformat(s)
    if not 1900 <= d.year <= 9998:
        raise ValueError('Date outside supported range.')
    return d


def plan(row, today, lead):
    asset, region, place, trigger, start, days, through = row
    if any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,19}', a) for a in (asset, region)):
        raise ValueError('Use short asset and region aliases.')
    if place not in PLACES or trigger not in TRIGGERS:
        raise ValueError('Check placement and trigger.')
    if days and not re.fullmatch('[1-9][0-9]{0,3}', days):
        raise ValueError('Use a positive count of up to four digits.')
    begin = parsed(start) if start else None
    end = parsed(through) if through else None
    name = f'{asset} / {region} / {PLACES[place]}'
    basis = TRIGGERS[trigger]
    detail = [basis + (' on ' + start if start else ''), days + ' calendar days' if days else '',
              'Through ' + through if through else '']
    result = dict(name=name, detail=' · '.join(filter(None, detail)), status='Clarify', events=[])

    def flag(message):
        return dict(result, action=message)

    if trigger == 'unknown':
        return flag('Which event starts this use? Confirm the first date in writing.')
    if not begin:
        return flag('Confirm the date for ' + basis.lower() + '.')
    if begin > today and trigger != 'fixed':
        return flag('Check the event date. A future event is unconfirmed.')
    if days:
        calculated = parsed((begin + (int(days) - 1) * DAY).isoformat())
        if end and calculated != end:
            return flag(f'Day {days} falls on {calculated}. Resolve the conflicting dates.')
        end = calculated
    if not end:
        return flag('Confirm the last included day or the number of calendar days.')
    if end < begin:
        return flag('The last day precedes the start. Check both dates.')
    result.update(end=end, detail=f'{basis} · {begin} through {end}')
    if end < today:
        return dict(result, status='Past date', action='Check for an extension and verify placements manually.')
    review = end - lead * DAY
    if today >= review:
        result.update(status='Review now', action=f'Last listed day is {end}.' if end > today
                      else 'Today is the last listed day.')
        review = today
    else:
        result.update(status='Scheduled', action=f'Review on {review}.')
    result['events'] = [(review, 'Review'), (end + DAY, 'Recheck')]
    return result


def read(path, today, lead):
    if not 0 <= lead <= 365:
        raise ValueError('Choose a review lead of 0 to 365 days.')
    headers = (ASSETS / 'uses.csv').read_text().strip().split(',')
    rows, seen = [], set()
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f, strict=True)
        if next(reader, []) != headers:
            raise ValueError('Use the exact columns from uses.csv.')
        for n, values in enumerate(reader, 2):
            if len(values) != len(headers):
                raise ValueError(f'Check column count on record {n}.')
            try:
                item = plan([v.strip() for v in values], today, lead)
            except (ValueError, OverflowError) as e:
                raise ValueError(f'Record {n}. {e}') from e
            key = item['name'].casefold()
            if key in seen:
                raise ValueError(f'Duplicate asset, region and placement on record {n}. Resolve overlaps first.')
            seen.add(key)
            rows.append(item)
    if not rows:
        raise ValueError('Add at least one placement.')
    priority = ['Clarify', 'Past date', 'Review now', 'Scheduled']
    return sorted(rows, key=lambda r: (priority.index(r['status']), r.get('end', date.max), r['name']))


def calendar(rows):
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//AgentDance//Instagram usage review//EN']
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    for row in rows:
        for when, action in row['events']:
            title = f"{action} {row['name']}"
            uid = sha256((title + str(row['end'])).encode()).hexdigest()[:32]
            lines.extend(['BEGIN:VEVENT', f'UID:{uid}@usage.local', 'DTSTAMP:' + stamp,
                          f'DTSTART;VALUE=DATE:{when:%Y%m%d}', f'DTEND;VALUE=DATE:{when+DAY:%Y%m%d}',
                          'CLASS:PRIVATE', 'TRANSP:TRANSPARENT', 'SUMMARY:' + title, 'END:VEVENT'])
    if len(lines) == 3:
        return b''
    lines.append('END:VCALENDAR')
    # All user-supplied text here is restricted to ASCII aliases.
    return ('\r\n'.join('\r\n '.join(line[i:i+72] for i in range(0, len(line), 72)) for line in lines)
            + '\r\n').encode('ascii')


def page(rows, today, lead):
    cards = []
    for row in rows:
        title, state, detail, action = (escape(row[k]) for k in ('name', 'status', 'detail', 'action'))
        cards.append(f'<article><small>{state}</small><h2>{title}</h2><p>{detail}</p><strong>{action}</strong></article>')
    values = dict(today=str(today), lead=str(lead), cards=''.join(cards),
                  pending=str(sum(r['status'] == 'Clarify' for r in rows)),
                  events=str(sum(len(r['events']) for r in rows)))
    return re.sub(r'@@([a-z]+)@@', lambda m: values[m[1]], (ASSETS / 'review.html').read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--as-of', required=True)
    parser.add_argument('--lead', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        today = parsed(args.as_of)
        rows = read(args.csv, today, args.lead)
        events = calendar(rows)
        html = page(rows, today, args.lead)
        args.out.mkdir(mode=0o700)
        if events:
            (args.out / 'review.ics').write_bytes(events)
        (args.out / 'review.html').write_text(html, encoding='utf-8')
        print('Open review.html before importing any calendar entries.')
    except UnicodeError:
        parser.error('Use UTF-8 CSV files.')
    except (ValueError, OverflowError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
