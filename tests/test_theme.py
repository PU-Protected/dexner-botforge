"""Theme hardening tests: a missing JSON must never break apply_theme()."""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import ui_theme
from customtkinter.windows.widgets.theme.theme_manager import ThemeManager


class ApplyThemeFallbackTests(unittest.TestCase):
    def setUp(self):
        # Testy prepisujú globálnu CTk tému; po sebe ju musia vrátiť,
        # inak ďalšie testy (a GUI testy) nemajú z čoho stavať widgety.
        self._theme = ThemeManager.theme
        self._loaded = getattr(ThemeManager, "_currently_loaded_theme", None)

    def tearDown(self):
        ThemeManager.theme = self._theme
        ThemeManager._currently_loaded_theme = self._loaded
        try:
            ui_theme.apply_theme()
        except Exception:
            pass

    def test_embedded_theme_is_complete_enough(self):
        for key in ("CTk", "CTkButton", "CTkLabel", "CTkEntry", "CTkFrame"):
            self.assertIn(key, ui_theme.BLUE_THEME)

    def test_apply_theme_survives_missing_theme_files(self):
        ThemeManager.theme = {}
        missing = FileNotFoundError("blue.json not found")
        with mock.patch.object(ui_theme.ctk, "set_default_color_theme",
                               side_effect=missing):
            ui_theme.apply_theme()
        # The embedded fallback must have populated a usable theme.
        self.assertTrue(ThemeManager.theme)
        self.assertIn("CTkButton", ThemeManager.theme)
        self.assertIn("fg_color", ThemeManager.theme["CTkButton"])

    def test_apply_theme_uses_first_working_candidate(self):
        ThemeManager.theme = {}
        calls = []

        def fake_load(name):
            calls.append(name)
            if name == "dark-blue":
                raise FileNotFoundError("dark-blue.json missing")
            ThemeManager.theme = {"CTkButton": {"fg_color": "blue"},
                                  "CTk": {}, "CTkLabel": {"fg_color": "white"}}

        with mock.patch.object(ui_theme.ctk, "set_default_color_theme",
                               side_effect=fake_load):
            ui_theme.apply_theme()
        self.assertEqual(calls[0], "dark-blue")
        self.assertEqual(calls[1], "blue")
        self.assertIn("CTkButton", ThemeManager.theme)


if __name__ == "__main__":
    unittest.main()
