from pathlib import Path
import json
import runpy
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

root = Path(__file__).resolve().parents[1]/'skills/instagram-reel-variant-check'
kit = runpy.run_path(str(root/'scripts/compare.py'))
analyze = kit['analyze']


def clip(path, intro=False, flash=False, mute=False, rate=10, sound=True):
    video = f'color=c=navy:s=108x192:d=2:r={rate}'
    if intro:
        video += ",drawbox=w=iw:h=ih:c=yellow:t=fill:enable='lt(t,0.5)'"
    if flash:
        video += ",drawbox=x=40:y=80:w=24:h=30:c=red:t=fill:enable='eq(n,14)'"
    args = ['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', video]
    if sound:
        audio = 'sine=f=470:d=2:r=16000'
        if mute:
            audio += ",volume=0:enable='between(t,1.2,1.6)'"
        args += ['-f', 'lavfi', '-i', audio, '-c:a', 'pcm_s16le']
    subprocess.run(args+['-c:v', 'libx264', '-crf','0', str(path)], check=True)
    return path


@skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs FFmpeg and ffprobe')
class VariantTests(TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.a = clip(cls.folder/'private original.mov')
        cls.b = clip(cls.folder/'variant.mov', intro=True)
        cls.bad = clip(cls.folder/'accident.mov', intro=True, flash=True, mute=True)
        cls.quiet = clip(cls.folder/'silent.mov', sound=False)

    def test_opening(self):
        r = analyze(self.a, self.b, .5)
        self.assertEqual(r['frames'], 20)
        self.assertEqual(r['audio'], [])
        self.assertEqual([(v['kind'],v['start'],v['end']) for v in r['video']],
                         [('opening',0,.5)])
        self.assertIn('Opening changes only', r['status'])

    def test_unintended_edits(self):
        r = analyze(self.a, self.bad, .5)
        self.assertEqual(r['status'], 'Review differences')
        self.assertEqual([(i['kind'],i['start'],i['end']) for i in r['video']],
                         [('opening',0,.5), ('review',1.4,1.5)])
        self.assertEqual(len(r['audio']), 1)
        self.assertEqual(r['audio'][0]['kind'], 'review')
        self.assertTrue(1.1 <= r['audio'][0]['start'] <= 1.3)
        self.assertTrue(1.5 <= r['audio'][0]['end'] <= 1.7)
        out = self.folder/'report'
        kit['write'](r,out)
        html = (out/'review.html').read_text()
        self.assertIn('data:image/png;base64',html)
        self.assertNotIn(self.a.name,html)
        info = json.loads((out/'intervals.json').read_text())
        self.assertNotIn('image',info['video'][0])
        with self.assertRaises(FileExistsError):
            kit['write'](r,out)

    def test_no_audio_or_difference(self):
        r = analyze(self.quiet, self.quiet, .7)
        self.assertEqual(r['channels'], 0)
        self.assertIn('No change detected',r['status'])
        self.assertIn('without audio tracks',kit['render'](r))

    def test_unaligned(self):
        different = clip(self.folder/'other.mov',rate=15)
        with self.assertRaisesRegex(ValueError,'timelines'):
            analyze(self.a, different, .9)
        with self.assertRaisesRegex(ValueError,'channels'):
            analyze(self.a, self.quiet, .9)
        with self.assertRaisesRegex(ValueError,'boundary'):
            analyze(self.a, self.b, 2)

    def test_misaligned_boundary(self):
        r = analyze(self.a, self.b, .45)
        self.assertEqual([v['kind'] for v in r['video']], ['opening','review'])
        self.assertEqual(r['video'][1]['start'],.4)


class AudioTests(TestCase):
    def test_audio_permission_and_length(self):
        with TemporaryDirectory() as temp:
            a, b = Path(temp)/'a', Path(temp)/'b'
            a.write_bytes(bytes(6400))
            b.write_bytes(b'\xff\x7f'*800+bytes(4800))
            differences = kit['compare_audio']((a,b),1,.05,True)
            self.assertEqual(differences,[dict(start=0,end=.05,kind='opening')])
            self.assertEqual(kit['compare_audio']((a,b),1,.05,False)[0]['kind'],'review')
            b.write_bytes(bytes(3200))
            self.assertEqual(kit['compare_audio']((a,b),1,.05,False)[0]['kind'],'length')

    def test_quiet_noise(self):
        with TemporaryDirectory() as temp:
            a,b = Path(temp)/'a',Path(temp)/'b'
            a.write_bytes(bytes(6400))
            b.write_bytes(b'\x01\x00'*3200)
            self.assertFalse(kit['compare_audio']((a,b),2,.05,False))
