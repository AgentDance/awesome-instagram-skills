import csv
import runpy
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]/'skills/instagram-trial-checkpoints'
mod = runpy.run_path(str(root/'scripts/checkpoints.py'))
plan, audit, instant = (mod[k] for k in ('plan','audit','instant'))


class Checkpoints(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'posted.csv'
        self.path.write_text((root/'assets/trials.csv').read_text() +
                             'A,2026-03-07T23:00:00-05:00\nB,2026-03-08T14:00:00+08:00\n')
        self.dest = Path(tmp.name)/'out'
        self.early = instant('2026-03-08T07:00:00Z')
        self.late = instant('2026-03-12T00:00:00Z')

    def test_times_and_dedup(self):
        result = plan(self.path,self.dest,[24,72],self.early)
        self.assertEqual(result['future_events'],4)
        cal = (self.dest/'checkpoints.ics').read_bytes()
        self.assertIn(b'DTSTART:20260309T040000Z\r\n',cal)
        self.assertIn(b'DTSTART:20260309T060000Z\r\n',cal)
        self.assertEqual(len(set(s for s in cal.splitlines() if s.startswith(b'UID:'))),4)
        with self.assertRaises(FileExistsError):
            plan(self.path,self.dest,[24],self.early)

    def review(self, a='04:00', b='06:00', stage='trial', scope='instagram'):
        plan(self.path,self.dest,[24],self.late)
        self.assertFalse((self.dest/'checkpoints.ics').exists())
        path = self.dest/'log.csv'
        rows = mod['read_rows'](path, mod['LOG'])
        rows[0].update(captured_at=f'2026-03-09T{a}:00Z',stage='trial',scope='instagram',views=120,shares=3)
        rows[1].update(captured_at=f'2026-03-09T{b}:00Z',stage=stage,scope=scope,views=970,shares=0,follows=6)
        with path.open('w',newline='') as f:
            w = csv.DictWriter(f,fieldnames=mod['LOG'])
            w.writeheader()
            w.writerows(rows)
        return audit(path,30,self.late)[0]

    def test_rates(self):
        r = self.review()
        self.assertEqual(r['shared_metrics'],['shares','views'])
        self.assertEqual(r['observations'][0]['per_1000_views'],{'shares':25.0})

    def test_spread(self):
        self.assertEqual(self.review('03:40','06:20')['status'],'age spread exceeds tolerance')

    def test_exclude(self):
        r = self.review(b='11:00',stage='everyone',scope='combined')
        self.assertEqual(len(r['observations'][1]['reasons']),3)
        self.assertFalse(r['shared_metrics'])

    def test_offset(self):
        with self.assertRaises(ValueError):
            instant('2026-02-01T22:00:00')
