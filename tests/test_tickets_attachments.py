"""Tests for ticket attachments and unseen reply notifications."""

import datetime
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import tickets


class _Resp:
    def __init__(self, status=200, payload=None, content=b""):
        self.status_code = status
        self._payload = payload
        self.content = content

    def json(self):
        return self._payload if self._payload is not None else {}


class EncodingTests(unittest.TestCase):
    def test_attachments_round_trip_through_firestore_values(self):
        attachments = [{"name": "tickets/t1/abc-file.png", "size": 42,
                        "type": "png"}]
        encoded = tickets._to_fs(attachments)
        self.assertIn("arrayValue", encoded)
        self.assertEqual(tickets._from_fs(encoded), attachments)


class AttachmentTests(unittest.TestCase):
    def test_name_and_size_labels(self):
        reference = "tickets/5/" + "a" * 32 + "-screenshot.png"
        self.assertEqual(tickets.attachment_display_name(reference),
                         "screenshot.png")
        self.assertEqual(tickets.attachment_size_label(2048), "2 kB")

    def test_rejects_unsupported_type_and_empty_file(self):
        with tempfile.TemporaryDirectory() as work:
            bad = os.path.join(work, "malware.exe")
            with open(bad, "wb") as handle:
                handle.write(b"x")
            self.assertTrue(tickets.attachment_problem(bad))

            empty = os.path.join(work, "empty.png")
            open(empty, "wb").close()
            self.assertTrue(tickets.attachment_problem(empty))

            good = os.path.join(work, "log.txt")
            with open(good, "wb") as handle:
                handle.write(b"hello")
            self.assertEqual(tickets.attachment_problem(good), "")

    def test_upload_posts_raw_bytes_with_token(self):
        calls = {}

        def responder(method, url, **kwargs):
            calls["method"] = method
            calls["url"] = url
            calls["params"] = kwargs.get("params")
            calls["data"] = kwargs.get("data")
            return _Resp(200, {"name": "tickets/t1/xyz-log.txt"})

        with tempfile.TemporaryDirectory() as work:
            path = os.path.join(work, "log.txt")
            with open(path, "wb") as handle:
                handle.write(b"hello")
            with mock.patch.object(tickets, "_headers",
                                   return_value={"Authorization": "Bearer t"}), \
                    mock.patch.object(tickets, "http_request",
                                      side_effect=responder):
                reference = tickets.upload_attachment("t1", path)

        self.assertEqual(calls["method"], "POST")
        self.assertEqual(calls["data"], b"hello")
        self.assertEqual(calls["params"]["uploadType"], "media")
        self.assertTrue(calls["params"]["name"].startswith("tickets/t1/"))
        self.assertEqual(reference["size"], 5)
        self.assertEqual(reference["type"], "txt")


class UnseenTests(unittest.TestCase):
    def test_counts_only_replies_from_someone_else(self):
        old = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
        new = datetime.datetime(2026, 1, 2, tzinfo=datetime.timezone.utc)
        items = [
            {"id": "1", "last_author": "staff@example.com", "updated_at": new},
            {"id": "2", "last_author": "me@example.com", "updated_at": new},
            {"id": "3", "last_author": "staff@example.com", "updated_at": old},
        ]
        unseen = tickets.unseen_replies(items, "me@example.com", old)
        self.assertEqual([item["id"] for item in unseen], ["1"])

    def test_iso_helpers_round_trip(self):
        parsed = tickets.parse_iso(tickets.now_iso())
        self.assertIsInstance(parsed, datetime.datetime)
        self.assertIsNotNone(parsed.tzinfo)
        self.assertIsNone(tickets.parse_iso(""))
        self.assertIsNone(tickets.parse_iso("nonsense"))


class PollIntervalTests(unittest.TestCase):
    def test_default_interval_and_off_switch(self):
        self.assertEqual(tickets.poll_interval_seconds(None), 300)
        self.assertEqual(tickets.poll_interval_seconds(""), 300)
        self.assertEqual(tickets.poll_interval_seconds(0), 0)
        self.assertEqual(tickets.poll_interval_seconds(-5), 0)

    def test_minutes_are_converted_and_clamped(self):
        self.assertEqual(tickets.poll_interval_seconds(1), 60)
        self.assertEqual(tickets.poll_interval_seconds("15"), 900)
        self.assertEqual(tickets.poll_interval_seconds(999), 7200)


if __name__ == "__main__":
    unittest.main()
