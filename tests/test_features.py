"""Tests for the new reliability and safety features."""

import hashlib
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app_config
import auth
import process_manager as pm
import updater


class _Resp:
    def __init__(self, status=200, text="", payload=None):
        self.status_code = status
        self.text = text
        self._payload = payload

    def json(self):
        return self._payload if self._payload is not None else {}


class PasswordBreachTests(unittest.TestCase):
    def test_matching_suffix_returns_count(self):
        password = "correct horse battery staple"
        digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
        body = f"{digest[5:]}:7\r\nAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:1\r\n"
        with mock.patch.object(auth, "http_request",
                               return_value=_Resp(200, text=body)):
            self.assertEqual(auth.pwned_password_count(password), 7)

    def test_network_failure_fails_open(self):
        with mock.patch.object(auth, "http_request",
                               side_effect=RuntimeError("offline")):
            self.assertEqual(auth.pwned_password_count("whatever"), 0)

    def test_unknown_suffix_returns_zero(self):
        with mock.patch.object(auth, "http_request",
                               return_value=_Resp(200, text="AAAA:3\r\n")):
            self.assertEqual(auth.pwned_password_count("unique-password"), 0)


class DiscordInviteTests(unittest.TestCase):
    def test_invite_url_has_client_scope_and_permissions(self):
        url = app_config.build_discord_invite_url(
            "123456789012345678", 2048 | 16384)
        parsed = urllib.parse.urlparse(url)
        params = urllib.parse.parse_qs(parsed.query)
        self.assertEqual(parsed.netloc, "discord.com")
        self.assertEqual(parsed.path, "/oauth2/authorize")
        self.assertEqual(params["client_id"], ["123456789012345678"])
        self.assertEqual(params["permissions"], [str(2048 | 16384)])
        self.assertIn("bot", params["scope"][0])
        self.assertIn("applications.commands", params["scope"][0])

    def test_invite_url_rejects_invalid_client_id(self):
        with self.assertRaises(ValueError):
            app_config.build_discord_invite_url("not-a-snowflake", 0)

    def test_bot_identity_reads_id_and_name(self):
        with mock.patch.object(
                app_config, "http_request",
                return_value=_Resp(200, payload={"id": "123",
                                                 "username": "TestBot"})):
            info = app_config.discord_bot_identity("token")
        self.assertEqual(info["id"], "123")
        self.assertEqual(info["username"], "TestBot")

    def test_bot_identity_rejects_bad_token(self):
        with mock.patch.object(app_config, "http_request",
                               return_value=_Resp(401)):
            with self.assertRaises(RuntimeError):
                app_config.discord_bot_identity("bad")


class UpdateMarkerTests(unittest.TestCase):
    def test_pending_is_cleared_only_after_ok(self):
        with tempfile.TemporaryDirectory() as work:
            pending = Path(work) / "update.pending"
            ok = Path(work) / "update_ok.marker"
            with mock.patch.object(app_config, "UPDATE_PENDING", pending), \
                    mock.patch.object(app_config, "UPDATE_OK", ok):
                self.assertFalse(app_config.mark_update_ok())
                app_config.begin_update_pending("v1.6.0")
                self.assertTrue(pending.exists())
                self.assertTrue(app_config.mark_update_ok())
                self.assertTrue(ok.exists())
                self.assertFalse(pending.exists())


class ReleaseChannelTests(unittest.TestCase):
    def test_beta_uses_releases_list(self):
        payload = [{"tag_name": "v1.6.0-beta", "published_at": "2026-02-01"}]
        with mock.patch.object(updater, "get_setting", return_value="beta"), \
                mock.patch.object(updater, "http_request",
                                  return_value=_Resp(200, payload=payload)) as call:
            response, data = updater.Updater()._fetch_release()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["tag_name"], "v1.6.0-beta")
        self.assertIn("/releases?", call.call_args[0][1])

    def test_stable_uses_latest(self):
        payload = {"tag_name": "v1.5.1"}
        with mock.patch.object(updater, "get_setting", return_value="stable"), \
                mock.patch.object(updater, "http_request",
                                  return_value=_Resp(200, payload=payload)) as call:
            _, data = updater.Updater()._fetch_release()
        self.assertEqual(data["tag_name"], "v1.5.1")
        self.assertTrue(call.call_args[0][1].endswith("/releases/latest"))


class AutoBackupTests(unittest.TestCase):
    def test_import_bots_creates_backup(self):
        with tempfile.TemporaryDirectory() as work:
            config = Path(work) / "bots.json"
            manager = pm.ProcessManager(config_file=str(config))
            source = Path(work) / "import.json"
            source.write_text("[]", encoding="utf-8")
            with mock.patch.object(pm, "BACKUP_DIR", Path(work) / "backups"):
                manager.import_bots(str(source), replace=True)
                backups = list((Path(work) / "backups").glob("pre-import-*.json"))
            self.assertTrue(backups)


class ConsoleGuardTests(unittest.TestCase):
    def test_dangerous_commands_are_detected(self):
        import botforge
        self.assertTrue(botforge._is_dangerous_command("del /s /q C:\\"))
        self.assertTrue(botforge._is_dangerous_command("format D:"))
        self.assertTrue(botforge._is_dangerous_command("taskkill /f /im node.exe"))
        self.assertFalse(botforge._is_dangerous_command("python --version"))


if __name__ == "__main__":
    unittest.main()
