"""Testy nových nástrojov: notifikácie, trezor, outbox, testy, telemetria."""

import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import bot_history
import crash_advisor
import i18n
import fixes
import notify
import outbox
import security_audit
import smoke_test
import telemetry
import token_vault


class TempFileMixin(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.root = Path(self._dir.name)

    def path(self, name):
        return self.root / name


# ---------- BOT HISTORY ----------
class BotHistoryChartTest(TempFileMixin):
    def setUp(self):
        super().setUp()
        self._old_file = bot_history.HISTORY_FILE
        bot_history.HISTORY_FILE = self.path("history.json")
        self.addCleanup(self._restore)

    def _restore(self):
        bot_history.HISTORY_FILE = self._old_file

    def test_daily_splits_uptime_by_day(self):
        today = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        start = (today - timedelta(days=1)).replace(hour=22)
        crash = today.replace(hour=2)
        bot_history.record("b", "start", at=start)
        bot_history.record("b", "crash", at=crash)
        rows = bot_history.daily("b", days=3, now=today)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[-1]["date"], today.date().isoformat())
        total = sum(row["uptime"] for row in rows)
        self.assertAlmostEqual(total, 4 * 3600, delta=1)
        self.assertEqual(rows[-1]["crashes"], 1)
        self.assertEqual(rows[0]["uptime"], 0)

    def test_daily_empty_history(self):
        rows = bot_history.daily("nic", days=7)
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(row["uptime"] == 0 for row in rows))

    def test_export_csv(self):
        now = datetime.now()
        bot_history.record("b", "start", "prvý", at=now - timedelta(hours=2))
        bot_history.record("b", "stop", at=now - timedelta(hours=1))
        target = self.path("historia.csv")
        count = bot_history.export_csv(str(target), "b")
        self.assertEqual(count, 2)
        text = target.read_text(encoding="utf-8-sig")
        lines = text.strip().splitlines()
        self.assertEqual(lines[0].split(",")[:4], ["bot", "at", "kind", "message"])
        self.assertIn("prvý", text)


# ---------- NOTIFY ----------
class NotifyTest(unittest.TestCase):
    def setUp(self):
        notify.reset_throttle()
        self._old_get = notify.get_setting
        self._settings = {"notify_desktop": True, "notify_events": "crash,restart",
                          "notify_webhook": ""}
        notify.get_setting = lambda key, default=None: self._settings.get(key, default)
        self.addCleanup(self._restore)

    def _restore(self):
        notify.get_setting = self._old_get
        notify.reset_throttle()

    def test_event_filter(self):
        self.assertTrue(notify.event_enabled("crash"))
        self.assertFalse(notify.event_enabled("ticket"))

    def test_toast_script_escapes(self):
        script = notify.toast_script("A <b>", "x & y")
        self.assertIn("&lt;b&gt;", script)
        self.assertIn("&amp;", script)
        self.assertNotIn("CreateToastNotifier('A <b>", script)

    def test_throttle_blocks_repeat(self):
        calls = []
        notify.desktop_enabled = lambda: True
        notify.desktop = lambda title, message: (calls.append(message), (True, ""))[1]
        first = notify.notify("crash", "T", "spadol", key="bot", block=True)
        second = notify.notify("crash", "T", "spadol", key="bot", block=True)
        self.assertTrue(first["sent"])
        self.assertEqual(second.get("reason"), "throttled")
        self.assertEqual(len(calls), 1)

    def test_disabled_event_is_skipped(self):
        result = notify.notify("ticket", "T", "m", block=True)
        self.assertFalse(result["sent"])
        self.assertEqual(result["reason"], "disabled")

    def test_webhook_requires_https(self):
        notify.webhook_url = lambda: "http://example.test/hook"
        ok, message = notify.webhook("test")
        self.assertFalse(ok)
        self.assertIn("https", message)

    def test_send_test_reports_channels(self):
        notify.desktop_enabled = lambda: True
        notify.desktop = lambda title, message: (True, "")
        notify.webhook_url = lambda: ""
        result = notify.send_test()
        self.assertTrue(result["desktop"])
        self.assertIsNone(result["webhook"])


