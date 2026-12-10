"""Tests for the switchable GUI palettes (light, dark, crimson...)."""

import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import ui_theme

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class PaletteTests(unittest.TestCase):
    def setUp(self):
        self._original = ui_theme.current_theme()
        self.addCleanup(ui_theme.apply_palette, self._original)

    def test_every_palette_is_complete(self):
        keys = set(ui_theme.PALETTES[ui_theme.DEFAULT_THEME])
        self.assertGreaterEqual(len(ui_theme.PALETTES), 5)
        for name, palette in ui_theme.PALETTES.items():
            self.assertEqual(set(palette), keys, name)
            self.assertIn(palette["appearance"], ("dark", "light"), name)
            for key in ui_theme._COLOR_NAMES:
                self.assertRegex(palette[key], HEX, f"{name}.{key}")
            # Svetlá téma musí mať svetlé plochy a tmavý text.
            if palette["appearance"] == "light":
                self.assertGreater(_luma(palette["BG_DARK"]),
                                   _luma(palette["TEXT_MAIN"]), name)

    def test_themes_differ_in_accent(self):
        accents = {palette["ACCENT"] for palette in ui_theme.PALETTES.values()}
        self.assertEqual(len(accents), len(ui_theme.PALETTES))

    def test_apply_palette_updates_module_globals(self):
        ui_theme.apply_palette("crimson")
        self.assertEqual(ui_theme.current_theme(), "crimson")
        self.assertEqual(ui_theme.ACCENT, ui_theme.PALETTES["crimson"]
                         ["ACCENT"])
        self.assertEqual(ui_theme.card.__globals__["BG_CARD"],
                         ui_theme.PALETTES["crimson"]["BG_CARD"])

    def test_unknown_theme_falls_back_to_default(self):
        self.assertEqual(ui_theme.apply_palette("no-such-theme"),
                         ui_theme.DEFAULT_THEME)

    def test_apply_palette_saves_the_choice(self):
        with mock.patch("app_config.save_setting") as save:
            ui_theme.apply_palette("emerald", save=True)
        save.assert_called_once_with("ui_theme", "emerald")

    def test_saved_theme_is_read_from_settings(self):
        with mock.patch("app_config.get_setting", return_value="violet"):
            self.assertEqual(ui_theme._saved_theme(), "violet")
        with mock.patch("app_config.get_setting", return_value="broken!"):
            self.assertEqual(ui_theme._saved_theme(), ui_theme.DEFAULT_THEME)

    def test_theme_labels_are_unique_translation_keys(self):
        labels = [ui_theme.theme_label(name)
                  for name in ui_theme.THEME_NAMES]
        self.assertEqual(len(labels), len(set(labels)))


def _luma(hex_color):
    """Vnímaná svetlosť farby (0 = čierna, 255 = biela)."""
    red, green, blue = (int(hex_color[index:index + 2], 16)
                        for index in (1, 3, 5))
    return 0.299 * red + 0.587 * green + 0.114 * blue


if __name__ == "__main__":
    unittest.main()
