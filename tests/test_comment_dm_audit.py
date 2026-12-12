import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'skills/instagram-comment-dm-audit/scripts/audit.py'
spec=importlib.util.spec_from_file_location('dm_audit',SCRIPT)
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def promise(post='Light',keyword='GUIDE',asset='Book'):
    return dict(post=post,keyword=keyword,asset=asset)


def comment(cid='01',word='guide',post='Light',author='PrivateUser'):
    return dict(id=cid,post=post,author=author,replies='2',text=word)


def event(status='sent',message='m1',post='Light',cid='01',author='PrivateUser',step='resource',asset='Book'):
    return dict(message=message,post=post,comment=cid,author=author,step=step,asset=asset,status=status)


def single(*events):
    return s.reconcile([promise()],[comment()],events)['items'][0]


def total(opening='on',runs='10',sends='7'):
    return dict(post='Light',opening=opening,runs=runs,sends=sends)


class Records(unittest.TestCase):
    def test_actual_examples(self):
        data=s.reconcile([promise(),promise('Setup')],s.read(ROOT/'examples/comments.csv','comments'),[])
        self.assertEqual(data['matches'],5)
        self.assertEqual([i['comments'] for i in data['items']],[[4],[9],[14],[21],[27]])
        self.assertTrue(all(i['state']=='missing' for i in data['items']))
        self.assertEqual(len(data['skipped']['other']),25)

    def test_same_word_different_guides(self):
        data=s.reconcile([promise(),promise('Setup',asset='Second')],
                         [comment(),comment(post='Setup')],[event(),event('clicked',message='m2',post='Setup')])
        self.assertEqual([i['state'] for i in data['items']],['sent','wrong'])
        self.assertEqual(data['items'][1]['messages'][0]['destination'],'different')

    def test_no_delivery_from_public_replies_or_opener(self):
        self.assertEqual(single()['state'],'missing')
        self.assertEqual(single(event('clicked',step='opening',asset=''))['state'],'opening')
        self.assertEqual(single(event('clicked',step='opening',asset=''),event(message='m2'))['state'],'sent')

    def test_message_progress_does_not_create_fake_resends(self):
        for states in [('delivered','sent','sent'),('sent','delivered','clicked')]:
            r=single(*(event(st) for st in states))
            self.assertEqual(len(r['messages']),1)
            self.assertEqual(r['state'],'clicked' if 'clicked' in states else 'delivered')
            self.assertEqual(r['messages'][0]['events'],[2,3,4])

    def test_review_flags(self):
        self.assertEqual(single(event('clicked',asset=''))['state'],'unknown')
        self.assertEqual(single(event('sent'),event('failed'))['state'],'failed')
        self.assertEqual(single(event('failed'),event('delivered'))['state'],'conflict')
        self.assertEqual(single(event(),event('sent',message='m2'))['state'],'multiple')
        self.assertEqual(single(event(asset='Old'),event('failed',message='m2',asset=''))['flags'],
                         ['wrong','multiple','failed','unknown'])
        self.assertEqual(single(event(asset=''),event('delivered'))['state'],'delivered')

    def test_repeated_requests(self):
        comments=[comment(),comment(),comment('02',' ＧＵＩＤＥ '),comment('03','清单'),comment('04',author='Someone')]
        r=s.reconcile([promise(),promise(keyword='清单')],comments,[event('delivered',cid='02')])
        self.assertEqual((r['matches'],r['repeated'],len(r['items'])),(4,2,2))
        self.assertEqual(r['items'][0]['state'],'delivered')
        self.assertEqual(r['items'][0]['comments'],[2,4,5])
        self.assertEqual(r['skipped']['duplicate'],[3])

    def test_distinct_assets_same_person(self):
        data=s.reconcile([promise(),promise(keyword='Checklist',asset='Other')],
                         [comment(),comment('02','checklist')],[event()])
        self.assertEqual([i['state'] for i in data['items']],['sent','missing'])

    def test_not_speculative(self):
        data=s.reconcile([promise()],[comment(),comment('02','GUIDE!'),comment('03',''),
                          comment(post='Other'),comment('04','do not send guide')],
                         [event(author='Else'),event(message='m2',cid='02'),event(message='m3',cid='1')])
        self.assertEqual(data['items'][0]['state'],'missing')
        self.assertEqual(data['skipped'],dict(partial=[3,6],blank=[4],unmapped=[5]))
        self.assertEqual(data['unmatched'],dict(author=[2],excluded=[3],absent=[4]))

    def test_reject_conflicting_identity(self):
        for second in [event(asset='Bad'),event(post='Alt'),event(cid='2'),event(author='X'),
                       event(step='opening',asset='')]:
            with self.assertRaises(ValueError):single(event(),second)
        for row in [comment(author='Other'),comment(word='secret')]:
            with self.assertRaises(ValueError):s.reconcile([promise()],[comment(),row],[])
        with self.assertRaises(ValueError):s.reconcile([promise(),promise(keyword='guide')],[comment()],[])

    def test_invalid_fields(self):
        for row in [event(status='ok'),event(step='reply'),event(post='@person'),
                    event(step='opening'),event(message=''),event(asset='https://example.com')]:
            with self.assertRaises(ValueError):single(row)
        for routes,comments in [([],[comment()]),([promise()],[]),([promise(keyword=' ')],[comment()])]:
            with self.assertRaises(ValueError):s.reconcile(routes,comments,[])

    def test_no_personal_fields_or_untrusted_text(self):
        payload='<script>alert(7)</script>'
        data=s.reconcile([promise()],[comment(),comment('02',payload)],[event()])
        output=json.dumps(data)+s.render(data)
        for value in ('PrivateUser','Book','Light','GUIDE','m1',payload,'@@'):
            self.assertNotIn(value,output)
        empty=s.reconcile([promise()],[comment(word='anything')],[])
        self.assertIn('No exact requests',s.render(empty))


