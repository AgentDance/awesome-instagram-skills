import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'skills/instagram-follower-balance/scripts/balance.py'
spec = importlib.util.spec_from_file_location('balance', SCRIPT)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def at(day):
    return f'2026-06-{day:02}T00:00:00Z'


def interval(start, end, opening, closing, follows, unfollows):
    return ['alpha', at(start), at(end), opening, closing, follows, unfollows]


def snap(day, value, reel='009', posted=1, scope='instagram', stage='trial', boosted='no'):
    return ['alpha', reel, at(posted), at(day), stage, scope, boosted, '', value]


FIRST = interval(2, 3, 200, 206, 9, 3)
NEXT = interval(3, 4, 206, 200, 8, 14)


class BalanceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.periods = self.folder / 'periods.csv'
        self.history = self.folder / 'history.csv'

    def write(self, path, fields, rows):
        with path.open('w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(fields)
            writer.writerows(rows)

    def report(self, *rows, confirmed=True):
        self.write(self.periods, b.PERIODS, rows)
        return b.reconcile(self.periods, confirmed)

    def credits(self, *rows, confirmed=True):
        self.write(self.history, b.HISTORY, rows)
        return b.credits(self.history, self.report(FIRST, NEXT, confirmed=confirmed))

    def test_zero_net_can_include_follows(self):
        report = self.report(NEXT, FIRST)
        self.assertEqual(report['totals'], dict(opening=200, closing=200, follows=17, unfollows=17,
                                                observed=0, events=0, difference=0))
        self.assertEqual(report['periods'][0]['opening'], 200)
        self.assertEqual(report['mismatches'], [])

    def test_opposite_discrepancies_must_surface(self):
        report = self.report(interval(2, 3, 200, 207, 9, 3), interval(3, 4, 207, 200, 8, 14))
        self.assertEqual(report['mismatches'], [1, 2])
        self.assertEqual([p['difference'] for p in report['periods']], [1, -1])
        self.assertEqual(report['totals']['difference'], 0)
        self.assertIn('intervals differ', b.summary(report))

    def test_no_loss_inferred_from_missing_events(self):
        report = self.report(interval(2, 3, 200, 198, 12, ''))
        self.assertIsNone(report['totals']['events'])
        self.assertIsNone(report['totals']['difference'])
        self.assertEqual(report['incomplete'], [1])

    def test_partial_intermediate_snapshots(self):
        report = self.report(interval(2, 3, 200, '', 9, 3), interval(3, 4, '', 200, 8, 14))
        self.assertEqual(report['totals']['difference'], 0)
        self.assertEqual(report['incomplete'], [1, 2])
        self.assertIn('lack counts', report['title'])

    def test_gap_suppresses_totals_without_losing_outer_change(self):
        report = self.report(FIRST, interval(4, 5, 201, 200, 5, 6))
        self.assertEqual(report['gaps_before'], [2])
        self.assertEqual(report['totals']['observed'], 0)
        for key in ('events', 'difference', 'follows', 'unfollows'):
            self.assertIsNone(report['totals'][key])

    def test_boundary_conflict(self):
        report = self.report(FIRST, interval(3, 4, 203, 200, 8, 11))
        self.assertEqual(report['conflicts_before'], [2])
        self.assertIsNone(report['totals']['difference'])

    def test_timestamps_normalized(self):
        row = NEXT.copy()
        row[1] = '2026-06-03T05:30:00+05:30'
        report = self.report(FIRST, row)
        self.assertEqual(report['gaps_before'], [])
        for bad in ('2026-06-03', '2026-06-03T00:00', '2026-06-03T00:00-00:00'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                b.instant(bad)

    def test_bad_records(self):
        for row in (FIRST, interval(2, 2, 0, 0, 0, 0), interval(3, 4, '2K', 0, 0, 0),
                    interval(3, 4, 206, 0, -1, 0), NEXT[:-1], ['other'] + NEXT[1:]):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.report(FIRST, row)
        with self.assertRaises(ValueError):
            self.report()

    def test_account_and_reel_follow_credits_are_separate(self):
        report = self.report(FIRST, NEXT)
        report['credits'] = self.credits(snap(4, 18), snap(2, 12), snap(4, 9, 'new', 3))
        self.assertEqual(report['totals']['observed'], 0)
        self.assertEqual([r['change'] for r in report['credits']], [6, 9])
        self.assertEqual(report['credits'][0]['reel'], '009')
        self.assertTrue(report['credits'][1]['new'])
        self.assertIn('separately', b.summary(report))
        self.assertNotIn('alpha', b.render(report))

    def test_no_baseline_for_existing_or_boundary_post(self):
        for day in [1, 2]:
            item = self.credits(snap(4, 80, posted=day))[0]
            self.assertIsNone(item['change'])
            self.assertIn('opening', item['reason'])

    def test_exact_cutoffs_required(self):
        self.assertIn('closing', self.credits(snap(2, 1), snap(3, 3), snap(5, 7))[0]['reason'])
        self.assertEqual(self.credits(snap(2, 0), snap(4, 0))[0]['change'], 0)

    def test_exclusion_reasons(self):
        cases = [('Missing follow', [snap(2, ''), snap(4, 9)]),
                 ('decreased', [snap(2, 3), snap(3, 9), snap(4, 4)]),
                 ('scope', [snap(2, 1), snap(4, 2, scope='combined')]),
                 ('Unknown distribution', [snap(4, 1, posted=3, boosted='')]),
                 ('changed', [snap(2, 1), snap(4, 4, stage='everyone')]),
                 ('changed', [snap(2, 1), snap(4, 4, boosted='yes')])]
        for reason, rows in cases:
            with self.subTest(reason=reason):
                item = self.credits(*rows)[0]
                self.assertIn(reason, item['reason'])
                self.assertIsNone(item['change'])

    def test_reject_wrong_account_post_and_duplicate(self):
        cases = [(snap(2, 1), snap(2, 1)), (snap(2, 1), snap(4, 4, posted=2)),
                 (snap(2, 1, posted=3),), (['beta'] + snap(2, 1)[1:],), (snap(2, 1, '<script>'),)]
        for rows in cases:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.credits(*rows)

    def test_unconfirmed_does_not_reconcile(self):
        report = self.report(FIRST, NEXT, confirmed=False)
        self.assertIsNone(report['totals']['difference'])
        self.assertTrue(all(r['difference'] is None for r in report['periods']))
        self.assertIsNone(self.credits(snap(2, 0), snap(4, 5), confirmed=False)[0]['change'])

    def test_no_overwrite_or_external_resources(self):
        self.report(FIRST)
        out = self.folder / 'review'
        cmd = [sys.executable, str(SCRIPT), str(self.periods), '--confirmed', '--out', str(out)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({p.name for p in out.iterdir()}, {'report.json', 'summary.txt', 'review.html'})
        page = (out / 'review.html').read_text(encoding='utf-8')
        self.assertIn("default-src 'none'", page)
        self.assertIn('<section hidden>', page)
        self.assertNotIn('@@', page)
        self.assertNotIn('<script', page)
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
        self.assertEqual(json.loads((out / 'report.json').read_text())['totals']['observed'], 6)
