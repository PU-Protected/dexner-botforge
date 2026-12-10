"""Tests for the Ed25519-signed update manifest."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app_config
import update_manifest
import updater


class _Resp:
    def __init__(self, status=200, text="", payload=None):
        self.status_code = status
        self.text = text
        self._payload = payload
        self.headers = {"content-length": str(len(text or ""))}

    def json(self):
        return self._payload if self._payload is not None else {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size=65536):
        data = (self.text or "").encode("utf-8")
        for start in range(0, len(data), chunk_size):
            yield data[start:start + chunk_size]


class ManifestTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_b64, cls.public_b64 = update_manifest.generate_keypair()

    def setUp(self):
        self._keys = mock.patch.dict(update_manifest.PUBLIC_KEYS,
                                     {update_manifest.KEY_ID: self.public_b64})
        self._keys.start()
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        self.exe = self.folder / "DexnerBotForge.exe"
        self.exe.write_bytes(b"exe-bytes" * 500)

    def tearDown(self):
        self._keys.stop()
        self._tmp.cleanup()

    def _payload(self, **overrides):
        payload = update_manifest.build_payload(self.exe, "v1.8.0")
        payload.update(overrides)
        return payload

    def _signed(self, payload=None):
        return update_manifest.sign_payload(payload or self._payload(),
                                            self.private_b64)


class ManifestSignatureTests(ManifestTestCase):
    def test_signed_manifest_verifies(self):
        payload = self._payload()
        verified = update_manifest.verify_signed(
            update_manifest.sign_payload(payload, self.private_b64))
        self.assertEqual(verified["sha256"], payload["sha256"])
        self.assertEqual(verified["size"], self.exe.stat().st_size)
        self.assertEqual(verified["version"], "v1.8.0")

    def test_payload_hash_matches_file(self):
        payload = self._payload()
        self.assertEqual(payload["sha256"],
                         update_manifest.sha256_file(self.exe))

    def test_tampered_payload_is_rejected(self):
        data = json.loads(self._signed())
        data["payload"]["sha256"] = "0" * 64
        with self.assertRaises(update_manifest.ManifestError):
            update_manifest.verify_signed(json.dumps(data))

    def test_signature_from_another_key_is_rejected(self):
        other_private, _other_public = update_manifest.generate_keypair()
        text = update_manifest.sign_payload(self._payload(), other_private)
        with self.assertRaises(update_manifest.ManifestError):
            update_manifest.verify_signed(text)

    def test_missing_signature_is_rejected(self):
        text = json.dumps({"payload": self._payload()})
        with self.assertRaises(update_manifest.ManifestError):
            update_manifest.verify_signed(text)

    def test_broken_json_is_rejected(self):
        for value in ("not json", "", "[]", b"\xff\xfe"):
            with self.assertRaises(update_manifest.ManifestError):
                update_manifest.verify_signed(value)

    def test_unknown_key_id_is_rejected(self):
        text = self._signed(self._payload(key_id="other-2030"))
        with self.assertRaises(update_manifest.ManifestError):
            update_manifest.verify_signed(text)

    def test_bad_hash_inside_signed_payload_is_rejected(self):
        with self.assertRaises(update_manifest.ManifestError):
            update_manifest.verify_signed(self._signed(self._payload(sha256="abc")))

    def test_missing_size_is_rejected(self):
        with self.assertRaises(update_manifest.ManifestError):
            update_manifest.verify_signed(self._signed(self._payload(size=0)))

    def test_canonical_form_is_stable(self):
        payload = {"b": 1, "a": 2}
        self.assertEqual(update_manifest.canonical(payload),
                         update_manifest.canonical({"a": 2, "b": 1}))

    def test_cli_verify_accepts_matching_exe(self):
        manifest = self.folder / "update-manifest.json"
        manifest.write_text(self._signed(), encoding="utf-8")
        self.assertEqual(update_manifest.main(
            ["verify", "--manifest", str(manifest), "--exe", str(self.exe)]), 0)

    def test_cli_verify_rejects_other_exe(self):
        manifest = self.folder / "update-manifest.json"
        manifest.write_text(self._signed(), encoding="utf-8")
        other = self.folder / "other.exe"
        other.write_bytes(b"different")
        self.assertEqual(update_manifest.main(
            ["verify", "--manifest", str(manifest), "--exe", str(other)]), 1)


class UpdaterManifestTests(ManifestTestCase):
    @staticmethod
    def _next_tag():
        """Tag, ktorý je novší ako APP_VERSION (test nezávisí od verzie)."""
        major, minor, _patch = app_config.APP_VERSION.lstrip("v").split(".")
        return f"v{major}.{int(minor) + 1}.0"

    def _release(self, with_manifest=True):
        assets = [
            {"name": "DexnerBotForge.exe",
             "browser_download_url": "https://x/exe"},
        ]
        if with_manifest:
            assets.append({"name": "update-manifest.json",
                           "browser_download_url":
                               "https://x/update-manifest.json"})
        return {"tag_name": self._next_tag(), "body": "SHA256: " + "a" * 64,
                "assets": assets}

    def _fetch(self, release, manifest_text, settings=None):
        def fake_request(method, url, **kwargs):
            if url.endswith("update-manifest.json"):
                return _Resp(200, text=manifest_text)
            if url.endswith("/releases/latest"):
                return _Resp(200, payload=release)
            return _Resp(404)

        values = {"update_channel": "stable"}
        values.update(settings or {})
        instance = updater.Updater()
        with mock.patch.object(updater, "get_setting",
                               side_effect=lambda key, default=None:
                               values.get(key, default)), \
                mock.patch.object(updater, "http_request",
                                  side_effect=fake_request):
            found, message = instance.check_for_updates()
        return instance, found, message

    def test_manifest_hash_replaces_release_notes_hash(self):
        payload = self._payload(version=self._next_tag())
        instance, found, message = self._fetch(
            self._release(), update_manifest.sign_payload(payload, self.private_b64))
        self.assertTrue(found)
        self.assertEqual(message, self._next_tag())
        self.assertTrue(instance.signed)
        self.assertEqual(instance.expected_hash, payload["sha256"])
        self.assertEqual(instance.expected_size, payload["size"])
        self.assertEqual(instance.manifest_error, "")

    def test_invalid_signature_blocks_the_update(self):
        data = json.loads(self._signed())
        data["payload"]["sha256"] = "b" * 64
        instance, found, _message = self._fetch(self._release(), json.dumps(data))
        self.assertTrue(found)
        self.assertFalse(instance.signed)
        self.assertTrue(instance.manifest_error)
        self.assertNotEqual(instance.expected_hash, "b" * 64)

    def test_manifest_for_other_version_blocks_the_update(self):
        text = self._signed(self._payload(version="v1.6.0"))
        instance, found, _message = self._fetch(self._release(), text)
        self.assertTrue(found)
        self.assertTrue(instance.manifest_error)

    def test_missing_manifest_blocks_by_default(self):
        instance, found, _message = self._fetch(self._release(False), "")
        self.assertTrue(found)
        self.assertTrue(instance.manifest_error)
        self.assertFalse(instance.signed)

    def test_missing_manifest_is_allowed_when_disabled(self):
        instance, found, _message = self._fetch(
            self._release(False), "", {"require_signed_update": "false"})
        self.assertTrue(found)
        self.assertEqual(instance.manifest_error, "")
        self.assertFalse(instance.signed)

    def test_download_is_refused_without_signed_manifest(self):
        instance = updater.Updater()
        instance.latest_version = self._next_tag()
        instance.download_url = "https://x/exe"
        instance.asset_name = "DexnerBotForge.exe"
        with mock.patch.object(updater, "get_setting",
                               side_effect=lambda key, default=None: default):
            with self.assertRaises(RuntimeError):
                instance.download_update()


if __name__ == "__main__":
    unittest.main()
