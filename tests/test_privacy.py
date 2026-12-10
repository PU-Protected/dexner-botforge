"""Tests for account and user-data deletion."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import auth
import privacy


class _Resp:
    def __init__(self, status=200, text="", payload=None):
        self.status_code = status
        self.text = text
        self._payload = payload

    def json(self):
        return self._payload if self._payload is not None else {}


class DeleteAccountTests(unittest.TestCase):
    def test_requires_token(self):
        client = auth.FirebaseAuth()
        ok, message = client.delete_account()
        self.assertFalse(ok)
        self.assertTrue(message)

    def test_posts_id_token_and_clears_session(self):
        client = auth.FirebaseAuth()
        client.id_token = "tok"
        client.refresh_token = "refresh"
        with mock.patch.object(auth, "http_request",
                               return_value=_Resp(200)) as request:
            ok, _ = client.delete_account()

        self.assertTrue(ok)
        self.assertIn("accounts:delete", request.call_args.args[1])
        self.assertEqual(request.call_args.kwargs["json"], {"idToken": "tok"})
        self.assertIsNone(client.id_token)
        self.assertIsNone(client.refresh_token)

    def test_reauthenticate_replaces_token(self):
        client = auth.FirebaseAuth()
        client.email = "user@example.com"
        payload = {"idToken": "fresh", "localId": "uid1",
                   "email": client.email, "refreshToken": "r2"}
        with mock.patch.object(auth, "http_request",
                               return_value=_Resp(200, payload=payload)), \
                mock.patch.object(auth, "_load_security",
                                  return_value={"fails": {}}), \
                mock.patch.object(auth, "_save_security"):
            ok, _ = client.reauthenticate("secret123")

        self.assertTrue(ok)
        self.assertEqual(client.id_token, "fresh")
        self.assertEqual(client.local_id, "uid1")

    def test_reauthenticate_rejects_wrong_password(self):
        client = auth.FirebaseAuth()
        client.email = "user@example.com"
        payload = {"error": {"message": "INVALID_LOGIN_CREDENTIALS"}}
        with mock.patch.object(auth, "http_request",
                               return_value=_Resp(400, payload=payload)), \
                mock.patch.object(auth.FirebaseAuth, "_record_failure",
                                  return_value=0):
            ok, message = client.reauthenticate("wrong")

        self.assertFalse(ok)
        self.assertTrue(message)


class CloudDataTests(unittest.TestCase):
    def _responder(self, method, url, **kwargs):
        if url.endswith(":runQuery"):
            collection = kwargs["json"]["structuredQuery"]["from"][0]["collectionId"]
            if collection == "tickets":
                return _Resp(200, text="[]", payload=[{
                    "document": {"name": "projects/p/databases/(default)/documents/"
                                         "tickets/t1"}}])
            return _Resp(200, text="[]", payload=[{
                "document": {"name": "projects/p/databases/(default)/documents/"
                                     "tickets/t1/messages/m1"}}])
        return _Resp(200, text="{}")

    def test_deletes_messages_before_ticket_and_profile(self):
        with mock.patch.object(privacy, "http_request",
                               side_effect=self._responder) as request:
            stats = privacy.delete_cloud_data(
                "tok", "User@Example.com", "uid1", "admin")

        self.assertEqual(stats["tickets"], 1)
        self.assertEqual(stats["messages"], 1)
        self.assertTrue(stats["profile"])
        self.assertTrue(stats["admin"])

        calls = [(call.args[0], call.args[1]) for call in request.call_args_list]
        deleted = [url for method, url in calls if method == "DELETE"]
        self.assertTrue(any("/tickets/t1/messages/m1" in url for url in deleted))
        self.assertTrue(any(url.endswith("/tickets/t1") for url in deleted))
        self.assertTrue(any("/users/uid1" in url for url in deleted))
        self.assertTrue(any("/admins/user%40example.com" in url for url in deleted))

        message_at = next(i for i, url in enumerate(deleted)
                          if "messages/m1" in url)
        ticket_at = next(i for i, url in enumerate(deleted)
                         if url.endswith("/tickets/t1"))
        self.assertLess(message_at, ticket_at)

    def test_permission_denied_is_readable(self):
        payload = {"error": {"message": "Missing or insufficient permissions.",
                             "status": "PERMISSION_DENIED"}}
        with mock.patch.object(privacy, "http_request",
                               return_value=_Resp(403, payload=payload)):
            with self.assertRaises(RuntimeError) as raised:
                privacy.delete_cloud_data("tok", "user@example.com")
        self.assertIn("pravid", str(raised.exception).lower())

    def test_permission_denied_is_recoverable(self):
        """403 must be distinguishable so the dialog can stay open."""
        payload = {"error": {"message": "Missing or insufficient permissions.",
                             "status": "PERMISSION_DENIED"}}
        with mock.patch.object(privacy, "http_request",
                               return_value=_Resp(403, payload=payload)):
            with self.assertRaises(privacy.RulesNotDeployed) as raised:
                privacy.delete_cloud_data("tok", "user@example.com")
        details = raised.exception.details
        self.assertIn(privacy.RULES_DEPLOY_COMMAND, details)
        self.assertIn(privacy.RULES_FILE, details)

    def test_rules_help_names_the_documented_command(self):
        self.assertEqual(privacy.RULES_DEPLOY_COMMAND,
                         "firebase deploy --only firestore:rules")
        self.assertIn(privacy.RULES_DEPLOY_COMMAND, privacy.rules_help())

    def test_other_errors_stay_generic(self):
        with mock.patch.object(privacy, "http_request",
                               return_value=_Resp(500, payload={})):
            with self.assertRaises(RuntimeError) as raised:
                privacy.delete_cloud_data("tok", "user@example.com")
        self.assertNotIsInstance(raised.exception, privacy.RulesNotDeployed)

    def test_account_role_permission_denied_is_recoverable(self):
        payload = {"error": {"message": "Missing or insufficient permissions."}}
        with mock.patch.object(privacy, "http_request",
                               return_value=_Resp(403, payload=payload)):
            with self.assertRaises(privacy.RulesNotDeployed):
                privacy.account_role("tok", "a@b.c")

    def test_account_role(self):
        with mock.patch.object(
                privacy, "http_request",
                return_value=_Resp(200, payload={
                    "fields": {"role": {"stringValue": "owner"}}})):
            self.assertEqual(privacy.account_role("tok", "a@b.c"), "owner")

        with mock.patch.object(privacy, "http_request",
                               return_value=_Resp(404, payload={})):
            self.assertEqual(privacy.account_role("tok", "a@b.c"), "")


class LocalDataTests(unittest.TestCase):
    def test_removes_files_and_folders(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "session.json").write_text("x", encoding="utf-8")
            (root / "bots.json").write_text("[]", encoding="utf-8")
            logs = root / "logs"
            logs.mkdir()
            (logs / "bot.log").write_text("x", encoding="utf-8")

            with mock.patch.object(privacy, "APP_DATA_DIR", root):
                result = privacy.delete_local_data()

            self.assertEqual(result["failed"], [])
            self.assertFalse((root / "session.json").exists())
            self.assertFalse((root / "bots.json").exists())
            self.assertFalse(logs.exists())
            self.assertTrue(result["deleted"])


if __name__ == "__main__":
    unittest.main()
