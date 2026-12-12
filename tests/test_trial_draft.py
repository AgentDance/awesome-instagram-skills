from pathlib import Path
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'skills/instagram-trial-draft'
SCRIPT = ROOT / 'scripts/draft.py'
spec = importlib.util.spec_from_file_location('trial_draft', SCRIPT)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
RAW = (d.ASSETS / 'examples.json').read_text()


class TrialDraftTests(unittest.TestCase):
    def setUp(self):
        self.fast, self.adapt, self.bridge, self.bulk = json.loads(RAW)
        self.f = self.fast['options']['controls']
        self.a = self.adapt['options']['instagramConfigs'][0]
        self.p = self.bridge['options']['platform_configurations']['instagram']
        self.b = self.bulk['options']['platformSpecific']['instagram']

    def test_examples(self):
        rows = d.review(RAW)
        self.assertEqual([r['status'] for r in rows], ['Conflict'] * 2 + ['Aligned'] * 2)
        self.assertNotIn('studio', d.render(rows) + json.dumps(rows))
        self.assertIn('Performance trial', rows[0]['notes'][0])
        self.assertIn('excludes', rows[1]['notes'][0])

    def test_fast(self):
        self.f['instagramTrialReelStrategy'] = 'MANUAL'
        self.assertEqual(d.inspect(self.fast)['status'], 'Aligned')
        self.f['instagramCollaborators'] = ['one']
        self.assertIn('excludes', d.inspect(self.fast)['notes'][0])
        self.f.clear()
        self.assertEqual(d.inspect(self.fast)['status'], 'Conflict')

    def test_adapt(self):
        del self.a['trialGraduation']
        self.assertEqual(d.inspect(self.adapt)['status'], 'Aligned')
        self.a['postType'] = 'FEED'
        self.assertEqual(d.inspect(self.adapt)['status'], 'Check')
        self.a['postType'] = 'STORY'
        self.assertEqual(d.inspect(self.adapt)['status'], 'Conflict')
        self.adapt['options']['instagramConfigs'].append({})
        with self.assertRaises(ValueError):
            d.inspect(self.adapt)

    def test_same_count_different_partners(self):
        self.p['collaborators'] = ['other']
        result = d.inspect(self.bridge)
        self.assertEqual(result['status'], 'Conflict')
        self.assertIn('missing', result['notes'][0])
        self.assertIn('Unexpected recipients', result['notes'][1])
        self.p['collaborators'] = ['Studio']
        self.assertEqual(d.inspect(self.bridge)['status'], 'Aligned')

    def test_bridge(self):
        self.p.update(trial_graduation='MANUAL')
        self.assertIn('without', d.inspect(self.bridge)['notes'][0])
        self.p.update(is_trial_reel=True)
        notes = ' '.join(d.inspect(self.bridge)['notes'])
        self.assertIn('Confirm combination', notes)
        self.assertNotIn('excludes', notes)
        self.p.clear()
        self.bridge.update(goal='manual', partners=[])
        self.p.update(is_trial_reel=True)
        self.assertEqual(d.inspect(self.bridge)['status'], 'Check')
        self.p.update(trial_graduation='MANUAL')
        self.assertEqual(d.inspect(self.bridge)['status'], 'Aligned')
        self.p.update(placement='story')
        self.assertEqual(d.inspect(self.bridge)['status'], 'Conflict')

    def test_bulk(self):
        self.b.update(trialReel=False)
        self.assertEqual(d.inspect(self.bulk)['status'], 'Conflict')
        self.b.clear()
        self.b['collaborators'] = 'one, two'
        self.bulk.update(goal='collab', partners=['two', 'one'])
        self.assertEqual(d.inspect(self.bulk)['status'], 'Aligned')
        del self.bulk['options']['postTypeOverrides']
        self.assertEqual(d.inspect(self.bulk)['status'], 'Conflict')

    def test_partner_limits(self):
        self.p['collaborators'] = self.bridge['partners'] = ['A','B','C','D']
        self.assertIn('maximum', d.inspect(self.bridge)['notes'][0])
        self.p['collaborators'] = ['a','A']
        with self.assertRaises(ValueError):
            d.inspect(self.bridge)

    def test_wrong_types(self):
        for value in (1, 'true', [], None):
            self.b['trialReel'] = value
            with self.assertRaises(ValueError):
                d.inspect(self.bulk)
        self.b['trialReel'] = True
        self.b['graduationStrategy'] = 'MANUAL'
        with self.assertRaises(ValueError):
            d.inspect(self.bulk)

    def test_unsafe_or_ambiguous(self):
        for raw in ('[]', '{}', '[{"id":"A","id":"B"}]', RAW.replace('"A"', '"C"'),
                    RAW.replace('"studio"', '"@person"'), RAW.replace('"A"', '"<script>"'),
                    RAW.replace('"controls":', '"access_token":"secret", "controls":')):
            with self.assertRaises(ValueError) as error:
                d.review(raw)
            self.assertNotIn('secret', str(error.exception))

    def test_ordinary_reel(self):
        self.f.pop('instagramTrialReelStrategy')
        self.fast['goal'] = 'regular'
        self.assertEqual(d.inspect(self.fast)['status'], 'Aligned')
        self.fast['partners'] = ['a']
        with self.assertRaises(ValueError):
            d.inspect(self.fast)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / 'out'
            args = [sys.executable, '-B', SCRIPT, d.ASSETS / 'examples.json', '--out', dest]
            subprocess.run(args, check=True, capture_output=True)
            self.assertEqual(len(json.loads((dest / 'review.json').read_text())), 4)
            self.assertNotIn('@@', (dest / 'review.html').read_text())
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
