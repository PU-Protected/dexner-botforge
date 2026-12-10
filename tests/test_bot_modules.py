"""Tests for the offline module library (no AI, diff before write)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import bot_modules
import project_write


class BuildFilesTests(unittest.TestCase):
    def test_all_modules_build_and_compile(self):
        files = bot_modules.build_files(bot_modules.module_ids())
        self.assertEqual(sorted(files), ["cogs/moderation.py",
                                         "cogs/tickets.py",
                                         "cogs/welcome.py"])
        for name, code in files.items():
            compile(code, name, "exec")

    def test_each_module_builds_alone(self):
        for module_id in bot_modules.module_ids():
            files = bot_modules.build_files([module_id])
            self.assertEqual(list(files), [f"cogs/{module_id}.py"])
            compile(files[f"cogs/{module_id}.py"], module_id, "exec")

    def test_welcome_text_is_escaped(self):
        text = 'Ahoj "kamo" {member}'
        code = bot_modules.build_files(["welcome"],
                                       welcome_text=text)["cogs/welcome.py"]
        compile(code, "welcome.py", "exec")
        self.assertIn('\\"kamo\\"', code)
        self.assertIn("{member}", code)

    def test_ticket_title_is_embedded(self):
        code = bot_modules.build_files(
            ["tickets"], ticket_title="Podpora")["cogs/tickets.py"]
        compile(code, "tickets.py", "exec")
        self.assertIn("Podpora", code)

    def test_unknown_module_is_skipped(self):
        self.assertEqual(bot_modules.build_files(["nope", ""]), {})

    def test_modules_do_not_use_ai_or_network(self):
        for code in bot_modules.build_files(bot_modules.module_ids()).values():
            self.assertNotIn("requests", code)
            self.assertNotIn("openai", code)
            self.assertIn("commands.Cog", code)

    def test_cogs_are_watermarked(self):
        code = bot_modules.build_files(["moderation"])["cogs/moderation.py"]
        self.assertTrue(code.startswith("#"))

    def test_python_bot_detection(self):
        with tempfile.TemporaryDirectory() as work:
            Path(work, "index.js").write_text("// js", encoding="utf-8")
            self.assertFalse(bot_modules.is_python_bot(work))
            Path(work, "bot.py").write_text("", encoding="utf-8")
            self.assertTrue(bot_modules.is_python_bot(work))
            self.assertTrue(bot_modules.is_python_bot(os.path.join(work, "empty")))

    def test_metadata_is_complete(self):
        for module in bot_modules.MODULES:
            for key in ("id", "emoji", "name", "description", "files",
                        "commands", "permissions"):
                self.assertTrue(module.get(key), f"{module.get('id')}: {key}")


class ApplyToRootTests(unittest.TestCase):
    def test_writes_files_and_creates_snapshot(self):
        with tempfile.TemporaryDirectory() as work:
            snapshots = Path(work) / "snapshots"
            files = bot_modules.build_files(["moderation"])
            with mock.patch.object(project_write, "SNAPSHOT_DIR", snapshots):
                result = project_write.apply_to_root(work, "testbot", files)
                self.assertEqual(result["written"], ["cogs/moderation.py"])
                self.assertTrue(Path(work, "cogs", "moderation.py").is_file())
                self.assertTrue(result["snapshot"])
                self.assertEqual(result["diff"][0]["status"], "added")

                undo = project_write.undo_last("testbot")
            self.assertEqual(undo["removed"], 1)
            self.assertFalse(Path(work, "cogs", "moderation.py").exists())

    def test_second_apply_reports_unchanged(self):
        with tempfile.TemporaryDirectory() as work:
            snapshots = Path(work) / "snapshots"
            files = bot_modules.build_files(["welcome"])
            with mock.patch.object(project_write, "SNAPSHOT_DIR", snapshots):
                project_write.apply_to_root(work, "testbot", files)
                again = project_write.apply_to_root(work, "testbot", files)
            self.assertEqual(again["diff"][0]["status"], "unchanged")

    def test_problems_do_not_block_but_are_reported(self):
        with tempfile.TemporaryDirectory() as work:
            with mock.patch.object(project_write, "SNAPSHOT_DIR",
                                   Path(work) / "snapshots"):
                result = project_write.apply_to_root(
                    work, "testbot", {"cogs/broken.py": "def x(:\n"})
            self.assertTrue(result["problems"])
            self.assertEqual(result["problems"][0]["path"], "cogs/broken.py")


class PreviewTests(unittest.TestCase):
    def test_unified_preview_shows_added_lines(self):
        with tempfile.TemporaryDirectory() as work:
            text = project_write.unified_preview(work, {"cogs/x.py": "print(1)\n"})
        self.assertIn("+print(1)", text)
        self.assertIn("a/cogs/x.py", text)

    def test_preview_is_limited(self):
        with tempfile.TemporaryDirectory() as work:
            body = "\n".join(f"line {index}" for index in range(300))
            text = project_write.unified_preview(work, {"big.py": body}, limit=20)
        self.assertLessEqual(len(text.splitlines()), 20)

    def test_diff_rows_count_changes(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work, "cogs", "x.py")
            target.parent.mkdir(parents=True)
            target.write_text("a = 1\n", encoding="utf-8")
            rows = project_write.diff_project(work, {"cogs/x.py": "a = 2\n"})
        self.assertEqual(rows[0]["status"], "changed")
        self.assertEqual(rows[0]["added"], 1)
        self.assertEqual(rows[0]["removed"], 1)


if __name__ == "__main__":
    unittest.main()
