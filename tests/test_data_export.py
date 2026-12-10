"""Tests for the user data export (ZIP of profile, tickets, settings)."""

import json
import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import data_export


class _Resp:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload if self._payload is not None else {}

    @property
    def text(self):
        return "{}"


def _document(path, fields=None):
    return {"name": path, "fields": fields or {}}


class ExportTests(unittest.TestCase):
    def test_export_without_token_only_has_local_data(self):
        with tempfile.TemporaryDirectory() as work:
            path = os.path.join(work, "export.zip")
            summary = data_export.export(path)

            self.assertFalse(summary["cloud"])
            self.assertTrue(os.path.exists(path))
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
                self.assertIn("data.json", names)
                self.assertIn("README.txt", names)
                payload = json.loads(archive.read("data.json").decode("utf-8"))
            self.assertIsNone(payload["cloud"])
            self.assertIn("local", payload)

    def test_export_never_contains_tokens(self):
        with tempfile.TemporaryDirectory() as work:
            path = os.path.join(work, "export.zip")
            empty = {"profile": None, "tickets": [], "admin": None}
            with mock.patch.object(data_export, "collect_cloud",
                                   return_value=empty):
                data_export.export(path, "id-token", "user@example.com",
                                   "uid1")
            with zipfile.ZipFile(path) as archive:
                raw = archive.read("data.json").decode("utf-8")
        self.assertNotIn("id-token", raw)
        self.assertNotIn("refresh_token", raw)

    def test_collects_profile_tickets_and_messages(self):
        def responder(method, url, **kwargs):
            if "/users/uid1" in url:
                return _Resp(200, _document(
                    "projects/p/databases/(default)/documents/users/uid1",
                    {"email": {"stringValue": "user@example.com"}}))
            return _Resp(404)

        ticket = {"id": "t1", "subject": "Help",
                  "created_at": "2026-01-01T10:00:00Z"}
        message = {"id": "m1", "body": "Hi",
                   "created_at": "2026-01-01T10:05:00Z",
                   "attachments": [{"name": "tickets/t1/x-a.png",
                                    "size": 10}]}
        with mock.patch.object(data_export, "http_request",
                               side_effect=responder), \
                mock.patch.object(data_export, "list_tickets",
                                  return_value=[ticket]) as tickets_call, \
                mock.patch.object(data_export, "list_messages",
                                  return_value=[message]) as messages_call:
            payload = data_export.collect_cloud("tok", "user@example.com",
                                                "uid1")

        self.assertEqual(payload["profile"]["email"], "user@example.com")
        self.assertEqual(len(payload["tickets"]), 1)
        messages = payload["tickets"][0]["messages"]
        self.assertEqual(messages[0]["body"], "Hi")
        self.assertEqual(messages[0]["attachments"][0]["name"],
                         "tickets/t1/x-a.png")
        self.assertEqual(messages[0]["attachments"][0]["size"], 10)
        # Export nesmie mať vlastné stránkovanie - použije to z ticketov.
        tickets_call.assert_called_once_with(email="user@example.com")
        messages_call.assert_called_once_with("t1")

    def test_export_pages_every_ticket_oldest_first(self):
        items = [{"id": "t2", "created_at": "2026-02-01T10:00:00Z"},
                 {"id": "t1", "created_at": "2026-01-01T10:00:00Z"}]
        asked = []

        def fake_messages(ticket_id):
            asked.append(ticket_id)
            return [{"id": f"{ticket_id}-m",
                     "created_at": "2026-01-01T10:00:00Z"}]

        with mock.patch.object(data_export, "http_request",
                               side_effect=lambda *a, **k: _Resp(404)), \
                mock.patch.object(data_export, "list_tickets",
                                  return_value=list(items)), \
                mock.patch.object(data_export, "list_messages",
                                  side_effect=fake_messages):
            payload = data_export.collect_cloud("tok", "user@example.com")

        self.assertEqual([row["ticket"]["id"] for row in payload["tickets"]],
                         ["t1", "t2"])
        self.assertEqual(asked, ["t1", "t2"])
        self.assertEqual([row["messages"][0]["id"]
                          for row in payload["tickets"]], ["t1-m", "t2-m"])

    def test_local_settings_are_redacted(self):
        with tempfile.TemporaryDirectory() as work:
            settings = os.path.join(work, "settings.json")
            with open(settings, "w", encoding="utf-8") as handle:
                json.dump({"language": "sk", "ai_token": "secret-value-123"},
                          handle)
            result = data_export.collect_local(settings)
        text = json.dumps(result)
        self.assertIn("sk", text)
        self.assertNotIn("secret-value-123", text)


if __name__ == "__main__":
    unittest.main()
