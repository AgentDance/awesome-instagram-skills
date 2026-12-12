"""Reconcile Instagram account totals and show Reel follow credits separately."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re

PERIODS = 'account start_at end_at opening closing follows unfollows'.split()
HISTORY = 'account reel posted_at captured_at stage scope boosted views follows'.split()
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,29}')


def instant(value):
    if value.endswith('-00:00') or not re.fullmatch(r'[0-9]{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', value):
        raise ValueError('Use ISO timestamps with UTC offsets.')
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)


def count(value):
    if not value:
        return None
    if not re.fullmatch('[0-9]{1,15}', value):
        raise ValueError('Use exact nonnegative whole counts or blank for unknown.')
    return int(value)


def read(path, fields):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != fields:
            raise ValueError('Use the header ' + ','.join(fields))
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'Check column count on line {reader.line_num}.')
            yield {k: v.strip() for k, v in row.items()}


def delta(new, old):
    return new - old if None not in (new, old) else None


def totals(opening, closing, follows, unfollows, comparable):
    observed = delta(closing, opening)
    events = delta(follows, unfollows)
    return dict(opening=opening, closing=closing, follows=follows, unfollows=unfollows,
                observed=observed, events=events, difference=delta(observed, events) if comparable else None)


def reconcile(path, confirmed):
    periods, accounts = [], set()
    for row in read(path, PERIODS):
        accounts.add(row['account'])
        if len(accounts) != 1 or not ID.fullmatch(row['account']):
            raise ValueError('Use one short account alias.')
        start, end = instant(row['start_at']), instant(row['end_at'])
        if end <= start:
            raise ValueError('Each interval must end after it begins.')
        values = totals(*(count(row[k]) for k in PERIODS[3:]), confirmed)
        periods.append(dict(start=start.isoformat(), end=end.isoformat(), **values))
    if not periods:
        raise ValueError('Add at least one account interval.')
    periods.sort(key=lambda r: instant(r['start']))
    gaps, conflicts = [], []
    for idx, (prev, cur) in enumerate(zip(periods, periods[1:]), 2):
        if instant(cur['start']) < instant(prev['end']):
            raise ValueError('Overlapping intervals would double count activity.')
        if cur['start'] != prev['end']:
            gaps.append(idx)
        elif delta(cur['opening'], prev['closing']) not in (None, 0):
            conflicts.append(idx)

    def complete_sum(key):
        values = [p[key] for p in periods]
        return sum(values) if not gaps and None not in values else None

    result = totals(periods[0]['opening'], periods[-1]['closing'], complete_sum('follows'),
                    complete_sum('unfollows'), confirmed and not conflicts and not gaps)
    mismatches = [idx for idx, row in enumerate(periods, 1) if row['difference'] not in (None, 0)]
    missing = [idx for idx, row in enumerate(periods, 1) if None in (row['events'], row['observed'])]
    if not confirmed:
        title = 'Confirm the reporting windows'
    elif gaps or conflicts:
        title = 'Check the interval boundaries'
    elif result['difference'] is None:
        title = 'Some counts are missing'
    elif result['difference'] != 0:
        title = 'The account totals differ'
    elif mismatches:
        title = 'The total matches, but some intervals differ'
    elif missing:
        title = 'The total matches. Some intervals lack counts.'
    else:
        title = 'The account totals reconcile'
    return dict(account=accounts.pop(), start=periods[0]['start'], end=periods[-1]['end'],
                confirmed=confirmed, title=title, periods=periods, totals=result,
                gaps_before=gaps, conflicts_before=conflicts, mismatches=mismatches, incomplete=missing)


def credits(path, report):
    start, end = instant(report['start']), instant(report['end'])
    groups, posted = defaultdict(dict), {}
    for row in read(path, HISTORY):
        key = row['reel']
        if row['account'] != report['account'] or not ID.fullmatch(key):
            raise ValueError('Use the same account and a short ID for each Reel.')
        t = instant(row['captured_at'])
        published = instant(row['posted_at'])
        if published > t or posted.setdefault(key, published) != published:
            raise ValueError('Check publication times for ' + key)
        if t in groups[key]:
            raise ValueError('Duplicate snapshot for ' + key)
        groups[key][t] = (count(row['follows']), row['scope'], row['stage'], row['boosted'])
    if not groups:
        raise ValueError('No Reel snapshots.')
    results = []
    for key, series in sorted(groups.items()):
        reason = None
        new = start < posted[key] <= end
        if not report['confirmed']:
            reason = 'Unconfirmed sources'
        elif end not in series:
            reason = 'Missing closing snapshot'
        elif not new and start not in series:
            reason = 'Missing opening snapshot'
        else:
            points = [series[t] for t in sorted(series) if start <= t <= end]
            if any(p[1] != 'instagram' for p in points):
                reason = 'Mixed or unknown scope'
            elif any(p[2] not in ('regular', 'trial', 'everyone') or p[3] not in ('yes', 'no') for p in points):
                reason = 'Unknown distribution'
            elif len({p[2:] for p in points}) > 1:
                reason = 'Distribution changed'
            elif (not new and points[0][0] is None) or points[-1][0] is None:
                reason = 'Missing follow count'
            else:
                values = [p[0] for p in points if p[0] is not None]
                if any(y < x for x, y in zip(values, values[1:])):
                    reason = 'Counter decreased'
        if reason:
            results.append(dict(reel=key, change=None, reason=reason))
        else:
            before = 0 if new else series[start][0]
            after, _, stage, boosted = series[end]
            results.append(dict(reel=key, change=after - before, opening=before, closing=after,
                                new=new, stage=stage, boosted=boosted, reason=None))
    return results


def number(n, signed=False):
    if n is None:
        return '—'
    return f'{n:+,}' if signed and n else f'{n:,}'


def stamp(raw):
    value = instant(raw)
    stamp = value.isoformat(sep=' ', timespec='minutes' if not value.second and not value.microsecond else 'auto')
    return stamp.removesuffix('+00:00')


def window(item):
    return ' → '.join(stamp(item[k]) for k in ('start', 'end')) + ' UTC'


def summary(report):
    t = report['totals']
    lines = [report['title'], window(report),
             f"Follower count {number(t['opening'])} → {number(t['closing'])}. Observed change {number(t['observed'], True)}.",
             f"Reported follows {number(t['follows'])}. Unfollows {number(t['unfollows'])}. Net events {number(t['events'], True)}."]
    if t['difference'] is not None:
        lines.append('Observed change less net events = ' + number(t['difference'], True) + '.')
    else:
        lines.append('Full-window difference withheld. Check scope, coverage and exact counts.')
    for key, label in [('gaps_before', 'Missing coverage before'), ('conflicts_before', 'Boundary mismatch before'),
                       ('mismatches', 'Nonzero differences in'), ('incomplete', 'Incomplete counts in')]:
        if report[key]:
            noun = ' interval ' if len(report[key]) == 1 else ' intervals '
            lines.append(label + noun + ', '.join(map(str, report[key])) + '.')
    if report.get('credits'):
        lines.append('Reel follow credits are shown separately. They cannot explain who stayed or left.')
    lines.append('A dash means unavailable. These records cannot identify people or establish why counts differ.')
    return '\n'.join(lines) + '\n'


def render(report):
    totals = report['totals']
    cards = []
    for label, k, note in [
            ('Observed change', 'observed', f"{number(totals['opening'])} → {number(totals['closing'])} followers"),
            ('Net events', 'events', f"{number(totals['follows'])} follows − {number(totals['unfollows'])} unfollows"),
            ('Difference', 'difference', 'Observed change − net events')]:
        cards.append(f'<div>{label}<strong>{number(totals[k], True)}</strong><small>{note}</small></div>')
    rows = []
    peak = max([1] + [p[k] or 0 for p in report['periods'] for k in ('follows', 'unfollows')])
    for idx, p in enumerate(report['periods'], 1):
        flags = []
        if idx in report['gaps_before']:
            flags.append('Gap before this interval')
        if idx in report['conflicts_before']:
            flags.append('Opening differs from prior close')
        if idx in report['mismatches']:
            flags.append('Totals differ')
        if idx in report['incomplete']:
            flags.append('Missing counts')
        badge = ''.join(f'<mark>{flag}</mark>' for flag in flags)
        bars = ''
        if p['follows'] is not None and p['unfollows'] is not None:
            widths = [100 * p[k] / peak for k in ('follows', 'unfollows')]
            bars = f'<div class="bars" aria-hidden="true"><i style="width:{widths[0]:.5f}%"></i><i style="width:{widths[1]:.5f}%"></i></div>'
        rows.append(f"""<article><div class="top"><b>#{idx}</b> {badge}</div>
        <div class="dates">{window(p)}</div>
        <div class="grid"><span>Followers<b>{number(p['opening'])} → {number(p['closing'])}</b></span>
        <span>Follows<b>{number(p['follows'])}</b></span><span>Unfollows<b>{number(p['unfollows'])}</b></span>
        <span>Observed<b>{number(p['observed'], True)}</b></span><span>Net events<b>{number(p['events'], True)}</b></span>
        <span>Difference<b>{number(p['difference'], True)}</b></span></div>{bars}</article>""")
    credit_rows = []
    for r in report.get('credits', []):
        if r['reason']:
            note = r['reason']
        else:
            origin = 'New within window' if r['new'] else 'Matched snapshots'
            paid = 'boosted' if r['boosted'] == 'yes' else 'unboosted'
            note = f"{origin} · {r['stage']} · {paid} · {number(r['opening'])} → {number(r['closing'])}"
        credit_rows.append(f"""<article class="reel"><div><b>{escape(r['reel'])}</b>
            <small>{note}</small></div><strong>{number(r['change'], True)}</strong></article>""")
    template = (Path(__file__).resolve().parents[1] / 'assets/review.html').read_text(encoding='utf-8')
    match = report['confirmed'] and not any(report[k] for k in ('mismatches','gaps_before','conflicts_before','incomplete'))
    values = dict(title=report['title'], window=window(report),
                  state='Checked' if match else 'Review needed', cards=''.join(cards), rows=''.join(rows),
                  hide='' if credit_rows else 'hidden', credits=''.join(credit_rows),
                  text=escape(summary(report)))
    return re.sub('@@([a-z]+)@@', lambda m: values[m[1]], template)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('periods', type=Path)
    p.add_argument('--history', type=Path)
    p.add_argument('--confirmed', action='store_true')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    try:
        report = reconcile(args.periods, args.confirmed)
        if args.history:
            report['credits'] = credits(args.history, report)
        files = {'report.json': json.dumps(report, indent=2) + '\n',
                 'summary.txt': summary(report), 'review.html': render(report)}
        args.out.mkdir(mode=0o700)
        for name, text in files.items():
            (args.out / name).write_text(text, encoding='utf-8')
        print(report['title'])
    except (ValueError, OSError, OverflowError, csv.Error) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