# ---------- OUTBOX ----------
class OutboxTest(TempFileMixin):
    def setUp(self):
        super().setUp()
        self._old = outbox.OUTBOX_FILE
        outbox.OUTBOX_FILE = self.path("outbox.json")
        self.addCleanup(self._restore)

    def _restore(self):
        outbox.OUTBOX_FILE = self._old

    def test_enqueue_and_count(self):
        outbox.enqueue("ticket_message", {"ticket": "t1", "body": "ahoj"},
                       label="t1")
        self.assertEqual(outbox.count(), 1)
        rows = outbox.items()
        self.assertEqual(rows[0]["kind"], "ticket_message")
        self.assertIn(i18n.tr("Odpoveď v tickete"), outbox.describe(rows[0]))

    def test_flush_sends_and_removes(self):
        outbox.enqueue("ticket_message", {"ticket": "t1", "body": "a"})
        outbox.enqueue("ticket_message", {"ticket": "t1", "body": "b"})
        sent = []
        result = outbox.flush({"ticket_message": lambda payload: sent.append(payload)})
        self.assertEqual(result["sent"], 2)
        self.assertEqual(result["remaining"], 0)
        self.assertEqual(len(sent), 2)

    def test_flush_keeps_failed_item(self):
        item = outbox.enqueue("ticket_message", {"ticket": "t1"})

        def boom(_payload):
            raise RuntimeError("offline")

        result = outbox.flush({"ticket_message": boom})
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["remaining"], 1)
        self.assertEqual(outbox.items()[0]["attempts"], 1)
        self.assertIn("offline", outbox.items()[0]["last_error"])
        self.assertTrue(outbox.remove(item["id"]))
        self.assertEqual(outbox.count(), 0)

    def test_unknown_kind_is_kept(self):
        outbox.enqueue("ticket", {"subject": "x"})
        result = outbox.flush({"ticket_message": lambda payload: None})
        self.assertEqual(result["remaining"], 1)


# ---------- TOKEN VAULT ----------
class TokenVaultTest(TempFileMixin):
    def setUp(self):
        super().setUp()
        self._old_file = token_vault.VAULT_FILE
        token_vault.VAULT_FILE = self.path("vault.json")
        self._old_protect = token_vault.secure_store.protect
        self._old_unprotect = token_vault.secure_store.unprotect
        token_vault.secure_store.protect = lambda value: "enc:" + value
        token_vault.secure_store.unprotect = lambda value: value[4:]
        self.addCleanup(self._restore)
        self.project = self.root / "proj"
        self.project.mkdir()

    def _restore(self):
        token_vault.VAULT_FILE = self._old_file
        token_vault.secure_store.protect = self._old_protect
        token_vault.secure_store.unprotect = self._old_unprotect

    def _env(self, text):
        (self.project / ".env").write_text(text, encoding="utf-8")

    def test_move_and_restore(self):
        self._env("DISCORD_TOKEN=real-token\nPREFIX=!\n")
        moved, error = token_vault.move_from_env("bot", str(self.project))
        self.assertEqual(error, "")
        self.assertEqual(moved, ["DISCORD_TOKEN"])
        env_text = (self.project / ".env").read_text(encoding="utf-8")
        self.assertIn("DISCORD_TOKEN=***", env_text)
        self.assertIn("PREFIX=!", env_text)
        self.assertEqual(token_vault.env_for("bot"),
                         {"DISCORD_TOKEN": "real-token"})

        restored, error = token_vault.restore_to_env("bot", str(self.project))
        self.assertEqual(error, "")
        self.assertEqual(restored, ["DISCORD_TOKEN"])
        self.assertIn("DISCORD_TOKEN=real-token",
                      (self.project / ".env").read_text(encoding="utf-8"))
        self.assertEqual(token_vault.env_for("bot"), {})

    def test_move_without_env(self):
        moved, error = token_vault.move_from_env("bot", str(self.project))
        self.assertEqual(moved, [])
        self.assertIn(".env", error)

    def test_placeholder_is_not_moved(self):
        self._env("DISCORD_TOKEN=***\n")
        moved, error = token_vault.move_from_env("bot", str(self.project))
        self.assertEqual(moved, [])
        self.assertTrue(error)

    def test_remove_bot(self):
        token_vault.set_secret("bot", "DISCORD_TOKEN", "abc")
        self.assertEqual(token_vault.keys("bot"), ["DISCORD_TOKEN"])
        self.assertTrue(token_vault.remove_bot("bot"))
        self.assertEqual(token_vault.keys("bot"), [])


