from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reminders import ReminderStore, TZ, normalize_task, next_due


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / 'reminders.json'
        self.store = ReminderStore(self.path)
        self.now = datetime(2026, 12, 8, 15, 0, tzinfo=TZ)

    def tearDown(self):
        self.temp.cleanup()

    def once(self, minute=1):
        when = self.now + timedelta(minutes=minute)
        return self.store.upsert({'title': '喝水', 'kind': 'once', 'date': when.date().isoformat(),
                                  'time': when.strftime('%H:%M')}, self.now)

    def test_once_queues_once_and_survives_restart(self):
        self.once()
        events = self.store.poll(self.now + timedelta(minutes=1))
        self.assertEqual(events[0]['outcome'], 'queued')
        reopened = ReminderStore(self.path)
        self.assertEqual(len(reopened.data['pending']), 1)
        self.assertEqual(reopened.poll(self.now + timedelta(minutes=2)), [])
        self.assertFalse(reopened.tasks[0]['enabled'])

    def test_acknowledgement_persists(self):
        self.once()
        self.store.poll(self.now + timedelta(minutes=1))
        self.store.finish(self.store.peek()['id'], 'acknowledged')
        reopened = ReminderStore(self.path)
        self.assertIsNone(reopened.peek())
        self.assertEqual(reopened.tasks[0]['last_status'], '已确认')

    def test_daily_next_is_tomorrow_after_delivery(self):
        self.store.upsert({'title': '结束学习', 'kind': 'daily', 'time': '21:30'}, self.now)
        self.store.poll(self.now.replace(hour=21, minute=30))
        self.assertEqual(self.store.tasks[0]['next_at'], '2026-12-09T21:30:00+08:00')

    def test_weekdays_skip_weekend(self):
        friday = datetime(2026, 12, 11, 18, 0, tzinfo=TZ)
        due = next_due({'kind': 'weekdays', 'time': '17:00'}, friday)
        self.assertEqual(due, datetime(2026, 12, 14, 17, 0, tzinfo=TZ))

    def test_missed_once_does_not_pop_up(self):
        self.once()
        events = self.store.poll(self.now + timedelta(minutes=7))
        self.assertEqual(events[0]['outcome'], 'missed')
        self.assertIsNone(self.store.peek())

    def test_pending_expires_after_five_minutes(self):
        self.once()
        self.store.poll(self.now + timedelta(minutes=1))
        events = self.store.poll(self.now + timedelta(minutes=7))
        self.assertEqual(events[0]['type'], 'custom_reminder_expired')
        self.assertIsNone(self.store.peek())

    def test_interval_resume_does_not_burst(self):
        self.store.upsert({'title': '起身', 'kind': 'interval', 'interval_minutes': 10}, self.now)
        events = self.store.poll(self.now + timedelta(minutes=95))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]['outcome'], 'missed')
        self.assertEqual(self.store.tasks[0]['next_at'], '2026-12-08T16:40:00+08:00')

    def test_disabled_task_does_not_fire(self):
        task = self.once()
        self.store.toggle(task['id'], self.now)
        self.assertEqual(self.store.poll(self.now + timedelta(minutes=1)), [])

    def test_remove_cancels_pending_delivery(self):
        task = self.once()
        self.store.poll(self.now + timedelta(minutes=1))
        self.store.remove(task['id'])
        self.assertIsNone(self.store.peek())
        self.assertEqual(self.store.tasks, [])

    def test_past_once_rejected(self):
        with self.assertRaises(ValueError):
            normalize_task({'title': '提醒', 'kind': 'once', 'date': '2026-12-08', 'time': '14:00'}, self.now)

    def test_bad_clock_and_interval_rejected(self):
        for fields in [{'title': '提醒', 'kind': 'daily', 'time': '25:90'},
                       {'title': '提醒', 'kind': 'interval', 'interval_minutes': 0}]:
            with self.assertRaises(ValueError):
                normalize_task(fields, self.now)

    def test_custom_phrases_saved_without_consecutive_repeat(self):
        self.store.set_phrases(['  看看远处  ', '伸个懒腰', '', '看看远处'])
        reopened = ReminderStore(self.path)
        values = [reopened.phrase() for _ in range(5)]
        self.assertEqual(set(values), {'看看远处', '伸个懒腰'})
        self.assertTrue(all(a != b for a, b in zip(values, values[1:])))


if __name__ == '__main__':
    unittest.main()
