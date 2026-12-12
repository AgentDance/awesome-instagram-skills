from datetime import date
from pathlib import Path
import importlib.util
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'skills/instagram-usage-calendar'
SCRIPT = ROOT / 'scripts/calendar_review.py'
spec = importlib.util.spec_from_file_location('calendar_review', SCRIPT)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
TODAY = date(2028, 2, 28)


def row(dates):
    return c.plan(['clip', 'US', 'brand_ad', *dates.split(',')], TODAY, 7)


class UsageCalendarTests(unittest.TestCase):
    def test_leap_and_year(self):
        leap = row('ad,2028-02-28,2,')
        self.assertEqual(leap['end'], date(2028, 2, 29))
        self.assertEqual(leap['events'], [(TODAY, 'Review'), (date(2028, 3, 1), 'Recheck')])
        future = row('fixed,2028-12-03,30,2029-01-01')
        self.assertEqual(future['events'][0][0], date(2028, 12, 25))

    def test_observed_dates(self):
        for trigger in ('delivery', 'post', 'ad'):
            self.assertEqual(row(trigger+',2028-03-01,30,')['events'], [])
        self.assertEqual(row('fixed,2028-03-01,,2028-03-31')['status'], 'Scheduled')

    def test_missing_or_inconsistent(self):
        for case in ('unknown,2028-02-28,1,', 'post,,30,', 'ad,2028-02-12,,',
                     'fixed,2028-01-01,30,2028-01-31', 'delivery,2028-02-11,,2028-01-12'):
            item = row(case)
            self.assertEqual(item['status'], 'Clarify')
            self.assertEqual(c.calendar([item]), b'')

    def test_no_past_events(self):
        item = row('post,2028-01-13,30,')
        self.assertEqual(item['status'], 'Past date')
        self.assertEqual(c.calendar([item]), b'')

    def test_single_day(self):
        case = row('ad,2028-02-28,1,')
        self.assertEqual(case['events'][0][0], TODAY)
        self.assertEqual(case['end'], TODAY)

    def test_reject_bad_inputs(self):
        for case in ('ad,2027-02-29,1,', 'post,2028-02-28,0,', 'post,2028-02-28,3.5,', 'other,,,'):
            with self.assertRaises(ValueError):
                row(case)
        for key in ('<img>', 'A,B', 'a\nATTENDEE', 'secret@domain.org'):
            with self.assertRaises(ValueError):
                c.plan([key, 'UK', 'repost', 'fixed', '', '', ''], TODAY, 7)

    def test_local_calendar(self):
        item = c.plan(['a'*20, 'b'*20, 'partner_ad', 'post', '2028-02-27', '12', ''], TODAY, 7)
        raw = c.calendar([item]).decode('ascii')
        self.assertTrue(all(len(line) <= 75 for line in raw.split('\r\n')))
        self.assertEqual(raw.count('BEGIN:VEVENT'), 2)
        self.assertIn('SUMMARY:Recheck ' + item['name'], raw.replace('\r\n ', ''))
        self.assertNotIn('ATTENDEE', raw)
        self.assertIn('DTSTART;VALUE=DATE:20280310\r\nDTEND;VALUE=DATE:20280311', raw)
        self.assertEqual(len(set(l for l in raw.splitlines() if l.startswith('UID:'))), 2)

    def test_duplicated_scope_and_extra_columns(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'test.csv'
            headers = (c.ASSETS / 'uses.csv').read_text()
            for values in ('one,US,brand_ad,unknown,,,\nONE,us,brand_ad,unknown,,,',
                           'one,US,brand_ad,unknown,,,,extra', ''):
                path.write_text(headers + values)
                with self.assertRaises(ValueError):
                    c.read(path, TODAY, 7)
            for lead in (-1, 366):
                with self.assertRaises(ValueError):
                    c.read(path, TODAY, lead)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'test.csv'
            path.write_text((c.ASSETS / 'uses.csv').read_text() + 'one,UK,repost,unknown,,30,\n')
            out = Path(d) / 'out'
            args = [sys.executable, '-B', SCRIPT, path, '--as-of', str(TODAY), '--lead', '7', '--out', out]
            subprocess.run(args, check=True, capture_output=True)
            self.assertFalse((out / 'review.ics').exists())
            page = (out / 'review.html').read_text()
            self.assertNotIn('@@', page)
            self.assertIn('1 to clarify', page)
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