# ---------- FIXES ----------
class FixesTest(TempFileMixin):
    def test_actions_for_checks(self):
        self.assertEqual(
            fixes.action_for_check({"id": "deps", "status": "warn"})["kind"],
            "install_deps")
        self.assertEqual(
            fixes.action_for_check({"id": "intents", "status": "fail"})["kind"],
            "open_url")
        self.assertIsNone(fixes.action_for_check({"id": "dir", "status": "ok"}))

    def test_diagnosis_action_installs_package(self):
        action = fixes.action_for_diagnosis(
            {"code": "module", "title": "Chýba Python modul: discord.py"})
        self.assertEqual(action["kind"], "pip_install")
        self.assertEqual(action["package"], "discord.py")

    def test_create_env_from_example(self):
        (self.root / ".env.example").write_text("DISCORD_TOKEN=\n",
                                                encoding="utf-8")
        ok, message = fixes.create_env(str(self.root))
        self.assertTrue(ok)
        self.assertTrue((self.root / ".env").exists())
        self.assertEqual(fixes.create_env(str(self.root))[1],
                         i18n.tr(".env už existuje."))

    def test_run_rejects_bad_url(self):
        ok, message = fixes.run({"kind": "open_url", "url": "file:///x"},
                                str(self.root))
        self.assertFalse(ok)
        self.assertEqual(message, i18n.tr("Neplatná adresa."))

    def test_run_unknown_action(self):
        ok, _message = fixes.run({"kind": "nonsense"}, str(self.root))
        self.assertFalse(ok)


# ---------- SMOKE TEST ----------
class SmokeTest(TempFileMixin):
    def test_good_bot_passes(self):
        (self.root / "bot.py").write_text(
            "import os\n\nif __name__ == '__main__':\n    raise SystemExit(0)\n",
            encoding="utf-8")
        result = smoke_test.run(str(self.root), "bot.py", timeout=25)
        self.assertTrue(result["ok"], result.get("output"))
        self.assertEqual(result["mode"], "python")

    def test_missing_module_fails(self):
        (self.root / "bot.py").write_text(
            "import definitely_missing_module_xyz\n", encoding="utf-8")
        result = smoke_test.run(str(self.root), "bot.py", timeout=25)
        self.assertFalse(result["ok"])
        self.assertIn("definitely_missing_module_xyz", result["output"])

    def test_syntax_error_fails(self):
        (self.root / "bot.py").write_text("def broken(:\n", encoding="utf-8")
        result = smoke_test.run(str(self.root), "bot.py", timeout=25)
        self.assertFalse(result["ok"])

    def test_missing_dir(self):
        result = smoke_test.run(str(self.root / "nic"), "bot.py")
        self.assertFalse(result["ok"])


# ---------- SECURITY AUDIT ----------
class SecurityAuditTest(unittest.TestCase):
    def test_parse_output_rows(self):
        payload = {
            "dependencies": [
                {"name": "requests", "version": "2.0.0", "vulns": [
                    {"id": "CVE-2024-0001", "fix_versions": ["2.32.0"],
                     "description": "x"}]},
                {"name": "flask", "version": "1.0", "vulns": []},
            ]
        }
        rows, error = security_audit.parse_output(json.dumps(payload))
        self.assertEqual(error, "")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "requests")
        self.assertEqual(rows[0]["fix"], "2.32.0")
        self.assertIn("requests", security_audit.fix_hint(rows[0]))

    def test_parse_output_bad_json(self):
        rows, error = security_audit.parse_output("pip-audit: error")
        self.assertEqual(rows, [])
        self.assertTrue(error)

    def test_requirements_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = security_audit.run(tmp)
        self.assertFalse(result["ok"])
        self.assertIn("requirements.txt", result["message"])


