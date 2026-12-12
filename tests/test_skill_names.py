import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/skill_names.py'
spec = importlib.util.spec_from_file_location('skill_names', SCRIPT)
sn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sn)


def item(key, label, raw):
    return sn.Entry(key, label, 'https://example.test/', sn.blob(raw), 'A | B', 'Read first.')


class NameTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'SKILL.md'
        self.raw = b'---\nname: reel-editor\n---\n# Cut\n'
        self.file.write_bytes(self.raw)
        self.entries = [
            item('reel-editor', 'Editor A', self.raw),
            item('reel-editor', 'Editor B', self.raw + b'B'),
            item('ig-story', 'Story', b'Story')
        ]
        self.groups = sn.group(self.entries)

    def test_exact_match_even_with_shared_name(self):
        key, msg = sn.identify(self.groups, self.file)
        self.assertEqual(key, 'reel-editor')
        self.assertTrue(msg.endswith('Editor A'))
        self.assertEqual(self.file.read_bytes(), self.raw)

    def test_changed_body_keeps_candidates_without_attribution(self):
        self.file.write_bytes(self.raw + b'new version')
        key, msg = sn.identify(self.groups, self.file)
        self.assertIn('No exact file match', msg)
        self.assertEqual(len(self.groups[key]), 2)
        self.assertNotIn('Editor A', msg)

    def test_literal_name_only(self):
        raw = '\ufeff---\r\nname: "reel-editor" # ok\r\n---\r\nname: outside'
        self.assertEqual(sn.declared(raw.encode()), 'reel-editor')
        for raw in (b'name: x', b'---\nname: a\n', b'---\n  name: a\n---',
                    b'---\nname: a\nname: b\n---', b'---\nname: !!custom a\n---',
                    b'---\nname: ../subfolder\n---', b'---\nname: a\x1b\n---'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                sn.declared(raw)

    def test_render_comparison_only(self):
        doc = sn.render(self.groups)
        self.assertIn('## reel-editor', doc)
        self.assertNotIn('## ig-story', doc)
        self.assertLess(doc.index('Editor A'), doc.index('Editor B'))
        self.assertIn(r'A \| B', doc)

    def test_disallow_duplicate_files_and_bad_keys(self):
        with self.assertRaises(ValueError):
            sn.group(self.entries + [item('other', 'Copy', self.raw)])
        with self.assertRaises(ValueError):
            sn.group([item('../unsafe', 'X', self.raw)])

    def test_only_read_one_small_file(self):
        with self.assertRaises(ValueError):
            sn.identify(self.groups, self.file.parent)
        self.file.write_bytes(self.raw + b'a' * sn.MAX_BYTES)
        with self.assertRaises(ValueError):
            sn.identify(self.groups, self.file)

    def test_cli_unknown_name(self):
        result = subprocess.run([sys.executable, str(SCRIPT), '--name', 'absent-synthetic-sample'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('0 catalog matches', result.stdout)

    def test_included_sources(self):
        groups = sn.group(sn.catalog())
        self.assertGreaterEqual(len(groups['trial-reels']), 2)
        self.assertTrue(any('ClawHub' in r.label for r in groups['instagram-carousel']))
        releases = json.loads((sn.ROOT / 'data/clawhub.json').read_text(encoding='utf-8'))
        held = {r['blob_sha'] for r in releases if r['registry_scan']['status'] != 'clean'}
        self.assertTrue(held.isdisjoint(r.digest for group in groups.values() for r in group))
