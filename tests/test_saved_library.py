from pathlib import Path
import importlib.util
import json
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'skills/instagram-saved-library/scripts/library.py'
spec=importlib.util.spec_from_file_location('library',SCRIPT)
lib=importlib.util.module_from_spec(spec)
spec.loader.exec_module(lib)


def post(code,caption='Test',stamp=1704067200):
    return {'timestamp':stamp,'label_values':[
        {'label':'URL','href':'https://www.instagram.com/reel/'+code+'/?igsh=private'},
        {'label':'Caption','value':caption},
        {'title':'Owner','dict':[{'dict':[{'label':'Username','value':'example.creator'},
                                           {'label':'URL','value':'https://www.instagram.com/p/Other/'}]}]},
        {'title':'Hashtags','dict':[{'dict':[{'label':'Name','value':'camera'}]}]}]}


def collection(name,*posts):
    return {'timestamp':1718440431,'label_values':[
        {'label':'Name','value':name},
        {'dict':[{'dict':p['label_values']} for p in posts]}]}


class Library(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder=Path(work.name)
        self.posts=self.folder/'saved_posts.json'
        self.folders=self.folder/'saved_collections.json'
        self.archive=self.folder/'part.zip'

    def save(self,data,file=None):
        (file or self.posts).write_text(json.dumps(data),encoding='utf-8-sig')

    def test_legacy_foreign_keys(self):
        self.save({'saved_saved_media':[{'title':'studio','string_map_data':{'已收藏':{
            'href':'https://instagram.com/studio/p/ZaY_2-/?junk=1','timestamp':1704067200}}}]})
        entry=lib.index([self.posts])['items'][0]
        self.assertEqual(entry['saved'],['2024-01-01T00:00:00Z'])
        self.assertEqual(entry['url'],'https://www.instagram.com/p/ZaY_2-/')
        self.assertEqual(entry['creators'],['studio'])
        self.assertEqual(entry['captions'],[])

    def test_single_entry_and_encoding(self):
        self.save(post('AbCd','cafÃ©'))
        report=lib.index([self.posts])
        self.assertEqual(len(report['items']),1)
        entry=report['items'][0]
        self.assertEqual(entry['creators'],['example.creator'])
        self.assertEqual(entry['captions'],['cafÃ©'])
        self.assertEqual(entry['possible_repairs'],['café'])
        self.assertEqual(entry['tags'],['camera'])
        self.assertNotIn('private',json.dumps(report))
        self.assertNotIn('Other',json.dumps(report))

    def test_missing_caption_and_translations(self):
        data=post('BB','中文配文')
        data['label_values'][1]['label']='配文'
        data['label_values'][2]['title']='所有者'
        data['label_values'][2]['dict'][0]['dict'][0]['label']='用户名'
        self.save(data)
        e=lib.index([self.posts])['items'][0]
        self.assertEqual(e['creators'],['example.creator'])
        self.assertEqual(e['captions'],['中文配文'])

    def test_collections_do_not_supply_save_times(self):
        self.save([collection('First',post('One'),post('Two')),collection('Second',post('One'))],self.folders)
        self.save([post('One'),post('one')])
        report=lib.index([self.folders,self.posts])
        records={r['code']:r for r in report['items']}
        self.assertEqual(len(records),3)
        self.assertEqual(records['One']['collections'],['First','Second'])
        self.assertEqual(records['one']['collections'],[])
        self.assertEqual(records['Two']['saved'],[])
        self.assertEqual(report['counts']['merged references'],2)
        self.assertEqual(report['counts']['no save time'],1)

    def test_conflicting_refs(self):
        old=post('Cool','first',1699500000)
        old['label_values'][0]['href']='https://m.instagram.com/p/Cool'
        self.save([old,post('Cool','second')])
        r=lib.index([self.posts])
        self.assertEqual(r['counts']['conflicting save times'],1)
        rec=r['items'][0]
        self.assertEqual(rec['routes'],['p','reel'])
        self.assertEqual(len(rec['saved']),2)
        self.assertEqual(rec['captions'],['first','second'])

    def test_untrusted_links(self):
        rows=[]
        for url in ('https://instagram.com.example.org/p/One','https://instagram.com@fake.net/reel/One',
                    'javascript:alert(1)','http://instagram.com/reels/Uno','https://instagram.com/p/../',
                    'https://www.instagram.com/alice/','https://instagram.com/reel/A%2fB/'):
            item=post('bad')
            item['label_values'][0]['href']=url
            rows.append(item)
        item=post('a')
        item['label_values'].append(dict(href='https://instagram.com/tv/B'))
        self.save(rows+[item,post('good')])
        report=lib.index([self.posts])
        self.assertEqual([r['code'] for r in report['items']],['good'])
        self.assertEqual(report['counts']['missing or unsupported links'],len(rows))
        self.assertEqual(report['counts']['ambiguous links'],1)

    def test_timestamp_bounds(self):
        for stamp in [None,'2026',False,0,-1,1704067200000,253402300800]:
            self.assertIsNone(lib.when(stamp))

    def test_saved_manifests_only(self):
        with zipfile.ZipFile(self.archive,'w') as z:
            for bad in ('../saved/saved_posts.json','messages/saved/saved_posts.json',
                        'posts/saved_posts.json','media/broken.txt','foo/bar/saved/saved_posts.json'):
                z.writestr(bad,b'not even json')
            z.writestr('account/your_instagram_activity/saved/saved_posts_2.json',json.dumps(post('Solo')))
        self.assertEqual(lib.index([self.archive])['items'][0]['code'],'Solo')
        self.assertEqual(list(self.folder.iterdir()),[self.archive])

    def test_refuses_symlink_manifest(self):
        with zipfile.ZipFile(self.archive,'w') as z:
            link=zipfile.ZipInfo('saved_posts.json')
            link.external_attr=(stat.S_IFLNK|0o700)<<16
            z.writestr(link,'not a file')
        with self.assertRaisesRegex(ValueError,'regular Saved manifests'):
            lib.index([self.archive])

    def test_limits_and_empty(self):
        self.save(post('test'))
        with patch.object(lib,'MAX_FILE',10),self.assertRaises(ValueError):
            lib.index([self.posts])
        with patch.object(lib,'MAX_ALL',self.posts.stat().st_size),self.assertRaises(ValueError):
            lib.index([self.posts,self.posts])
        self.save([])
        with self.assertRaises(ValueError):
            lib.index([self.posts])
        with self.assertRaises(ValueError):
            lib.index([self.folder/'followers.json'])

    def test_safe_embedding_and_no_overwrite(self):
        attack='</script><img src=x onerror=alert(1)>'
        self.save(post('demo',attack))
        out=self.folder/'review'
        args=[sys.executable,SCRIPT,self.posts,'--out',out]
        subprocess.run(args,check=True,capture_output=True)
        doc=(out/'index.html').read_text()
        self.assertNotIn(attack,doc)
        self.assertNotIn('@@DATA@@',doc)
        original=json.loads((out/'index.json').read_text())
        self.assertEqual(original['items'][0]['captions'],[attack])
        self.save(post('another'))
        again=subprocess.run(args,capture_output=True,text=True)
        self.assertNotEqual(again.returncode,0)
        self.assertNotIn('Traceback',again.stderr)
        self.assertEqual(json.loads((out/'index.json').read_text()),original)