# ---------- TELEMETRY ----------
class TelemetryTest(unittest.TestCase):
    def setUp(self):
        self._old_events = telemetry.bot_history.events
        self._old_bots = telemetry._bots_count
        self._old_enabled = telemetry.enabled
        self._old_id = telemetry.install_id
        telemetry.bot_history.events = lambda limit=100000: [
            {"bot": "x", "at": datetime.now().isoformat(), "kind": "start"},
            {"bot": "x", "at": datetime.now().isoformat(), "kind": "crash"},
            {"bot": "x", "at": (datetime.now() - timedelta(days=40)).isoformat(),
             "kind": "crash"},
        ]
        telemetry._bots_count = lambda: (3, 1)
        telemetry.install_id = lambda: "abc12345"
        self.addCleanup(self._restore)

    def _restore(self):
        telemetry.bot_history.events = self._old_events
        telemetry._bots_count = self._old_bots
        telemetry.enabled = self._old_enabled
        telemetry.install_id = self._old_id

    def test_collect_is_anonymous(self):
        data = telemetry.collect()
        self.assertEqual(data["bots"], 3)
        self.assertEqual(data["crashes_30d"], 1)
        self.assertEqual(data["install"], "abc12345")
        self.assertNotIn("email", json.dumps(data).lower())
        self.assertNotIn("x", [data["bots"]])

    def test_send_requires_consent(self):
        telemetry.enabled = lambda: False
        ok, message = telemetry.send()
        self.assertFalse(ok)
        self.assertEqual(message, i18n.tr("Telemetria je vypnutá."))

    def test_send_requires_server(self):
        telemetry.enabled = lambda: True
        old = telemetry.admin_cloud.configured
        telemetry.admin_cloud.configured = lambda: False
        try:
            ok, message = telemetry.send()
        finally:
            telemetry.admin_cloud.configured = old
        self.assertFalse(ok)
        self.assertIn("server", message.lower())


# ---------- CRASH ADVISOR ----------
class CrashAdvisorTest(unittest.TestCase):
    def test_advise_uses_diagnosis_and_ai(self):
        old_chat = crash_advisor.ai_client.chat
        old_tail = crash_advisor.log_tail
        crash_advisor.log_tail = lambda bot, lines=60: (
            "discord.errors.LoginFailure: Improper token has been passed.")
        crash_advisor.ai_client.chat = lambda messages, timeout=90: (
            "Token je neplatný. Skontroluj DISCORD_TOKEN.")
        try:
            result = crash_advisor.advise("bot", ".", "bot.py")
        finally:
            crash_advisor.ai_client.chat = old_chat
            crash_advisor.log_tail = old_tail
        self.assertTrue(result["ok"])
        self.assertEqual(result["known"]["code"], "token")
        self.assertIn("DISCORD_TOKEN", result["explanation"])

    def test_advise_reports_ai_error(self):
        old_chat = crash_advisor.ai_client.chat
        old_tail = crash_advisor.log_tail
        crash_advisor.log_tail = lambda bot, lines=60: "Traceback"
        crash_advisor.ai_client.chat = lambda messages, timeout=90: (
            _ for _ in ()).throw(RuntimeError("Chýba AI token."))
        try:
            result = crash_advisor.advise("bot", ".", "bot.py")
        finally:
            crash_advisor.ai_client.chat = old_chat
            crash_advisor.log_tail = old_tail
        self.assertFalse(result["ok"])
        self.assertIn("AI token", result["error"])

    def test_tail_is_redacted(self):
        old = crash_advisor.diagnostics.redact
        crash_advisor.diagnostics.redact = lambda text: text.replace(
            "secret", "***")
        try:
            tail = crash_advisor.tail_from_text("a\nsecret\nb", lines=2)
        finally:
            crash_advisor.diagnostics.redact = old
        self.assertIn("secret", tail)


if __name__ == "__main__":
    unittest.main()
