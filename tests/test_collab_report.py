import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'skills/instagram-collab-report/scripts/report.py'
spec=importlib.util.spec_from_file_location('collab_report',SCRIPT)
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
T='2026-05-01T10:00:00Z'
URL='https://www.instagram.com/reel/Case_01/?utm_source=secret'


def row(post=URL,**kw):
    return dict(dict(post=post,source='PrivateCreator',captured_at=T,scope='ig-post',
                     delivery='total',views='5000',reach='3500',saves='75',
                     follow_scope='unknown',follows='26'),**kw)


def audit(*rows,expected=1,**kwargs):
    return s.audit(rows,s.instant(T),30,'total',expected,**kwargs)


class Collab(unittest.TestCase):
    def test_canonical_post(self):
        rows=[row(),row('Case_01'),row('https://instagram.com/alias/p/Case_01#more'),
              row('https://m.instagram.com/reels/Case_01/')]
        a=audit(*rows)
        self.assertEqual(a['observations'],4)
        self.assertEqual(a['totals'],dict(views=5000,reach=[3500,3500],saves=75,follows=None))
        self.assertNotIn('utm_source',json.dumps(a))

    def test_preserve_case(self):
        a=audit(row(),row('case_01',reach='2000'),expected=2)
        self.assertEqual(a['totals']['reach'],[3500,5500])
        self.assertEqual(a['totals']['views'],10000)

    def test_ambiguous_link(self):
        for u in ['http://instagram.com/p/Case_01','https://instagram.com.bad.com/p/Case_01',
                  'https://instagram.com/share/reel/Case_01','https://instagram.com/stories/Case_01',
                  'https://x@instagram.com/reel/Case_01','https://instagram.com/p/Case_01/more',
                  'https://instagram.com/p/','', 'not a link']:
            with self.subTest(u=u), self.assertRaises(ValueError):
                audit(row(u))

    def test_conflict_by_metric(self):
        rows=[row(),row(source='BrandX',views='6000',saves='',follow_scope='target-post')]
        for order in [rows,rows[::-1]]:
            a=audit(*order)
            self.assertEqual(a['totals'],dict(views=None,reach=[3500,3500],saves=75,follows=26))
            self.assertEqual(a['posts']['Case_01']['checks'],dict(views='conflict'))
            self.assertEqual(a['coverage']['views'],0)
            self.assertIn('conflict',s.render(a))

    def test_unmatched_values_never_count(self):
        for kw in [dict(captured_at=''),dict(captured_at='2026-05-01T09:29:59Z'),
                   dict(captured_at='2026-05-01T10:00:01Z'),dict(delivery='organic'),
                   dict(scope='unknown'),dict(scope='account'),dict(scope='combined')]:
            a=audit(row(follow_scope='target-post',**kw))
            self.assertTrue(all(x is None for x in a['totals'].values()))
            self.assertTrue(a['posts']['Case_01']['records'][0]['issues'])
            self.assertEqual(audit(row(),row(views='7000',**kw))['totals']['views'],5000)

    def test_zero_missing_and_offset(self):
        a=audit(row(captured_at='2026-05-01T11:30:00+02:00',views='0',saves='',follow_scope='target-post',follows='0'))
        self.assertEqual(a['totals'],dict(views=0,reach=[3500,3500],saves=None,follows=0))

    def test_partial_campaign_withholds_total(self):
        a=audit(row(),row('Other_2',reach='',follow_scope='target-post'),expected=2)
        self.assertIsNone(a['totals']['reach'])
        self.assertEqual(a['coverage']['reach'],1)
        self.assertIsNone(a['totals']['follows'])
        self.assertIn('1 of 2 posts resolved',s.render(a))

    def test_target_and_net(self):
        a=audit(row(),row(follows='8',follow_scope='target-post'),before='300',after='289',since='2026-04-01T10:00:00Z')
        self.assertEqual(a['net_change'],-11)
        self.assertEqual(a['totals']['follows'],8)
        self.assertNotIn('net followers',s.render(audit(row())))
        self.assertIn('-11',s.render(a))
        self.assertIsNone(audit(row(follow_scope='account'))['totals']['follows'])
        self.assertIsNone(audit(row(follow_scope='target-post'),row(follow_scope='target-post',follows='25'))['totals']['follows'])

    def test_no_raw_identifiers(self):
        html=s.render(audit(row()))
        for marker in ['PrivateCreator','Case_01','secret','@@','https://','<script']:
            self.assertNotIn(marker,html)

    def test_bad_input(self):
        for kw in [dict(source='@brand'),dict(captured_at='2026-05-01T10:00'),dict(views='1K'),
                   dict(reach='-1'),dict(saves='3.0'),dict(follows='=1+1')]:
            with self.assertRaises(ValueError):
                audit(row(**kw))
        for kw in [dict(expected=2),dict(before='20'),dict(after='20'),dict(before='1k',after='30',since='2026-04-01T10:00:00Z'),
                   dict(before='5',after='40',since=T),dict(before='3',after='1')]:
            with self.assertRaises(ValueError):
                audit(row(),**kw)
        with self.assertRaises(ValueError):audit()
        with self.assertRaises(ValueError):s.audit([row()],s.instant(T),-1,'total',1)
        with self.assertRaises(ValueError):s.audit([row()],s.instant('2999-01-01T12:00:00Z'),30,'total',1)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            p=d/'collabs.csv'
            template=(SCRIPT.parents[1]/'assets/collabs.csv').read_text()
            self.assertEqual(template.strip(),','.join(s.FIELDS))
            p.write_text(template)
            with p.open('a',newline='') as f:
                w=csv.DictWriter(f,s.FIELDS)
                w.writerows([row(),row(delivery='organic',views='2000')])
            args=[sys.executable,SCRIPT,p,'--cutoff',T,'--posts','1','--out',d/'review','--delivery','organic']
            result=subprocess.run(args,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
            data=json.loads((d/'review/private-audit.json').read_text())
            self.assertEqual(data['totals']['views'],2000)
            self.assertTrue((d/'review/summary.html').is_file())
            self.assertNotEqual(subprocess.run(args,capture_output=True).returncode,0)
