import csv
import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'skills/instagram-reel-period-views'
mod = runpy.run_path(str(ROOT/'scripts/period.py'))
instant, compare, render = (mod[k] for k in ('instant','compare','render'))
START = instant('2026-06-01T00:00:00+02:00')
END = instant('2026-07-01T00:00:00+02:00')


class TestPeriod(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def write(self, name, rows, account='brand'):
        path = self.folder/name
        with path.open('w',encoding='utf-8-sig',newline='') as stream:
            stream.write((ROOT/'assets/snapshot.csv').read_text())
            out = csv.writer(stream)
            for rid,n,*rest in rows:
                date,scope,basis = rest+['','instagram','lifetime'][len(rest):]
                out.writerow([account,rid,date,scope,basis,n])
        return path

    def calculate(self, before, after):
        return compare(self.write('opening',before),self.write('closing',after),START,END)

    def test_distinct_sources_of_views(self):
        result = self.calculate([('001',10000),('1',200),('lost',17)],
                                [('1',200),('001',10300),('new',150,'2026-06-20T13:00Z'),
                                 ('unconfirmed',8200),('old',1350,'2026-05-11T09:00Z')])
        self.assertEqual(result['observed_gain'],450)
        self.assertEqual(result['groups']['existing'],dict(views=300,count=2))
        self.assertEqual(result['groups']['new'],dict(views=150,count=1))
        self.assertEqual(result['excluded'],3)

    def test_boundary_and_time_zone(self):
        result = self.calculate([('old',22)],
                                [('before',40,'2026-05-31T22:00Z'),('at_end',30,'2026-06-30T22:00Z'),
                                 ('future',11,'2026-06-30T22:01Z'),('date_only',14,'2026-06-20')])
        self.assertEqual(result['observed_gain'],30)
        self.assertEqual(result['excluded'],4)

    def test_excluded_is_unknown(self):
        r = self.calculate([(str(i),10) for i in range(5)],
                           [('0',2),('1',14,'','combined'),('2','1.2K'),
                            ('3',12,'','instagram','period'),('4','')])
        self.assertIsNone(r['observed_gain'])
        self.assertEqual(r['excluded'],5)
        self.assertEqual(r['ledger'][0]['change'],-8)
        self.assertEqual(self.calculate([('same',0)],[('same',0)])['observed_gain'],0)

    def test_ambiguous_keys(self):
        with self.assertRaises(ValueError):
            self.calculate([('a',200),('a',200)],[('a',300)])
        with self.assertRaises(ValueError):
            compare(self.write('a',[('a',1)]),self.write('b',[('a',2)],'other'),START,END)
        with self.assertRaises(ValueError):
            self.calculate([], [('a',1)])
        with self.assertRaises(ValueError):
            instant('2026-06-01T00:00:00')

    def test_bad_date_and_escaped_html(self):
        tag = '<b>private</b>'
        r = self.calculate([(tag,8),('missing',70,'2026-05-02T00:00Z')],
                           [(tag,15),('missing',80,'2026-05-05T00:00Z')])
        self.assertEqual(r['observed_gain'],7)
        self.assertNotIn(tag,render(r))
        self.assertIn('&lt;b&gt;private&lt;/b&gt;',render(r))
