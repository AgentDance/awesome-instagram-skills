from datetime import datetime, timezone
import importlib.util
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'skills'
SCRIPT = ROOT / 'instagram-collab-check/scripts/check.py'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


c = load('check', SCRIPT)
report = load('report', ROOT / 'instagram-collab-report/scripts/report.py')
LINK = 'https://www.instagram.com/handle/reel/Mixed_12/?track=private'
YES = [LINK, 'Owner01','PartnerA','Mixed_12','accepted','accepted','joint']


class CollabCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.path = self.folder / 'checks.csv'
        self.export = self.folder / 'export.csv'
        self.evidence(YES)

    def evidence(self, *rows):
        with self.path.open('w', newline='') as f:
            csv.writer(f).writerows([c.FIELDS,*rows])

    def source(self, *links, provider='metricool', profile='PartnerA'):
        with self.export.open('w', newline='') as f:
            csv.writer(f).writerows([['Text','Post URL'], *[['private comment',l] for l in links]])
        return [provider,profile,self.export,'Post URL']

    def test_match(self):
        for path in ('reels','reel','p'):
            self.assertEqual(c.code('https://instagram.com/'+path+'/Mixed_12/?token=private'), c.code(LINK))
        self.assertNotEqual(c.code('MiXeD_12'),c.code(LINK))
        for bad in ['https://instagram.com/share/reel/abcDE/', 'https://example.com/p/abcDE',
                    'https://instagram.com@elsewhere.test/p/Mixed_12/', '', 'unknown', '=12345']:
            with self.assertRaises(ValueError):
                c.code(bad)

    def test_states(self):
        for state, inv, response, byline in [
                ('pending','pending','unknown','unknown'),
                ('declined','pending','declined','absent'),
                ('tag','tag','unknown','absent'),
                ('blocked_view','pending','unavailable','unknown'),
                ('conflict','accepted','unavailable','joint'),
                ('conflict','pending','accepted','joint'),
                ('conflict','accepted','accepted','absent'),
                ('confirmed','unknown','accepted','joint'),
                ('check','unknown','unknown','joint')]:
            self.assertEqual(c.classify('Mixed_12',LINK,inv,response,byline),state)
        self.assertEqual(c.classify('Mixed_12','','accepted','accepted','joint'),'check')
        self.assertEqual(c.classify('Other123',LINK,'accepted','accepted','joint'),'different')

    def test_two_partners_one_post(self):
        self.evidence(YES, [LINK,'owner01','B','','pending','unavailable','unknown'])
        result, seeds = c.review(self.path,[])
        self.assertEqual(len(seeds),1)
        self.assertEqual(result['posts'][0]['confirmed'],1)
        self.assertEqual(len(result['posts'][0]['partners']),2)
        self.assertIn('1 of 2',c.render(result))

    def test_coverage_and_privacy(self):
        source = self.source(LINK,'Mixed_12','', 'Outside7', provider='sprout')
        result, seeds = c.review(self.path,[source])
        self.assertEqual(result['exports'][0]['invalid'],[4])
        self.assertEqual(result['exports'][0]['outside'],[5])
        self.assertIn('one source profile',result['posts'][0]['reports'][0]['note'])
        self.assertEqual(len(seeds),1)
        for token in ('private','PartnerA','Owner01','Mixed_12','Outside7'):
            self.assertNotIn(token, c.render(result)+json.dumps(result))
        self.assertEqual(seeds[0][0],'https://www.instagram.com/reel/Mixed_12/')

    def test_missing_by_role(self):
        for provider,profile,expected in [('later','PartnerA','Joined posts'),('metricool','PartnerA','Joined posts'),
                                          ('metricool','Owner01','date range'), ('sprout','PartnerA','Joined Collaborations'),
                                          ('sprout','Owner01','Authored Collaborations')]:
            result,seeds=c.review(self.path,[self.source('other0',provider=provider,profile=profile)])
            self.assertIn(expected,result['posts'][0]['reports'][0]['note'])
            self.assertEqual(seeds[0][5:8],['','',''])

    def test_no_inference_from_report_link(self):
        self.evidence([LINK,'Owner01','PartnerA','','pending','unknown','unknown'])
        result,seeds=c.review(self.path,[self.source(LINK)])
        self.assertEqual(result['posts'][0]['hits'],1)
        self.assertFalse(seeds)

    def test_duplicates_and_bad_rows(self):
        for rows in [(YES,YES), (YES,[LINK,'Owner02','PartnerB',*YES[3:]]),
                     ([LINK,'owner01','OWNER01',*YES[3:]],), (YES[:-1],), (YES[:-1]+['tagged'],)]:
            self.evidence(*rows)
            with self.assertRaises(ValueError):
                c.review(self.path,[])

    def test_file_guards(self):
        file=self.source(LINK)
        for batch in [[file,file], [['unknown','Owner01',self.export,'Post URL']],
                      [['other','Guest',self.export,'Post URL']], [['other','Owner01',self.export,'Wrong']]]:
            with self.assertRaises(ValueError):
                c.review(self.path,batch)
        with self.assertRaises(ValueError):
            c.review(self.path,[self.source('','https://example.org/')])

    def test_handoff(self):
        self.evidence(YES,[LINK,'owner01','PartnerB',*YES[3:]])
        dest=self.folder/'out'
        args=[sys.executable, '-B', SCRIPT, self.path, '--report', *self.source(LINK), '--out',dest]
        subprocess.run(args,capture_output=True,check=True)
        self.assertNotEqual(subprocess.run(args,capture_output=True).returncode,0)
        self.assertNotIn('@@',(dest/'review.html').read_text())
        rows=list(report.read(dest/'collabs.csv'))
        self.assertEqual(len(rows),1)
        cutoff=datetime(2025,1,2,tzinfo=timezone.utc)
        data=report.audit(rows,cutoff,30,'total',1)
        self.assertIsNone(data['totals']['views'])
        rows[0].update(views='501',scope='ig-post',delivery='total',captured_at=cutoff.isoformat())
        self.assertEqual(report.audit(rows,cutoff,30,'total',1)['totals']['views'],501)

    def test_all_held(self):
        self.evidence([LINK,'owner01','partnerA','Other99','accepted','accepted','joint'])
        dest=self.folder/'out'
        subprocess.run([sys.executable,'-B',SCRIPT,self.path,'--out',dest],capture_output=True,check=True)
        self.assertFalse((dest/'collabs.csv').exists())
        self.assertIn('different posts',(dest/'review.html').read_text())
