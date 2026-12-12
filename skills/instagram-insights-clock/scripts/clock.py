"""Translate Instagram Insights chart times into dated local posting candidates."""
import argparse
import csv
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from html import escape
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc
DAYS = 'Mon Tue Wed Thu Fri Sat Sun'.split()
FIELDS = 'slot day time'.split()
COLUMNS = 'slot source_zone chart_time status source_offset target_zone local_time day_change utc'.split()


def zone(value):
    if value == 'UTC':
        return UTC
    fixed = re.fullmatch(r'UTC([+-])([0-9]{2}):([0-9]{2})', value)
    if fixed:
        h, m = int(fixed[2]), int(fixed[3])
        if m >= 60 or h * 60 + m > 840:
            raise ValueError('Check fixed UTC offset.')
        return timezone(timedelta(minutes=(1 if fixed[1] == '+' else -1) * (h * 60 + m)))
    if not re.fullmatch(r'[A-Za-z_]+(?:/[A-Za-z0-9_+-]+)+', value) or value.startswith(('posix/', 'right/')):
        raise ValueError('Use an IANA region such as Asia/Kolkata or an explicit offset such as UTC-08:00.')
    try:
        return ZoneInfo(value)
    except ZoneInfoNotFoundError:
        raise ValueError('Unknown region or missing time zone database. Check the name and tzdata.') from None


def slots(path):
    result = {}
    with path.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError('Expected slot,day,time.')
        for row in reader:
            if None in row or None in row.values():
                raise ValueError('Check the column count.')
            key, day, clock = (row[k].strip() for k in FIELDS)
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,23}', key) or key in result:
                raise ValueError('Use unique slot IDs with up to 24 letters, digits, hyphens or underscores.')
            if day not in DAYS or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', clock):
                raise ValueError('Use Mon through Sun and 24-hour HH:MM.')
            pair = (DAYS.index(day), time.fromisoformat(clock))
            if pair in result.values():
                raise ValueError('Duplicate day and time.')
            result[key] = pair
    if not 1 <= len(result) <= 168:
        raise ValueError('Choose 1 to 168 chart times.')
    return result


def instants(wall, source):
    # Spring gaps cannot round-trip. A repeated hour maps to two distinct UTC instants.
    choices = {wall.replace(tzinfo=source, fold=f).astimezone(UTC) for f in (0, 1)}
    return sorted(t for t in choices if t.astimezone(source).replace(tzinfo=None) == wall)


def wall_text(dt):
    return f'{DAYS[dt.weekday()]} {dt:%Y-%m-%d %H:%M}'


def offset(dt):
    return 'UTC' + dt.isoformat(timespec='minutes')[16:]


def translate(values, monday, weeks, sources, target):
    if monday.weekday() or not 2000 <= monday.year <= 2099:
        raise ValueError('Choose a Monday in the chart time zone between 2000 and 2099.')
    if not 1 <= weeks <= 12 or not 1 <= len(sources) <= 4 or len(set(sources)) != len(sources):
        raise ValueError('Choose 1 to 12 weeks and 1 to 4 distinct chart zones.')
    zones = [(s, zone(s)) for s in sources]
    dest = zone(target)
    rows = []
    for w in range(weeks):
        for slot, (day, clock) in sorted(values.items(), key=lambda pair: pair[1]):
            wall = datetime.combine(monday + timedelta(days=w*7 + day), clock)
            for label, source in zones:
                options = instants(wall, source)
                base = dict(slot=slot, source_zone=label, chart_time=wall_text(wall), target_zone=target)
                if not options:
                    rows.append(dict(base, status='skipped hour', source_offset='', local_time='',
                                     day_change='', utc=''))
                for t in options:
                    local = t.astimezone(dest)
                    delta = (local.date() - wall.date()).days
                    rows.append(dict(base, status='repeated hour' if len(options) > 1 else 'unique',
                                     source_offset=offset(t.astimezone(source)),
                                     local_time=wall_text(local) + ' ' + offset(local),
                                     day_change=str(delta), utc=t.strftime('%Y-%m-%dT%H:%MZ')))
    return rows


def calendar(rows, stamp):
    if not rows or len({r['source_zone'] for r in rows}) != 1 or any(r['status'] != 'unique' for r in rows):
        raise ValueError('Calendar needs one confirmed source and no skipped or repeated chart hours.')
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//ReelTrials//Insights Clock//EN']
    for r in rows:
        key = sha256((r['slot'] + '|' + r['utc']).encode()).hexdigest()[:32]
        lines.extend(['BEGIN:VEVENT', f'UID:{key}@reeltrials.com',
                      f'DTSTAMP:{stamp.astimezone(UTC):%Y%m%dT%H%M%SZ}',
                      'DTSTART:' + r['utc'].replace('-', '').replace(':', '')[:-1] + '00Z',
                      'DURATION:PT15M', 'STATUS:TENTATIVE', 'TRANSP:TRANSPARENT',
                      'SUMMARY:Instagram timing test ' + r['slot'], 'END:VEVENT'])
    return '\r\n'.join(lines + ['END:VCALENDAR', ''])


