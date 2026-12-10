"""Redaction tests: secrets must never reach logs or bots.json crash tails."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import process_manager as pm
import updater

TOKEN = "MTIzNDU2Nzg5MDEyMzQ1Njc4.abcdef." + "a" * 38
OPENAI = "sk-abcdefghijklmnopqrstuvwxyz012345"


class BotLogRedactionTests(unittest.TestCase):
    def test_bot_log_redacts_token_on_disk_and_in_memory(self):
        with tempfile.TemporaryDirectory() as work:
            bot = pm.BotProcess("RedactBot", work)
            bot.log_path = Path(work) / "bot.log"
            bot._log(f"DISCORD_TOKEN={TOKEN}")
            self.assertNotIn(TOKEN, bot.get_full_log())
            self.assertIn("***", bot.get_full_log())
            self.assertNotIn(TOKEN, bot.read_log_file())

    def test_crash_tail_and_signal_are_redacted(self):
        with tempfile.TemporaryDirectory() as work:
            bot = pm.BotProcess("RedactBot", work)
            bot.log_path = Path(work) / "bot.log"
            bot._log(f"error with {OPENAI}")
            bot._record_crash("crash", 1, TOKEN)
            self.assertNotIn(TOKEN, bot.last_crash["signal"])
            self.assertNotIn(OPENAI, bot.last_crash["tail"])

    def test_old_crash_data_is_sanitized_on_load(self):
        bot = pm.BotProcess(
            "RedactBot", ".", last_crash={
                "reason": "crash",
                "signal": f"Bearer {TOKEN}",
                "tail": f"key={OPENAI}",
                "at": "2026-01-01T00:00:00",
            })
        self.assertNotIn(TOKEN, bot.last_crash["signal"])
        self.assertNotIn(OPENAI, bot.last_crash["tail"])
        self.assertEqual(bot.last_crash["at"], "2026-01-01T00:00:00")


class StoredFileSanitizationTests(unittest.TestCase):
    def test_existing_log_file_is_rewritten_without_secrets(self):
        with tempfile.TemporaryDirectory() as work:
            log = Path(work) / "bot.log"
            log.write_text(f"DISCORD_TOKEN={TOKEN}\n", encoding="utf-8")
            bot = pm.BotProcess("RedactBot", work)
            bot.log_path = log
            bot._sanitize_log_file()
            self.assertNotIn(TOKEN, log.read_text(encoding="utf-8"))

    def test_bots_json_rewritten_without_secret_tail(self):
        with tempfile.TemporaryDirectory() as work:
            config = Path(work) / "bots.json"
            config.write_text(json.dumps([{
                "name": "OldBot",
                "project_dir": work,
                "last_crash": {"reason": "crash", "signal": TOKEN,
                               "tail": f"key={OPENAI}"},
            }]), encoding="utf-8")
            pm.ProcessManager(config_file=str(config))
            stored = config.read_text(encoding="utf-8")
            self.assertNotIn(TOKEN, stored)
            self.assertNotIn(OPENAI, stored)
            backup = Path(str(config) + ".bak")
            if backup.exists():
                self.assertNotIn(TOKEN, backup.read_text(encoding="utf-8"))


class UpdateLogRedactionTests(unittest.TestCase):
    def test_update_log_line_is_redacted(self):
        line = f"Bearer {TOKEN} sk-{OPENAI[3:]}"
        cleaned = updater._redact(line)
        self.assertNotIn(TOKEN, cleaned)
        self.assertNotIn(OPENAI, cleaned)


if __name__ == "__main__":
    unittest.main()
