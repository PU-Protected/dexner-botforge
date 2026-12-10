"""Tests for delta updates (the update downloads only the changed bytes)."""

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import delta
import updater


class _Stream:
    """Malá náhrada requests odpovede so streamovaním."""

    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status
        self.headers = {"content-length": str(len(payload))}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return {}

    def iter_content(self, chunk_size=65536):
        for start in range(0, len(self._payload), chunk_size):
            yield self._payload[start:start + chunk_size]


def _blob(seed: bytes, size: int = 300_000) -> bytes:
    """Deterministické dáta, aby test nebol náhodný."""
    out = bytearray()
    counter = 0
    while len(out) < size:
        out += hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        counter += 1
    return bytes(out[:size])


class DeltaRoundTripTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.folder = Path(self._temp.name)
        self.old = _blob(b"old")
        self.new = self.old[:100_000] + _blob(b"new", 20_000) + self.old[120_000:]

    def tearDown(self):
        self._temp.cleanup()

    def _paths(self, old: bytes, new: bytes):
        old_path = self.folder / "old.exe"
        new_path = self.folder / "new.exe"
        patch_path = self.folder / "patch.bfd"
        old_path.write_bytes(old)
        new_path.write_bytes(new)
        return str(old_path), str(new_path), str(patch_path)

    def test_identical_file_is_all_copies(self):
        old_path, new_path, patch_path = self._paths(self.old, self.old)
        stats = delta.create_patch(old_path, new_path, patch_path)
        self.assertEqual(stats["inserted"], 0)
        self.assertLess(stats["patch_size"], 2048)

        out = self.folder / "out.exe"
        delta.apply_patch(patch_path, old_path, str(out))
        self.assertEqual(out.read_bytes(), self.old)

    def test_changed_block_rebuilds_exact_file(self):
        old_path, new_path, patch_path = self._paths(self.old, self.new)
        stats = delta.create_patch(old_path, new_path, patch_path)
        self.assertGreater(stats["copied"], 0)
        self.assertLess(stats["patch_size"], len(self.new) // 2)

        out = self.folder / "out.exe"
        delta.apply_patch(patch_path, old_path, str(out))
        self.assertEqual(out.read_bytes(), self.new)

    def test_wrong_source_is_rejected(self):
        old_path, new_path, patch_path = self._paths(self.old, self.new)
        delta.create_patch(old_path, new_path, patch_path)
        Path(old_path).write_bytes(_blob(b"other"))
        with self.assertRaises(delta.DeltaError):
            delta.apply_patch(patch_path, old_path, str(self.folder / "out.exe"))

    def test_damaged_patch_is_rejected(self):
        old_path, new_path, patch_path = self._paths(self.old, self.new)
        delta.create_patch(old_path, new_path, patch_path)
        raw = bytearray(Path(patch_path).read_bytes())
        raw[-40] ^= 0xFF
        Path(patch_path).write_bytes(bytes(raw))
        with self.assertRaises(delta.DeltaError):
            delta.apply_patch(patch_path, old_path, str(self.folder / "out.exe"))

    def test_foreign_file_is_rejected(self):
        old_path, _new_path, patch_path = self._paths(self.old, self.new)
        Path(patch_path).write_bytes(b"not a patch at all")
        with self.assertRaises(delta.DeltaError):
            delta.apply_patch(patch_path, old_path, str(self.folder / "out.exe"))

    def test_chunks_cover_whole_file(self):
        spans = delta.chunk_spans(self.old)
        self.assertEqual(sum(length for _offset, length in spans), len(self.old))
        self.assertEqual(spans[0][0], 0)


class UpdatePatchSelectionTests(unittest.TestCase):
    def test_patch_for_current_version_is_selected(self):
        updater_instance = updater.Updater()
        updater_instance.latest_version = "v1.7.0"
        assets = [
            {"name": "DexnerBotForge.exe", "browser_download_url": "https://x/exe"},
            {"name": "patch-v1.6.0-to-v1.7.0.bfd",
             "browser_download_url": "https://x/patch", "size": 4096},
        ]
        with mock.patch.object(updater, "APP_VERSION", "v1.6.0"):
            updater_instance._select_patch(assets)
        self.assertEqual(updater_instance.patch_url, "https://x/patch")
        self.assertEqual(updater_instance.patch_size, 4096)

    def test_patch_for_other_version_is_ignored(self):
        updater_instance = updater.Updater()
        updater_instance.latest_version = "v1.7.0"
        with mock.patch.object(updater, "APP_VERSION", "v1.5.1"):
            updater_instance._select_patch([
                {"name": "patch-v1.6.0-to-v1.7.0.bfd",
                 "browser_download_url": "https://x/patch"},
            ])
        self.assertEqual(updater_instance.patch_url, "")


class DeltaDownloadTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.folder = Path(self._temp.name)
        self.old = _blob(b"old", 300_000)
        self.new = self.old[:100_000] + _blob(b"new") + self.old[200_000:]
        self.exe_path = self.folder / "current.exe"
        self.exe_path.write_bytes(self.old)
        self.patch_path = self.folder / "patch.bfd"
        new_path = self.folder / "new.exe"
        new_path.write_bytes(self.new)
        delta.create_patch(str(self.exe_path), str(new_path), str(self.patch_path))

    def tearDown(self):
        self._temp.cleanup()

    def _updater(self, expected_hash: str):
        instance = updater.Updater()
        instance.latest_version = "v1.7.0"
        instance.download_url = "https://x/exe"
        instance.asset_name = "DexnerBotForge.exe"
        instance.patch_url = "https://x/patch"
        instance.patch_name = "patch-v1.6.0-to-v1.7.0.bfd"
        instance.expected_hash = expected_hash
        # Manifest je overený samostatne v test_update_manifest.py.
        # Tu ide len o mechaniku patche, preto ho preskočíme.
        instance.signed = True
        instance.delta_planned = True
        return instance

    def _run(self, patch_payload: bytes, expected_hash: str):
        def fake_request(method, url, **kwargs):
            if "patch" in url:
                return _Stream(patch_payload)
            return _Stream(self.new)

        instance = self._updater(expected_hash)
        with mock.patch.object(updater, "http_request", side_effect=fake_request), \
                mock.patch.object(updater, "local_exe", return_value=str(self.exe_path)), \
                mock.patch.object(updater.tempfile, "gettempdir",
                                  return_value=str(self.folder)), \
                mock.patch.object(updater, "APP_DATA_DIR", self.folder):
            path = instance.download_update()
        return instance, Path(path).read_bytes()

    def test_patch_builds_the_new_exe(self):
        digest = hashlib.sha256(self.new).hexdigest()
        instance, data = self._run(self.patch_path.read_bytes(), digest)
        self.assertEqual(instance.mode, "delta")
        self.assertTrue(instance.hash_verified)
        self.assertEqual(data, self.new)

    def test_broken_patch_falls_back_to_full_download(self):
        digest = hashlib.sha256(self.new).hexdigest()
        instance, data = self._run(b"broken patch", digest)
        self.assertEqual(instance.mode, "full")
        self.assertEqual(data, self.new)

    def test_patch_with_wrong_result_falls_back_to_full_download(self):
        # Patch zloží iný súbor, než aký je v release notes -> musí sa stiahnuť celý .exe.
        bad_target = self.folder / "bad.exe"
        bad_target.write_bytes(_blob(b"bad", 300_000))
        bad_patch = self.folder / "bad.bfd"
        delta.create_patch(str(self.exe_path), str(bad_target), str(bad_patch))

        digest = hashlib.sha256(self.new).hexdigest()
        instance, data = self._run(bad_patch.read_bytes(), digest)
        self.assertEqual(instance.mode, "full")
        self.assertEqual(data, self.new)


if __name__ == "__main__":
    unittest.main()
