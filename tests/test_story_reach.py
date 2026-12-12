import importlib.util
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1] / 'skills/instagram-story-reach'
SCRIPT = BASE / 'scripts/reach.py'
spec = importlib.util.spec_from_file_location('story_reach', SCRIPT)
story = importlib.util.module_from_spec(spec)
spec.loader.exec_module(story)
SAMPLE = """acct,s,1,Intro,24,1000
acct,s,2,Poll,24,700
acct,s,3,Link,24,1050
"""


class StoryReachTests(unittest.TestCase):
    def test_all_small_audiences(self):
        # Each bit denotes one account. Enumerate all ways to reach up to
        # four people across two to four frames and compare attainable bounds.
        for n in range(2, 5):
            outcomes = {}
            for sets in product(range(16), repeat=n):
                union, common = 0, 15
                for frame in sets:
                    union |= frame
                    common &= frame
                counts = tuple(x.bit_count() for x in sets)
                outcomes.setdefault((counts, union.bit_count()), set()).add(common.bit_count())
            for (counts, total), possible in outcomes.items():
                distinct, overlap = story.bounds(counts, total)
                self.assertEqual(distinct, [total, total])
                self.assertEqual(possible, set(range(overlap[0], overlap[1]+1)))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / 'frames.csv'
        self.out = self.folder / 'out'

    def run_tool(self, rows=SAMPLE, *args, valid=True):
        self.path.write_text((BASE/'assets/frames.csv').read_text() + rows)
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.path), '--out', str(self.out), *args],
                                text=True, capture_output=True)
        if not valid:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('Traceback', result.stderr)
            self.assertFalse(self.out.exists())
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads((self.out/'report.json').read_text())

    def test_larger_final_frame(self):
        d = self.run_tool()
        self.assertEqual(d['minimum_final_absent_from_opening'], 50)
        self.assertEqual(d['final_vs_opening_percent'], 105)
        self.assertEqual(d['distinct_accounts'], [1050, 2750])
        self.assertEqual(d['reached_on_every_frame'], [0, 700])
        self.assertEqual([f['change_vs_previous'] for f in d['frames']], [None, -300, 350])
        self.assertIn('At least 50', (self.out/'brief.txt').read_text())

    def test_supplied_total(self):
        d = self.run_tool(SAMPLE, '--unique', '1200', '--confirm-same-set')
        self.assertEqual(d['distinct_accounts'], [1200, 1200])
        self.assertEqual(d['reached_on_every_frame'], [350, 700])

    def test_zero_opening_and_escaping(self):
        d = self.run_tool(SAMPLE.replace('1000','0').replace('Intro','<script>alert(1)</script>'))
        self.assertIsNone(d['final_vs_opening_percent'])
        page = (self.out/'report.html').read_text()
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('<script>', page)
        self.assertIn('Undefined', page)
        self.assertNotIn('acct', page)

    def test_no_scope_mixing_or_silent_skips(self):
        for replacement in ('other,s,2,Poll,24,700','acct,b,2,Poll,24,700',
                            'acct,s,3,Poll,24,700','acct,s,2,Poll,12,700',
                            'acct,s,2,Poll,24,','acct,s,2,Poll,24,7K',
                            'acct,s,2,Poll,24,-2','acct,s,2,,24,2',''):
            with self.subTest(replacement=replacement):
                self.run_tool(SAMPLE.replace('acct,s,2,Poll,24,700', replacement), valid=False)

    def test_mismatched_union(self):
        for args in [('--unique','1200'), ('--confirm-same-set',),
                     ('--unique','1049','--confirm-same-set'), ('--unique','2751','--confirm-same-set')]:
            self.run_tool(SAMPLE, *args, valid=False)

    def test_action_when_counts_fall_or_stay_flat(self):
        for counts, message in [([100, 95, 54], 'frames 2 and 3'), ([8, 8], 'stayed level'),
                                ([0, 0], 'reporting has finished'), ([7, 8], 'repeating the offer')]:
            frames = [dict(frame=i, label='A', reach=c) for i, c in enumerate(counts, 1)]
            self.assertIn(message, story.page(story.analyze(frames, 24, None)))

    def test_existing_output_preserved(self):
        self.run_tool()
        saved = (self.out/'report.json').read_bytes()
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.path), '--out', str(self.out)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('File exists', result.stderr)
        self.assertEqual((self.out/'report.json').read_bytes(),saved)
