import csv
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import random
from statistics import median
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'skills/instagram-reel-baseline/scripts/baseline.py'
PLAN=ROOT/'skills/instagram-trial-checkpoints/scripts/checkpoints.py'
spec=importlib.util.spec_from_file_location('baseline',SCRIPT)
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
PIVOT=datetime(2025,5,15,12,tzinfo=timezone.utc)
NOW=datetime(2026,1,1,tzinfo=timezone.utc)


def row(name,days,views,minutes=0,**kw):
    start=PIVOT+timedelta(days=days)
    return dict(dict(account='PrivateAccount',reel=name,posted_at=start.isoformat(),
                     captured_at=(start+timedelta(hours=24,minutes=minutes)).isoformat(),
                     views=str(views),follows='',stage='regular',scope='instagram',boosted='no'),**kw)


def history(before=(80,100,120),after=(130,150,160)):
    return ([row(f'Pre{i}',(i-len(before))*2,v) for i,v in enumerate(before)]+
            [row('Peak',0,150000)]+[row(f'Post{i}',(i+1)*2,v) for i,v in enumerate(after)])


def report(rows,sources=None,size=3):
    return s.compare(rows,'Peak',sources,24,30,size,'regular',NOW)


class Compare(unittest.TestCase):
    def test_before_after(self):
        data=report(history()[::-1])
        self.assertEqual(data['direction'],'higher')
        self.assertEqual((data['change'],data['percent'],data['above']),(50,'50.00',3))
        self.assertEqual((data['low'],data['high']),(30,65))
        self.assertEqual(data['excluded'],[dict(reel='Peak',reason='anchor family')])
        self.assertEqual(data['groups']['before'][0]['reel'],'Pre0')
        html=s.render(data)
        for text in ('PrivateAccount','150,000','@@'):
            self.assertNotIn(text,html)

    def test_even_medians_and_no_baseline(self):
        r=report(history([2,3,4,10],[1,3,8,99]),size=4)
        self.assertEqual(r['before']['median'],3.5)
        self.assertEqual(r['after']['median'],5.5)
        self.assertEqual(r['percent'],'57.14')
        self.assertEqual(r['before']['typical'],['Pre1','Pre2'])
        self.assertEqual(r['after']['typical'],['Post1','Post2'])
        r=report(history([0,0,0],[1,2,3]))
        self.assertIsNone(r['percent'])
        self.assertIn('zero baseline',s.render(r))

    def test_direction_changes(self):
        self.assertEqual(report(history(after=[30,40,60]))['direction'],'lower')
        self.assertEqual(report(history([2]*3,[2]*3))['direction'],'level')
        for counts in [[2,130,280],[80,110,140],[70,80,140]]:
            self.assertEqual(report(history(after=counts))['direction'],'sensitive')

    def test_range_matches_every_pair_of_omissions(self):
        rng=random.Random(1940)
        for k in range(3,12):
            for _ in range(20):
                a,b=[[rng.randrange(23) for _ in range(k)] for _ in range(2)]
                data=report(history(a,b),size=k)
                expected=[median(b[:j]+b[j+1:])-median(a[:i]+a[i+1:]) for i in range(k) for j in range(k)]
                self.assertEqual((min(expected),max(expected)),(data['low'],data['high']))

    def test_exclude_anchor_and_group_repeated_material(self):
        rows=history()+[row('Cut',1,800000),row('Again',3,223333),row('Repost',5,720000)]
        sources={r['reel']:r['reel'] for r in rows}
        sources.update(Cut='Peak',Again='Post0',Repost='Pre1')
        data=report(rows,sources)
        self.assertEqual(data['after']['median'],150)
        self.assertEqual(len(data['excluded']),4)
        self.assertEqual([r['reel'] for r in data['groups']['after']],['Post0','Post1','Post2'])

    def test_observation_overlap_and_fixed_windows(self):
        rows=history()+[row('Overlap',-1,90000),row('Old',-10,190000),row('Late',10,200000)]
        data=report(rows)
        reasons={r['reel']:r['reason'] for r in data['excluded']}
        self.assertIn('overlaps',reasons['Overlap'])
        self.assertEqual(reasons['Old'],reasons['Late'])
        self.assertEqual(data['before']['median'],100)

    def test_bad_data_cannot_select_another_reel(self):
        for kw in [dict(views=''),dict(views='1K'),dict(scope='combined'),dict(stage='everyone'),
                   dict(boosted='yes'),dict(captured_at=''),dict(captured_at='2025-05-14T00:00:00'),
                   dict(captured_at='2029-01-01T10:00:00Z')]:
            rows=history()+[row('Extra',14,450)]
            rows[4].update(kw)
            data=report(rows)
            self.assertEqual(data['direction'],'blocked')
            self.assertNotIn('change',data)
            self.assertNotIn('median views',s.render(data))
            self.assertEqual(data['groups']['after'][0]['reel'],'Post0')

    def test_age_and_offsets(self):
        rows=history()
        rows[0]=row('Pre0',-6,80,minutes=-20)
        rows[4]=row('Post0',2,130,minutes=20)
        self.assertIn('too far apart',report(rows)['problems'][0])
        rows[4]=row('Post0',2,130,minutes=40)
        self.assertIn('outside checkpoint tolerance',report(rows)['groups']['after'][0]['issues'])
        rows[4]=row('Post0',2,130,captured_at='2025-05-18T14:00:00+02:00')
        self.assertEqual(report(rows)['direction'],'higher')

    def test_missing_records_and_ambiguous_boundary(self):
        self.assertEqual(report(history()[:-1])['direction'],'blocked')
        self.assertEqual(report(history()+[row('Tie',6,999)])['direction'],'blocked')
        rows=history()+[row('Another',2,999)]
        src={r['reel']:r['reel'] for r in rows}
        src['Another']='Post0'
        self.assertEqual(report(rows,src)['direction'],'blocked')

    def test_missing_anchor_alias_and_duplicate(self):
        for rows in [[],history()+[row('Peak',2,3)],history()+[row('<div>',1,3)],
                     history()+[row('Future',999,7)]]:
            with self.assertRaises(ValueError):report(rows)
        with self.assertRaises(ValueError):report(history(),{'Peak':'orig'})
        with self.assertRaises(ValueError):report(history(),size=2)


