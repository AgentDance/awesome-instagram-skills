import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'skills/instagram-trial-hook-review/scripts/review.py'
CHECK=ROOT/'skills/instagram-trial-checkpoints/scripts/checkpoints.py'
spec=importlib.util.spec_from_file_location('hook_review',SCRIPT)
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
NOW=datetime(2026,5,6,tzinfo=timezone.utc)


def item(arm='A',pair='one',**kw):
    t=NOW-timedelta(days=5 if arm=='A' else 2)
    return dict(dict(arm=arm,pair=pair,trial=pair+arm,posted_at=t.isoformat(),
                     captured_at=(t+timedelta(days=1)).isoformat(),stage='trial',scope='instagram',
                     views='820',length_s='9',average_watch_s='5.0' if arm=='A' else '7.0',
                     skip_pct='42' if arm=='A' else '28'),**kw)


def review(rows,confirmed=True):
    return s.review(rows,24,500,30,confirmed,NOW)


class PairedReview(unittest.TestCase):
    def test_better_b_both_metrics(self):
        r=review([item('B'),item()])
        self.assertEqual(r['signal'],'B')
        p=r['pairs'][0]
        self.assertEqual(p['watch']['delta'],'2.0')
        self.assertEqual(p['skip']['delta'],'-14')
        self.assertEqual(p['skip']['advantage'],'B')
        self.assertEqual(D(p['skip']['high']),-13)
        self.assertEqual(D(p['watch']['low']),D('1.90'))
        self.assertIn('Retest B',s.page(r))
        self.assertIn('-14 pp',s.brief(r))

    def test_switching_labels_reverses_direction(self):
        a=item();b=item('B')
        a['arm']='B';b['arm']='A'
        self.assertEqual(review([a,b])['signal'],'A')

    def test_skip_and_watch_disagree(self):
        r=review([item(),item('B',skip_pct='56.0')])
        self.assertEqual(r['signal'],'trade-off')
        self.assertIn('transition',r['next'])

    def test_display_precision(self):
        self.assertEqual(s.change(D(7),D(8),False)['advantage'],'overlap')
        self.assertEqual(s.change(D('7.0'),D('8.0'),False)['advantage'],'B')
        self.assertEqual(s.change(D('7.1'),D('7.2'),False)['advantage'],'overlap')
        self.assertEqual(s.change(D('7'),D('7.5'),False)['advantage'],'overlap')
        r=review([item(),item('B',average_watch_s='5.1')])
        self.assertEqual(r['signal'],'unclear')

    def test_boundary_percentage(self):
        self.assertEqual(s.interval(D('0'),100),(0,D('0.5')))
        self.assertEqual(s.interval(D('100'),100),(D('99.5'),100))
        self.assertEqual(review([item(skip_pct='100'),item('B',skip_pct='0')])['signal'],'B')

    def test_watch_ratio_never_clipped(self):
        r=review([item(average_watch_s='0'),item('B',average_watch_s='13.5')])
        a,b=r['pairs'][0]['versions'].values()
        self.assertEqual(D(a['relative_watch_pct']),0)
        self.assertEqual(D(b['relative_watch_pct']),150)
        self.assertTrue(b['over_runtime'])
        self.assertIn('Check replays',s.page(r))
        self.assertNotIn('completion_rate',json.dumps(r))

    def test_unknowns_cannot_become_winners(self):
        for props in [dict(scope='combined'),dict(stage='everyone'),dict(length_s='8'),
                      dict(average_watch_s=''),dict(skip_pct=''),dict(captured_at=''),dict(views=''),
                      dict(views='499'),dict(captured_at='2027-01-01T00:00:00+00:00')]:
            with self.subTest(props=props):
                r=review([item(),item('B',**props)])
                self.assertEqual(r['signal'],'blocked')
                self.assertNotIn('watch',r['pairs'][0])
                self.assertTrue(r['pairs'][0]['issues'])
        self.assertEqual(review([item()])['signal'],'blocked')
        self.assertEqual(review([item(),item('B')],False)['signal'],'blocked')

    def test_individually_acceptable_but_too_far_apart(self):
        a=item(captured_at='2026-05-01T23:40:00Z')
        b=item('B',captured_at='2026-05-05T00:20:00Z')
        r=review([a,b])
        self.assertEqual(r['pairs'][0]['issues'],['observation ages too far apart'])

    def test_offsets(self):
        b=item('B',captured_at='2026-05-05T02:00:00+02:00')
        self.assertEqual(review([item(),b])['signal'],'B')
        with self.assertRaises(ValueError):review([item(),item('B',captured_at='2026-05-05T00:00:00')])

    def test_inconsistent_topics_and_missing_arm(self):
        rows=[item(),item('B'),item('A','two'),item('B','two',average_watch_s='4.0',skip_pct='77')]
        self.assertEqual(review(rows)['signal'],'mixed')
        self.assertEqual(review(rows[:-1])['signal'],'blocked')
        self.assertEqual(review(rows[:-1])['pairs'][0]['signal'],'B')

    def test_reject_ambiguous_numbers_ids(self):
        for props in [dict(skip_pct='100.01'),dict(skip_pct='35%'),dict(views='2k'),
                      dict(average_watch_s='NaN'),dict(average_watch_s='-1'),dict(length_s='0'),
                      dict(trial='oneA'),dict(pair='<i>'),dict(trial='a/b')]:
            with self.assertRaises(ValueError):review([item(),item('B',**props)])
        with self.assertRaises(ValueError):review([item(),item(trial='other')])
        with self.assertRaises(ValueError):review([item(),item('X')])

    def test_bad_schedules(self):
        log=dict(item(),hours='24',due_utc='2026-05-02T00:00:00Z')
        with self.assertRaises(ValueError):s.attach([item()],[log,log],24)
        with self.assertRaises(ValueError):s.attach([item()],[log],72)
        with self.assertRaises(ValueError):s.attach([item()],[dict(log,due_utc=log['posted_at'])],24)

    def test_invalid_parameters(self):
        for h,m,t in [(0,500,30),(24,0,30),(1,200,60),(24,10,-1)]:
            with self.assertRaises(ValueError):s.review([item()],h,m,t,True,NOW)


