import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest

from PIL import Image, ImageDraw

module = runpy.run_path(str(Path(__file__).resolve().parents[1]/
                            'skills/instagram-mixed-carousel/scripts/fit.py'))
build = module['build']


class CarouselTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.wide = self.root/'wide 10.png'
        self.tall = self.root/'2.jpg'
        self.out = self.root/'result'
        im = Image.new('RGBA',(600,300),(0,0,0,0))
        draw = ImageDraw.Draw(im)
        draw.rectangle((0,0,40,299),fill='red')
        draw.rectangle((560,0,599,299),fill='blue')
        im.save(self.wide)
        exif = Image.Exif()
        exif[274] = 6
        Image.new('RGB',(600,300),'orange').save(self.tall,exif=exif)

    def test_keep_edges_order_rotation_and_alpha(self):
        old = self.wide.read_bytes(), self.tall.read_bytes()
        r = build([self.wide,self.tall],self.out,matte='FFFFFF',inset=40)
        self.assertEqual(r['slides'][0]['content_size'],(1000,500))
        self.assertEqual(r['slides'][1]['source_size'],(300,600))
        self.assertEqual(r['slides'][1]['content_size'],(635,1270))
        self.assertEqual(old,(self.wide.read_bytes(),self.tall.read_bytes()))
        with Image.open(self.out/'slides/01.jpg') as im:
            self.assertEqual(im.size,(1080,1350))
            self.assertGreater(im.getpixel((60,675))[0],240)
            self.assertLess(im.getpixel((60,675))[2],20)
            self.assertLess(im.getpixel((1020,675))[0],20)
            self.assertGreater(min(im.getpixel((540,675))),245)
        with self.assertRaises(FileExistsError):
            build([self.tall,self.wide],self.out)
        self.assertNotIn(self.root.name,(self.out/'manifest.json').read_text())

    def test_bad_input_leaves_no_partial_output(self):
        bad = self.root/'bad.png'
        bad.write_bytes(b'bad')
        with self.assertRaises(OSError):
            build([self.wide,bad],self.out)
        self.assertFalse(self.out.exists())
        for opts in ({'inset':-1},{'matte':'red'}):
            with self.assertRaises(ValueError):
                build([self.wide,self.tall],self.out,**opts)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
    def test_mixed_clips(self):
        clip = self.root/'with audio.mp4'
        rotated = self.root/'silent.mov'
        ffmpeg = ['ffmpeg','-nostdin','-v','error']
        subprocess.run(ffmpeg+['-f','lavfi','-i','color=c=red:s=320x180:d=0.5:r=24',
                               '-f','lavfi','-i','sine=frequency=440:duration=0.5',
                               '-c:v','libx264','-c:a','aac',str(clip)],check=True)
        help_text = subprocess.check_output(ffmpeg+['-h','full'],text=True)
        rotate = (['-display_rotation:v:0','90','-i',str(clip)] if '-display_rotation' in help_text
                  else ['-i',str(clip),'-metadata:s:v:0','rotate=90'])
        subprocess.run(ffmpeg+rotate+['-an','-c:v','copy',str(rotated)],check=True)
        stream,_ = module['probe'](rotated)
        self.assertTrue(any(abs(s.get('rotation',0))==90 for s in stream.get('side_data_list',[])))
        inputs = [self.tall, clip, rotated, self.wide]
        build(inputs,self.out,ratio='3:4',matte='000000')
        slides = json.loads((self.out/'manifest.json').read_text())['slides']
        self.assertEqual([s['file'] for s in slides],['01.jpg','02.mp4','03.mp4','04.jpg'])
        self.assertEqual([s['output_audio_tracks'] for s in slides[1:3]],[1,0])
        self.assertEqual(slides[2]['source_size'],[180,320])
        for name in ('02.mp4','03.mp4'):
            stream, _ = module['probe'](self.out/'slides'/name)
            self.assertEqual((stream['width'],stream['height']),(1080,1440))
            self.assertAlmostEqual(float(stream['duration']),0.5,delta=0.05)
        with Image.open(self.out/'proof.jpg') as proof:
            self.assertLess(max(proof.getpixel((452,45))),25)
            self.assertGreater(proof.getpixel((755,45))[0],225)
            self.assertLess(max(proof.getpixel((630,183))),25)
