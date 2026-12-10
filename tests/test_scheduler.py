"""Testy plánovača a politiky reštartov."""

import tempfile
import unittest
from datetime import datetime, time, timedelta
from pathlib import Path

import scheduler


class SchedulerTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = scheduler.SCHEDULES_FILE
        scheduler.SCHEDULES_FILE = Path(self._tmp.name) / "schedules.json"

    def tearDown(self):
        scheduler.SCHEDULES_FILE = self._old
        self._tmp.cleanup()

    def test_normalize_rejects_bad_input(self):
        self.assertIsNone(scheduler.normalize(None))
        self.assertIsNone(scheduler.normalize({"bot": "A", "start": "x",
                                               "stop": "10:00"}))
        self.assertIsNone(scheduler.normalize({"bot": "A", "start": "08:00",
                                               "stop": "08:00"}))
        self.assertIsNone(scheduler.normalize({"bot": "", "start": "08:00",
                                               "stop": "10:00"}))
        clean = scheduler.normalize({"bot": "A", "start": "8:5",
                                     "stop": "22:00", "days": [5, 1, 1]})
        self.assertEqual(clean["start"], "08:05")
        self.assertEqual(clean["days"], [1, 5])

    def test_save_and_load_roundtrip(self):
        scheduler.set_for("Bot", "08:00", "22:00", [0, 1], True)
        rows = scheduler.load()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["bot"], "Bot")
        scheduler.set_for("Bot", "09:00", "23:00", [2], False)
        rows = scheduler.load()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["start"], "09:00")
        self.assertFalse(rows[0]["enabled"])
        scheduler.remove_for("Bot")
        self.assertEqual(scheduler.load(), [])

    def test_in_window_same_day(self):
        plan = {"bot": "A", "start": "08:00", "stop": "22:00",
                "days": [0, 1, 2, 3, 4, 5, 6], "enabled": True}
        self.assertTrue(scheduler.in_window(plan, datetime(2026, 1, 5, 9, 0)))
        self.assertFalse(scheduler.in_window(plan, datetime(2026, 1, 5, 23, 0)))

    def test_in_window_crosses_midnight(self):
        plan = {"bot": "A", "start": "22:00", "stop": "06:00",
                "days": [0], "enabled": True}          # pondelok
        monday = datetime(2026, 1, 5, 23, 0)
        tuesday = datetime(2026, 1, 6, 5, 0)
        tuesday_late = datetime(2026, 1, 6, 7, 0)
        self.assertTrue(scheduler.in_window(plan, monday))
        self.assertTrue(scheduler.in_window(plan, tuesday))
        self.assertFalse(scheduler.in_window(plan, tuesday_late))

    def test_pending_action_uses_grace(self):
        plan = {"bot": "A", "start": "08:00", "stop": "22:00",
                "days": [0, 1, 2, 3, 4, 5, 6], "enabled": True}
        now = datetime(2026, 1, 5, 8, 0, 30)
        self.assertEqual(scheduler.pending_action(plan, now), "start")
        later = datetime(2026, 1, 5, 8, 30)
        self.assertIsNone(scheduler.pending_action(plan, later))
        evening = datetime(2026, 1, 5, 22, 1)
        self.assertEqual(scheduler.pending_action(plan, evening), "stop")

    def test_due_actions_is_idempotent(self):
        plans = [{"bot": "A", "start": "08:00", "stop": "22:00",
                  "days": list(range(7)), "enabled": True}]
        now = datetime(2026, 1, 5, 8, 0, 10)
        self.assertEqual(scheduler.due_actions(plans, [], now),
                         [{"bot": "A", "action": "start"}])
        self.assertEqual(scheduler.due_actions(plans, ["A"], now), [])

        stop_now = datetime(2026, 1, 5, 22, 0, 10)
        self.assertEqual(scheduler.due_actions(plans, ["A"], stop_now),
                         [{"bot": "A", "action": "stop"}])
        self.assertEqual(scheduler.due_actions(plans, [], stop_now), [])

    def test_disabled_plan_does_nothing(self):
        plans = [{"bot": "A", "start": "08:00", "stop": "22:00",
                  "days": list(range(7)), "enabled": False}]
        now = datetime(2026, 1, 5, 8, 0, 10)
        self.assertEqual(scheduler.due_actions(plans, [], now), [])

    def test_describe_and_next_change(self):
        plan = {"bot": "A", "start": "08:00", "stop": "22:00",
                "days": [0, 1], "enabled": True}
        self.assertIn("08:00", scheduler.describe(plan))
        upcoming = scheduler.next_change(plan, datetime(2026, 1, 5, 9, 0))
        self.assertIsNotNone(upcoming)
        self.assertEqual(upcoming[0], "stop")
        self.assertGreater(upcoming[1], datetime(2026, 1, 5, 9, 0))


class RestartGateTest(unittest.TestCase):
    def test_limits_restarts_per_hour(self):
        gate = scheduler.RestartGate(max_per_hour=3, base_delay=15,
                                     max_delay=300)
        for index in range(3):
            allowed, _delay = gate.allow("bot", now=index * 10.0)
            self.assertTrue(allowed)
        allowed, wait = gate.allow("bot", now=40.0)
        self.assertFalse(allowed)
        self.assertGreater(wait, 0)

    def test_backoff_grows_and_caps(self):
        gate = scheduler.RestartGate(max_per_hour=10, base_delay=15,
                                     max_delay=60)
        delays = []
        for index in range(4):
            allowed, delay = gate.allow("bot", now=index * 1.0)
            self.assertTrue(allowed)
            delays.append(delay)
        self.assertEqual(delays[0], 15)
        self.assertEqual(delays[1], 30)
        self.assertEqual(delays[2], 60)
        self.assertEqual(delays[3], 60)

    def test_reset_clears_history(self):
        gate = scheduler.RestartGate(max_per_hour=1)
        self.assertTrue(gate.allow("bot", now=0.0)[0])
        self.assertFalse(gate.allow("bot", now=1.0)[0])
        gate.reset("bot")
        self.assertTrue(gate.allow("bot", now=2.0)[0])


if __name__ == "__main__":
    unittest.main()
