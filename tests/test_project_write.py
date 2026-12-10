"""Testy validácie, diffu, snapshotu a vrátenia AI projektu."""

import json
import tempfile
import unittest
from pathlib import Path

import project_write


class ProjectWriteTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root_dir = Path(self._tmp.name)
        self.base = self.root_dir / "projects"
        self.base.mkdir()
        self._old_snapshots = project_write.SNAPSHOT_DIR
        project_write.SNAPSHOT_DIR = self.root_dir / "snapshots"

    def tearDown(self):
        project_write.SNAPSHOT_DIR = self._old_snapshots
        self._tmp.cleanup()

    def test_project_root_rejects_escape(self):
        with self.assertRaises(ValueError):
            project_write.project_root(str(self.base), "..")
        self.assertTrue(
            project_write.project_root(str(self.base), "../evil").startswith(
                str(self.base)))

    def test_safe_project_name(self):
        self.assertEqual(project_write.safe_project_name("a/b:c*"), "abc")
        self.assertEqual(project_write.safe_project_name("  "), "AIBot")

    def test_validate_python_and_json(self):
        problems = project_write.validate_files({
            "ok.py": "print('hi')\n",
            "bad.py": "def broken(:\n",
            "ok.json": '{"a": 1}',
            "bad.json": "{oops",
        })
        paths = {item["path"] for item in problems}
        self.assertEqual(paths, {"bad.py", "bad.json"})
        self.assertTrue(all(item["problem"] for item in problems))

    def test_validate_ignores_unknown_extensions(self):
        self.assertEqual(project_write.validate_files({"README.md": "x"}), [])

    def test_diff_statuses(self):
        root = self.base / "Bot"
        root.mkdir()
        (root / "same.py").write_text("a = 1\n", encoding="utf-8")
        (root / "old.py").write_text("a = 1\n", encoding="utf-8")
        files = {"same.py": "a = 1\n", "old.py": "a = 2\n", "new.py": "b = 1\n"}
        rows = {row["path"]: row for row in project_write.diff_project(str(root), files)}
        self.assertEqual(rows["same.py"]["status"], "unchanged")
        self.assertEqual(rows["old.py"]["status"], "changed")
        self.assertEqual(rows["old.py"]["added"], 1)
        self.assertEqual(rows["old.py"]["removed"], 1)
        self.assertEqual(rows["new.py"]["status"], "added")
        counts = project_write.summarize_diff(list(rows.values()))
        self.assertEqual(counts, {"added": 1, "changed": 1, "unchanged": 1})
        self.assertIn("old.py", project_write.format_diff(list(rows.values())))

    def test_apply_and_undo_restores_previous_state(self):
        files = {"bot.py": "print('v1')\n", "data.json": json.dumps({"a": 1})}
        result = project_write.apply_project(str(self.base), "Bot", files)
        root = Path(result["root"])
        self.assertTrue((root / "bot.py").is_file())
        self.assertTrue(result["snapshot"])

        second = {"bot.py": "print('v2')\n", "extra.py": "print('x')\n"}
        project_write.apply_project(str(self.base), "Bot", second)
        self.assertEqual((root / "bot.py").read_text(encoding="utf-8"),
                         "print('v2')\n")
        self.assertTrue((root / "extra.py").is_file())

        undone = project_write.undo_last("Bot")
        self.assertEqual(undone["restored"], 1)
        self.assertEqual(undone["removed"], 1)
        self.assertEqual((root / "bot.py").read_text(encoding="utf-8"),
                         "print('v1')\n")
        self.assertFalse((root / "extra.py").exists())

    def test_undo_without_snapshot_raises(self):
        with self.assertRaises(RuntimeError):
            project_write.undo_last("Nikdy")

    def test_snapshots_are_listed_and_pruned(self):
        files = {"bot.py": "print(1)\n"}
        for _ in range(project_write.MAX_SNAPSHOTS_PER_PROJECT + 3):
            project_write.apply_project(str(self.base), "Bot", files)
        rows = project_write.list_snapshots("Bot")
        self.assertLessEqual(len(rows),
                             project_write.MAX_SNAPSHOTS_PER_PROJECT)
        self.assertIsNotNone(project_write.latest_snapshot("Bot"))


if __name__ == "__main__":
    unittest.main()
