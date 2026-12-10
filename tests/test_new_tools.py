"""Tests for the new local tools: export, secret scan, history, crashes."""

import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import bot_export
import crash_overview
import project_write
import quick_replies
import rollback
import secret_scan

# Fake Discord token, built from parts so no full token appears in this file
# (GitHub push protection blocks real-looking tokens in commits).
FAKE_TOKEN_ID = "MTAxMjM0NTY3ODkw" + "MTIzNDU2"
FAKE_DISCORD_TOKEN = FAKE_TOKEN_ID + ".GaBcDe." + "fGhIjKlMnOpQrStUvWxYz0123456789"


class SecretScanTests(unittest.TestCase):
    def test_discord_token_is_found(self):
        text = "TOKEN = '" + FAKE_DISCORD_TOKEN + "'"
        found = secret_scan.scan_text(text, "bot.py")
        self.assertTrue(found)
        self.assertEqual(found[0]["kind"], "discord")

    def test_assignment_is_found(self):
        found = secret_scan.scan_text("password = 'super-secret'\n", "a.py")
        self.assertEqual(found[0]["kind"], "password")

    def test_env_lookup_is_not_secret(self):
        found = secret_scan.scan_text('token = os.getenv("DISCORD_TOKEN")\n')
        self.assertEqual(found, [])

    def test_redaction_hides_value(self):
        text = "password = 'super-secret'\n"
        out = secret_scan.redact_text(text)
        self.assertNotIn("super-secret", out)
        self.assertIn("***", out)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.bot = self.base / "MyBot"
        self.bot.mkdir()
        (self.bot / "bot.py").write_text(
            "TOKEN = '" + FAKE_DISCORD_TOKEN + "'\n",
            encoding="utf-8")
        (self.bot / ".env").write_text("DISCORD_TOKEN=abc\n", encoding="utf-8")
        (self.bot / "cogs").mkdir()
        (self.bot / "cogs" / "mod.py").write_text("x = 1\n", encoding="utf-8")
        (self.bot / "__pycache__").mkdir()
        (self.bot / "__pycache__" / "x.pyc").write_bytes(b"x")

    def tearDown(self):
        self._tmp.cleanup()

    def test_zip_keeps_code_and_drops_env(self):
        target = self.base / "out.zip"
        result = bot_export.export_zip(str(self.bot), str(target), "MyBot")
        self.assertEqual(result["main_script"], "bot.py")
        self.assertTrue(result["env_skipped"])
        with zipfile.ZipFile(target) as archive:
            names = set(archive.namelist())
            self.assertIn("bot.py", names)
            self.assertIn("cogs/mod.py", names)
            self.assertIn("bot.json", names)
            self.assertNotIn(".env", names)
            self.assertFalse(any(name.startswith("__pycache__")
                                 for name in names))
            body = archive.read("bot.py").decode("utf-8")
            self.assertNotIn(FAKE_TOKEN_ID, body)
            meta = json.loads(archive.read("bot.json").decode("utf-8"))
            self.assertEqual(meta["name"], "MyBot")

    def test_export_reports_secrets(self):
        target = self.base / "out.zip"
        result = bot_export.export_zip(str(self.bot), str(target))
        self.assertGreaterEqual(result["secrets"], 1)

    def test_exported_zip_can_be_imported(self):
        import bot_import
        target = self.base / "out.zip"
        bot_export.export_zip(str(self.bot), str(target), "MyBot")
        dest = self.base / "bots"
        result = bot_import.import_bot(str(target), str(dest), "MyBot")
        self.assertEqual(result["main_script"], "bot.py")
        self.assertTrue((dest / "MyBot" / "bot.py").is_file())


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.snap = self.base / "snapshots"
        self._patch = mock.patch.object(project_write, "SNAPSHOT_DIR", self.snap)
        self._patch.start()
        self.root = self.base / "Bot"
        self.root.mkdir()
        (self.root / "bot.py").write_text("v1\n", encoding="utf-8")

    def tearDown(self):
        self._patch.stop()
        self._tmp.cleanup()

    def test_restore_selected_snapshot(self):
        project_write.apply_to_root(str(self.root), "Bot",
                                    {"bot.py": "v2\n"})
        (self.root / "bot.py").write_text("v3\n", encoding="utf-8")
        rows = project_write.list_snapshots("Bot")
        self.assertEqual(len(rows), 1)
        diff = project_write.snapshot_diff(rows[0]["path"])
        self.assertIn("v1", diff)
        self.assertIn("v3", diff)
        project_write.restore_snapshot(rows[0]["path"])
        self.assertEqual((self.root / "bot.py").read_text(encoding="utf-8"),
                         "v1\n")

    def test_new_file_is_removed_on_restore(self):
        project_write.apply_to_root(str(self.root), "Bot",
                                    {"bot.py": "v1\n", "new.py": "x\n"})
        rows = project_write.list_snapshots("Bot")
        project_write.restore_snapshot(rows[0]["path"])
        self.assertFalse((self.root / "new.py").exists())


