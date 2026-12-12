import base64
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'skills/instagram-reel-series-index/scripts/series.py'
spec = importlib.util.spec_from_file_location('series', SCRIPT)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def row(n, **changes):
    item = dict(episode=str(n), title=f'Topic {n}', status='public',
                permalink=f'https://instagram.com/reel/Example{n}/', approved='yes')
    return dict(item, **changes)


class SeriesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def run_build(self, items, *flags):
        with (self.folder / 'items.csv').open('w', newline='', encoding='utf-8') as file:
            writer = csv.DictWriter(file, fieldnames=s.EPISODES)
            writer.writeheader()
            writer.writerows(items)
        return subprocess.run([sys.executable, str(SCRIPT), 'build', 'items.csv',
                               '--title', 'Series', '--creator', 'Host', '--out', 'review', *flags],
                              cwd=self.folder, text=True, capture_output=True)

    def test_normalization_preserves_shortcode_case(self):
        for domain in ('instagram.com', 'WWW.instagram.com', 'm.instagram.com'):
            url = f'https://{domain}/ab.c_d/reels/AA_3-z?igsh=foo#bar'
            self.assertEqual(s.permalink(url), 'https://www.instagram.com/reel/AA_3-z/')

    def test_refuse_indirect_or_ambiguous_links(self):
        for url in ('javascript:alert(0)', 'https://instagram.com.invalid/reel/Example/',
                    'https://instagram.com@invalid.com/reel/Example/',
                    'https://instagram.com/share/reel/Example/', 'https://instagram.com/p/Example/',
                    'http://www.instagram.com/reel/Example/', 'https://instagram.com/reel/abcde%2F',
                    'https://instagram.com/reel/abcde\nbad', 'https://instagram.com/../reel/abcde/'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                s.permalink(url)

    def test_bad_episode_ids(self):
        for bad in ('0', '-1', '1.1', '', '10000', '١٢'):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                s.number(bad)

    def test_duplicate_number(self):
        with self.assertRaisesRegex(ValueError, 'repeats'):
            s.inspect([row(2), row('02')], True)

    def test_duplicate_url_even_when_unapproved(self):
        for state in ('draft', 'public'):
            with self.assertRaisesRegex(ValueError, 'same Reel'):
                s.inspect([row(1), row(2, status=state,
                           permalink='https://m.instagram.com/artist/reels/Example1?igsh=x')], False)

    def test_check_visibility_and_approval_independently(self):
        hidden = [row(i, status=state) for i, state in enumerate(s.STATES[1:], 2)]
        hidden.extend([row(7, approved='no'), row(8, approved='')])
        items, audit = s.inspect([row(1)] + hidden, False)
        self.assertEqual([entry['episode'] for entry in items], [1])
        self.assertEqual(len(audit['excluded']), 7)
        self.assertFalse(audit['blocked'])

    def test_ambiguous_states_and_invalid_public_links_stop(self):
        for item in (row(1, status='up'), row(1, approved='y'), row(1, permalink=''),
                     row(1, title='bad\u202ename'), row(1, title='x' * 101)):
            with self.subTest(item=item), self.assertRaises(ValueError):
                s.inspect([item], False)

    def test_explicit_gaps_keep_original_order_and_ids(self):
        items, audit = s.inspect([row(5), row(2)], True)
        self.assertEqual([r['episode'] for r in items], [2, 5])
        self.assertEqual(audit['gaps'], [1, 3, 4])
        self.assertFalse(audit['blocked'])

    def test_gaps_block_page_and_keep_audit(self):
        result = self.run_build([row(1), row(3)])
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.folder / 'review/public').exists())
        audit = json.loads((self.folder / 'review/private-audit.json').read_text())
        self.assertEqual(audit['gaps'], [2])

    def test_allow_gaps_cannot_release_empty_page(self):
        result = self.run_build([row(1, status='trial')], '--allow-gaps')
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.folder / 'review/public').exists())

    def test_html_text_and_inline_script(self):
        items, _ = s.inspect([row(1, title='</script><img src=x> @@creator@@')], False)
        page = s.render(items, 'Test "><script>alert(1)</script>', 'A & B')
        self.assertIn('&lt;img src=x&gt; @@creator@@', page)
        self.assertIn('A &amp; B', page)
        self.assertEqual(page.count('<script>'), 1)
        script = re.search(r'<script>(.*?)</script>', page, re.S)[1]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", page)
        self.assertNotIn('unsafe-eval', page)

    def test_public_file_isolated_and_no_overwrite(self):
        result = self.run_build([row(1, permalink='https://instagram.com/reel/Valid1/?igsh=secret'),
                                 row(2, title='Unreleased', status='trial')])
        self.assertEqual(result.returncode, 0, result.stderr)
        folder = self.folder / 'review/public'
        self.assertEqual([p.name for p in folder.iterdir()], ['index.html'])
        page = (folder / 'index.html').read_text(encoding='utf-8')
        for value in ('Unreleased', 'Example2', 'secret', 'igsh=', 'private-audit'):
            self.assertNotIn(value, page)
        self.assertIn('href="https://www.instagram.com/reel/Valid1/"', page)
        self.assertEqual(self.run_build([row(1)]).returncode, 2)
        self.assertEqual(page, (folder / 'index.html').read_text(encoding='utf-8'))

    def test_import_exact_series_as_unapproved_drafts(self):
        path = self.folder / 'plan.csv'
        dest = self.folder / 'drafts.csv'
        path.write_text(','.join(s.PLAN) + '\nA,2,x,Second,secret,y,1,z\nB,1,x,No,a,b,c,d\n'
                        'A,1,x,"First, cut",a,b,c,d\n', encoding='utf-8-sig')
        self.assertEqual(s.prepare(path, 'A', dest), 2)
        self.assertEqual(list(s.records(dest, s.EPISODES)), [
            row(1, title='First, cut', status='draft', permalink='', approved='no'),
            row(2, title='Second', status='draft', permalink='', approved='no')])
        with self.assertRaises(FileExistsError):
            s.prepare(path, 'A', dest)

    def test_reject_bad_plan_without_output(self):
        path = self.folder / 'plan.csv'
        dest = self.folder / 'drafts.csv'
        for text in ('A,1,x,=danger,a,b,c,d', 'A,1,x', 'B,1,x,Other,a,b,c,d',
                     'A,1,x,Title,a,b,c,d\nA,01,x,Other,a,b,c,d'):
            path.write_text(','.join(s.PLAN) + '\n' + text, encoding='utf-8')
            with self.assertRaises(ValueError):
                s.prepare(path, 'A', dest)
            self.assertFalse(dest.exists())
