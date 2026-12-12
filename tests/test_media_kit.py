import csv
import datetime as dt
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest


root = Path(__file__).resolve().parents[1] / 'skills/instagram-reel-media-kit'
kit = runpy.run_path(str(root / 'scripts/card.py'))
first = dt.date(2026, 5, 1)
last = dt.date(2026, 5, 31)


def row(key='private-id', **changes):
    data = dict(account='private-account', reel=key, published_at='2026-05-01T00:00:00Z',
                measured_at='2026-05-08T00:00:00Z', release='regular',
                partnership='independent', boosted='no', scope='instagram', views='100')
    return {**data, **changes}


def review(*rows):
    return kit['evaluate'](rows, first, last, 168, 60, 'regular', 'independent',
                           kit['timestamp']('2026-06-08T00:00Z'))


class MediaKit(unittest.TestCase):
    def test_distribution(self):
        s = kit['stats']([300000, 8000, 9000, 10000, 11000, 12000, 0])
        self.assertEqual((s['median'], s['mean'], s['q1'], s['q3']), (10000, 50000, 8500, 11500))
        self.assertAlmostEqual(s['top_share'], 600/7)
        self.assertEqual(kit['stats']([0])['median'], 0)
        self.assertIsNone(kit['stats']([0, 0])['top_share'])

    def test_separate_samples(self):
        changes = [dict(scope='combined'), dict(boosted='yes'), dict(boosted='unknown'),
                   dict(partnership='sponsored'), dict(release='trial'), dict(release='graduated'),
                   dict(views='1K'), dict(views=''), dict(views='-1')]
        r = review(row(views='0'), *[row(str(i), **x) for i,x in enumerate(changes)])
        self.assertEqual(r['excluded'], len(changes))
        self.assertEqual(r['summary']['median'], 0)
        self.assertTrue(all(item['reasons'] for item in r['ledger'][1:]))

    def test_time(self):
        r = review(row('01', measured_at='2026-05-07T23:00Z'),
                   row('02', published_at='2026-06-01T01:00+02:00', measured_at='2026-06-08T00:00Z'),
                   row('03', measured_at='2026-05-08T01:00:01Z'),
                   row('04', published_at='2026-05-01T00:30+01:00'),
                   row('05', measured_at='2026-05-08T00:00'),
                   row('06', measured_at='2026-05-08T00:00+00:60'),
                   row('07', measured_at='2026-06-08T00:01Z'))
        self.assertEqual(r['summary']['n'], 2)
        self.assertIn('outside publication window', r['ledger'][3]['reasons'])
        self.assertIn('impossible measurement time', r['ledger'][6]['reasons'])

    def test_identity(self):
        for bad in [row(), row('two', account='other'), row('')]:
            with self.assertRaises(ValueError):
                review(row(), bad)

    def test_quote(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'fees.csv'
            header = (root/'assets/quote.csv').read_text().strip()+'\n'
            path.write_text(header+'<b>clip</b>,3,0.10\nUse,1,20.05\n')
            html = kit['quote_lines'](path, 'USD')
            self.assertIn('20.35', html)
            self.assertIn('&lt;b&gt;', html)
            for bad in ['clip,1,', 'clip,1,10.123', 'clip,0,5', 'clip,1,2,3']:
                path.write_text(header+bad+'\n')
                with self.assertRaises(ValueError):
                    kit['quote_lines'](path, 'USD')

    def test_local_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            args = SimpleNamespace(out=p/'review', csv=p/'input.csv', from_date=first,
                                   to_date=last, hours=168, tolerance_minutes=60,
                                   release='regular', partnership='independent',
                                   quote=None, currency=None, display_name='<Demo>')
            with args.csv.open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(row()))
                writer.writeheader()
                writer.writerow(row())
            kit['build'](args)
            html = (args.out/'card.html').read_text()
            self.assertIn('&lt;Demo&gt;', html)
            for token in ('private-account', 'private-id', str(p), 'Proposed deliverables'):
                self.assertNotIn(token, html)
            with self.assertRaises(FileExistsError):
                kit['build'](args)
            args.out, args.release = p/'empty', 'trial'
            self.assertFalse(kit['build'](args)['card_created'])
            self.assertFalse((args.out/'card.html').exists())
            audit = json.loads((args.out/'private-audit.json').read_text())
            self.assertEqual(audit['ledger'][0]['reel'], 'private-id')
