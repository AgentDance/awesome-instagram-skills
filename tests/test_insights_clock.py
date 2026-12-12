import csv
from datetime import date, datetime, time, timezone
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'skills/instagram-insights-clock/scripts/clock.py'
spec = importlib.util.spec_from_file_location('clock', SCRIPT)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
LA = 'America/Los_Angeles'
STAMP = datetime(2026, 6, 1, tzinfo=timezone.utc)


class ClockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.file = self.folder / 'slots.csv'
        self.file.write_text('slot,day,time\nA,Sun,18:00\n', encoding='utf-8-sig')
        self.out = self.folder / 'result'

    def invoke(self, *flags):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.file), '--out', str(self.out),
                               '--monday', '2026-07-06', '--target', 'Asia/Kolkata',
                               '--source', LA, *flags], capture_output=True, text=True)

    def test_summer_and_fixed_offsets_diverge(self):
        rows = c.translate(c.slots(self.file), date(2026, 7, 6), 1, [LA, 'UTC-08:00'], 'Asia/Kolkata')
        self.assertEqual([r['local_time'] for r in rows],
                         ['Mon 2026-07-13 06:30 UTC+05:30', 'Mon 2026-07-13 07:30 UTC+05:30'])
        self.assertEqual([r['day_change'] for r in rows], ['1', '1'])
        with self.assertRaises(ValueError):
            c.calendar(rows, STAMP)

    def test_previous_day_and_quarter_hour(self):
        rows = c.translate({'B': (0, time(0, 10))}, date(2026, 7, 6), 1, ['Asia/Kathmandu'], 'UTC')
        self.assertEqual(rows[0]['source_offset'], 'UTC+05:45')
        self.assertEqual(rows[0]['utc'], '2026-07-05T18:25Z')
        self.assertEqual(rows[0]['day_change'], '-1')

    def test_weekly_slots_follow_local_chart_clock(self):
        rows = c.translate(c.slots(self.file), date(2026, 2, 23), 2, [LA], 'UTC')
        self.assertEqual([r['utc'] for r in rows], ['2026-03-02T02:00Z', '2026-03-09T01:00Z'])

    def test_missing_hour(self):
        rows = c.translate({'A': (6, time(2, 30))}, date(2026, 3, 2), 1, [LA], 'UTC')
        self.assertEqual(rows[0]['status'], 'skipped hour')
        self.assertEqual(rows[0]['utc'], '')
        self.assertIn('No matching instant', c.page(rows, True))
        with self.assertRaises(ValueError):
            c.calendar(rows, STAMP)

    def test_repeated_hour_requires_review(self):
        rows = c.translate({'A': (6, time(1, 30))}, date(2026, 10, 26), 1, [LA], 'UTC')
        self.assertEqual([r['utc'] for r in rows], ['2026-11-01T08:30Z', '2026-11-01T09:30Z'])
        self.assertEqual(c.page(rows, False).count('repeated hour'), 2)
        with self.assertRaises(ValueError):
            c.calendar(rows, STAMP)

    def test_destination_repeats_preserve_offsets(self):
        values = {'A': (6, time(8, 30)), 'B': (6, time(9, 30))}
        rows = c.translate(values, date(2026, 10, 26), 1, ['UTC'], LA)
        self.assertEqual([r['local_time'] for r in rows],
                         ['Sun 2026-11-01 01:30 UTC-07:00', 'Sun 2026-11-01 01:30 UTC-08:00'])

    def test_no_inferred_zone(self):
        for name in ('PST', 'IST', 'local', 'UTC+14:15', 'UTC-03:60', '../etc', 'Unknown/Region', ''):
            with self.subTest(name=name), self.assertRaises(ValueError):
                c.zone(name)

    def test_check_input_rows(self):
        for data in ('', 'X,Tue,24:01', 'X,Thu,1:45', 'X,Monday,00:00', '=X,Tue,15:00',
                     'A,Mon,12:00\nA,Mon,12:30', 'A,Mon,12:00\nB,Mon,12:00', 'A,Mon', 'A,Mon,12:00,extra'):
            self.file.write_text('slot,day,time\n' + data, encoding='utf-8')
            with self.subTest(data=data), self.assertRaises(ValueError):
                c.slots(self.file)

    def test_check_range(self):
        for day, weeks, zones in [(7, 1, [LA]), (6, 13, [LA]), (6, 0, [LA]), (6, 1, [LA, LA])]:
            with self.assertRaises(ValueError):
                c.translate(c.slots(self.file), date(2026, 7, day), weeks, zones, 'UTC')

    def test_calendar_requires_confirmation_and_one_source(self):
        for flags in [('--calendar',), ('--source', 'UTC', '--confirmed', '--calendar')]:
            self.assertEqual(self.invoke(*flags).returncode, 2)
            self.assertFalse(self.out.exists())

    def test_calendar_is_tentative_and_in_utc(self):
        result = self.invoke('--calendar', '--confirmed', '--weeks', '2')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = (self.out / 'tests.ics').read_bytes()
        self.assertEqual(data.count(b'STATUS:TENTATIVE\r\n'), 2)
        self.assertIn(b'DTSTART:20260713T010000Z\r\n', data)
        self.assertTrue(data.endswith(b'END:VCALENDAR\r\n'))
        self.assertEqual(len({line for line in data.splitlines() if line.startswith(b'UID:')}), 2)
        self.assertTrue(all(len(line) <= 75 for line in data.splitlines()))

    def test_comparison_has_no_calendar_and_no_overwrite(self):
        result = self.invoke('--source', 'UTC-08:00')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({p.name for p in self.out.iterdir()}, {'times.csv', 'review.html'})
        with (self.out / 'times.csv').open(encoding='utf-8') as f:
            self.assertEqual([r['confirmed'] for r in csv.DictReader(f)], ['no', 'no'])
        self.assertEqual(self.invoke('--confirmed', '--calendar').returncode, 2)
        self.assertFalse((self.out / 'tests.ics').exists())
