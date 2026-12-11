"""Rebuild pri prepnutí témy: dialógy, toast, badge, scroll a callbacky."""

import os
import sys
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app_config

# Test nesmie prepísať skutočné settings.json.
app_config.save_setting = lambda *args, **kwargs: None

import botforge
import ui_theme
from customtkinter import CTk, CTkLabel, CTkToplevel


def _pump(app, rounds=60, pause=0.01):
    for _ in range(rounds):
        try:
            app.update()
        except Exception:
            return
        time.sleep(pause)


class ThemeRebuildTests(unittest.TestCase):
    def setUp(self):
        self._original_theme = ui_theme.current_theme()
        self._tutorial = botforge.BotForge.start_tutorial
        botforge.BotForge.start_tutorial = lambda self: None
        # Test nesmie vytvoriť skutočnú ikonu v lište.
        self._tray_available = botforge.TRAY_AVAILABLE
        botforge.TRAY_AVAILABLE = False
        try:
            self.app = botforge.BotForge(user_email="smoke@example.com",
                                         offline=True)
        except Exception as exc:      # pragma: no cover - bez displeja
            self.skipTest(f"Tk okno sa nedá vytvoriť: {exc}")
        _pump(self.app)

    def tearDown(self):
        botforge.BotForge.start_tutorial = self._tutorial
        botforge.TRAY_AVAILABLE = self._tray_available
        # Zruš naplánované callbacky, inak Tk po destroy hlási chyby.
        try:
            for job in self.app.tk.call("after", "info"):
                self.app.after_cancel(job)
        except Exception:
            pass
        try:
            self.app.destroy()
        except Exception:
            pass
        ui_theme.apply_palette(self._original_theme)

    def test_rebuild_keeps_open_state_and_drops_stale_callbacks(self):
        app = self.app
        app.switch_page("Settings", animate=False)
        _pump(app)

        scrollable = app._find_scrollable(app.pages["Settings"])
        self.assertIsNotNone(scrollable)
        canvas = scrollable._parent_canvas
        canvas.yview_moveto(0.45)
        _pump(app, 20)
        scrolled = canvas.yview()[0]
        self.assertGreater(scrolled, 0.2)

        dialog = CTkToplevel(app)
        dialog.title("testovací dialóg")
        label = CTkLabel(dialog, text="obsah")
        label.pack()
        _pump(app, 10)
        self.assertTrue(dialog.winfo_exists())

        app._show_toast("Test", "hláška", "warning", 60000)
        _pump(app, 10)
        self.assertIsNotNone(app._toast)
        self.assertTrue(app._toast.winfo_exists())

        app._set_runner_alert(3)
        _pump(app, 5)
        self.assertEqual(app.nav_buttons["Runner"].hint.cget("text"), "⚠ 3")

        old_cpu = app.cpu_label
        old_generation = app._ui_gen
        # Callback z "pozadia" so starou generáciou nesie staré widgety.
        app._ui_call(lambda: app.nav_buttons["Runner"].set_alert(99))

        # Téma musí byť iná ako aktuálna, inak je prepnutie (správne) no-op.
        target = next(key for key in ui_theme.THEME_NAMES
                      if key != ui_theme.current_theme())
        app._apply_ui_theme(target)
        _pump(app, 40, 0.02)

        self.assertEqual(ui_theme.current_theme(), target)
        self.assertTrue(app.winfo_exists())
        self.assertEqual(app._active_page, "Settings")
        # Stránky sa stavajú až pri prvom otvorení, preto po prestavbe
        # existuje aktívna stránka a šablóny. Menu má stále všetkých 8 položiek.
        self.assertIn("Settings", app.pages)
        self.assertIn("Templates", app.pages)
        self.assertEqual(len(app.nav_buttons), 8)

        # Otvorený dialóg musí zostať.
        self.assertTrue(dialog.winfo_exists())

        # Toast sa obnovil so zvyšným časom.
        self.assertIsNotNone(app._toast, "toast po prestavbe zmizol")
        self.assertTrue(app._toast.winfo_exists())

        # Badge patrí novému menu; starý callback sa nesmel spustiť.
        self.assertEqual(app.nav_buttons["Runner"].hint.cget("text"), "⚠ 3")
        self.assertEqual(app._bot_alerts, 3)

        # Scroll sa vrátil na pôvodnú pozíciu.
        new_canvas = app._find_scrollable(app.pages["Settings"])._parent_canvas
        self.assertAlmostEqual(new_canvas.yview()[0], scrolled, delta=0.06)

        # Staré widgety sú preč a starý tick ich nesmie použiť.
        self.assertFalse(old_cpu.winfo_exists())
        app._monitor_tick(old_generation)
        self.assertTrue(app.winfo_exists())

        # Nová generácia beží ďalej a fronta je prázdna/vybavená.
        self.assertNotEqual(app._ui_gen, old_generation)
        _pump(app, 30)
        self.assertEqual(app.nav_buttons["Runner"].hint.cget("text"), "⚠ 3")

        dialog.destroy()

    def test_language_rebuild_also_keeps_dialog_and_theme(self):
        app = self.app
        dialog = CTkToplevel(app)
        _pump(app, 10)

        self.assertTrue(app._rebuild_ui("Settings", "test jazyka"))
        _pump(app, 30)

        self.assertTrue(dialog.winfo_exists())
        self.assertEqual(app._active_page, "Settings")
        self.assertTrue(app.winfo_exists())
        dialog.destroy()


if __name__ == "__main__":
    unittest.main()