class Workflow(unittest.TestCase):
    def test_checkpoints_match_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            def save(name,header,rows):
                with (d/name).open('w',encoding='utf-8',newline='') as f:
                    w=csv.DictWriter(f,header,extrasaction='ignore')
                    w.writeheader()
                    w.writerows(rows)
            def run(*args,ok=True):
                p=subprocess.run([sys.executable,*args],cwd=d,capture_output=True,text=True)
                self.assertEqual(p.returncode==0,ok,p.stderr)
            samples=history()
            for r in samples:r.update(stage='trial',trial=r['reel'],source=r['reel'])
            self.assertEqual((ROOT/'skills/instagram-reel-retest/assets/history.csv').read_bytes(),
                             (s.TEMPLATES/'history.csv').read_bytes())
            save('trials.csv',['trial','posted_at'],samples)
            save('history.csv',s.fields('history.csv'),samples)
            save('sources.csv',s.fields('sources.csv'),samples)
            run(PLAN,'plan','trials.csv','--hours','24','72','--out','log')
            log=list(s.rows(d/'log/log.csv',[s.LOG]))
            by_id={r['reel']:r for r in samples}
            for r in log:
                if r['hours']=='24':
                    for k in ('stage','scope','views','captured_at'):
                        r[k]=by_id[r['trial']][k]
            save('log/log.csv',s.LOG,log)
            common=['--hours','24','--size','3','--anchor','Peak','--stage','trial']
            run(SCRIPT,'history.csv',*common,'--sources','sources.csv','--out','standalone')
            run(SCRIPT,'log/log.csv',*common,'--distinct','--out','trial',ok=False)
            run(SCRIPT,'log/log.csv',*common,'--distinct','--confirm-one-organic-account','--out','trial')
            for name in ('review.html','report.json'):
                self.assertEqual((d/'standalone'/name).read_bytes(),(d/'trial'/name).read_bytes())
            self.assertEqual(json.loads((d/'trial/report.json').read_text())['direction'],'higher')
            run(SCRIPT,'history.csv',*common,'--distinct','--out','standalone',ok=False)
            save('short.csv',s.LOG,[r for r in log if not (r['trial']=='Post1' and r['hours']=='24')])
            with self.assertRaises(ValueError):s.load(d/'short.csv',24,'trial',True)
            save('repeat.csv',s.LOG,log+log[:1])
            with self.assertRaises(ValueError):s.load(d/'repeat.csv',24,'trial',True)
            samples[0]['account']='Other'
            save('mixed.csv',s.fields('history.csv'),samples)
            with self.assertRaises(ValueError):s.load(d/'mixed.csv',24,'trial',False)
            save('map.csv',s.fields('sources.csv'),samples+samples[:1])
            with self.assertRaises(ValueError):s.source_map(d/'map.csv')