class Workflow(unittest.TestCase):
    def test_standalone_and_real_checkpoints_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            a,b=item(),item('B')
            def save(name,keys,rows):
                with (d/name).open('w',newline='') as f:
                    out=csv.DictWriter(f,keys,extrasaction='ignore')
                    out.writeheader()
                    out.writerows(rows)
            save('trials.csv',['trial','posted_at'],[a,b])
            save('hooks.csv',s.HOOK,[a,b])
            save('review.csv',s.HOOK+s.SNAPSHOT,[a,b])
            for name in ('hooks.csv','review.csv'):
                self.assertEqual((SCRIPT.parents[1]/'assets'/name).read_text().strip(),(d/name).read_text().splitlines()[0])
            def run(*args):
                p=subprocess.run([sys.executable,*args],capture_output=True,text=True)
                self.assertEqual(p.returncode,0,p.stderr)
            run(CHECK,'plan',d/'trials.csv','--hours','24','72','--out',d/'log')
            path=d/'log/log.csv'
            rows=s.read(path,s.LOG)
            for row in rows:
                if row['hours']=='24':
                    snap=a if row['trial']==a['trial'] else b
                    row.update({k:snap[k] for k in s.SNAPSHOT})
            save('log/log.csv',s.LOG,rows)
            common=['--hours','24','--min-views','500','--confirm-paired']
            run(SCRIPT,d/'review.csv',*common,'--out',d/'standalone')
            run(SCRIPT,d/'hooks.csv','--log',path,*common,'--out',d/'linked')
            for target in ('review.html','brief.txt','report.json'):
                self.assertEqual((d/'linked'/target).read_bytes(),(d/'standalone'/target).read_bytes())
            self.assertEqual(json.loads((d/'linked/report.json').read_text())['signal'],'B')
