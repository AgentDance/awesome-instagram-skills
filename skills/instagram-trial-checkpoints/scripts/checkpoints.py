"""Local Trial Reels observation planner and comparability audit."""
import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = ('trial', 'posted_at')
COUNTS = ('views', 'shares', 'follows')
LOG = BASE + ('hours', 'due_utc', 'captured_at', 'stage', 'scope') + COUNTS
UTC = timezone.utc


def instant(value):
    date = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if date.tzinfo is None:
        raise ValueError('Include a UTC offset on each timestamp.')
    return date.astimezone(UTC)


def read_rows(path, fields):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError('Use the original CSV header and column order.')
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'Check the column count on line {reader.line_num}.')
            row = {k: v.strip() for k, v in row.items()}
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,29}', row['trial']):
                raise ValueError('Use short letter or number IDs, with optional dashes or underscores.')
            rows.append(row)
    if not rows:
        raise ValueError('Add at least one trial.')
    return rows


def stamp(date):
    return date.strftime('%Y%m%dT%H%M%SZ')


def plan(path, out, hours, now):
    if len(set(hours)) != len(hours) or not hours or not all(1 <= h <= 8760 for h in hours):
        raise ValueError('Use distinct hours between 1 and 8760.')
    rows = read_rows(path, BASE)
    if len(set(r['trial'] for r in rows)) != len(rows):
        raise ValueError('Use a distinct ID per trial.')
    calendar = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//ReelTrials//Trial Checkpoints//EN']
    log = []
    scheduled = 0
    for row in rows:
        posted = instant(row['posted_at'])
        if posted > now:
            raise ValueError('Use actual publication times, not planned posts.')
        for h in sorted(hours):
            due = posted + timedelta(hours=h)
            log.append(dict(row, hours=h, due_utc=due.isoformat()))
            if due <= now:
                continue
            uid = hashlib.sha256(f"{row['trial']}|{posted.isoformat()}|{h}".encode()).hexdigest()[:32]
            calendar.extend(['BEGIN:VEVENT', f'UID:{uid}@reeltrials.com', 'DTSTAMP:'+stamp(now),
                             'DTSTART:'+stamp(due), 'DTEND:'+stamp(due+timedelta(minutes=10)),
                             f"SUMMARY:Check trial {row['trial']} at {h}h", 'END:VEVENT'])
            scheduled += 1
    out.mkdir(parents=True, exist_ok=False)
    with (out/'log.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=LOG)
        writer.writeheader()
        writer.writerows(log)
    if scheduled:
        calendar.append('END:VCALENDAR')
        (out/'checkpoints.ics').write_bytes(('\r\n'.join(calendar)+'\r\n').encode())
    return {'observations': len(log), 'future_events': scheduled, 'already_due': len(log)-scheduled}


def audit(path, tolerance, now):
    if tolerance < 0:
        raise ValueError('Tolerance must be nonnegative.')
    groups, seen, dates = defaultdict(list), set(), {}
    for r in read_rows(path, LOG):
        name = r['trial']
        h = int(r['hours'])
        posted = instant(r['posted_at'])
        if (not 1 <= h <= 8760 or dates.setdefault(name, posted) != posted or
                (name, h) in seen or instant(r['due_utc']) != posted + timedelta(hours=h)):
            raise ValueError('Duplicate or inconsistent schedule for ' + name)
        seen.add((name, h))
        issues = []
        item = dict(trial=name, reasons=issues)
        groups[h].append(item)
        if not r['captured_at']:
            issues.append('no snapshot')
            continue
        captured = instant(r['captured_at'])
        age = (captured - posted).total_seconds()
        item['age_seconds'] = age
        if captured > now or captured < posted:
            issues.append('impossible capture time')
        if abs(age - h * 3600) > tolerance * 60:
            issues.append('outside time window')
        if r['stage'] != 'trial':
            issues.append('trial distribution unconfirmed or ended')
        if r['scope'] != 'instagram':
            issues.append('Instagram-only scope unconfirmed')
        if any(r[k] and not re.fullmatch('[0-9]{1,20}', r[k]) for k in COUNTS):
            issues.append('check counts')
            continue
        counts = {k:int(r[k]) for k in COUNTS if r[k]}
        if not counts.get('views'):
            issues.append('missing or zero views')
        if not issues:
            item['reported'] = counts
            item['per_1000_views'] = {k:round(v*1000/counts['views'], 3)
                                      for k,v in counts.items() if k != 'views'}
    report = []
    for h, items in sorted(groups.items()):
        eligible = [i for i in items if not i['reasons']]
        ages = [i['age_seconds'] for i in eligible]
        if len(ages) < 2:
            status = 'need two eligible observations'
        elif max(ages)-min(ages) > tolerance*60:
            status = 'age spread exceeds tolerance'
        else:
            status = 'comparable subset'
        report.append(dict(hours=h,status=status,observations=items,
                           shared_metrics=sorted(set.intersection(*(set(i['reported']) for i in eligible)))
                           if status == 'comparable subset' else []))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    make = sub.add_parser('plan')
    make.add_argument('csv', type=Path)
    make.add_argument('--out', type=Path, required=True)
    make.add_argument('--hours', type=int, nargs='+', default=[24,72])
    review = sub.add_parser('review')
    review.add_argument('csv', type=Path)
    review.add_argument('--tolerance-minutes', type=int, default=30)
    args = parser.parse_args()
    now = datetime.now(UTC)
    try:
        result = plan(args.csv,args.out,args.hours,now) if args.mode == 'plan' else audit(args.csv,args.tolerance_minutes,now)
        print(json.dumps(result, indent=2))
    except (ValueError, OverflowError, OSError, csv.Error) as error:
        parser.error(str(error))
