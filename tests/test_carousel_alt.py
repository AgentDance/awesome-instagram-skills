import base64
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import tempfile
import unittest

from PIL import Image

folder = Path(__file__).resolve().parents[1]/'skills/instagram-carousel-alt-text'
pair = runpy.run_path(str(folder/'scripts/pair.py'))
build = pair['build']


class AltTextTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a = self.root/'private 10.jpg'
        self.b = self.root/'private 2.png'
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = 'private camera note'
        Image.new('RGB', (120, 80), 'gold').save(self.a, exif=exif)
        Image.new('RGBA', (80, 120), (255,0,0,45)).save(self.b)
        self.draft = self.root/'draft'
        self.out = self.root/'delivery'
        flags = build([self.a, self.b], self.draft)
        self.assertEqual(list(flags), ['1','2'])
        self.assertFalse((self.draft/'transcript.txt').exists())
        self.copy = self.draft/'descriptions.json'
        self.rows = json.loads(self.copy.read_text())
        self.rows[0].update(alt='金色长条。')
        self.rows[1].update(alt='粉色长条。', detail='背景透明。')

    def save(self):
        self.copy.write_text(json.dumps(self.rows))

    def test_order_and_rename(self):
        self.save()
        b = self.b.rename(self.root/'other.png')
        self.assertFalse(build([b, self.a], self.out, self.copy, 'zh-Hans', '图片'))
        self.assertEqual((self.out/'01-alt.txt').read_text(), '粉色长条。')
        self.assertEqual((self.out/'02-alt.txt').read_text(), '金色长条。')
        expected = '图片 1\n粉色长条。\n背景透明。\n\n图片 2\n金色长条。\n'
        self.assertEqual((self.out/'transcript.txt').read_text(), expected)
        self.assertIn('lang="zh-Hans"', (self.out/'review.html').read_text())
        with self.assertRaises(FileExistsError):
            build([b, self.a], self.out)

    def test_same_filename_different_bytes(self):
        self.save()
        Image.new('RGB', (80, 120), 'blue').save(self.b)
        with self.assertRaisesRegex(ValueError, 'changed slides: 2'):
            build([self.a, self.b], self.out, self.copy)
        self.assertFalse(self.out.exists())

    def test_ambiguous_keys(self):
        self.rows.append(self.rows[0])
        self.save()
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            build([self.a, self.b], self.out, self.copy)
        with self.assertRaisesRegex(ValueError, 'identical'):
            build([self.a, self.a], self.out)

    def test_lint_blocks_files(self):
        self.rows[0]['alt'] = 'WIDE   frame'
        self.rows[1]['alt'] = 'ｗide frame'
        self.save()
        flags = build([self.a, self.b], self.out, self.copy)
        self.assertEqual(list(flags), ['1','2'])
        self.assertFalse(list(self.out.glob('*.txt')))
        self.assertTrue((self.out/'review.html').exists())
        for bad in ('\u200b', 'Slide 2 of 8', '待填', '第 3 页', 'TBD'):
            self.assertTrue(pair['review']([(bad, '')])[0], bad)
        self.assertTrue(pair['review']([('A red dot.', 'A red dot.')])[0])

    def test_private_metadata_and_literal_copy(self):
        self.rows[0].update(alt='<script>example</script>')
        self.save()
        build([self.a, self.b], self.out, self.copy)
        html = (self.out/'review.html').read_text()
        self.assertIn('&lt;script&gt;', html)
        self.assertNotIn('<script>', html)
        self.assertNotIn(self.a.name, html)
        data = base64.b64decode(re.search('base64,([^"]+)', html).group(1))
        self.assertNotIn(b'private camera note', data)
        with Image.open(BytesIO(data)) as thumb:
            self.assertEqual(thumb.size, (80,120))
            self.assertFalse(thumb.getexif())

    def test_unsupported_or_missing_file(self):
        self.b.write_bytes(b'bad')
        with self.assertRaises(OSError):
            build([self.a, self.b], self.out)
        self.assertFalse(self.out.exists())
        with self.assertRaises(ValueError):
            build([self.a], self.out)
