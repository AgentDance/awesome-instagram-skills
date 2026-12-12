import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/instagram-creator-codes/scripts/codes.py'
spec = importlib.util.spec_from_file_location('codes', SCRIPT)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
START, END = '2026-02-01T00:00:00Z', '2026-03-01T00:00:00Z'
PLACED = '2026-02-10 23:15:20 -0500'
MAP = [['C1', 'P1', 'Get files', 'SAVE-X'], ['C1', 'P2', 'Files', 'SAVE-X'],
       ['C2', 'P3', 'Files', 'SAVE-Y']]


def order(name, code='save-X', status='paid', refund='0.00', canceled='', placed=PLACED, uid=''):
    return [name, placed, code, status, canceled, refund, uid, 'private@example.test']


def comment(n, post='P1', author='guest001', text='Get files'):
    return [n, post, author, '0', text]


class CreatorCodesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.campaign = self.write('campaign', MAP)

    def write(self, kind, rows):
        columns = (c.ASSETS / (kind + '.csv')).read_text().strip().split(',')
        if kind == 'orders':
            columns += ['Id', 'Email']
        target = self.folder / (kind + '.csv')
        with target.open('w', newline='', encoding='utf-8-sig') as file:
            writer = csv.writer(file)
            writer.writerow(columns)
            writer.writerows(rows)
        return target

    def report(self, rows, comments=None):
        src = self.write('orders', rows)
        requests = self.write('comments', comments) if comments is not None else None
        return c.analyze(self.campaign, src, c.instant(START), c.instant(END), requests)

    def test_group_line_items_and_repeated_export_rows(self):
        r = self.report([order('#123', uid='100'), ['#123'] + [''] * 7,
                         order('#123', uid='100'), order('#124', code='save-y')])
        self.assertEqual((r['source_rows'], r['order_count']), (4, 2))
        self.assertEqual([p['paid'] for p in r['creators']], [1, 1])
        self.assertEqual(r['orders'][0]['records'], [2, 3, 4])
        self.assertIsNone(r['creators'][0]['requests'])
        self.assertIn('Comments not supplied', c.render(r))

    def test_order_clock_and_exclusive_end(self):
        rows = [order('o1', placed='2026-01-31 19:00:00 -0500'),
                order('o2', placed='2026-02-28T19:00:00-05:00'),
                order('o3', placed='2026-02-06'), order('o4', placed=START)]
        r = self.report(rows)
        self.assertEqual(r['unassigned'], {'outside': 1, 'time': 1})
        self.assertEqual(r['creators'][0]['paid'], 2)
        with self.assertRaises(ValueError):
            c.orders(self.folder / 'orders.csv', {}, c.instant(END), c.instant(START))

    def test_conflict_never_picks_one_side(self):
        for second in (order('1', status='refunded'), order('1', uid='002'), order('1', code='save-y'),
                       order('1', placed=END)):
            with self.subTest(second=second):
                r = self.report([order('1', uid='001'), second])
                self.assertEqual(r['unassigned'], {'conflict': 1})
                self.assertEqual(sum(p['matched'] for p in r['creators']), 0)

    def test_cancellations_refunds_and_partial_payments(self):
        r = self.report([order('a', status='paid', canceled=PLACED), order('b', status='refunded', refund='12'),
                         order('c', status='partially refunded', refund='3'), order('d', status='authorized'),
                         order('e', status='partially_paid'), order('f', status='paid', refund=''),
                         order('g', status='paid', refund='2'), order('h', status='unexpected')])
        creator = r['creators'][0]
        self.assertEqual([creator[k] for k in c.STATES], [0, 1, 1, 1, 2, 3])
        self.assertEqual(creator['matched'], 8)
        self.assertEqual(sum(creator[k] for k in c.STATES), creator['matched'])

    def test_ambiguous_and_unmapped_codes(self):
        r = self.report([order('a', code='save-X, SAVE-Y'), order('b', code=''),
                         order('c', code='SAVE'), order('d', code='save-X+Promo')])
        self.assertEqual(r['unassigned'], {'multiple': 2, 'no_code': 1, 'other': 1})
        self.assertEqual([p['paid'] for p in r['creators']], [0, 0])

    def test_one_owner_per_code_and_one_route_per_keyword(self):
        for extra in (['C2', 'new', 'Get', 'save-x'], ['C1', 'P1', 'Get   FILES', 'SAVE2'],
                      ['C1', 'new', '    ', 'SAVE2'], ['bad!', 'new', 'Get', 'SAVE2']):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                c.mapping(self.write('campaign', MAP + [extra]))

    def test_request_counts_and_distinct_authors_by_creator(self):
        r = self.report([order('1')], [comment('01', text='Ｇｅｔ  Files'), comment('01', 'P2', text='files'),
                                      comment('01', 'P3', text='FILES'), comment('02', text='GET FILES!'),
                                      comment('03', 'P4'), comment('04', author='guest002')])
        self.assertEqual([(p['requests'], p['requesters']) for p in r['creators']], [(3, 2), (1, 1)])
        self.assertEqual(r['comment_flags'], dict(repeat=[3], unmatched=[5], unknown_post=[6]))

    def test_comment_rows_do_not_change_orders(self):
        rows = [order('001'), order('002', status='pending')]
        a = self.report(rows)
        b = self.report(rows, [comment('one'), comment('two', 'P3', text='files')])
        self.assertEqual(a['orders'], b['orders'])
        self.assertEqual(a['creators'][0]['paid'], b['creators'][0]['paid'])

    def test_no_duplicate_comment_or_inferred_parent(self):
        for rows, comments in [([order('A')], [comment(1), comment(1)]), ([order('')], None),
                               ([order('A', uid='42'), order('B', uid='42')], None), ([], None),
                               ([order('A')], []), ([order('A')[:-1]], None)]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.report(rows, comments)

    def test_input_headers_and_precision(self):
        path = self.folder / 'bad.csv'
        for text in ('Name,Name\n', 'Name,Created at\n'):
            path.write_text(text)
            with self.assertRaises(ValueError):
                list(c.read(path, 'orders'))
        self.assertIn('02:00:30', c.display_time('2026-02-01T02:00:30+00:00'))
        self.assertIn('02:00', c.display_time('2026-02-01T02:00:00+00:00'))

    def test_cli_report_omits_identifiers_and_never_overwrites(self):
        out = self.folder / 'reports'
        rows = self.write('orders', [order('#Sensitive', uid='uniqueOrder001')])
        notes = self.write('comments', [comment('sensitiveKey'), comment('otherID', text='<script>')])
        cmd = [sys.executable, str(SCRIPT), str(self.campaign), str(rows), '--comments', str(notes),
               '--start', START, '--end', END, '--out', str(out)]
        result = subprocess.run(cmd, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({p.name for p in out.iterdir()}, {'ledger.json', 'review.html'})
        for p in out.iterdir():
            contents = p.read_text(encoding='utf-8').lower()
            for word in ('sensitive', 'uniqueorder001', 'example.test', 'guest001', '<script>',
                         'get files', 'save-x', 'otherid', '@@'):
                self.assertNotIn(word, contents)
        self.assertEqual(json.loads((out / 'ledger.json').read_text())['order_count'], 1)
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
