"""Unit tests for the modules that do not need a Tk window.

Run with:  python -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import backup
import diagnose
import diagnostics
import preflight
import tickets


class RedactTests(unittest.TestCase):
    def test_discord_token_is_redacted(self):
        text = "DISCORD_TOKEN=MTIzNDU2Nzg5MDEyMzQ1Njc4.abcdef.ghijklmnopqrstuvwxyz012345"
        self.assertNotIn("MTIzNDU2Nzg5MDEyMzQ1Njc4", diagnostics.redact(text))
        self.assertIn("***", diagnostics.redact(text))

    def test_openai_key_is_redacted(self):
        text = "Authorization: Bearer sk-abcdefghijklmnopqrstuvwxyz012345"
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz012345",
                         diagnostics.redact(text))

    def test_json_secret_is_redacted(self):
        text = '{"api_key": "super-secret-value"}'
        self.assertNotIn("super-secret-value", diagnostics.redact(text))


class DiagnoseTests(unittest.TestCase):
    def test_missing_module(self):
        result = diagnose.analyze("ModuleNotFoundError: No module named 'discord'")
        self.assertEqual(result["code"], "module")
        self.assertIn("discord.py", result["hint"] + result["title"])

    def test_invalid_token(self):
        result = diagnose.analyze("discord.errors.LoginFailure: Improper token has been passed.")
        self.assertEqual(result["code"], "token")

    def test_empty_log(self):
        self.assertIsNone(diagnose.analyze(""))


class PreflightTests(unittest.TestCase):
    def test_summary_picks_worst_status(self):
        self.assertEqual(preflight.summary([{"status": "ok"}, {"status": "warn"}]), "warn")
        self.assertEqual(
            preflight.summary([{"status": "ok"}, {"status": "warn"}, {"status": "fail"}]),
            "fail")
        self.assertEqual(preflight.summary([{"status": "ok"}]), "ok")


class TicketEncodingTests(unittest.TestCase):
    def test_roundtrip(self):
        data = {"subject": "Help", "message_count": 3, "is_staff": False}
        decoded = tickets._decode(tickets._encode(data))
        self.assertEqual(decoded["subject"], "Help")
        self.assertEqual(decoded["message_count"], 3)
        self.assertIs(decoded["is_staff"], False)

    def test_unknown_category_falls_back(self):
        self.assertEqual(tickets.normalize_category("nonsense"), tickets.DEFAULT_CATEGORY)


class BackupTests(unittest.TestCase):
    def test_export_and_restore_roundtrip(self):
        with tempfile.TemporaryDirectory() as work:
            project = os.path.join(work, "MyBot")
            os.makedirs(project)
            with open(os.path.join(project, "bot.py"), "w", encoding="utf-8") as fh:
                fh.write("print('hi')\n")
            with open(os.path.join(project, ".env"), "w", encoding="utf-8") as fh:
                fh.write("DISCORD_TOKEN=secret\n")

            package = os.path.join(work, "backup.bfpack")
            bots = [{"name": "MyBot", "project_dir": project,
                     "main_script": "bot.py", "auto_restart": True}]
            count, manifest = backup.export_package(package, bots, "pass123")
            self.assertEqual(count, 1)
            self.assertEqual(manifest["format"], backup.FORMAT)
            self.assertTrue(backup.is_encrypted(package))

            with self.assertRaises(ValueError):
                backup.read_package(package, "wrong-password")

            manifest2 = backup.read_package(package, "pass123")
            self.assertEqual(manifest2["bots"][0]["name"], "MyBot")

            target = os.path.join(work, "restored")
            restored = backup.restore_package(package, target, "pass123")
            self.assertEqual(len(restored), 1)
            self.assertTrue(os.path.exists(
                os.path.join(target, "MyBot", "bot.py")))


class JsonHelperTests(unittest.TestCase):
    def test_manifest_is_valid_json(self):
        payload = {"a": 1, "b": [1, 2, 3]}
        self.assertEqual(json.loads(json.dumps(payload)), payload)


if __name__ == "__main__":
    unittest.main()
