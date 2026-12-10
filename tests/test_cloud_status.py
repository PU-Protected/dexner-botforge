"""Tests for the cloud status checks (Firestore rules, auth)."""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import cloud_status


class _Resp:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload if self._payload is not None else {}

    @property
    def text(self):
        return "{}"


class CloudStatusTests(unittest.TestCase):
    def test_missing_token_reports_sign_in(self):
        items = cloud_status.check("", "user@example.com")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], cloud_status.FAIL)

    def test_rules_not_deployed_explains_what_to_run(self):
        calls = []

        def responder(method, url, **kwargs):
            calls.append((method, url))
            if "accounts:lookup" in url:
                return _Resp(200, {"users": [{}]})
            if url.endswith(":runQuery"):
                return _Resp(200, [])
            if method == "GET" and "/users/" in url:
                return _Resp(404)
            if method == "DELETE":
                return _Resp(403, {"error": {
                    "message": "Missing or insufficient permissions."}})
            return _Resp(404)

        with mock.patch.object(cloud_status, "http_request",
                               side_effect=responder):
            items = cloud_status.check("tok", "User@Example.com", "uid1")

        by_id = {item["id"]: item for item in items}
        self.assertEqual(by_id["delete"]["status"], cloud_status.FAIL)
        self.assertIn(cloud_status.RULES_DEPLOY_COMMAND,
                      by_id["delete"]["detail"])
        self.assertIn(cloud_status.RULES_FILE, by_id["delete"]["detail"])
        self.assertTrue(cloud_status.has_failures(items))
        self.assertEqual(cloud_status.first_failure(items)["id"], "delete")

    def test_all_checks_pass(self):
        def responder(method, url, **kwargs):
            if "accounts:lookup" in url:
                return _Resp(200, {"users": [{}]})
            if url.endswith(":runQuery"):
                return _Resp(200, [])
            return _Resp(404)

        with mock.patch.object(cloud_status, "http_request",
                               side_effect=responder):
            items = cloud_status.check("tok", "user@example.com", "uid1")

        self.assertFalse(cloud_status.has_failures(items))
        self.assertEqual([item["status"] for item in items],
                         ["ok", "ok", "ok", "ok"])

    def test_existing_profile_is_never_deleted_by_the_probe(self):
        calls = []

        def responder(method, url, **kwargs):
            calls.append((method, url))
            if "accounts:lookup" in url:
                return _Resp(200, {"users": [{}]})
            if url.endswith(":runQuery"):
                return _Resp(200, [])
            if method == "GET" and "/users/" in url:
                return _Resp(200, {"fields": {}})
            return _Resp(404)

        with mock.patch.object(cloud_status, "http_request",
                               side_effect=responder):
            items = cloud_status.check("tok", "user@example.com", "uid1")

        self.assertFalse([1 for method, _ in calls if method == "DELETE"])
        by_id = {item["id"]: item for item in items}
        self.assertEqual(by_id["delete"]["status"], cloud_status.WARN)

    def test_missing_uid_skips_delete_probe(self):
        with mock.patch.object(cloud_status, "http_request",
                               return_value=_Resp(200, {"users": [{}]})):
            items = cloud_status.check("tok", "user@example.com", "")

        by_id = {item["id"]: item for item in items}
        self.assertEqual(by_id["delete"]["status"], cloud_status.WARN)


if __name__ == "__main__":
    unittest.main()
