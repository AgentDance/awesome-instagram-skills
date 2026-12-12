from array import array
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

SCRIPT = Path(__file__).resolve().parents[1]/'skills/instagram-reel-audio/scripts/listen.py'
spec = importlib.util.spec_from_file_location('listen', SCRIPT)
audio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audio)


def pcm(*pairs):
    data = array('h')
    for pair in pairs:
        data.extend(array('h', pair) * audio.WINDOW)
    if sys.byteorder != 'little':
        data.byteswap()
    return data.tobytes()


class Analysis(unittest.TestCase):
    def test_loss_and_imbalance(self):
        raw = pcm((6000, 0), (0, 8000), (5500, -5500), (3000, 3000), (0, 0))
        result = audio.analyze(raw, 2)
        self.assertEqual([w['flag'] for w in result['windows']], ['left','right','loss','clear','quiet'])
        self.assertAlmostEqual(result['windows'][0]['mono_change_db'], -3.01)
        self.assertIsNone(result['windows'][2]['mono_dbfs'])
        self.assertEqual(result['windows'][3]['mono_change_db'], 0)
        json.dumps(result, allow_nan=False)

    def test_merged_and_partial(self):
        d = audio.analyze(pcm((2222, 0), (2121, 0)) + pcm((0, 0))[:480], 2)
        self.assertEqual(len(d['spans']), 2)
        self.assertEqual(d['spans'][0]['end'], .5)
        self.assertAlmostEqual(d['spans'][1]['end'], .5025)

    def test_quiet_priority_and_thresholds(self):
        self.assertEqual(audio.measure([10], [-10])['flag'], 'quiet')
        self.assertEqual(audio.measure([1000], [150])['flag'], 'clear')
        self.assertEqual(audio.measure([1000], [120])['flag'], 'left')
        self.assertEqual(audio.measure([1000], [-850])['flag'], 'loss')

    def test_mono_full_scale(self):
        d = audio.analyze(pcm((-32768,)), 1)['windows'][0]
        self.assertEqual(d['left_dbfs'], 0)
        self.assertEqual(d['mono_dbfs'], 0)
        self.assertEqual(d['flag'], 'clear')


@unittest.skipUnless(shutil.which('ffprobe') and shutil.which('ffmpeg'), 'FFmpeg required')
class Outputs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.src = self.base/'name <private>.wav'
        self.out = self.base/'result'

    def write(self, channels, raw):
        with wave.open(str(self.src), 'wb') as f:
            f.setparams((channels, 2, audio.RATE, 0, 'NONE', 'NONE'))
            f.writeframes(raw)

    def run_tool(self, *args, ok=True):
        p = subprocess.run([sys.executable, str(SCRIPT), str(self.src), '--out', str(self.out), *args],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        self.assertNotIn('Traceback', p.stderr)
        return p.stderr

    def check_wave(self, name, channels, raw):
        with wave.open(str(self.out/name), 'rb') as f:
            self.assertEqual(f.getnchannels(), channels)
            self.assertEqual(f.readframes(f.getnframes()), raw)

    def test_signed_averages_and_center(self):
        raw = pcm((6000,0), (4000,-4000), (-3000,5000))
        self.write(2, raw)
        before = self.src.read_bytes()
        self.run_tool('--center','left','--confirm-discard-other')
        self.assertEqual(self.src.read_bytes(), before)
        self.check_wave('reference.wav', 2, raw)
        self.check_wave('mono.wav', 1, pcm((3000,), (0,), (1000,)))
        self.check_wave('center.wav', 2, pcm((6000,6000), (4000,4000), (-3000,-3000)))
        self.assertNotIn('<private>', (self.out/'report.html').read_text())
        self.run_tool(ok=False)
        self.check_wave('reference.wav', 2, raw)

    def test_silent_side_and_consent(self):
        self.write(2, pcm((0,5000)))
        self.run_tool('--center','right',ok=False)
        self.run_tool('--confirm-discard-other',ok=False)
        self.assertIn('silent', self.run_tool('--center','left','--confirm-discard-other',ok=False))
        self.assertFalse(self.out.exists())
        self.run_tool('--center','right','--confirm-discard-other')
        self.check_wave('center.wav', 2, pcm((5000,5000)))

    def test_mono_source(self):
        self.write(1, pcm((8000,)))
        self.run_tool('--center','left','--confirm-discard-other',ok=False)
        self.run_tool()
        self.assertFalse((self.out/'mono.wav').exists())
        self.assertFalse((self.out/'center.wav').exists())
        self.check_wave('reference.wav', 1, pcm((8000,)))

    def test_missing_and_multiple_tracks(self):
        self.src = self.base/'missing.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=64x96:d=0.5',
                        '-c:v','mpeg4',str(self.src)],check=True)
        self.assertIn('exactly one', self.run_tool(ok=False))
        self.src = self.base/'double.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=d=0.5',
                        '-map','0:a','-map','0:a','-c:a','aac',str(self.src)],check=True)
        self.assertIn('exactly one', self.run_tool(ok=False))
        self.assertFalse(self.out.exists())
