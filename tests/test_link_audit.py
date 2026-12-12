import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'skills/instagram-link-audit'
SCRIPT = ROOT/'scripts/links.py'
spec = importlib.util.spec_from_file_location('links', SCRIPT)
links = importlib.util.module_from_spec(spec)
spec.loader.exec_module(links)
BASE = 'https://example.org/learn'
KEY = ('instagram', 'social', 'course', 'bio')
POST = links.build(BASE, KEY)


def slot(label='bio', posted=POST, final=POST, taps=''):
    return [label, BASE, posted, final, taps]


class Links(unittest.TestCase):
    def audit(self, *data, totals=None):
        return links.analyze(data, 'course', 'social', totals)

    def test_draft_cannot_claim_historical_sessions(self):
        result = self.audit(slot(posted='',final=''), totals={KEY: 40})
        self.assertEqual(result['groups'][0]['placements'], [])
        self.assertEqual(result['placements'][0]['proposed'], POST)
        self.assertIsNone(result['placements'][0]['taps'])

    def test_three_links_one_bucket(self):
        r = self.audit(slot(),slot('story-1'),slot('story-2',final=''),totals={KEY:21})
        self.assertEqual(len(r['groups']),1)
        self.assertEqual(r['groups'][0]['sessions'],21)
        self.assertEqual(r['groups'][0]['placements'],['bio','story-1','story-2'])
        self.assertTrue(all('Shared tags' in str(p['notes']) for p in r['placements']))
        self.assertEqual(len(set(p['proposed'] for p in r['placements'])),3)

    def test_arrival_and_case(self):
        k=('Instagram','social','course','bio')
        r=self.audit(slot(final=links.build(BASE,k)),totals={KEY:1,k:4})
        self.assertEqual(len(r['groups']),2)
        self.assertIn('utm_source changed',str(r['placements'][0]['notes']))
        self.assertTrue(all('unverified' in g['status'] for g in r['groups']))

    def test_short_url_collision_and_zero(self):
        r=self.audit(slot(taps='0'),slot('story','https://example.net/s',POST),totals={KEY:0})
        self.assertEqual(r['groups'][0]['sessions'],0)
        self.assertEqual(r['groups'][0]['placements'],['bio','story'])
        self.assertEqual(r['placements'][0]['taps'],0)
        self.assertIsNone(self.audit(slot(),totals={})['groups'][0]['sessions'])

    def test_missing_ambiguous_or_broken_labels(self):
        for url in [POST+'&utm_content=bio',POST+'&UTM_CONTENT=2',POST[:-3],
                    POST.replace('?', '#'),POST.replace('utm_source','utm_Source'),
                    POST.replace('utm_medium','other'),POST+'%00']:
            with self.subTest(url=url):
                r=self.audit(slot(final=url))
                self.assertIsNone(r['placements'][0]['landing_tags'])
                self.assertIn('unverified',r['groups'][0]['status'])

    def test_encoded_values_and_fragment(self):
        url=links.build(BASE+'?lang=en&sku=05#lesson',KEY)
        self.assertTrue(url.startswith(BASE+'?lang=en&sku=05&utm_source='))
        self.assertTrue(url.endswith('utm_content=bio#lesson'))
        self.assertEqual(links.inspect_url(url.replace('bio','b%69o'), 'URL', []),KEY)
        self.assertEqual(links.inspect_url(url.replace('bio','two+words'), 'URL', [])[-1],'two words')

    def test_localized_historical_tags_and_draft(self):
        key=('instagram','social','夏季','教程')
        url=links.build(BASE,key)
        result=self.audit(slot(posted=url,final=url),slot('story',url,url),totals={key:22})
        result['period']='UTC'
        summary=links.brief(result)
        self.assertEqual(summary.count('夏季 / 教程 · 22'),1)
        self.assertIn('Do not split sessions',summary)
        self.assertIn('different utm_content',summary)
        self.assertNotIn('https://',summary)
        self.assertIn('no reading',summary)

    def test_invalid_rows(self):
        for data in [[slot(),slot()], [slot('=bad')], [slot(taps='1.2')], [slot(taps='-1')],
                     [slot(posted='',final='',taps='0')], [slot(posted='')]]:
            with self.assertRaises(ValueError):
                self.audit(*data)

    def test_reject_unsafe_destinations(self):
        for url in [BASE+'?sig=secret',BASE+'?lang=fr&lang=en',POST,BASE+'#utm_content=x',
                    'https://user:pass@example.org','http://example.org','https://127.0.0.1',
                    'https://example.org\\x','https://example.org/%XY','https://example.org:8888',
                    'javascript:alert(0)',BASE+'?lang=xx%0a',BASE+'\n']:
            with self.assertRaises(ValueError):
                links.build(url,KEY)

    def test_does_not_expose_raw_observed_links(self):
        r=self.audit(slot(posted=POST+'&fbclid=private-data', final=POST+'#private-data'))
        r['period']='UTC'
        self.assertNotIn('private-data',json.dumps(r)+links.report(r))

    def test_changed_routes_and_mismatched_content(self):
        result=self.audit(slot('story', final=POST.replace('/learn','/other')))
        self.assertIn('utm_content differs',str(result))
        self.assertIn('path differs',str(result))


class Files(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.output=self.root/'review'
        self.ga=self.root/'session.csv'
        self.input=self.root/'input.csv'
        self.write(self.input,[links.PLACEMENTS,slot(taps='9')])
        self.write(self.ga,[links.GA,(*KEY,12)])
        self.window=['--dates','2026-08-01','2026-08-07','--zone','UTC']

    def write(self,path,content):
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            csv.writer(f).writerows(content)

    def run_cli(self, *args, fail=False):
        p=subprocess.run([sys.executable,SCRIPT,self.input,'--out',self.output,
                          '--campaign','course',*args],capture_output=True,text=True)
        self.assertNotIn('Traceback',p.stderr)
        self.assertEqual(p.returncode!=0,fail,p.stderr)

    def test_full_review(self):
        self.run_cli(*self.window,'--sessions',self.ga)
        report=json.loads((self.output/'report.json').read_text())
        self.assertEqual(report['groups'][0]['sessions'],12)
        self.assertEqual(report['placements'][0]['taps'],9)
        self.assertIn('2026-08-07',report['period'])
        self.assertIn('12 sessions',(self.output/'report.html').read_text())
        self.assertIn(POST,(self.output/'proposals.csv').read_text())
        self.run_cli(*self.window,fail=True)

    def test_window_errors(self):
        for flags in [[],['--zone','UTC'],['--dates','2026-03-31','2026-02-02','--zone','UTC'],
                      [*self.window[:-1],'Nowhere/Here']]:
            self.run_cli(*flags,fail=True)
            self.assertFalse(self.output.exists())

    def test_ambiguous_ga_file(self):
        for rows in [[links.GA], [links.GA,(*KEY,12),(*KEY,10)], [links.GA,(*KEY,'1,000')],
                     [links.GA,('a','b')], [list(reversed(links.GA)),(*KEY,1)]]:
            self.write(self.ga,rows)
            with self.assertRaises(ValueError):
                links.sessions(self.ga)

    def test_assets(self):
        self.input=ROOT/'assets/placements.csv'
        self.run_cli()
        self.assertEqual(len(links.sessions(ROOT/'assets/sessions.csv')),3)
        self.assertEqual(len((self.output/'proposals.csv').read_text().splitlines()),4)
