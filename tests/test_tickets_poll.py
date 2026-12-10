"""Testy brány, ktorá púšťa kontrolu ticketov len v popredí a online."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import botforge


class _Fake:
    offline_mode = False
    _tickets_last_poll = None      # None = ešte sa nikdy nekontrolovalo

    def __init__(self, focused=True, visible=True, seconds=300):
        self.focused = focused
        self.visible = visible
        self.seconds = seconds
        self.calls = 0

    def state(self):
        return "normal" if self.visible else "iconic"

    def focus_displayof(self):
        return object() if self.focused else None

    def _tickets_poll_seconds(self):
        return self.seconds

    def _tickets_foreground(self):
        return botforge.BotForge._tickets_foreground(self)

    def _tickets_poll_due(self, seconds):
        return botforge.BotForge._tickets_poll_due(self, seconds)

    def _on_tickets_loaded(self, items):
        pass

    def _tickets_task(self, fn, on_done=None, on_error=None):
        self.calls += 1


class ForegroundTests(unittest.TestCase):
    def test_foreground_requires_visible_window_with_focus(self):
        check = botforge.BotForge._tickets_foreground
        self.assertTrue(check(_Fake()))
        self.assertFalse(check(_Fake(focused=False)))
        self.assertFalse(check(_Fake(visible=False)))

        class Broken:
            def state(self):
                raise RuntimeError("no window")

        self.assertFalse(check(Broken()))


class PollOnceTests(unittest.TestCase):
    def test_due_poll_runs_only_online_and_in_foreground(self):
        run = botforge.BotForge._tickets_poll_once

        focused = _Fake()
        run(focused)
        self.assertEqual(focused.calls, 1)

        hidden = _Fake(focused=False)
        run(hidden)
        self.assertEqual(hidden.calls, 0)

        offline = _Fake()
        offline.offline_mode = True
        run(offline)
        self.assertEqual(offline.calls, 0)

        disabled = _Fake(seconds=0)
        run(disabled)
        self.assertEqual(disabled.calls, 0)

    def test_interval_is_respected(self):
        fake = _Fake()
        fake._tickets_last_poll = float("inf")  # ešte neubehol interval
        botforge.BotForge._tickets_poll_once(fake)
        self.assertEqual(fake.calls, 0)


if __name__ == "__main__":
    unittest.main()
