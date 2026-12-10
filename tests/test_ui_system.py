"""GUI testy nových kariet a dialógov (plán, história, retheme)."""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app_config

app_config.save_setting = lambda *args, **kwargs: None

import bot_history
import botforge
import process_manager
import scheduler
import ui_theme
from customtkinter import CTkButton, CTkFrame, CTkLabel, CTkToplevel


def _pump(app, rounds=40, pause=0.01):
    for _ in range(rounds):
        try:
            app.update()
        except Exception:
            return
        time.sleep(pause)


def _dialogs(app):
    return [w for w in app.winfo_children() if isinstance(w, CTkToplevel)]


class SystemUiTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        folder = Path(self._tmp.name)
        self._saved = (process_manager.CONFIG_FILE,
                       scheduler.SCHEDULES_FILE,
                       bot_history.HISTORY_FILE,
                       botforge.BotForge.start_tutorial,
                       botforge.TRAY_AVAILABLE)
        process_manager.CONFIG_FILE = str(folder / "bots.json")
        scheduler.SCHEDULES_FILE = folder / "schedules.json"
        bot_history.HISTORY_FILE = folder / "bot_history.json"
        self._theme = ui_theme.current_theme()
        botforge.BotForge.start_tutorial = lambda self: None
        botforge.TRAY_AVAILABLE = False

        try:
            self.app = botforge.BotForge(user_email="ui@example.com",
                                         offline=True)
        except Exception as exc:      # pragma: no cover - bez displeja
            self.skipTest(f"Tk okno sa nedá vytvoriť: {exc}")
        _pump(self.app)

        project = folder / "bot"
        project.mkdir()
        (project / "bot.py").write_text("print('x')\n", encoding="utf-8")
        self.app.process_manager.add_bot("TestBot", str(project))

    def tearDown(self):
        (process_manager.CONFIG_FILE,
         scheduler.SCHEDULES_FILE,
         bot_history.HISTORY_FILE,
         botforge.BotForge.start_tutorial,
         botforge.TRAY_AVAILABLE) = self._saved
        try:
            for job in self.app.tk.call("after", "info"):
                self.app.after_cancel(job)
        except Exception:
            pass
        try:
            self.app.destroy()
        except Exception:
            pass
        ui_theme.apply_palette(self._theme)
        self._tmp.cleanup()

    def test_settings_has_system_and_schedule_cards(self):
        self.app._rebuild_ui("Settings", "test")
        _pump(self.app, 60)
        self.assertIn("Settings", self.app.pages)
        texts = []

        def walk(widget):
            for child in widget.winfo_children():
                try:
                    value = child.cget("text")
                except Exception:
                    value = ""
                if isinstance(value, str) and value:
                    texts.append(value)
                walk(child)

        walk(self.app.pages["Settings"])
        self.assertIn(botforge.tr("SYSTÉM"), texts)
        self.assertIn(botforge.tr("PLÁN A HISTÓRIA"), texts)
        self.assertIn("TestBot", texts)

    def test_schedule_dialog_opens(self):
        self.app._open_schedule_dialog("TestBot")
        _pump(self.app, 30)
        dialogs = _dialogs(self.app)
        self.assertTrue(dialogs, "dialóg plánu sa neotvoril")
        for dialog in dialogs:
            dialog.destroy()
        _pump(self.app, 10)

    def test_history_dialog_opens(self):
        bot_history.record("TestBot", "start", "test")
        self.app._open_history_dialog("TestBot")
        _pump(self.app, 30)
        dialogs = _dialogs(self.app)
        self.assertTrue(dialogs, "dialóg histórie sa neotvoril")
        for dialog in dialogs:
            dialog.destroy()
        _pump(self.app, 10)

    def test_bot_card_more_menu_lists_actions(self):
        self.app.switch_page("Runner")
        _pump(self.app, 40)
        self.app.refresh_bots_list()
        _pump(self.app, 30)

        def find_button(widget, needle):
            for child in widget.winfo_children():
                if isinstance(child, CTkButton) and needle in str(
                        child.cget("text")):
                    return child
                found = find_button(child, needle)
                if found is not None:
                    return found
            return None

        def button_texts(widget, collected=None):
            collected = collected if collected is not None else []
            for child in widget.winfo_children():
                if isinstance(child, CTkButton):
                    collected.append(str(child.cget("text")))
                button_texts(child, collected)
            return collected

        more = find_button(self.app.bots_container, botforge.tr("Viac"))
        self.assertIsNotNone(more, "tlačidlo '⋯ Viac' sa nenašlo")
        more.invoke()
        _pump(self.app, 8)

        menu = getattr(self.app, "_bot_menu", None)
        self.assertIsNotNone(menu, "menu '⋯ Viac' sa neotvorilo")
        self.assertTrue(menu.winfo_exists())

        labels = button_texts(menu)
        for expected in (botforge.tr("Závislosti"),
                         botforge.tr("Pozvať bota na server"),
                         botforge.tr("Exportovať logy botov"),
                         botforge.tr("Exportovať bota (ZIP)"),
                         botforge.tr("Odstrániť bota")):
            self.assertIn(expected, labels)

        # Menu musí ostať celé na obrazovke.
        self.assertGreaterEqual(menu.winfo_x(), 0)
        self.assertGreaterEqual(menu.winfo_y(), 0)
        self.assertLessEqual(menu.winfo_x() + menu.winfo_width(),
                             self.app.winfo_screenwidth())
        self.assertLessEqual(menu.winfo_y() + menu.winfo_height(),
                             self.app.winfo_screenheight())

        self.app._close_bot_menu()
        _pump(self.app, 5)
        self.assertFalse(menu.winfo_exists())
        self.assertIsNone(getattr(self.app, "_bot_menu", None))

        # Druhé otvorenie a klik do appky menu zavrie.
        more.invoke()
        _pump(self.app, 8)
        menu = getattr(self.app, "_bot_menu", None)
        self.assertIsNotNone(menu, "menu sa neotvorilo druhý raz")
        self.app.event_generate("<Button-1>", x=5, y=5)
        _pump(self.app, 5)
        self.assertFalse(menu.winfo_exists(), "klik do appky menu nezavrel")
        self.assertIsNone(getattr(self.app, "_bot_menu", None))

    def test_retheme_recolors_open_dialog(self):
        before = ui_theme.palette_snapshot()
        target = next(key for key in ui_theme.THEME_NAMES
                      if key != ui_theme.current_theme())
        after = ui_theme.PALETTES[target]

        dialog = CTkToplevel(self.app)
        box = CTkFrame(dialog, fg_color=before["BG_CARD"], corner_radius=8)
        box.pack(padx=10, pady=10)
        label = CTkLabel(dialog, text="test", text_color=before["TEXT_MAIN"])
        label.pack(padx=10)
        _pump(self.app, 10)

        ui_theme.apply_palette(target)
        try:
            changed = ui_theme.retheme_dialogs(self.app, before,
                                               ui_theme.palette_snapshot())
            self.assertGreater(changed, 0)
            self.assertEqual(str(box.cget("fg_color")).lower(),
                             str(after["BG_CARD"]).lower())
            self.assertEqual(str(label.cget("text_color")).lower(),
                             str(after["TEXT_MAIN"]).lower())
        finally:
            dialog.destroy()
            _pump(self.app, 5)


    def test_bot_card_buttons_fit_at_min_width(self):
        long_name = "MojDlhyNazovBotaPreServer"
        short_name = "Bot A"
        for name, folder_name in ((long_name, "dlhy"), (short_name, "kratky")):
            project = Path(self._tmp.name) / folder_name
            project.mkdir()
            (project / "bot.py").write_text("print('x')\n", encoding="utf-8")
            self.app.process_manager.add_bot(name, str(project))
        self.app.switch_page("Runner")
        _pump(self.app, 40)
        self.app.refresh_bots_list()
        _pump(self.app, 30)

        def find(widget, cls, needle):
            for child in widget.winfo_children():
                if isinstance(child, cls) and needle in str(child.cget("text")):
                    return child
                found = find(child, cls, needle)
                if found is not None:
                    return found
            return None

        def card(name_text):
            name = find(self.app.bots_container, CTkLabel, name_text)
            self.assertIsNotNone(name, "názov bota sa nenašiel")
            top = name.master.master
            more = find(top, CTkButton, botforge.tr("Viac"))
            self.assertIsNotNone(more, "tlačidlo '⋯ Viac' sa nenašlo")
            return name, top, more

        def check(name, top, more):
            """Overí šírku tlačidiel a vráti riadok, v ktorom sedia."""
            _pump(self.app, 25)
            btns = more.master
            for btn in btns.winfo_children():
                self.assertGreaterEqual(
                    btn.winfo_width(), btn.winfo_reqwidth() - 2,
                    f"tlačidlo {btn.cget('text')!r} je zúžené")
            self.assertGreaterEqual(more.winfo_width(), 80)
            row = int(btns.grid_info()["row"])
            if row == 0:
                self.assertLessEqual(name.winfo_rootx() + name.winfo_width(),
                                     btns.winfo_rootx(),
                                     "tlačidlá prekrývajú názov bota")
            self.assertLessEqual(name.winfo_rootx() + name.winfo_width(),
                                 top.winfo_rootx() + top.winfo_width(),
                                 "názov bota je odrezaný")
            return row

        # Okno nemôže byť širšie ako obrazovka: na runneri (1024x768) sa
        # požiadavka na 1140 px oreže na ~1028 px, preto berieme najväčšiu
        # šírku, akú obrazovka dovolí (minimálna šírka okna je 1000 px).
        wide = max(1000, min(1140, self.app.winfo_screenwidth() - 20))
        self.app.geometry(f"{wide}x720")
        _pump(self.app, 25)

        # Krátky názov: tlačidlá sedia v riadku s názvom na každej obrazovke.
        short_label, short_top, short_more = card(short_name)
        self.assertEqual(check(short_label, short_top, short_more), 0,
                         "pri širokom okne majú byť tlačidlá v riadku s názvom")

        # Dlhý názov: v riadku s názvom, ak je okno naozaj dosť široké.
        long_label, long_top, long_more = card(long_name)
        need = (long_label.master.winfo_reqwidth()
                + long_more.master.winfo_reqwidth() + 16)
        if long_top.winfo_width() >= need:
            self.assertEqual(check(long_label, long_top, long_more), 0,
                             "pri širokom okne majú byť tlačidlá v riadku "
                             "s názvom")

        # Úzke okno (minimum aplikácie): tlačidlá pod názvom.
        self.app.geometry("1000x660")
        self.assertEqual(check(long_label, long_top, long_more), 1,
                         "pri úzkom okne sa tlačidlá nepresunuli pod názov")


if __name__ == "__main__":
    unittest.main()
