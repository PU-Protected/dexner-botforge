"""Dexner BotForge - tutoriál pri prvom spustení.

Okno sa zobrazí po prvom prihlásení a je preložené do jazyka, ktorý si
používateľ vybral. Po zavretí (aj po preskočení) sa uloží príznak
``tutorial_done``, takže sa už sám neotvára. V Nastaveniach sa dá spustiť
znova.
"""

import customtkinter as ctk

from app_config import save_setting
from i18n import tr
from ui_theme import (ACCENT, ACCENT_HOVER, ACCENT_SOFT, BG_CARD, BG_DARK,
                      BG_INPUT, BG_PANEL, BORDER, BORDER_SOFT, RADIUS,
                      RADIUS_SM, TEXT_DIM, TEXT_FAINT, TEXT_MAIN,
                      apply_theme, center_window, font, mono)

apply_theme()

# (titulok, text) - kľúče sú zdrojové slovenské texty prekladané cez tr()
STEPS = (
    ("Vitaj v Dexner BotForge",
     "Táto appka ťa prevedie od nápadu k hotovému Discord botovi. "
     "V piatich krokoch si ukážeme, kde čo je."),
    ("1 · Vytvor bota",
     "V Builderi otvor wizard, vyber príkazy a jazyk odpovedí bota. "
     "BotForge vytvorí celý projekt — cogs, README, start.bat aj watermark."),
    ("2 · Uprav kód priamo v appke",
     "Na stránke Kód otvoríš súbory bota, skontroluješ chyby a jedným "
     "kliknutím ich auto-opravíš. Každá chyba má číslo riadku a skočíš naň."),
    ("3 · Spusti a sleduj bota",
     "V Runneri bota pridáš a spustíš, v Konzole vidíš jeho výstup "
     "a v Monitore CPU, RAM, disk aj logy."),
    ("4 · Všetko v tvojom jazyku",
     "Jazyk appky zmeníš v Nastaveniach — prepne sa celé rozhranie, wizard "
     "aj texty vygenerovaného bota. Tutoriál si tu môžeš spustiť znova."),
)


class TutorialWindow(ctk.CTkToplevel):
    """Modálne okno s krátkym sprievodcom."""

    def __init__(self, master, on_finish=None):
        super().__init__(master)
        self.master_window = master
        self.on_finish = on_finish
        self.index = 0

        self.title(f"{tr('Tutoriál')} — Dexner BotForge")
        self.configure(fg_color=BG_DARK)
        self.resizable(False, False)
        self.transient(master)
        center_window(self, 660, 470, master)

        try:
            self.grab_set()
        except Exception:
            pass

        self.protocol("WM_DELETE_WINDOW", self.finish)

        card = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=18,
                            border_width=1, border_color=BORDER)
        card.pack(fill="both", expand=True, padx=22, pady=22)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(22, 0))

        badge = ctk.CTkLabel(header, text="⚡", width=38, height=38,
                             fg_color=ACCENT_SOFT, corner_radius=10,
                             font=font(18), text_color=ACCENT)
        badge.pack(side="left")
        badge.pack_propagate(False)

        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(titles, text="DEXNER BOTFORGE", font=mono(8, "bold"),
                     text_color=ACCENT).pack(anchor="w")
        self.counter_label = ctk.CTkLabel(titles, text="", font=font(9),
                                          text_color=TEXT_FAINT)
        self.counter_label.pack(anchor="w")

        self.body = ctk.CTkFrame(card, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=28, pady=(22, 0))

        self.dots = ctk.CTkFrame(card, fg_color="transparent")
        self.dots.pack(fill="x", padx=28, pady=(18, 0))

        footer = ctk.CTkFrame(card, fg_color="transparent")
        footer.pack(fill="x", padx=28, pady=(16, 22))

        self.skip_btn = ctk.CTkButton(
            footer, text=tr("Preskočiť"), width=110, height=40,
            fg_color="transparent", hover_color=BG_CARD,
            text_color=TEXT_DIM, font=font(11), command=self.finish)
        self.skip_btn.pack(side="left")

        self.next_btn = ctk.CTkButton(
            footer, text=tr("Ďalej"), width=150, height=40,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=BG_DARK,
            font=font(11, "bold"), corner_radius=RADIUS_SM,
            command=self.next_step)
        self.next_btn.pack(side="right")

        self.back_btn = ctk.CTkButton(
            footer, text=tr("Späť"), width=110, height=40,
            fg_color=BG_INPUT, hover_color=BG_CARD, border_width=1,
            border_color=BORDER, text_color=TEXT_MAIN, font=font(11),
            corner_radius=RADIUS_SM, command=self.prev_step)
        self.back_btn.pack(side="right", padx=(0, 8))

        ctk.CTkLabel(card, text="dexner.xyz", font=font(8),
                     text_color=TEXT_FAINT).pack(side="bottom", pady=(0, 8))

        self.render()
        self.after(60, self._focus)

    def _focus(self):
        try:
            self.lift()
            self.focus_force()
        except Exception:
            pass

    # ---------- KROKY ----------
    def render(self):
        for widget in list(self.body.winfo_children()):
            widget.destroy()

        title, text = STEPS[self.index]
        ctk.CTkLabel(self.body, text=tr(title), font=font(21, "bold"),
                     text_color=TEXT_MAIN, anchor="w", justify="left",
                     wraplength=540).pack(fill="x")
        ctk.CTkLabel(self.body, text=tr(text), font=font(12),
                     text_color=TEXT_DIM, anchor="w", justify="left",
                     wraplength=540).pack(fill="x", pady=(10, 0))

        self.counter_label.configure(
            text=tr("Krok {current} z {total}",
                    current=self.index + 1, total=len(STEPS)))

        for widget in list(self.dots.winfo_children()):
            widget.destroy()
        for index in range(len(STEPS)):
            active = index == self.index
            ctk.CTkLabel(
                self.dots, text="", width=26 if active else 10, height=6,
                fg_color=ACCENT if active else BORDER_SOFT,
                corner_radius=3).pack(side="left", padx=3)

        self.back_btn.configure(state="normal" if self.index else "disabled")
        last = self.index == len(STEPS) - 1
        self.next_btn.configure(text=tr("Začať") if last else tr("Ďalej"))
        self.skip_btn.configure(text=tr("Preskočiť") if not last else tr("Zavrieť"))

    def next_step(self):
        if self.index >= len(STEPS) - 1:
            self.finish()
            return
        self.index += 1
        self.render()

    def prev_step(self):
        if self.index == 0:
            return
        self.index -= 1
        self.render()

    def finish(self):
        try:
            save_setting("tutorial_done", True)
        except Exception:
            pass
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        if self.on_finish:
            try:
                self.on_finish()
            except Exception:
                pass


def show_tutorial(master, on_finish=None) -> TutorialWindow:
    """Otvorí tutoriál a vráti jeho okno."""
    return TutorialWindow(master, on_finish=on_finish)
