"""Testy histórie behu a uptimu."""

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import bot_history


class BotHistoryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = bot_history.HISTORY_FILE
        bot_history.HISTORY_FILE = Path(self._tmp.name) / "bot_history.json"

    def tearDown(self):
        bot_history.HISTORY_FILE = self._old
        self._tmp.cleanup()

    def test_start_stop_uptime(self):
        base = datetime.now() - timedelta(hours=1)
        bot_history.record("Bot", "start", at=base)
        bot_history.record("Bot", "stop", at=base + timedelta(seconds=90))
        self.assertAlmostEqual(bot_history.uptime_seconds("Bot"), 90, delta=1)

    def test_open_interval_counts_to_now(self):
        start = datetime.now() - timedelta(seconds=30)
        bot_history.record("Bot", "start", at=start)
        self.assertAlmostEqual(bot_history.uptime_seconds("Bot"), 30, delta=2)

    def test_crash_closes_interval(self):
        base = datetime.now() - timedelta(hours=1)
        bot_history.record("Bot", "start", at=base)
        bot_history.record("Bot", "crash", "boom", at=base + timedelta(minutes=2),
                           code=1)
        bot_history.record("Bot", "start", at=base + timedelta(minutes=5))
        bot_history.record("Bot", "stop", at=base + timedelta(minutes=6))
        self.assertAlmostEqual(bot_history.uptime_seconds("Bot"), 180, delta=1)

    def test_summary_counts(self):
        base = datetime.now() - timedelta(hours=2)
        bot_history.record("Bot", "start", at=base)
        bot_history.record("Bot", "crash", at=base + timedelta(minutes=10))
        bot_history.record("Bot", "gaveup", at=base + timedelta(minutes=20))
        data = bot_history.summary("Bot")
        self.assertEqual(data["starts"], 1)
        self.assertEqual(data["crashes"], 2)
        self.assertEqual(data["events"], 3)
        self.assertEqual(data["last"]["kind"], "gaveup")

    def test_prune_drops_old_events(self):
        old = datetime.now() - timedelta(days=120)
        bot_history.record("Bot", "start", at=old)
        bot_history.record("Bot", "stop", at=datetime.now())
        rows = bot_history.events("Bot")
        self.assertEqual(len(rows), 1)

    def test_events_are_scoped_per_bot(self):
        bot_history.record("A", "start")
        bot_history.record("B", "start")
        self.assertEqual(len(bot_history.events("A")), 1)
        self.assertEqual(len(bot_history.events()), 2)
        bot_history.clear("A")
        self.assertEqual(bot_history.events("A"), [])

    def test_format_duration(self):
        self.assertIn("s", bot_history.format_duration(5))
        self.assertIn("min", bot_history.format_duration(300))
        self.assertTrue(bot_history.format_duration("bad"))
        self.assertIn("h", bot_history.format_duration(7200))

    def test_record_requires_name(self):
        with self.assertRaises(ValueError):
            bot_history.record("", "start")


if __name__ == "__main__":
    unittest.main()
