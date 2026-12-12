"""Check labelled Reel views without merging distinct snapshots."""
import argparse
import csv
import json
import re
from pathlib import Path

KEY = ('reel', 'snapshot', 'window')
METRICS = ('instagram', 'facebook', 'combined')
FIELDS = KEY + METRICS + ('unlabelled', 'additive')


def reconcile(row):
    result = {key: row[key] for key in KEY}
    if not all(result.values()) or row['additive'] not in ('yes', 'no'):
        raise ValueError('Supply reel, snapshot, window and additive (yes or no).')
    counts = {}
    unclear = {}
    for field in METRICS:
        raw = row[field]
        if re.fullmatch('[0-9]{1,20}', raw):
            counts[field] = int(raw)
        elif raw:
            unclear[field] = raw
    if row['unlabelled']:
        unclear['unlabelled'] = row['unlabelled']
    result.update(reported=counts, needs_clarification=unclear)
    if not counts and not unclear:
        raise ValueError('Supply at least one observation.')
    if row['additive'] == 'no':
        result['status'] = 'separate observations'
    elif len(counts) < 2 or any(key in unclear for key in METRICS):
        result['status'] = 'missing or imprecise breakdown'
    elif len(counts) == 3:
        gap = counts['combined'] - counts['instagram'] - counts['facebook']
        result.update(difference=gap, status='mismatch' if gap else 'reconciled')
    else:
        missing = next(k for k in METRICS if k not in counts)
        if missing == 'combined':
            value = counts['instagram'] + counts['facebook']
        else:
            value = counts['combined'] - counts.get('instagram', counts.get('facebook'))
        if value < 0:
            result['status'] = 'component exceeds total'
        else:
            result.update(status='calculated only', derived={missing: value})
    return result


def check(stream):
    reader = csv.DictReader(stream)
    if sorted(reader.fieldnames or []) != sorted(FIELDS):
        raise ValueError('Use the supplied header and one column per field.')
    seen = set()
    output = []
    for row in reader:
        try:
            if None in row or None in row.values():
                raise ValueError('Unexpected column count. Remove number separators.')
            row = {k: v.strip() for k, v in row.items()}
            key = tuple(row[k] for k in KEY)
            if key in seen:
                raise ValueError('Duplicate observation. Distinguish the snapshots.')
            seen.add(key)
            output.append(reconcile(row))
        except ValueError as error:
            raise ValueError(f'Line {reader.line_num}: {error}') from error
    if not output:
        raise ValueError('No observations.')
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    args = parser.parse_args()
    try:
        with args.csv.open(encoding='utf-8-sig', newline='') as stream:
            print(json.dumps(check(stream), indent=2, ensure_ascii=False))
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
