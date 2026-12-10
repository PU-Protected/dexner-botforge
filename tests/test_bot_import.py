"""Tests for importing an existing bot from a folder or ZIP."""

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

import bot_import


class FolderImportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.source = self.base / "MyBot"
        self.source.mkdir()
        (self.source / "bot.py").write_text("print('hi')\n", encoding="utf-8")
        (self.source / "cogs").mkdir()
        (self.source / "cogs" / "mod.py").write_text("x = 1\n",
                                                     encoding="utf-8")
        (self.source / ".env").write_text("DISCORD_TOKEN=abc\n",
                                          encoding="utf-8")
        self.dest = self.base / "bots"

    def tearDown(self):
        self._tmp.cleanup()

    def test_folder_copies_and_finds_main(self):
        result = bot_import.import_bot(str(self.source), str(self.dest))
        self.assertEqual(result["name"], "MyBot")
        self.assertEqual(result["main_script"], "bot.py")
        self.assertTrue((self.dest / "MyBot" / "bot.py").is_file())
        self.assertTrue((self.dest / "MyBot" / "cogs" / "mod.py").is_file())
        self.assertTrue((self.dest / "MyBot" / ".env").is_file())

    def test_parent_folder_with_single_bot_is_unwrapped(self):
        result = bot_import.import_bot(str(self.source.parent), str(self.dest))
        self.assertEqual(result["main_script"], "bot.py")
        self.assertTrue((self.dest / "MyBot" / "bot.py").is_file())

    def test_main_script_fallback_is_main_py(self):
        (self.source / "bot.py").unlink()
        (self.source / "main.py").write_text("print(1)\n", encoding="utf-8")
        info = bot_import.scan(str(self.source))
        self.assertEqual(info["main_script"], "main.py")

    def test_junk_folders_are_skipped(self):
        for folder in ("__pycache__", "venv", "node_modules", ".git"):
            path = self.source / folder
            path.mkdir()
            (path / "junk.py").write_text("junk\n", encoding="utf-8")
        (self.source / "old.pyc").write_bytes(b"x")
        result = bot_import.import_bot(str(self.source), str(self.dest))
        for folder in ("__pycache__", "venv", "node_modules", ".git"):
            self.assertFalse((self.dest / "MyBot" / folder).exists())
        self.assertFalse((self.dest / "MyBot" / "old.pyc").exists())
        self.assertGreaterEqual(result["files"], 2)

    def test_missing_main_script_is_rejected(self):
        (self.source / "bot.py").unlink()
        (self.source / "cogs" / "mod.py").unlink()
        (self.source / "a.py").write_text("a\n", encoding="utf-8")
        (self.source / "b.py").write_text("b\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            bot_import.import_bot(str(self.source), str(self.dest))

    def test_empty_folder_is_rejected(self):
        empty = self.base / "empty"
        empty.mkdir()
        with self.assertRaises(ValueError):
            bot_import.import_bot(str(empty), str(self.dest))

    def test_missing_source_is_rejected(self):
        with self.assertRaises(ValueError):
            bot_import.import_bot(str(self.base / "nope"), str(self.dest))

    def test_existing_folder_is_not_overwritten(self):
        first = bot_import.import_bot(str(self.source), str(self.dest))
        (Path(first["project_dir"]) / "note.txt").write_text("keep\n",
                                                             encoding="utf-8")
        with self.assertRaises(ValueError):
            bot_import.import_bot(str(self.source), str(self.dest))
        self.assertTrue((Path(first["project_dir"]) / "note.txt").is_file())

    def test_name_is_cleaned(self):
        result = bot_import.import_bot(str(self.source), str(self.dest),
                                       name='My<Bot>:1?')
        self.assertEqual(result["name"], "MyBot1")
        self.assertTrue(os.path.isdir(result["project_dir"]))

    def test_too_many_files_is_rejected(self):
        with mock.patch.object(bot_import, "MAX_FILES", 1):
            with self.assertRaises(ValueError):
                bot_import.import_bot(str(self.source), str(self.dest))

    def test_env_note_and_size(self):
        info = bot_import.scan(str(self.source))
        self.assertTrue(any(".env" in note for note in info["notes"]))
        self.assertGreater(info["size"], 0)
        self.assertEqual(bot_import.format_size(0), "0 B")
        self.assertEqual(bot_import.format_size(1536), "1.5 KB")


class ZipImportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.dest = self.base / "bots"
        self.zip_path = self.base / "pack.zip"

    def tearDown(self):
        self._tmp.cleanup()

    def _make_zip(self, entries):
        with zipfile.ZipFile(self.zip_path, "w") as archive:
            for name, content in entries.items():
                archive.writestr(name, content)

    def test_single_root_folder_is_stripped(self):
        self._make_zip({"MyBot/bot.py": "print(1)\n",
                        "MyBot/cogs/mod.py": "x = 1\n",
                        "MyBot/README.md": "# bot\n"})
        result = bot_import.import_bot(str(self.zip_path), str(self.dest))
        self.assertEqual(result["name"], "MyBot")
        self.assertEqual(result["main_script"], "bot.py")
        self.assertTrue((self.dest / "MyBot" / "bot.py").is_file())
        self.assertTrue((self.dest / "MyBot" / "cogs" / "mod.py").is_file())
        self.assertFalse((self.dest / "MyBot" / "MyBot").exists())

    def test_files_at_zip_root_are_kept(self):
        self._make_zip({"bot.py": "print(1)\n", ".env": "DISCORD_TOKEN=abc\n"})
        result = bot_import.import_bot(str(self.zip_path), str(self.dest),
                                       name="Zipped")
        self.assertEqual(result["main_script"], "bot.py")
        self.assertTrue((self.dest / "Zipped" / ".env").is_file())

    def test_zip_traversal_is_not_written_outside(self):
        self._make_zip({"../evil.txt": "bad\n",
                        "MyBot/bot.py": "print(1)\n"})
        bot_import.import_bot(str(self.zip_path), str(self.dest))
        self.assertFalse((self.base / "evil.txt").exists())
        self.assertFalse((self.dest.parent / "evil.txt").exists())
        self.assertTrue((self.dest / "MyBot" / "bot.py").is_file())

    def test_bad_zip_is_rejected(self):
        self.zip_path.write_bytes(b"not a zip")
        with self.assertRaises(ValueError):
            bot_import.import_bot(str(self.zip_path), str(self.dest))

    def test_junk_inside_zip_is_skipped(self):
        self._make_zip({"MyBot/bot.py": "print(1)\n",
                        "MyBot/__pycache__/bot.pyc": "x",
                        "MyBot/.git/config": "x"})
        bot_import.import_bot(str(self.zip_path), str(self.dest))
        self.assertFalse((self.dest / "MyBot" / "__pycache__").exists())
        self.assertFalse((self.dest / "MyBot" / ".git").exists())


if __name__ == "__main__":
    unittest.main()
