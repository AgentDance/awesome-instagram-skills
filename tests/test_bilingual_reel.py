from itertools import product
from pathlib import Path
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/instagram-bilingual-reel/scripts/merge.py'
spec = importlib.util.spec_from_file_location('merge', SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TOP = """2
00:00:00,000 --> 00:00:01,000
Cut here.

4
00:00:01,000 --> 00:00:02,000
Keep this.

6
00:00:03,000 --> 00:00:04,000
Save it!
"""
BOTTOM = """7
00:00:00,200 --> 00:00:02,200
在这里剪，保留这部分。

9
00:00:03,200 --> 00:00:04,200
保存！
"""


class Bilingual(unittest.TestCase):
    def test_unequal_tracks(self):
        report=m.merge(m.parse(TOP), m.parse(BOTTOM), -200)
        rows=report['segments']
        self.assertEqual([r['ids'] for r in rows],[[[2],[7]],[[4],[7]],[[6],[9]]])
        self.assertEqual(report['summary']['both_ms'],3000)
        self.assertEqual(m.parse(m.srt(rows))[2],(1000,2000,'Keep this.\n在这里剪，保留这部分。'))

    def test_held_translation_uses_its_own_duration(self):
        result=m.merge(m.parse(TOP),m.parse(BOTTOM),-200)
        self.assertEqual(result['original_cps']['bottom']['7'], len('在这里剪，保留这部分。')/2)
        self.assertEqual(result['original_cps']['top']['2'],9)
        page=m.page(result)
        self.assertEqual(page.count('Bottom 7 (5.5/s)'),2)

    def test_solo_and_flash(self):
        report=m.merge(m.parse(TOP),m.parse(BOTTOM))
        self.assertEqual(report['summary'],dict(both_ms=2600, top_only_ms=400, bottom_only_ms=400, short_segments=4))
        self.assertTrue(report['segments'][0]['short'])
        self.assertEqual(report['segments'][-1]['state'],'bottom_only')
        self.assertEqual(m.merge(m.parse(TOP),m.parse(BOTTOM),0,200)['summary']['short_segments'],0)

    def test_each_instant_preserved(self):
        # Every 4-step pattern includes changes, repetitions, gaps or adjacent cues.
        patterns=[s for s in product(['','A','B'],repeat=4) if any(s)]
        for top in patterns:
            a={i:(i,i+1,v) for i,v in enumerate(top) if v}
            for bottom in patterns:
                b={i:(i,i+1,v) for i,v in enumerate(bottom) if v}
                rows=m.merge(a,b)['segments']
                reconstructed=[['',''] for _ in range(4)]
                for row in rows:
                    for i in range(row['start'], row['end']):
                        self.assertEqual(reconstructed[i],['',''])
                        reconstructed[i]=row['texts']
                self.assertEqual(reconstructed,[list(x) for x in zip(top,bottom)])

    def test_same_text_contiguous_keeps_ids(self):
        rows=m.merge({1:(0,1,'a'),3:(1,2,'a'),8:(5,7,'a')},{7:(4,5,'b')})['segments']
        self.assertEqual(rows[0]['ids'],[[1,3],[]])
        self.assertEqual(len(rows),3)

    def test_bad_srt(self):
        for source in ['',TOP.replace('4\n00:', '2\n00:'), TOP.replace('01,000 -->','00,999 -->'),
                       TOP.replace('Save it!','<script>'),TOP.replace('Keep this.',''),
                       TOP.replace('00:00:04','00:00:03'),TOP.replace('00:00:01','00:00:61')]:
            with self.subTest(source=source),self.assertRaises(ValueError):
                m.parse(source)
        with self.assertRaises(ValueError):
            m.merge(m.parse(TOP),m.parse(BOTTOM),-201)

    def test_rtl_and_newlines(self):
        t=TOP.replace('Save it!', 'قهوة\nثانية & 2 < 5')
        rows=m.merge(m.parse(t.replace('\n','\r\n')),m.parse(BOTTOM),-200)
        self.assertIn('قهوة\nثانية & 2 < 5',m.srt(rows['segments']))
        self.assertIn('ثانية &amp; 2 &lt; 5',m.page(rows))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            top, bottom, out=folder/'top.srt',folder/'bottom.srt',folder/'output'
            top.write_text(TOP,encoding='utf-8-sig')
            bottom.write_text(BOTTOM,encoding='utf-8')
            def run(*args):
                result=subprocess.run([sys.executable,SCRIPT,top,bottom,'--out',out,*args],
                                      text=True,capture_output=True)
                self.assertNotIn('Traceback',result.stderr)
                return result.returncode
            self.assertEqual(run('--anchor','2','404'),2)
            self.assertEqual(run('--anchor','2','7','--shift-ms','1'),2)
            self.assertFalse(out.exists())
            self.assertEqual(run('--anchor','2','7'),0)
            self.assertEqual(json.loads((out/'report.json').read_text())['shift_ms'],-200)
            self.assertEqual(run('--shift-ms','0'),2)
            self.assertEqual(len(m.parse((out/'bilingual.srt').read_text())),3)
            self.assertIn('Bottom shift -200 ms',(out/'preview.html').read_text())