class CrashOverviewTests(unittest.TestCase):
    def test_summary_reads_history(self):
        events = {
            "BotA": [
                {"bot": "BotA", "kind": "crash", "message": "ModuleNotFoundError",
                 "at": "2026-12-08T10:00:00"},
                {"bot": "BotA", "kind": "crash", "message": "ModuleNotFoundError",
                 "at": "2026-12-08T11:00:00"},
                {"bot": "BotA", "kind": "start", "message": "",
                 "at": "2026-12-08T09:00:00"},
            ],
            "BotB": [
                {"bot": "BotB", "kind": "crash", "message": "old",
                 "at": "2026-01-01T10:00:00"},
            ],
        }
        from datetime import datetime
        with mock.patch.object(crash_overview.bot_history, "load_all",
                               return_value=events):
            rows = crash_overview.summary(7, now=datetime(2026, 12, 9, 12, 0))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["bot"], "BotA")
        self.assertEqual(rows[0]["crashes"], 2)
        self.assertEqual(rows[0]["reason"], "ModuleNotFoundError")
        self.assertEqual(crash_overview.total_crashes(rows), 2)


class QuickRepliesTests(unittest.TestCase):
    def test_add_and_remove(self):
        store = {}
        with mock.patch.object(quick_replies, "get_setting",
                               side_effect=lambda key, default=None:
                               store.get(key)), \
                mock.patch.object(quick_replies, "save_setting",
                                  side_effect=lambda key, value:
                                  store.update({key: value})):
            quick_replies.add("Pozdrav", "Ahoj, ako môžem pomôcť?")
            rows = quick_replies.load()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["title"], "Pozdrav")
            quick_replies.remove(0)
            self.assertEqual(quick_replies.load(), [])

    def test_empty_text_is_rejected(self):
        with self.assertRaises(ValueError):
            quick_replies.add("", "   ")


class RollbackTests(unittest.TestCase):
    def test_no_meta_means_not_available(self):
        with mock.patch.object(rollback, "META_FILE",
                               Path(tempfile.gettempdir()) / "nope-rollback.json"):
            self.assertFalse(rollback.available())
            self.assertEqual(rollback.version(), "")

    def test_meta_without_backup_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            meta = Path(folder) / "rollback.json"
            meta.write_text(json.dumps({"version": "v1.7.0",
                                        "backup": str(Path(folder) / "x.bak")}),
                            encoding="utf-8")
            with mock.patch.object(rollback, "META_FILE", meta):
                self.assertFalse(rollback.available())


class CloudBackupTests(unittest.TestCase):
    class _Response:
        def __init__(self, status=200, payload=None, content=b""):
            self.status_code = status
            self._payload = payload or {}
            self.content = content

        def json(self):
            return self._payload

    def _client(self):
        client = mock.Mock()
        client.id_token = "token"
        client.local_id = "uid1"
        return client

    def test_upload_uses_user_folder(self):
        import cloud_backup
        calls = {}

        def fake_request(method, url, **kwargs):
            calls["method"] = method
            calls["url"] = url
            calls["params"] = kwargs.get("params")
            calls["data"] = kwargs.get("data")
            return self._Response(200)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "z.bfpack"
            path.write_bytes(b"data")
            with mock.patch.object(cloud_backup, "_ready",
                                   return_value=(self._client(), "uid1")), \
                    mock.patch.object(cloud_backup, "http_request",
                                      side_effect=fake_request):
                result = cloud_backup.upload(str(path))
        self.assertEqual(result["name"], "backups/uid1/z.bfpack")
        self.assertEqual(calls["params"]["name"], "backups/uid1/z.bfpack")
        self.assertEqual(calls["method"], "POST")

    def test_foreign_backup_path_is_rejected(self):
        import cloud_backup
        with mock.patch.object(cloud_backup, "_ready",
                               return_value=(self._client(), "uid1")):
            with self.assertRaises(RuntimeError):
                cloud_backup.download("backups/other/z.bfpack", "x")

    def test_list_filters_bfpack(self):
        import cloud_backup
        payload = {"items": [
            {"name": "backups/uid1/a.bfpack", "size": 10,
             "updated": "2026-12-09T10:00:00"},
            {"name": "backups/uid1/note.txt", "size": 3,
             "updated": "2026-12-09T09:00:00"},
        ]}
        with mock.patch.object(cloud_backup, "_ready",
                               return_value=(self._client(), "uid1")), \
                mock.patch.object(cloud_backup, "http_request",
                                  return_value=self._Response(200, payload)):
            rows = cloud_backup.list_backups()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["file"], "a.bfpack")


if __name__ == "__main__":
    unittest.main()
