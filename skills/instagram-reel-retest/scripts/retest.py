"""Shortlist comparable Instagram Reels for a follow-focused creative retest."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
from fractions import Fraction
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

UTC = timezone.utc
HISTORY = 'account,reel,posted_at,captured_at,stage,scope,boosted,views,follows'.split(',')
CHECKPOINT = 'trial,posted_at,hours,due_utc,captured_at,stage,scope,views,shares,follows'.split(',')


def instant(value):
    if not re.fullmatch(r'[0-9]{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', value):
        raise ValueError('Missing or invalid timestamp offset.')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(UTC)


def load(path, hours, stage, confirmed):
    selected, known, seen = [], {}, set()
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        log = reader.fieldnames == CHECKPOINT
        if not log and reader.fieldnames != HISTORY:
            raise ValueError('Use history.csv or an unmodified Trial Checkpoints header.')
        if log and (stage != 'trial' or not confirmed):
            raise ValueError('Logs require trial mode and confirmation of one organic account.')
        accounts = set()
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'Check column count at line {reader.line_num}.')
            r = {k: v.strip() for k, v in row.items()}
            rid = r['trial' if log else 'reel']
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,29}', rid):
                raise ValueError(f'Use a short Reel ID on line {reader.line_num}.')
            if log:
                h = int(r['hours'])
                posted = instant(r['posted_at'])
                if (not 1 <= h <= 8760 or known.setdefault(rid, posted) != posted or
                        instant(r['due_utc']) != posted + timedelta(hours=h)):
                    raise ValueError('Inconsistent checkpoint schedule for ' + rid)
                r.update(reel=rid, boosted='no')
            else:
                h = hours
                accounts.add(r['account'])
                if len(accounts) != 1 or '' in accounts:
                    raise ValueError('Use one nonempty account alias per history file.')
            if (rid, h) in seen:
                raise ValueError(f'Duplicate observation for {rid}.')
            seen.add((rid, h))
            if h == hours:
                selected.append(r)
    if not selected:
        raise ValueError('No rows for this checkpoint.')
    return selected


def inspect(row, hours, tolerance, stage, floor, now):
    reasons = []
    item = dict(reel=row['reel'], reasons=reasons)
    for key, expected in [('stage', stage), ('scope', 'instagram'), ('boosted', 'no')]:
        if row[key] != expected:
            reasons.append(f'{key} must be {expected}')
    for key in ('views', 'follows'):
        if not re.fullmatch(r'[0-9]{1,15}', row[key]):
            reasons.append(f'missing or imprecise {key}')
        else:
            item[key] = int(row[key])
    if 'views' in item and item['views'] < floor:
        reasons.append('below chosen view floor')
    if 'follows' in item and 'views' in item and item['follows'] > item['views']:
        reasons.append('verify counts and scope')
    try:
        start, end = instant(row['posted_at']), instant(row['captured_at'])
    except (ValueError, OverflowError):
        reasons.append('check timestamps and offsets')
        return item
    item['posted_utc'] = start.isoformat()
    item['captured_utc'] = end.isoformat()
    item['age_seconds'] = age = (end-start).total_seconds()
    if end > now or age < 0:
        reasons.append('impossible capture time')
    if abs(age - hours * 3600) > tolerance * 60:
        reasons.append('outside checkpoint tolerance')
    return item


def rate(item, loss=0):
    return Fraction((item['follows']-loss)*1000, item['views'])


def dominated(item, others, loss=0):
    count, yield_ = item['follows']-loss, rate(item, loss)
    for other in others:
        if other is item or other['follows'] < count:
            continue
        value = rate(other)
        if value >= yield_ and (other['follows'] > count or value > yield_):
            return True
    return False


def analyze(path, hours, tolerance, stage, floor, confirmed=False, now=None):
    if not (1 <= hours <= 8760 and 0 <= tolerance < hours*60 and floor >= 1
            and stage in ('trial', 'regular')):
        raise ValueError('Check target age, tolerance, stage and minimum views.')
    now = now or datetime.now(UTC)
    rows = load(path, hours, stage, confirmed)
    audit = [inspect(r, hours, tolerance, stage, floor, now) for r in rows]
    pool = [i for i in audit if not i['reasons']]
    pool.sort(key=lambda i: (-i['follows'], -rate(i), i['reel']))
    report = dict(hours=hours, tolerance_minutes=tolerance, stage=stage, min_views=floor,
                  audit=audit, eligible=len(pool), shortlist=[], leaders={})
    if len(pool) < 2:
        report['status'] = 'Need two comparable observations.'
        return report
    ages = [i['age_seconds'] for i in pool]
    if max(ages)-min(ages) > tolerance*60:
        report['status'] = 'Age spread exceeds tolerance. Collect closer observations.'
        return report
    if not pool[0]['follows']:
        report['status'] = 'No observed follows. Collect more evidence.'
        return report
    report['status'] = 'Candidates for editorial review'
    for name, metric in [('views', lambda i: i['views']), ('follows', lambda i: i['follows']),
                         ('follows_per_1000', rate)]:
        best = max(map(metric, pool))
        report['leaders'][name] = [i['reel'] for i in pool if metric(i) == best]
    for item in pool:
        item['per_1000'] = float(rate(item))
        if not dominated(item, pool):
            item['sensitive'] = item['follows'] == 1 or dominated(item, pool, 1)
            report['shortlist'].append(item['reel'])
    return report


def markdown(report):
    lines = ['# Reel retest review', '', report['status'], '',
             f"{report['stage'].title()} · {report['hours']} h · {report['tolerance_minutes']} min tolerance · "
             f"{report['min_views']:,} view minimum · {report['eligible']} eligible", '']
    if report['shortlist']:
        labels = [('views', 'Most views among eligible Reels'), ('follows', 'Most follows'),
                  ('follows_per_1000', 'Most follows per 1,000 views')]
        for key, label in labels:
            lines.append('- ' + label + ' — ' + ', '.join(report['leaders'][key]))
        lines.extend(['', '| Reel | Views | Follows | Per 1,000 views | Review |',
                      '| --- | ---: | ---: | ---: | --- |'])
        for item in report['audit']:
            if item['reasons']:
                continue
            note = 'Outperformed on count or rate with no offsetting advantage'
            if 'sensitive' in item:
                note = 'Retest candidate'
                if item['sensitive']:
                    note += ' · drops out with one fewer follow'
            lines.append(f"| {item['reel']} | {item['views']:,} | {item['follows']:,} | "
                         f"{item['per_1000']:.6g} | {note} |")
        lines.extend(['', '## Prepare one retest', '',
                      'Review ' + ', '.join(report['shortlist']) + ' against the actual source footage. '
                      'Choose one creator-owned idea. Give the original promise and its timecode.',
                      '', '- Original opening and timeline position —',
                      '- Replacement opening using the same promise —',
                      '- Keep the body, offer and closing line fixed —',
                      f"- Record Instagram views and attributed follows at {report['hours']} h for each new trial.",
                      '- Compare only the new trials together. Note audience and timing differences.', '',
                      'Repeated plays can contribute to views. This ratio is descriptive. '
                      'A repeat test cannot guarantee more followers.'])
    if any(i['reasons'] for i in report['audit']):
        lines.extend(['', '## Excluded', ''])
        for item in report['audit']:
            if item['reasons']:
                lines.append('- ' + item['reel'] + ' — ' + ', '.join(item['reasons']))
    return '\n'.join(lines) + '\n'


def write(out, report):
    if out.exists() or out.is_symlink():
        raise FileExistsError('Use a new output directory.')
    out.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)/'review'
        folder.mkdir(mode=0o700)
        (folder/'report.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
        (folder/'review.md').write_text(markdown(report), encoding='utf-8')
        if out.exists() or out.is_symlink():
            raise FileExistsError('Use a new output directory.')
        folder.rename(out)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv', type=Path)
    p.add_argument('--stage', choices=['regular', 'trial'], required=True)
    p.add_argument('--hours', type=int, required=True)
    p.add_argument('--tolerance-minutes', type=int, default=30)
    p.add_argument('--min-views', type=int, required=True)
    p.add_argument('--confirm-one-organic-account', action='store_true')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    try:
        result = analyze(args.csv, args.hours, args.tolerance_minutes, args.stage,
                         args.min_views, args.confirm_one_organic_account)
        write(args.out, result)
        print(json.dumps({k:result[k] for k in ('status', 'eligible', 'shortlist')}))
    except (ValueError, OSError, OverflowError, csv.Error) as exc:
        p.error(str(exc))
