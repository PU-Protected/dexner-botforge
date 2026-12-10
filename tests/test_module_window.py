"""GUI test knižnice modulov: náhľad, zápis a odmietnutie JS bota."""

import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import customtkinter as ctk

import project_write
import ui_theme


def _pump(root, rounds=25, pause=0.01):
    for _ in range(rounds):
        try:
            root.update()
        except Exception:
            return
        time.sleep(pause)


class _Manager:
    """Malá náhrada ProcessManager pre okno knižnice."""

    def __init__(self, bot):
        self.bot = bot

    def get_all(self):
        return [self.bot]

    def get_bot(self, name):
        return self.bot if name == self.bot.name else None


class ModuleLibraryWindowTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = ctk.CTk()
        except Exception as exc:      # pragma: no cover - bez displeja
            self.skipTest(f"Tk okno sa nedá vytvoriť: {exc}")
        self.root.withdraw()
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        self.project = self.folder / "bot"
        self.project.mkdir()
        (self.project / "bot.py").write_text("print('x')\n", encoding="utf-8")
        self.bot = types.SimpleNamespace(name="TestBot",
                                         project_dir=str(self.project),
                                         main_script="bot.py")
        self._snapshots = project_write.SNAPSHOT_DIR
        project_write.SNAPSHOT_DIR = self.folder / "snapshots"

    def tearDown(self):
        project_write.SNAPSHOT_DIR = self._snapshots
        try:
            self.root.destroy()
        except Exception:
            pass
        ui_theme.apply_palette(ui_theme.current_theme())
        self._tmp.cleanup()

    def _open(self):
        from modules_window import ModuleLibraryWindow
        window = ModuleLibraryWindow(self.root, _Manager(self.bot))
        _pump(self.root)
        self.addCleanup(lambda: self._close(window))
        return window

    def _close(self, window):
        try:
            for job in window.tk.call("after", "info"):
                window.after_cancel(job)
        except Exception:
            pass
        try:
            window.destroy()
        except Exception:
            pass
        _pump(self.root, 5)

    def test_window_lists_all_modules(self):
        import bot_modules
        window = self._open()
        self.assertEqual(sorted(window.selected), sorted(bot_modules.module_ids()))

    def test_window_can_preselect_bot(self):
        from modules_window import ModuleLibraryWindow
        window = ModuleLibraryWindow(self.root, _Manager(self.bot),
                                     bot_name="TestBot")
        _pump(self.root)
        self.addCleanup(lambda: self._close(window))
        self.assertEqual(window.bot_var.get(), "TestBot")

    def test_preview_shows_diff_for_selected_module(self):
        window = self._open()
        window.selected["moderation"].set(True)
        window.refresh_preview()
        _pump(self.root, 5)
        text = window.preview_box.get("1.0", "end")
        self.assertIn("cogs/moderation.py", text)
        self.assertIn("+", text)

    def test_apply_writes_the_files(self):
        window = self._open()
        window.selected["welcome"].set(True)
        with mock.patch("modules_window.messagebox") as box:
            box.askyesno.return_value = True
            window.apply()
        _pump(self.root, 5)
        target = self.project / "cogs" / "welcome.py"
        self.assertTrue(target.is_file())
        self.assertIn("commands.Cog", target.read_text(encoding="utf-8"))

    def test_javascript_bot_gets_js_modules(self):
        (self.project / "bot.py").unlink()
        (self.project / "index.js").write_text("// js\n", encoding="utf-8")
        window = self._open()
        window.selected["tickets"].set(True)
        window.refresh_preview()
        _pump(self.root, 5)
        text = window.preview_box.get("1.0", "end")
        self.assertIn("modules/tickets.js", text)
        with mock.patch("modules_window.messagebox") as box:
            box.askyesno.return_value = True
            window.apply()
        _pump(self.root, 5)
        self.assertTrue((self.project / "modules" / "tickets.js").is_file())
        self.assertFalse((self.project / "cogs").exists())


if __name__ == "__main__":
    unittest.main()
