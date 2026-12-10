"""Dexner BotForge - história verzií projektu.

Ukazuje snapshoty, ktoré ukladá ``project_write`` pri AI zápise aj pri
knižnici modulov. Každý snapshot sa dá pozrieť (diff) a vrátiť.
"""

import os

import customtkinter as ctk
from tkinter import messagebox

import project_write
from i18n import tr
from ui_theme import (ACCENT, ACCENT_HOVER, BG_CARD, BG_CARD_HOVER, BG_DARK,
                      BG_INPUT, BG_PANEL, BORDER, BORDER_SOFT, ERROR_RED,
                      RADIUS, RADIUS_SM, SUCCESS_GREEN, TEXT_DIM, TEXT_FAINT,
                      TEXT_MAIN, center_window, font, mono)


class HistoryWindow(ctk.CTkToplevel):
    """Zoznam snapshotov bota a návrat k vybranému."""

    def __init__(self, parent, process_manager=None, on_done=None):
        super().__init__(parent)
        self.process_manager = process_manager
        self.on_done = on_done
        self.snapshot_path = ""

        self.title(tr("História verzií") + " — Dexner BotForge")
        self.configure(fg_color=BG_DARK)
        self.transient(parent)
        self.minsize(760, 560)
        center_window(self, 880, 680, parent)
        try:
            self.grab_set()
        except Exception:
            pass

        names = self._bot_names()
        if not names:
            self.after(50, self._no_bots)
            return
        self.build_ui(names)

    def _no_bots(self):
        messagebox.showinfo(tr("História verzií"), tr("Zatiaľ žiadni boti."),
                            parent=self)
        self.destroy()

    def _bot_names(self):
        try:
            bots = self.process_manager.get_all() if self.process_manager else []
            return [bot.name for bot in bots]
        except Exception:
            return []

    def _bot(self):
        name = self.bot_menu.get() if hasattr(self, "bot_menu") else ""
        if not self.process_manager or not name:
            return None
        try:
            return self.process_manager.get_bot(name)
        except Exception:
            return None

    def build_ui(self, names):
        header = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text=tr("História verzií"),
                     font=font(20, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=28, pady=(20, 0))
        ctk.CTkLabel(header,
                     text=tr("Každý zápis AI alebo modulu uloží snapshot. "
                             "Vyber verziu a vráť ju."),
                     font=font(10), text_color=TEXT_DIM, anchor="w",
                     justify="left", wraplength=720).pack(
            fill="x", padx=28, pady=(0, 16))

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=28, pady=(14, 6))
        self.bot_menu = ctk.CTkOptionMenu(
            top, values=names, width=220, height=36,
            fg_color=BG_CARD, button_color=BG_CARD_HOVER,
            button_hover_color=BORDER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_CARD, dropdown_text_color=TEXT_MAIN,
            font=font(11), command=lambda _v: self.refresh())
        self.bot_menu.pack(side="left")
        ctk.CTkButton(top, text=tr("Obnoviť zoznam"), width=130, height=36,
                      fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.refresh).pack(side="left", padx=(8, 0))

        self.list_box = ctk.CTkScrollableFrame(self, fg_color=BG_DARK,
                                                corner_radius=0, height=220)
        self.list_box.pack(fill="both", expand=True, padx=(28, 14),
                           pady=(4, 10))

        self.preview = ctk.CTkTextbox(self, height=170, fg_color=BG_INPUT,
                                      border_width=1, border_color=BORDER,
                                      corner_radius=RADIUS_SM,
                                      text_color=TEXT_DIM, font=mono(9),
                                      wrap="none")
        self.preview.pack(fill="x", padx=28, pady=(0, 8))
        self.preview.configure(state="disabled")

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=28, pady=(0, 20))
        self.status = ctk.CTkLabel(footer, text="", font=font(9),
                                   text_color=TEXT_DIM, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(footer, text=tr("Zavrieť"), width=100, height=36,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.destroy).pack(side="right")

        self.refresh()

    def _set_preview(self, text):
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", text)
        self.preview.configure(state="disabled")

    def refresh(self):
        bot = self._bot()
        for widget in self.list_box.winfo_children():
            widget.destroy()
        if bot is None:
            return
        name = str(getattr(bot, "name", "") or "")
        rows = project_write.list_snapshots(name)
        if not rows:
            ctk.CTkLabel(self.list_box,
                         text=tr("Pre tohto bota zatiaľ nie je žiadna "
                                 "uložená verzia."),
                         font=font(11), text_color=TEXT_DIM).pack(pady=30)
            self._set_preview("")
            return

        for row in rows:
            card = ctk.CTkFrame(self.list_box, fg_color=BG_PANEL,
                                corner_radius=RADIUS_SM)
            card.pack(fill="x", padx=8, pady=(6, 0))
            ctk.CTkLabel(card, text=str(row.get("at") or ""),
                         font=mono(9, "bold"), text_color=TEXT_MAIN,
                         anchor="w").pack(side="left", padx=12, pady=10)
            ctk.CTkLabel(card,
                         text=tr("Súbory: {count}",
                                 count=row.get("files", 0)),
                         font=font(9), text_color=TEXT_FAINT).pack(
                side="left", padx=(4, 0))
            ctk.CTkButton(
                card, text=tr("Vrátiť túto verziu"), width=140, height=28,
                fg_color=ACCENT, hover_color=ACCENT_HOVER,
                text_color=BG_DARK, font=font(9, "bold"),
                corner_radius=RADIUS_SM,
                command=lambda p=row["path"]: self.restore(p)).pack(
                side="right", padx=(4, 10), pady=8)
            ctk.CTkButton(
                card, text=tr("Náhľad"), width=80, height=28,
                fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
                border_width=1, border_color=BORDER,
                text_color=TEXT_MAIN, font=font(9),
                corner_radius=RADIUS_SM,
                command=lambda p=row["path"]: self.preview_snapshot(p)).pack(
                side="right", padx=4, pady=8)

        self.status.configure(text=tr("Verzie: {count}", count=len(rows)),
                              text_color=SUCCESS_GREEN)

    def preview_snapshot(self, path):
        self.snapshot_path = path
        detail = project_write.snapshot_diff(path)
        self._set_preview(detail or tr("Bez rozdielu."))

    def restore(self, path):
        bot = self._bot()
        name = str(getattr(bot, "name", "")) if bot else ""
        if not messagebox.askyesno(
                tr("Vrátiť túto verziu"),
                tr("Vrátiť projekt {name} do vybranej verzie?", name=name),
                parent=self):
            return
        try:
            result = project_write.restore_snapshot(path)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e), parent=self)
            return
        self.status.configure(
            text=tr("Vrátené: {restored} obnovených, {removed} zmazaných.",
                    restored=result["restored"], removed=result["removed"]),
            text_color=SUCCESS_GREEN)
        if self.on_done:
            try:
                self.on_done()
            except Exception:
                pass
        self.refresh()