class Totals(unittest.TestCase):
    def test_counts_and_modes(self):
        for mode,runs,sends,state,gap in [('on','10','7','gap',3),('off','10','7','mismatch',None),
                    ('changed','10','7','changed',None),('unknown','10','7','changed',None),
                    ('off','5','5','equal',0),('on','5','6','mismatch',None),('on','0','0','empty',0)]:
            data=s.totals([total(mode,runs,sends)])
            self.assertEqual((data['items'][0]['state'],data['items'][0]['difference']),(state,gap))
            self.assertNotIn('Light',s.render(data))

    def test_counts_reject_ambiguous_data(self):
        for rows in [[total(),total()],[],[total(opening='maybe')],[total(sends='')],[total(runs='2k')]]:
            with self.assertRaises(ValueError):s.totals(rows)


class CLI(unittest.TestCase):
    def test_both_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for kind,row in [('promises',promise()),('comments',comment()),('events',event()),('totals',total())]:
                path=folder/(kind+'.csv')
                path.write_bytes((s.ASSETS/path.name).read_bytes())
                with path.open('a',newline='') as f:
                    csv.writer(f).writerow(row.values())
                self.assertEqual(list(s.read(path,kind)),[row])
            for args in [('totals','totals.csv'),('records','promises.csv','comments.csv','events.csv')]:
                cmd=[sys.executable,SCRIPT,*args,'--out',args[0]]
                p=subprocess.run(cmd,cwd=folder,capture_output=True)
                self.assertEqual(p.returncode,0,p.stderr)
                self.assertEqual(json.loads((folder/args[0]/'review.json').read_text())['mode'],args[0])
                self.assertNotIn('@@',(folder/args[0]/'review.html').read_text())
                self.assertNotEqual(subprocess.run(cmd,cwd=folder,capture_output=True).returncode,0)
            with self.assertRaises(ValueError):list(s.read(folder/'totals.csv','comments'))
