from pathlib import Path
import importlib.util
import json
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT=Path(__file__).resolve().parents[1]/'skills/instagram-story-split/scripts/split.py'
spec=importlib.util.spec_from_file_location('story_split',SCRIPT)
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class Planning(unittest.TestCase):
    def test_no_one_second_tail(self):
        cuts=s.boundaries(61*30,60,[],[])
        self.assertEqual(cuts,[(0,'start'),(915,'manual review'),(1830,'end')])

    def test_prefers_an_extra_clean_cut(self):
        # A two-part split needs a cut between 4 and 5 seconds, outside both pauses.
        cuts=s.boundaries(270,5,[(2800,3200),(5800,6200)],[])
        self.assertEqual([why for _,why in cuts],['start','quiet','quiet','end'])
        self.assertEqual([x for x,_ in cuts],[0,90,180,270])

    def test_overlong_subtitle(self):
        cues=[(0,6900,'Keep the sentence.')]
        with self.assertRaisesRegex(ValueError,'protects'):
            s.boundaries(210,5,[(3200,3800)],cues)
        pieces=s.plan(s.boundaries(210,5,[(3200,3800)],cues,True))
        self.assertEqual(pieces[0]['end_reason'],'split cue')
        for part in pieces:
            body=s.local_srt(cues,part['start_ms'],part['end_ms'])
            self.assertEqual(s.subtitles(body,part['duration_ms']),[(0,min(6900,part['end_ms'])-part['start_ms'],'Keep the sentence.')])

    def test_subtitle_wins_over_pause(self):
        cuts=s.boundaries(240,5,[(3800,4200)],[(0,3240,'First'),(3550,8000,'Second')])
        self.assertEqual(cuts[1][1],'subtitle gap')
        self.assertTrue(3240<=s.millis(cuts[1][0])<=3550)

    def test_foreign_text_and_rounding(self):
        text='1\r\n00:00:01,033 --> 00:00:03,067\r\n你好\r\nHello'
        cues=s.subtitles(text,3067)
        side=s.local_srt(cues,1033,3067,2033)
        self.assertEqual(s.subtitles(side,2033),[(0,2033,'你好\nHello')])
        self.assertEqual(s.local_srt(cues,3067,5000),'')

    def test_bad_subtitles(self):
        valid='1\n00:00:00,000 --> 00:00:01,000\nA'
        for bad in ('',valid+ '\n\n'+valid, valid.replace('01,000','00,000'),valid+'<i>',
                    valid.replace('01,000','12,000'),valid.replace(' --> ',' ')):
            with self.assertRaises(ValueError):
                s.subtitles(bad,5000)

    def test_two_log_formats(self):
        for label in ('Parsed_silencedetect_2','silencedetect'):
            log=f'[{label} @ 0xab] silence_start: 1.7\n[{label} @ 0xab] silence_end: 2.43 | silence_duration: 0.73\n'
            with patch.object(s,'run',return_value=subprocess.CompletedProcess([],0,b'',log.encode())):
                self.assertEqual(s.pauses('test.mp4',-35),[(1700,2430)])

    def test_consecutive_frame_ranges(self):
        rng=random.Random(57)
        for _ in range(60):
            total=rng.randrange(1,3900)
            cap=rng.randrange(5,80)
            quiet=[(a,a+450) for a in range(1600,s.millis(total),3700)]
            pieces=s.plan(s.boundaries(total,cap,quiet,[]))
            self.assertEqual(pieces[0]['start_frame'],0)
            self.assertEqual(pieces[-1]['end_frame'],total)
            for row in pieces:
                self.assertTrue(0<row['end_frame']-row['start_frame']<=cap*30)
            for a,b in zip(pieces,pieces[1:]):
                self.assertEqual(a['end_frame'],b['start_frame'])

    def test_unsupported_audio_and_hdr(self):
        video=dict(index=0,codec_type='video',width=64,height=128,duration='17')
        for extra in [[dict(video,color_transfer='smpte2084')],
                      [video,dict(codec_type='audio',duration='18',channels=1)],[video,video],
                      [video,dict(codec_type='audio',duration='17',channels=6)]]:
            with self.assertRaises(ValueError):s.inspect({'streams':extra})


