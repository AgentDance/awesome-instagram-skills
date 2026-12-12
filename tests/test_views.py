import io
import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'skills/instagram-reel-view-check'
check = runpy.run_path(str(ROOT / 'scripts/check_views.py'))['check']
header = (ROOT / 'assets/views.csv').read_text()


class ViewTests(unittest.TestCase):
    def one(self, counts):
        return check(io.StringIO(header + 'A,day1,lifetime,' + counts))[0]

    def test_parts(self):
        self.assertEqual(self.one('0,22,22,,yes')['status'], 'reconciled')
        self.assertEqual(self.one('700,300,990,,yes')['difference'], -10)
        self.assertEqual(self.one('700,300,,,yes')['derived'], {'combined': 1000})
        self.assertEqual(self.one('700,,990,,yes')['derived'], {'facebook': 290})
        self.assertEqual(self.one(',300,990,,yes')['derived'], {'instagram': 690})

    def test_unknown(self):
        for value in ['700,,600,,yes', '700,,800,,no', ',,800,600,yes', '1.2K,300,1500,,yes']:
            self.assertNotIn('derived', self.one(value))
        self.assertEqual(self.one(',,,1K,no')['reported'], {})

    def test_distinct_snapshots(self):
        data = header + 'A,1,lifetime,40,,,,yes\nA,2,lifetime,,,100,,yes\n'
        self.assertTrue(all('derived' not in x for x in check(io.StringIO(data))))
        with self.assertRaises(ValueError):
            check(io.StringIO(data.replace(',2,', ',1,')))

    def test_bad_rows(self):
        for bad in ['1,000,200,1200,,yes', ',,,,no', '120,,,,maybe']:
            with self.assertRaises(ValueError):
                self.one(bad)
