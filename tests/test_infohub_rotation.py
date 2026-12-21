"""Exercise real log rotation without changing ASUS's live log files."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from ryuostudio.sources import read_infohub


class InfoHubRotationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.current = Path(self.temp.name) / '2026-12-20.log'
        self.previous = self.current.with_name('2026-12-20.old.log')

    def state(self, path, timestamp=9500, mtime=10000, temperature=59):
        body = dict(timestamp=timestamp, cpu=dict(temperaturePackage=temperature),
                    fans=[dict(name='Water Pump+ 1', value=3146)])
        path.write_text('unrelated\n\tbody: ' + json.dumps(body) + '\n', encoding='utf-8')
        os.utime(path, (mtime / 1000, mtime / 1000))

    def test_rotation_keeps_fresh_previous_state_until_new_record_completes(self):
        self.state(self.current)
        self.current.rename(self.previous)
        self.current.write_text('new file header\n\tbody: {"timestamp": 9950,', encoding='utf-8')
        result = read_infohub(self.current, now_ms=10000)
        self.assertEqual(result['status'], 'LIVE')
        self.assertEqual(result['cpu']['packageTemperatureC'], 59)
        self.assertEqual(result['fans'][0]['rpm'], 3146)
        self.assertEqual(result['sourceAgeMs'], 500)
        self.assertTrue(result['rotationFallback'])
        self.state(self.current, timestamp=9950, temperature=61)
        result = read_infohub(self.current, now_ms=10000)
        self.assertEqual(result['cpu']['packageTemperatureC'], 61)
        self.assertEqual(result['sourceAgeMs'], 50)
        self.assertFalse(result.get('rotationFallback', False))

    def test_missing_and_empty_new_file_can_use_only_matching_archive(self):
        self.state(self.previous)
        for empty in (False, True):
            with self.subTest(empty=empty):
                if empty:
                    self.current.write_bytes(b'')
                result = read_infohub(self.current, now_ms=10000)
                self.assertEqual(result['status'], 'LIVE')
                self.assertEqual(result['sourceAgeMs'], 500)
        self.previous.rename(self.current.with_name('unrelated.old.log'))
        self.assertEqual(read_infohub(self.current, now_ms=10000)['status'], 'UNAVAILABLE')

    def test_archive_does_not_extend_timestamp_or_file_freshness(self):
        for timestamp, mtime, now, expected in (
            (9500, 10000, 12500, 'LIVE'),
            (9500, 12501, 12501, 'STALE'),
            (12501, 9500, 12501, 'STALE'),
            (12000, 10000, 10000, 'CLOCK_MISMATCH'),
            (9500, 12000, 10000, 'CLOCK_MISMATCH'),
        ):
            with self.subTest(timestamp=timestamp, mtime=mtime, now=now):
                self.state(self.previous, timestamp=timestamp, mtime=mtime)
                result = read_infohub(self.current, now_ms=now)
                self.assertEqual(result['status'], expected)
                if expected != 'LIVE':
                    self.assertIsNone(result['cpu']['packageTemperatureC'])
                    self.assertEqual(result['fans'], [])

    def test_valid_current_stale_or_future_state_is_not_hidden_by_archive(self):
        self.state(self.previous)
        for timestamp, expected in ((6000, 'STALE'), (12000, 'CLOCK_MISMATCH')):
            with self.subTest(timestamp=timestamp):
                self.state(self.current, timestamp=timestamp)
                result = read_infohub(self.current, now_ms=10000)
                self.assertEqual(result['status'], expected)
                self.assertIsNone(result['cpu']['packageTemperatureC'])
                self.assertEqual(result['fans'], [])

    def test_invalid_timestamp_does_not_hide_earlier_complete_current_record(self):
        self.state(self.current)
        with self.current.open('a', encoding='utf-8') as stream:
            stream.write('\tbody: ' + json.dumps(dict(timestamp=True, cpu={}, fans=[])) + '\n')
        os.utime(self.current, (10, 10))
        result = read_infohub(self.current, now_ms=10000)
        self.assertEqual(result['status'], 'LIVE')
        self.assertEqual(result['cpu']['packageTemperatureC'], 59)

    def test_archive_read_is_still_limited_to_last_mib(self):
        self.state(self.previous)
        with self.previous.open('ab') as stream:
            stream.write(b'x' * (1024 * 1024))
        os.utime(self.previous, (10, 10))
        self.assertEqual(read_infohub(self.current, now_ms=10000)['status'], 'UNAVAILABLE')
