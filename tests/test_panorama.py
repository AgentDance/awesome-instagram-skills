from pathlib import Path
import importlib.util
import itertools
import json
import subprocess
import tempfile
import sys
import unittest
import zipfile

from PIL import Image, ImageChops, ImageCms

SCRIPT = Path(__file__).resolve().parents[1]/'skills/instagram-panorama-carousel/scripts/split.py'
spec = importlib.util.spec_from_file_location('split', SCRIPT)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class Geometry(unittest.TestCase):
    def test_offsets_against_exhaustive_placement(self):
        for width, n, left, margin in itertools.product(range(6,25),(2,3),range(4),(0,1)):
            x = width//2
            boxes = [(left,left+2), (x-1,x+2)]
            span=n*6
            valid=[]
            for dx in range(min(0,span-width),max(0,span-width)+1):
                if dx >= 6 or dx+width <= span-6:
                    continue
                if all(any(i*6+margin<=a+dx and b+dx<=(i+1)*6-margin for i in range(n)) for a,b in boxes):
                    valid.append(dx)
            value=s.place(width,width,6,n,boxes,margin)
            if valid:
                self.assertIn(value, valid)
                mid=(span-width)//2
                self.assertEqual(abs(value-mid),min(abs(d-mid) for d in valid))
            else:
                self.assertIsNone(value)

    def test_matched_ratio_and_no_safe_seam(self):
        d=s.layout((4320,1440),'3:4','contain',[],0)
        self.assertEqual(d['slides'],4)
        self.assertEqual(d['retained'],1)
        self.assertEqual(d['coverage'],1)
        with self.assertRaises(ValueError):
            s.layout((4320,1440),'3:4','contain',[(1050,80,1180,100)],0,4)

    def test_boundary_protection(self):
        d=s.layout((3640,1350),'4:5','cover',[(1190,120,1370,500)],30,3)
        # Both nearest placements move the subject 120 px from its centered position.
        self.assertIn(d['offset_px'], ([-80,0],[-320,0]))
        start = 1190 + d['offset_px'][0]
        self.assertTrue(start >= 1110 or start + 180 <= 1050)
        closer=s.layout((3640,1350),'4:5','cover',[(1190,120,1390,500)],30,3)
        self.assertEqual(closer['offset_px'],[-80,0])
        self.assertEqual(d['resized_px'],[3640,1350])
        self.assertAlmostEqual(d['retained'],3240/3640)

    def test_two_separate_constraints_cannot_both_be_relaxed(self):
        boxes = [(950, 80, 1270, 180), (1350, 400, 1720, 500)]
        for box in boxes:
            s.layout((2600,1350), '4:5', 'cover', [box], 41, 2)
        with self.assertRaisesRegex(ValueError, 'No layout'):
            s.layout((2600,1350), '4:5', 'cover', boxes, 41, 2)
        plan = s.layout((2600,1350), '4:5', 'cover', boxes, 40, 2)
        self.assertEqual(plan['offset_px'], [-230, 0])

    def test_auto_avoids_empty_panels(self):
        with self.assertRaises(ValueError):
            s.layout((80,1400),'1:1','contain',[],0,4)
        d=s.layout((80,1400),'1:1','contain',[],0)
        self.assertEqual(d['slides'],2)

    def test_transparency_and_padding(self):
        src=Image.new('RGBA',(2017,910),(45,60,90,0))
        d=s.layout(src.size,'4:5','contain',[],0,2)
        result=s.render(src,d,'#123456')
        self.assertEqual(result.getextrema(),((18,18),(52,52),(86,86)))
        self.assertEqual(result.size,(2160,1350))


class Exports(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.folder=Path(t.name)
        self.source=self.folder/'original.png'
        self.out=self.folder/'proof'

    def cli(self,*args, ok=True):
        proc=subprocess.run([sys.executable,SCRIPT,self.source,'--out',self.out,*args],
                            capture_output=True,text=True)
        self.assertNotIn('Traceback',proc.stderr)
        self.assertEqual(proc.returncode==0,ok,proc.stderr)

    def test_odd_width_reassembles_as_one_resample(self):
        # A repeated grid crossing every cut makes lost or repeated columns visible.
        im=Image.linear_gradient('L').resize((19,1901)).rotate(90,expand=True).resize((1901,863)).convert('RGB')
        for x in range(0,1901,7):
            im.paste((x%256,13,30),(x,0,x+1,863))
        im.save(self.source)
        original=self.source.read_bytes()
        self.cli('--slides','3','--ratio','4:5')
        self.assertEqual(self.source.read_bytes(),original)
        d=json.loads((self.out/'manifest.json').read_text())
        expected=Image.new('RGB',(3240,1350),'#F8F6EF')
        expected.paste(im.resize(tuple(d['resized_px']),Image.Resampling.LANCZOS),tuple(d['offset_px']))
        joined=Image.new('RGB',expected.size)
        with zipfile.ZipFile(self.out/'slides.zip') as z:
            self.assertEqual(z.namelist(),['01.png','02.png','03.png'])
            for i,name in enumerate(z.namelist()):
                path=self.out/'slides'/name
                self.assertEqual(z.read(name),path.read_bytes())
                with Image.open(path) as panel:
                    self.assertEqual(panel.size,(1080,1350))
                    joined.paste(panel,(1080*i,0))
        self.assertIsNone(ImageChops.difference(expected,joined).getbbox())
        self.cli(ok=False)

    def test_orientation_and_profile(self):
        exif=Image.Exif()
        exif[274]=6
        profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
        Image.new('RGB',(45,120),'red').save(self.source,exif=exif,icc_profile=profile)
        self.assertEqual(s.read_image(self.source).size,(120,45))

    def test_reject_invalid_inputs(self):
        Image.new('RGB',(200,100),'red').save(self.source)
        for bad in [('--protect','0,0,201,11'),('--slides','0'),('--matte','abcd'),
                    ('--margin','22'),('--protect','3,2,1,5'),('--protect','oops')]:
            self.cli(*bad,ok=False)
            self.assertFalse(self.out.exists())

    def test_no_animation_or_invalid_profile(self):
        im=Image.new('RGB',(31,15),'green')
        im.save(self.source,save_all=True,append_images=[Image.new('RGB',im.size,'blue')])
        self.cli(ok=False)
        im.save(self.source,icc_profile=b'wrong')
        self.cli(ok=False)
        self.assertFalse(self.out.exists())