@unittest.skipUnless(shutil.which('ffprobe') and shutil.which('ffmpeg'),'FFmpeg required')
class Render(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.video=self.root/'clip.mp4'
        self.out=self.root/'clips'

    def ff(self,*cmd,raw=None):
        return subprocess.run(['ffmpeg','-nostdin','-v','error',*cmd],input=raw,
                              capture_output=True,check=True,timeout=30).stdout

    def cli(self,*args,fail=False):
        p=subprocess.run([sys.executable,SCRIPT,self.video,'--cap','5','--out',self.out,*args],
                         capture_output=True,text=True,timeout=40)
        self.assertEqual(p.returncode!=0,fail,p.stderr)
        self.assertNotIn('Traceback',p.stderr)

    def test_video_order_audio_alignment_and_captions(self):
        # Binary frame IDs in eight wide stripes survive the H.264 round trip.
        raw=b''.join(b''.join(bytes([235 if n&(1<<b) else 16])*8 for b in range(8))*96
                     for n in range(240))
        self.ff('-f','rawvideo','-pix_fmt','gray','-s','64x96','-r','30','-i','pipe:0',
                '-f','lavfi','-i','sine=frequency=330:duration=8:sample_rate=48000',
                '-af',"volume=0:enable='between(t,3.3,4.0)+between(t,5.0,5.6)'",
                '-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac',self.video,raw=raw)
        captions=self.root/'clip.srt'
        captions.write_text('1\n00:00:00,000 --> 00:00:03,350\nOne\n\n2\n00:00:04,000 --> 00:00:07,900\nTwo')
        self.cli('--srt',captions,'--export')
        parts=json.loads((self.out/'plan.json').read_text())['parts']
        self.assertEqual(len(parts),2)
        self.assertEqual(parts[0]['end_reason'],'quiet')
        numbers=[]
        samples=[]
        for i,r in enumerate(parts):
            path=self.out/r['file']
            gray=self.ff('-i',path,'-an','-pix_fmt','gray','-f','rawvideo','pipe:1')
            numbers.extend(sum(1<<b for b in range(8) if gray[j+8*b+3]>128)
                           for j in range(0,len(gray),64*96))
            sound=self.ff('-i',path,'-vn','-ac','1','-ar','48000','-f','s16le','pipe:1')
            length=(r['end_frame']-r['start_frame'])*1600
            self.assertLessEqual(abs(len(sound)//2-length),1024)
            samples.extend(v for v, in struct.iter_unpack('<h',sound[:2*length]))
            self.assertLessEqual(r['file_duration_ms'],5000)
            cues=s.subtitles((self.out/r['srt']).read_text(),r['duration_ms'])
            self.assertEqual(cues[0][-1],('One','Two')[i])
        self.assertEqual(numbers,list(range(240)))
        for when,expected in [(3,True),(3.6,False),(4.25,True),(5.3,False),(6,True)]:
            start=int(when*48000)
            self.assertEqual(max(map(abs,samples[start:start+2400]))>500,expected)
        self.cli('--export',fail=True)

    def test_fractional_rate_stereo(self):
        self.ff('-f','lavfi','-i','color=red:s=96x64:r=60000/1001:d=10.03',
                '-f','lavfi','-i','sine=frequency=800:duration=10.03:sample_rate=44100',
                '-ac','2','-c:a','aac','-c:v','libx264',self.video)
        self.cli('--export')
        result=json.loads((self.out/'plan.json').read_text())
        self.assertEqual(len(result['parts']),3)
        self.assertTrue(all(r['file_duration_ms']<=5000 for r in result['parts']))
        for part in result['parts']:
            info=s.probe(self.out/part['file'])
            audio=next(t for t in info['streams'] if t['codec_type']=='audio')
            self.assertEqual(audio['sample_rate'],'48000')
            self.assertEqual(audio['channels'],2)

    def test_single_clip_and_no_audio(self):
        self.ff('-f','lavfi','-i','color=black:s=64x96:d=5:r=24','-c:v','libx264',self.video)
        self.cli('--export')
        plan=json.loads((self.out/'plan.json').read_text())
        self.assertFalse(plan['has_audio'])
        self.assertEqual(len(plan['parts']),1)
        self.assertEqual(plan['parts'][0]['file_duration_ms'],5000)

    def test_no_output_on_impossible_layout(self):
        self.ff('-f','lavfi','-i','color=white:s=64x96:d=7:r=30','-c:v','libx264',self.video)
        captions=self.root/'long.srt'
        captions.write_text('1\n00:00:00,000 --> 00:00:07,000\nLong')
        self.cli('--srt',captions,'--export',fail=True)
        self.assertFalse(self.out.exists())
        self.cli()
        self.assertFalse(list(self.out.glob('*.mp4')))
        self.assertTrue((self.out/'review.html').exists())