def page(rows, confirmed):
    heading = 'Review your test times' if confirmed else 'Which time zone is the chart using?'
    parts = []
    last = None
    for row in rows:
        r = {k: escape(v) for k, v in row.items()}
        if r['chart_time'] != last:
            last = r['chart_time']
            parts.append(f"<h2><span>{r['slot']}</span> {last}</h2>")
        flag = r['status'] if r['status'] != 'unique' else ''
        if not r['local_time']:
            output = '<b>No matching instant</b>'
        else:
            day = int(r['day_change'])
            badge = ('Same date' if day == 0 else
                     {1: 'Next day', -1: 'Previous day'}.get(day, f'{day:+} days'))
            output = f"<b>{r['local_time']}</b><small>{badge} · {r['utc']}</small>"
        if r['source_zone'] == r['source_offset']:
            r['source_offset'] = 'Fixed offset'
        parts.append(f"""<article><div>{r['source_zone']}<small>{r['source_offset']}</small></div>
        <div>{output}{f'<mark>{flag}</mark>' if flag else ''}</div></article>""")
    message = ('Source selected by the creator. Confirm the account and scheduler clock before use.'
               if confirmed else 'Check the chart’s display time zone before scheduling a post.')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Insights clock</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f2e9;color:#082e30;font:16px/1.45 system-ui,sans-serif}}
main{{max-width:820px;margin:auto;padding:clamp(15px,4vw,40px);overflow-wrap:anywhere}}
header{{border-top:3px solid;padding-top:12px;letter-spacing:.12em;font:bold 13px monospace}}
h1{{font:normal clamp(38px,7vw,64px)/1.05 Georgia,serif;letter-spacing:-.045em;margin:25px 0 12px}}
p{{max-width:62ch}}aside{{background:#073c3c;color:white;border-radius:16px;padding:19px}}
h2{{font-size:18px;margin:30px 0 10px}}span{{display:inline-block;background:#c2ec8b;border-radius:8px;padding:4px 9px}}
article{{display:grid;grid-template-columns:1fr 1.6fr;gap:10px;background:#fffef8;border-radius:14px;padding:17px;margin:7px 0}}
b{{font-size:18px;font-variant-numeric:tabular-nums}}small{{display:block;color:#45615c;margin-top:4px}}
mark{{display:inline-block;background:#ffcfaf;padding:2px 8px;border-radius:5px;margin-top:6px}}
@media(max-width:610px){{article{{grid-template-columns:1fr}}article>div:first-child small{{display:inline;margin-left:6px}}}}
</style></head><body><main><header>INSTAGRAM / INSIGHTS</header><h1>{heading}</h1>
<p>{message}</p><aside>Local times in <strong>{escape(rows[0]['target_zone'])}</strong><br>
Each heading shows a time from the chart. Read across each source zone to see your local date and time.</aside>
{''.join(parts)}<p>Follower activity describes existing followers. Measure Trial Reels separately. No post has been scheduled.</p></main></body></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', type=Path)
    p.add_argument('--monday', required=True, type=date.fromisoformat)
    p.add_argument('--weeks', type=int, default=1)
    p.add_argument('--source', action='append', required=True)
    p.add_argument('--target', required=True)
    p.add_argument('--confirmed', action='store_true', help='Creator verified the chart display zone')
    p.add_argument('--calendar', action='store_true', help='Include tentative 15-minute calendar entries')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if args.confirmed and len(args.source) != 1:
        p.error('Confirmation requires exactly one source clock.')
    if args.calendar and not args.confirmed:
        p.error('Verify the chart clock before using --confirmed with --calendar.')
    try:
        rows = translate(slots(args.file), args.monday, args.weeks, args.source, args.target)
        ics = calendar(rows, datetime.now(UTC)) if args.calendar else None
        html = page(rows, args.confirmed)
        args.out.mkdir(mode=0o700)
        with (args.out / 'times.csv').open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['confirmed'] + COLUMNS)
            writer.writeheader()
            writer.writerows(dict(r, confirmed='yes' if args.confirmed else 'no') for r in rows)
        (args.out / 'review.html').write_text(html, encoding='utf-8')
        if ics:
            (args.out / 'tests.ics').write_bytes(ics.encode('ascii'))
        print(f'{len(rows)} rows. Check review.html. No posts scheduled.')
    except (ValueError, OSError, csv.Error) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
