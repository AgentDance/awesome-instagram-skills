from hashlib import sha256
import json
from pathlib import Path
import runpy
import stat
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile, ZipInfo

kit = runpy.run_path(str(Path(__file__).resolve().parents[1]/'skills/instagram-reel-archive/scripts/archive.py'))
build = kit['build']
manifest = 'your_instagram_activity/media/reels.json'
video = 'media/reels/202405/01.mp4'


def wrapped(*media):
    return {'ig_reels_media':[{'media':[m]} for m in media]}


def entry(uri=video, caption='冰咖啡 🧊', stamp=1714521600):
    return dict(uri=uri, title=caption, creation_timestamp=stamp)


class ReelArchive(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root/'index'

    def pack(self, name, records=None, files=None, key=manifest):
        path = self.root/(name+'.zip')
        with ZipFile(path,'w') as z:
            if records is not None:
                z.writestr(key, json.dumps(records))
            for filename, data in (files or {}).items():
                z.writestr(filename, data)
        return path

    def test_separate_parts_and_private_files(self):
        a = self.pack('one', wrapped(entry()), {'messages/inbox/data.json':'secret',
                                                'content/stories.json': 'broken text',
                                                'messages/reels.json':'not JSON'})
        data = bytes(range(256))*5000
        b = self.pack('two',files={'wrapper/'+video:data, 'media/posts/01.mp4':b'other'})
        report = build([a,b],self.out)
        self.assertEqual(report['matched'],1)
        r = report['records'][0]
        self.assertEqual(r['created_utc'],'2024-05-01T00:00:00Z')
        self.assertEqual(r['caption'],'冰咖啡 🧊')
        self.assertFalse(r['possible_repair'])
        self.assertEqual(len(list(self.out.iterdir())),2)
        self.assertNotIn('secret',(self.out/'index.json').read_text())
        new = self.root/'selected'
        info = build([b,a],new,[r['id']])['copied'][r['id']]
        self.assertEqual((new/info['file']).read_bytes(),data)
        self.assertEqual(info['sha256'],sha256(data).hexdigest())

    def test_legacy_and_encoding(self):
        text = 'Café 🎥'
        raw = text.encode().decode('latin1')
        a = self.pack('one',[dict(title=raw,creation_timestamp=1714521600,
                                  media=[dict(uri=video)])],key='export/content/reels_1.json')
        data = build([a],self.out)
        r = data['records'][0]
        self.assertEqual((r['status'],r['caption'],r['possible_repair']),('missing',raw,text))
        self.assertEqual(r['created_utc'],'2024-05-01T00:00:00Z')

    def test_duplicate_and_conflicting(self):
        a = self.pack('one',wrapped(entry(),entry()),{video:b'clip'})
        b = self.pack('two',files={video:b'different'})
        r = build([a,b],self.out)
        self.assertEqual(r['issues']['repeated metadata entries'],1)
        self.assertEqual(r['records'][0]['status'],'multiple files')
        c = self.pack('three',wrapped(entry(caption='Different')))
        conflict = build([a,c], self.root/'conflict')
        self.assertEqual(conflict['unique_paths'],1)
        self.assertEqual(conflict['matched'],0)
        self.assertEqual(len(conflict['records']),2)
        self.assertTrue(all(row['status']=='metadata conflict' for row in conflict['records']))
        with self.assertRaises(ValueError):
            build([a,c],self.root/'bad',[r['records'][0]['id']])
        self.assertFalse((self.root/'bad').exists())

    def test_exact_path_and_no_fallback(self):
        a = self.pack('one', [entry(stamp=True),entry('media/reels/202406/01.mp4',stamp=None)],
                      {'media/reels/202406/01.mp4':b'clip'})
        rows = build([a],self.out)['records']
        self.assertTrue(all(r['created_utc'] is None for r in rows))
        self.assertEqual({r['path']:r['status'] for r in rows}[video],'missing')

    def test_unsafe_and_literal_text(self):
        bad = ['media/reels/../../../outside.mp4','/media/reels/x.mp4','media/reels/..\\x.mp4',
               'messages/inbox/x.mp4','https://code.test/v.mp4','media/reels/x.jpg']
        caption = '</script><script>pretend()</script>'
        a = self.pack('one',wrapped(*[entry(x) for x in bad],entry(caption=caption)),{video:b'data'})
        report = build([a],self.out)
        self.assertEqual(report['issues']['unrecognized or unsafe media paths'],len(bad))
        self.assertEqual(report['unique_paths'],1)
        html=(self.out/'index.html').read_text()
        self.assertNotIn(caption,html)
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn(self.root.name, html)

    def test_symlink_and_empty_media(self):
        link = ZipInfo(video)
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        a = self.pack('one',wrapped(entry(),entry('media/reels/none.mp4')),
                      {link:b'../local', 'media/reels/none.mp4':b''})
        result = build([a],self.out)
        self.assertEqual(result['matched'],0)
        self.assertEqual({r['status'] for r in result['records']},{'missing','check file'})

    def test_no_guesses_or_overwrite(self):
        a=self.pack('one',wrapped(entry()),{video:b'data'})
        for item in [self.pack('wrong',{'unrelated':[]}),self.pack('html',files={'reels.html':b'<p>'})]:
            with self.assertRaises(ValueError):
                build([item],self.out)
        with self.assertRaises(ValueError):
            build([a],self.out,['unknown'])
        self.assertFalse(self.out.exists())
        build([a],self.out)
        with self.assertRaises(FileExistsError):
            build([a],self.out)
