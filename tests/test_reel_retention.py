import base64
from decimal import Decimal as D
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/instagram-reel-retention/scripts/retention.py'
spec = importlib.util.spec_from_file_location('retention', SCRIPT)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)

HEADER = ','.join(r.HEADER) + '\n'
INPUT = 'A,2,60,,\nA,5,40,,\nB,2,75,,\nB,5,35,,\n'


class RetentionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / 'readings.csv'
        self.path.write_text(HEADER + INPUT, encoding='utf-8-sig')

    def analyze(self, text=INPUT, confirm=True, start=2, later=5):
        self.path.write_text(HEADER + text, encoding='utf-8')
        a, b = r.read(self.path, ('A', 'B'), D(6))
        return r.analyze(a, b, D(6), D(start), D(later), confirm)

    def test_lead_switch(self):
        data = self.analyze()
        self.assertEqual(data['checks']['Handoff']['pp'], '15')
        self.assertEqual(data['checks']['Later']['pp'], '-5')
        self.assertEqual(data['gap_change'], dict(pp='-20', low='-22', high='-18', direction='negative'))
        self.assertIn('switches', data['headline'])

    def test_missing_timestamp_cannot_be_interpolated(self):
        data = self.analyze(INPUT.replace('A,5,40,,', 'A,4,46,,\nA,6,34,,'))
        self.assertIsNone(data['gap_change'])
        self.assertIsNone(data['checks']['Later'])
        self.assertEqual([p['second'] for p in data['rows']], ['2', '4', '5', '6'])

    def test_both_missing(self):
        data = self.analyze(start=1)
        self.assertIsNone(data['checks']['Handoff'])
        self.assertIsNone(data['rows'][0]['a'])
        self.assertIn('missing', data['headline'])

    def test_no_conclusion_for_unconfirmed_pair(self):
        data = self.analyze(confirm=False)
        self.assertTrue(all(row['gap'] is None for row in data['rows']))
        self.assertIsNone(data['gap_change'])
        self.assertIn('comparable', data['headline'])

    def test_touching_zero_is_inconclusive(self):
        first = self.analyze(INPUT.replace('75', '61'))
        self.assertEqual(first['checks']['Handoff']['low'], '0')
        self.assertIn('No clear lead', first['headline'])
        last = self.analyze(INPUT.replace('35', '39'))
        self.assertIn('unclear later', last['headline'])

    def test_precision_and_clipping(self):
        self.assertEqual(r.bounds('0.0'), (0, 0, D('0.05')))
        self.assertEqual(r.bounds('100'), (100, D('99.5'), 100))
        data = self.analyze(INPUT.replace('60', '60.0').replace('75', '60.2').replace('35', '45'))
        self.assertEqual(data['checks']['Handoff']['low'], '0.1')
        self.assertIn('B leads', data['headline'])
        self.assertIn('A leads', self.analyze(INPUT.replace('75', '51'))['headline'])

    def test_zero_is_observed_blank_is_unknown(self):
        data = self.analyze(INPUT.replace('35', '0'))
        self.assertEqual(data['checks']['Later']['pp'], '-40')
        self.assertIsNone(self.analyze(INPUT.replace('35', ''))['checks']['Later'])

    def test_order_and_fractional_seconds(self):
        data = self.analyze('\n'.join(reversed(INPUT.replace(',2,', ',2.25,').splitlines())), start='2.25')
        self.assertEqual(data['rows'][0]['second'], '2.25')
        self.assertEqual(data['checks']['Handoff']['pp'], '15')

    def test_reject_unusable_inputs(self):
        for extra in ['A,2.0,20,,', 'C,3,10,,', 'A,3,100.01,,', 'B,7,40,,', 'A,3,NaN,,',
                      'A,3,75%,,', 'B,3,0,', 'B,3,0,,,', 'A,3,-1,,', 'A,3,8.0000,,']:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.analyze(INPUT + extra)
        with self.assertRaises(ValueError):
            self.analyze('A,2,70,,\nB,2,,,\n')
        with self.assertRaises(ValueError):
            r.read(self.path, ('A', 'A'), D(6))

    def test_reject_misordered_checkpoints(self):
        for a, b in [(0, 3), (5, 3), (2, 2), (2, 7)]:
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                self.analyze(start=a, later=b)

    def test_notes_stay_text_and_script_is_pinned(self):
        note = 'A,3,55,"</button><script>test</script>",@@script@@\n'
        html = r.render(self.analyze(INPUT + note))
        self.assertIn('&lt;script&gt;test&lt;/script&gt;', html)
        self.assertIn('@@script@@', html)
        self.assertEqual(html.count('<script>'), 1)
        script = re.search(r'<script>(.*?)</script>', html, re.S)[1]
        digest = base64.b64encode(sha256(script.encode()).digest()).decode('ascii')
        self.assertIn("script-src 'sha256-" + digest + "'", html)
        self.assertIn("default-src 'none'", html)
        self.assertIn('media-src blob:', html)

    def test_cli_private_files_and_no_overwrite(self):
        out = self.folder / 'review'
        cmd = [sys.executable, str(SCRIPT), str(self.path), '--a', 'A', '--b', 'B',
               '--duration', '6', '--handoff', '2', '--later', '5', '--out', str(out)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({p.name for p in out.iterdir()}, {'report.json', 'review.html'})
        result = subprocess.run(cmd + ['--confirm-pair'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(json.loads((out / 'report.json').read_text())['confirmed'])
