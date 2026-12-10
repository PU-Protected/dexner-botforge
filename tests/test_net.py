"""Retry/backoff behaviour for net.request."""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import net


class _Response:
    def __init__(self, status, headers=None, text="", payload=None):
        self.status_code = status
        self.headers = headers or {}
        self.text = text
        self._payload = payload

    def json(self):
        return self._payload if self._payload is not None else {}


class NetRetryTests(unittest.TestCase):
    def test_retries_503_then_succeeds(self):
        first = _Response(503)
        final = _Response(200, payload={"ok": True})
        with mock.patch.object(net.requests, "request",
                               side_effect=[first, final]) as call, \
                mock.patch.object(net.time, "sleep") as sleep:
            response = net.request("GET", "https://example.test")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(call.call_count, 2)
        sleep.assert_called_once()

    def test_respects_retry_after(self):
        first = _Response(429, headers={"Retry-After": "3"})
        final = _Response(200)
        with mock.patch.object(net.requests, "request",
                               side_effect=[first, final]), \
                mock.patch.object(net.time, "sleep") as sleep:
            net.request("GET", "https://example.test")
        sleep.assert_called_once_with(3.0)

    def test_returns_4xx_immediately(self):
        response = _Response(401)
        with mock.patch.object(net.requests, "request",
                               return_value=response) as call:
            result = net.request("GET", "https://example.test")
        self.assertEqual(result.status_code, 401)
        self.assertEqual(call.call_count, 1)

    def test_raises_after_all_connection_errors(self):
        import requests
        with mock.patch.object(
                net.requests, "request",
                side_effect=requests.exceptions.ConnectionError("down")), \
                mock.patch.object(net.time, "sleep"):
            with self.assertRaises(requests.exceptions.ConnectionError):
                net.request("GET", "https://example.test", attempts=2)

    def test_last_retryable_status_is_returned(self):
        response = _Response(503)
        with mock.patch.object(net.requests, "request",
                               return_value=response), \
                mock.patch.object(net.time, "sleep"):
            result = net.request("GET", "https://example.test", attempts=2)
        self.assertEqual(result.status_code, 503)

    def test_post_is_not_retried_on_5xx(self):
        response = _Response(503)
        with mock.patch.object(net.requests, "request",
                               return_value=response) as call, \
                mock.patch.object(net.time, "sleep") as sleep:
            result = net.request("POST", "https://example.test",
                                 json={"message": "hi"}, attempts=3)
        self.assertEqual(result.status_code, 503)
        self.assertEqual(call.call_count, 1)
        sleep.assert_not_called()

    def test_post_requires_explicit_opt_in_to_retry(self):
        first = _Response(503)
        final = _Response(200)
        with mock.patch.object(net.requests, "request",
                               side_effect=[first, final]) as call, \
                mock.patch.object(net.time, "sleep"):
            result = net.request("POST", "https://example.test",
                                 attempts=2, idempotent=True)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(call.call_count, 2)

    def test_post_connection_error_is_not_retried(self):
        import requests
        with mock.patch.object(
                net.requests, "request",
                side_effect=requests.exceptions.ConnectionError("down")) as call, \
                mock.patch.object(net.time, "sleep") as sleep:
            with self.assertRaises(requests.exceptions.ConnectionError):
                net.request("POST", "https://example.test", attempts=3)
        self.assertEqual(call.call_count, 1)
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
