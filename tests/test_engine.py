import unittest
from engine import Engine, Settings
from report import summarize, generate
from pathlib import Path
from tempfile import TemporaryDirectory
import json


class TimingTests(unittest.TestCase):
    def engine(self):
        return Engine(Settings(reminder_minutes=1, lock_minutes=5, rest_minutes=1, warning_seconds=10))

    def advance(self, engine, seconds, start=0, idle=0, interactive=True):
        events, used = [], 0
        for i in range(seconds):
            u, e = engine.step(1, start+i+1, idle, interactive, 'plan')
            events += e
            used += u
        return used, events

    def test_reminder_is_not_break_completion(self):
        engine = self.engine()
        used, events = self.advance(engine, 60)
        self.assertEqual(used, 60)
        self.assertEqual([e['type'] for e in events], ['look_far'])
        self.assertIsNone(engine.pending)

    def test_countdown_does_not_lock_early(self):
        engine = self.engine()
        _, events = self.advance(engine, 300)
        self.assertEqual(events[-1]['type'], 'break_due')
        _, events = self.advance(engine, 9, start=300)
        self.assertNotIn('request_lock', [e['type'] for e in events])
        _, events = self.advance(engine, 1, start=309)
        self.assertEqual(events[0]['type'], 'request_lock')

    def test_full_break_requires_observed_lock(self):
        engine = self.engine()
        self.advance(engine, 310)
        used, events = self.advance(engine, 60, start=310, interactive=False)
        self.assertEqual(used, 0)
        self.assertEqual(events[-1]['outcome'], 'completed')
        self.assertEqual(events[-1]['rest_seconds'], 60)
        self.assertIsNone(engine.pending)

    def test_early_unlock_counted_failure(self):
        engine = self.engine()
        self.advance(engine, 310)
        self.advance(engine, 20, start=310, interactive=False)
        _, events = self.advance(engine, 1, start=330)
        self.assertEqual(events[-1]['outcome'], 'early_unlock')
        self.assertEqual(events[-1]['rest_seconds'], 20)

    def test_lock_request_not_accepted_as_success(self):
        engine = self.engine()
        self.advance(engine, 310)
        _, events = self.advance(engine, 10, start=310)
        self.assertEqual(events[-1]['outcome'], 'lock_failed')

    def test_sleep_gap_not_assumed_success_or_usage(self):
        engine = self.engine()
        self.advance(engine, 310)
        self.advance(engine, 10, start=310, interactive=False)
        used, events = engine.step(900, 1220, 900, False, 'unused')
        self.assertEqual(used, 0)
        self.assertEqual(events[0]['outcome'], 'unverified_gap')
        self.assertIsNone(engine.pending)

    def test_idle_and_reading_mode(self):
        engine = self.engine()
        used, _ = engine.step(1, 1, 150, True, 'unused')
        self.assertEqual(used, 0)
        engine.reading_mode = True
        used, _ = engine.step(1, 2, 150, True, 'unused')
        self.assertEqual(used, 1)

    def test_natural_break_single_event(self):
        engine = self.engine()
        self.advance(engine, 50)
        _, a = engine.step(1, 51, 60, True, 'unused')
        _, b = engine.step(1, 52, 61, True, 'unused')
        self.assertEqual(a[0]['type'], 'natural_rest')
        self.assertEqual(b, [])
        self.assertEqual(engine.cycle, 0)

    def test_pause_no_lock_and_no_usage(self):
        engine = self.engine()
        engine.pause_until = 900
        used, events = self.advance(engine, 400)
        self.assertEqual(used, 0)
        self.assertEqual(events, [])

    def test_skip_remains_in_denominator(self):
        engine = self.engine()
        _, events = self.advance(engine, 300)
        events += engine.cancel('skipped')
        days, plans = summarize([{'at': '2026-12-08T09:00:00+08:00', **e} for e in events])
        self.assertEqual(days['2026-12-08']['due'], 1)
        self.assertEqual(days['2026-12-08']['completed'], 0)
        self.assertEqual(plans['plan']['outcome'], 'skipped')

    def test_cross_day_result_belongs_to_plan_day(self):
        days, _ = summarize([
            {'at': '2026-12-08T23:59:00+08:00', 'type': 'break_due', 'id': 'x', 'target_seconds': 600},
            {'at': '2026-12-09T00:10:00+08:00', 'type': 'break_finished', 'id': 'x', 'outcome': 'completed', 'rest_seconds': 600}])
        self.assertEqual(days['2026-12-08']['completed'], 1)
        self.assertEqual(days['2026-12-09']['completed'], 0)

    def test_duplicates_not_double_counted(self):
        due = {'at': '2026-12-08T12:00:00+08:00', 'type': 'break_due', 'id': 'x', 'target_seconds': 600}
        done = {'at': '2026-12-08T12:11:00+08:00', 'type': 'break_finished', 'id': 'x', 'outcome': 'completed'}
        days, _ = summarize([due, due, done, done])
        self.assertEqual((days['2026-12-08']['due'], days['2026-12-08']['completed']), (1, 1))

    def test_report_generated_without_network(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'data').mkdir()
            (base / 'data' / 'events.jsonl').write_text(json.dumps({'at': '2026-12-08T12:00:00+08:00', 'type': 'usage', 'seconds': 3600})+'\ninvalid-partial-line', encoding='utf-8')
            content = generate(base).read_text(encoding='utf-8')
            self.assertIn('1.00 小时', content)
            self.assertNotIn('<script', content)

    def test_invalid_settings_rejected(self):
        with self.assertRaises(ValueError):
            Settings(lock_minutes=0).validate()


if __name__ == '__main__':
    unittest.main()
