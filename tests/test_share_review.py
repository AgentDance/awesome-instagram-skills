import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase


skills = Path(__file__).resolve().parents[1]/'skills'
kit = runpy.run_path(str(skills/'instagram-trial-share-review/scripts/review.py'))
clock = runpy.run_path(str(skills/'instagram-trial-checkpoints/scripts/checkpoints.py'))
now = datetime(2026, 5, 30, tzinfo=timezone.utc)


def row(hour, stage, views, account='demo', scope='instagram'):
    return [account, 'R1', f'2026-05-15T{hour:02d}:00:00Z', stage, scope, views]


class ShareReview(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root/'input.csv'

    def check(self, *rows):
        with self.file.open('w', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(kit['DIRECT'])
            writer.writerows(rows)
        return kit['report'](self.file, 'R1', now=now)

    def test_transition_uncertainty(self):
        x = row(10,'trial',1000)
        x[2] = '2026-05-15T18:00:00+08:00'
        r = self.check(row(14,'everyone',1450), x, row(8,'trial',300),
                       row(12,'everyone',1300), row(13,'everyone',1370))
        self.assertEqual((r['lower'],r['upper'],r['unassigned']), (150,450,300))
        self.assertEqual((r['gap_seconds'],r['observed_seconds']),(7200,7200))
        self.assertEqual(r['observations'][1]['at'],'2026-05-15T10:00:00+00:00')
        out = self.root/'result'
        kit['write'](r,out)
        self.assertEqual(json.loads((out/'review.json').read_text()),r)
        self.assertIn('150 to 450', (out/'review.html').read_text())
        self.assertNotIn('demo',(out/'review.html').read_text())
        with self.assertRaises(FileExistsError):
            kit['write'](r,out)

    def test_boundary(self):
        r = self.check(row(9,'trial',1000),row(10,'handoff',1120),
                       row(11,'everyone',1300),row(12,'everyone',1450))
        self.assertEqual((r['lower'],r['upper'],r['unassigned']),(330,330,0))
        self.assertTrue(r['verified_handoff'])
        self.assertEqual(r['observed_seconds'],7200)

    def test_sparse_data(self):
        r = self.check(row(1,'trial',0),row(2,'everyone',50))
        self.assertEqual((r['lower'],r['upper'],r['observed_seconds']), (0,50,0))
        self.assertIn('Only one reading',kit['render'](r))
        r = self.check(row(1,'everyone',20),row(2,'everyone',25))
        self.assertNotIn('upper',r)
        self.assertEqual(r['subsequent_change'],5)
        self.assertIn('+5',kit['render'](r))
        self.assertNotIn('lower',self.check(row(1,'trial',0)))
        self.assertNotIn('lower',self.check(row(1,'everyone',25)))

    def test_equal_counts(self):
        r = self.check(row(1,'trial',10),row(2,'everyone',10),row(3,'everyone',10))
        self.assertEqual((r['lower'],r['upper']), (0,0))
        self.assertNotIn('class="bar"',kit['render'](r))

    def test_reject_invalid_comparison(self):
        first = row(2,'trial',50)
        for bad in [row(3,'everyone',49), row(3,'unknown',60), row(3,'everyone','1K'),
                    row(3,'everyone',''), row(3,'everyone',60,account='other'),
                    row(3,'everyone',60,scope='combined'),row(2,'everyone',51)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.check(first,bad)
        for stamp in ['2026-05-15T03:00','2036-05-01T03:00Z','2026-05-15T10:00+08:00']:
            bad=row(4,'everyone',51)
            bad[2]=stamp
            with self.assertRaises(ValueError):
                self.check(first,bad)
        with self.assertRaises(ValueError):
            self.check(row(1,'everyone',1), first)
        with self.assertRaises(ValueError):
            self.check(row(1,'handoff',2),row(3,'handoff',3))

    def test_checkpoint_import(self):
        trials=self.root/'trials.csv'
        trials.write_text('trial,posted_at\nR1,2026-05-01T00:00Z\nR2,2026-05-02T00:00Z\n')
        dest=self.root/'clock'
        clock['plan'](trials,dest,[24,48,72,96],now)
        path=dest/'log.csv'
        rows=clock['read_rows'](path,clock['LOG'])
        for item,stage,count in zip(rows,['trial','everyone','everyone'],[10,14,21]):
            item.update(stage=stage,scope='instagram',views=count,captured_at=item['due_utc'])
        rows[1]['captured_at']='2026-05-03T01:00Z'
        with path.open('w',newline='') as f:
            writer=csv.DictWriter(f,clock['LOG'])
            writer.writeheader()
            writer.writerows(rows)
        with self.assertRaises(ValueError):
            kit['report'](path,'R1',now=now)
        r=kit['report'](path,'R1',True,now)
        self.assertEqual(r['blank_log_lines'],[5])
        self.assertEqual((r['lower'],r['upper'],r['observed_seconds']),(7,11,23*3600))
        with self.assertRaises(ValueError):
            kit['report'](path,'R2',True,now)

    def test_bounds_cover_every_possible_switch_count(self):
        for last_trial in range(0,8,2):
            for first_everyone in range(last_trial,10):
                for last in range(first_everyone,12):
                    data = [dict(stage=s,views=v,at=f'2026-05-01T0{i}:00Z')
                            for i,(s,v) in enumerate([('trial',last_trial),
                                                      ('everyone',first_everyone),('everyone',last)])]
                    r = kit['calculate'](data)
                    gains = [last-switch for switch in range(last_trial,first_everyone+1)]
                    self.assertEqual((r['lower'],r['upper']),(min(gains),max(gains)))
