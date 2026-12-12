import json
from pathlib import Path
import runpy
import tempfile
import unittest

from PIL import Image

tool = runpy.run_path(str(Path(__file__).resolve().parents[1]/'skills/instagram-reel-subtitle-check/scripts/check.py'))
parse, assess, check = (tool[k] for k in ('parse','assess','check'))


def measure(text):
    return max(map(len,text.splitlines())), len(text.splitlines())


def cue(i,start,end,text):
    return f'{i}\n00:00:{start},000 --> 00:00:{end},000\n{text}'


class SubtitleTests(unittest.TestCase):
    def test_overlaps_and_touching(self):
        items = parse('\n\n'.join([cue('01','00','07','hold'),
                                  cue(2,'01','03','overlap'),
                                  cue(3,'03','08','second overlap'),
                                  cue(4,'08','09','end')]))
        assess(items, measure, (16,2), 18, True)
        self.assertEqual([c.get('overlap_ms') for c in items],[None,2000,4000,None])
        self.assertEqual(items[2]['overlaps_with'],'01')
        self.assertIn('overlap',items[0]['issues'])
        self.assertEqual(items[-1]['issues'],[])

    def test_only_break_at_spaces(self):
        for text, expected in [('one short','one\nshort'), ('太长了而且没有空格','太长了而且没有空格'),
                               ('two\nspeakers','two\nspeakers'), ('a\u00a0b012345','a\u00a0b012345'),
                               ('one\ntwo\nthree','one\ntwo\nthree')]:
            items = parse(cue(1,'00','01',text))
            c = assess(items,measure,(5,2),5,True)[0]
            self.assertEqual(c['candidate'],expected)
            self.assertIn('fast',c['issues'])
            self.assertEqual('overflow' in c['issues'],text!='one short')

    def test_malformed(self):
        good = cue(1,'00','01','one')
        for text in ['',good+'\n\n'+good, good+'\n'+cue(2,'02','03','two'),
                     cue(1,'00','00','empty'),cue(2,'60','61','bad'),
                     cue(3,'00','02','<b>Keep tags</b>'),
                     cue(4,'01','02','later')+'\n\n'+good]:
            with self.assertRaises(ValueError):
                parse(text)

    def test_real_font(self):
        font = next((p for p in [Path('/System/Library/Fonts/Supplemental/Arial.ttf'),
                               Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
                     if p.is_file()),None)
        if not font:
            self.skipTest('No test font on this machine')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root/'input.srt'
            content = '\n\n'.join(cue(n,f'0{n}',f'0{n+1}','Wide Wide') for n in range(1,5))
            source.write_bytes(content.replace('\n','\r\n').encode('utf-8-sig'))
            before = source.read_bytes()
            out = root/'proof'
            result = check(source,font,out,(100,900,420,1200),size=72,rewrap=True)
            self.assertEqual(result['rewrapped'],4)
            self.assertEqual(source.read_bytes(),before)
            after = parse((out/'candidate.srt').read_text())
            self.assertEqual([c['timing'] for c in after],[c['timing'] for c in parse(content)])
            self.assertTrue(all(c['text']=='Wide\nWide' for c in after))
            self.assertEqual(json.loads((out/'report.json').read_text())['cues'][0]['issues'],[])
            with Image.open(out/'proof-002.png') as sheet:
                self.assertEqual(sheet.size,(864,790))
            with self.assertRaises(FileExistsError):
                check(source,font,out,(100,900,420,1200))
            check(source,font,root/'audit',(100,900,420,1200))
            self.assertFalse((root/'audit/candidate.srt').exists())
