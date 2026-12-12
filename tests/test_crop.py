import json
from pathlib import Path
import runpy
import tempfile
import unittest
from PIL import Image

code = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'skills/instagram-cover-crop-check/scripts/preview.py'))
rect, placement, build = (code[n] for n in ('rect','placement','build'))


class CropTests(unittest.TestCase):
    def test_portrait(self):
        self.assertEqual(rect((1080,1920),'3:4',(.5,.5)), (0,240,1080,1680))
        self.assertEqual(rect((1080,1920),'1:1',(.5,0)), (0,0,1080,1080))
        self.assertEqual(rect((1920,1080),'1:1',(1,.5)), (840,0,1920,1080))

    def test_minimum_move(self):
        crop = (20, 20, 90, 90)
        self.assertEqual(placement(crop,(10,80,50,100))['shift_xy'],[10,-10])
        self.assertEqual(placement(crop,crop)['status'],'fits')
        self.assertEqual(placement(crop,(0,0,90,90))['status'],'resize')

    def test_exif_and_exports(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d)/'test.jpg', Path(d)/'proof'
            exif = Image.Exif()
            exif[274] = 6
            Image.new('RGB',(1920,1080),'navy').save(src,exif=exif)
            original = src.read_bytes()
            args = src, out, ['9:16','3:4','1:1'], (.5,.5), (100,80,980,260)
            build(*args)
            report = json.loads((out/'report.json').read_text())
            self.assertEqual(report['common'],[0,420,1080,1500])
            self.assertEqual(report['common_result']['shift_xy'],[0,340])
            with Image.open(out/'preview.png') as sheet:
                self.assertEqual(sheet.size,(1152,648))
            with self.assertRaises(FileExistsError):
                build(*args)
            self.assertEqual(original,src.read_bytes())
