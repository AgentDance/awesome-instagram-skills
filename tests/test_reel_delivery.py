import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parents[1]/'skills/instagram-reel-delivery/scripts/delivery.py'


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.media = self.root/'exports'
        self.media.mkdir()
        self.plan = self.root/'order'
        self.review = self.root/'review'
        self.bundle = self.root/'order.zip'

    def cli(self, command, *args, expected=0):
        if command != 'plan':
            args = ('--plan', self.plan, '--media', self.media, *args)
        if command == 'pack':
            args = (*args, '--report', self.review/'report.json', '--out', self.bundle)
        elif command == 'check':
            args = (*args, '--out', self.review)
        else:
            args = (*args, '--out', self.plan)
        p = subprocess.run([sys.executable, SCRIPT, command, *args], text=True, capture_output=True)
        self.assertNotIn('Traceback', p.stderr)
        self.assertEqual(p.returncode, expected, p.stderr)
        return p

    def slots(self):
        return json.loads((self.plan/'scope.json').read_text())

    def select(self, *names):
        with (self.plan/'files.csv').open('w', newline='') as f:
            out = csv.writer(f)
            out.writerow(['slot','source'])
            out.writerows(zip(self.slots(), names))

    def test_multiple_editions(self):
        self.cli('plan','--hooks','3','--endings','2','--editions','clean','captioned')
        self.assertEqual(len(set(self.slots())), 12)
        self.assertEqual(self.slots()[-1], 'H03-B01-C02-captioned')

    def test_excessive_or_duplicate(self):
        self.cli('plan','--hooks','99','--bodies','2',expected=2)
        self.cli('plan','--editions','clean','clean',expected=2)
        self.cli('plan','--endings','0',expected=2)
        self.assertFalse(self.plan.exists())

    def test_missing_links_and_paths(self):
        self.cli('plan','--hooks','5')
        (self.root/'hidden.mp4').write_bytes(b'no')
        (self.media/'linked.mp4').symlink_to(self.root/'hidden.mp4')
        self.select('linked.mp4','../hidden.mp4','missing.mp4','<b>bad</b>.mp4')
        self.cli('check',expected=1)
        notes=json.loads((self.review/'report.json').read_text())['issues']
        self.assertEqual(len(notes), 5)
        self.assertEqual(notes[self.slots()[-1]], 'Missing export')
        page=(self.review/'review.html').read_text()
        self.assertIn('&lt;b&gt;',page)
        self.assertNotIn('<b>bad</b>',page)
        self.cli('pack',expected=2)
        self.assertFalse(self.bundle.exists())

    def test_unexpected_slot(self):
        self.cli('plan')
        with (self.plan/'files.csv').open('a') as f:
            f.write('H09-B09-C09-final,out.mp4\n')
        self.cli('check',expected=2)
        self.assertFalse(self.review.exists())

    def test_unsafe_scope(self):
        self.cli('plan')
        (self.plan/'scope.json').write_text('["../raw"]')
        self.cli('check',expected=2)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class RealFiles(unittest.TestCase):
    setUp = Delivery.setUp
    cli, slots, select = Delivery.cli, Delivery.slots, Delivery.select

    def clip(self, name='draft, private.mp4', color='purple'):
        path = self.media/name
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={color}:s=90x160:d=1',
                        '-c:v','mpeg4',str(path)],check=True)
        return path

    def test_renamed_duplicate(self):
        self.cli('plan','--hooks','2')
        a=self.clip()
        b=shutil.copyfile(a,self.media/'another.mp4')
        self.select(a.name,b.name)
        self.cli('check',expected=1)
        self.assertEqual(len(json.loads((self.review/'report.json').read_text())['issues']),2)
        self.assertEqual((self.review/'review.html').read_text().count('data:image/jpeg;base64,'),6)
        self.cli('pack',expected=2)
        self.assertFalse(self.bundle.exists())

    def test_changed_after_review(self):
        self.cli('plan')
        a=self.clip()
        self.select(a.name)
        self.cli('check')
        a.write_bytes(b'new edit')
        self.cli('pack',expected=2)
        self.assertFalse(self.bundle.exists())

    def test_clean_archive_and_preservation(self):
        self.cli('plan','--endings','2')
        a=self.clip()
        b=self.clip('second.MOV','lime')
        self.clip('unused.mp4','white')
        (self.media/'private.txt').write_bytes(b'private')
        self.select(a.name,b.name)
        self.cli('check')
        self.assertEqual((self.review/'review.html').read_text().count('data:image/jpeg;base64,'),6)
        self.cli('pack')
        with zipfile.ZipFile(self.bundle) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.namelist(),['H01-B01-C01-final.mp4','H01-B01-C02-final.mov','manifest.csv'])
            text=z.read('manifest.csv').decode()
            self.assertNotIn('private',text)
            rows=list(csv.DictReader(text.splitlines()))
            for row,path in zip(rows,[a,b],strict=True):
                self.assertEqual(z.read(row['file']),path.read_bytes())
                self.assertEqual(row['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
        before=self.bundle.read_bytes()
        self.cli('pack',expected=2)
        self.assertEqual(self.bundle.read_bytes(),before)
