import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase

skills = Path(__file__).resolve().parents[1]/'skills'
kit = runpy.run_path(str(skills/'instagram-reel-retest/scripts/retest.py'))
checkpoint = runpy.run_path(str(skills/'instagram-trial-checkpoints/scripts/checkpoints.py'))
now = datetime(2026, 6, 30, tzinfo=timezone.utc)


def sample(key, views, follows, **kwargs):
    base = dict(account='demo', reel=key, posted_at='2026-05-01T03:00:00+03:00',
                captured_at='2026-05-02T00:00:00Z', stage='regular', scope='instagram',
                boosted='no', views=str(views), follows=str(follows))
    return {**base, **kwargs}


class Retest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'history.csv'

    def analyze(self, *rows, floor=500):
        with self.path.open('w', newline='') as f:
            writer = csv.DictWriter(f, kit['HISTORY'])
            writer.writeheader()
            writer.writerows(rows)
        return kit['analyze'](self.path, 24, 30, 'regular', floor, now=now)

    def test_different_leaders_and_sensitivity(self):
        r = self.analyze(sample('reach', 100000, 20), sample('volume', 10000, 40),
                         sample('yield', 2000, 12), sample('edge', 500, 4),
                         sample('tiny', 10, 2))
        self.assertEqual(r['leaders'], {'views':['reach'], 'follows':['volume'],
                                        'follows_per_1000':['edge']})
        self.assertEqual(r['shortlist'], ['volume','yield','edge'])
        self.assertFalse(r['audit'][2]['sensitive'])
        self.assertTrue(r['audit'][3]['sensitive'])
        self.assertIn('below chosen view floor', r['audit'][4]['reasons'])
        self.assertIn('drops out', kit['markdown'](r))

    def test_ties_rounding_and_comparison(self):
        r = self.analyze(sample('A', 1000, 3), sample('B', 1000, 3), sample('C', 500, 1))
        self.assertEqual(r['shortlist'], ['A','B'])
        self.assertEqual(r['leaders']['follows_per_1000'], ['A','B'])
        r = self.analyze(sample('A', 100000000, 1), sample('B', 100000001, 1))
        self.assertEqual(r['shortlist'], ['A'])
        self.assertTrue(r['audit'][0]['sensitive'])

    def test_missing_or_unmatched(self):
        changes = [dict(scope='combined'), dict(boosted='yes'), dict(stage='trial'),
                   dict(stage='everyone'), dict(captured_at='2026-05-02T00:31Z'),
                   dict(captured_at='2026-05-02T00:00'),
                   dict(captured_at='2099-01-01T00:00Z')]
        r = self.analyze(sample('valid', 800, 0),
                         *[sample(str(i), 800, 1, **x) for i,x in enumerate(changes)],
                         sample('zero', 0, 0), sample('blank', 800, ''), sample('round', 800, '1K'),
                         sample('scope', 800, 9999))
        self.assertEqual(r['eligible'], 1)
        self.assertEqual(r['shortlist'], [])
        self.assertNotIn('## Prepare', kit['markdown'](r))
        self.assertFalse(r['audit'][0]['reasons'])

    def test_zeroes_and_spread(self):
        self.assertFalse(self.analyze(sample('a', 500, 0), sample('b', 800, 0))['shortlist'])
        result = self.analyze(sample('a', 800, 12, captured_at='2026-05-01T23:40Z'),
                              sample('b', 700, 5, captured_at='2026-05-02T00:20Z'))
        self.assertIn('spread', result['status'])
        self.assertFalse(result['leaders'])

    def test_invalid_input(self):
        for bad in (sample('a', 1000, 12), sample('b', 500, 4, account='other'),
                    sample('=1+1', 600, 2)):
            with self.assertRaises(ValueError):
                self.analyze(sample('a', 800, 3), bad)
        with self.assertRaises(ValueError):
            self.analyze(sample('a', 500, 2), floor=0)

    def test_real_checkpoint_log(self):
        source = self.root/'trials.csv'
        source.write_text('trial,posted_at\nA,2026-05-01T00:00Z\nB,2026-05-03T00:00Z\n')
        folder = self.root/'calendar'
        checkpoint['plan'](source, folder, [24,72], now)
        path = folder/'log.csv'
        log = checkpoint['read_rows'](path, checkpoint['LOG'])
        for item in log:
            item.update(captured_at=item['due_utc'], stage='trial', scope='instagram', views='500',
                        follows='4' if item['trial']=='A' else '2')
        log[1]['stage'] = 'everyone'
        with path.open('w', newline='') as f:
            writer = csv.DictWriter(f, checkpoint['LOG'])
            writer.writeheader()
            writer.writerows(log)
        with self.assertRaises(ValueError):
            kit['analyze'](path, 24, 30, 'trial', 500, now=now)
        r = kit['analyze'](path, 24, 30, 'trial', 500, True, now)
        self.assertEqual(r['shortlist'], ['A'])
        self.assertEqual(kit['analyze'](path, 72, 30, 'trial', 500, True, now)['eligible'], 1)
        out = self.root/'final'
        kit['write'](out, r)
        self.assertEqual(json.loads((out/'report.json').read_text()), r)
        with self.assertRaises(FileExistsError):
            kit['write'](out, r)

    def test_against_integer_cross_products(self):
        rng = random.Random(19)
        for _ in range(40):
            rows = [sample(str(i), rng.randint(500, 4000), rng.randint(0, 10)) for i in range(15)]
            result = self.analyze(*rows)
            for item in result['audit']:
                def selected(loss):
                    count, views = item['follows']-loss, item['views']
                    if count <= 0:
                        return False
                    for other in result['audit']:
                        if other is item:
                            continue
                        x = other['follows'] - count
                        y = other['follows']*views - count*other['views']
                        if x >= 0 and y >= 0 and x+y > 0:
                            return False
                    return True
                self.assertEqual(item['reel'] in result['shortlist'], selected(0))
                if selected(0):
                    self.assertEqual(item['sensitive'], not selected(1))
