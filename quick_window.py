"""Dexner BotForge - správa rýchlych odpovedí pre tickety."""

import customtkinter as ctk
from tkinter import messagebox

import quick_replies
from i18n import tr
from ui_theme import (ACCENT, ACCENT_HOVER, BG_CARD, BG_CARD_HOVER, BG_DARK,
                      BG_INPUT, BG_PANEL, BORDER, ERROR_RED, RADIUS_SM,
                      TEXT_DIM, TEXT_FAINT, TEXT_MAIN, center_window, font,
                      mono)


class QuickRepliesWindow(ctk.CTkToplevel):
    """Zoznam uložených odpovedí, pridanie a odstránenie."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title(tr("Rýchle odpovede") + " — Dexner BotForge")
        self.configure(fg_color=BG_DARK)
        self.transient(parent)
        self.minsize(620, 460)
        center_window(self, 720, 600, parent)
        try:
            self.grab_set()
        except Exception:
            pass

        header = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text=tr("Rýchle odpovede"),
                     font=font(20, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=28, pady=(20, 0))
        ctk.CTkLabel(header,
                     text=tr("Text sa v tickete vloží jedným kliknutím."),
                     font=font(10), text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=28, pady=(0, 14))

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(fill="both", expand=False, padx=28, pady=(14, 6))

        ctk.CTkLabel(form, text=tr("Názov"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x")
        self.title_entry = ctk.CTkEntry(form, height=36, fg_color=BG_INPUT,
                                        border_color=BORDER, border_width=1,
                                        corner_radius=RADIUS_SM,
                                        text_color=TEXT_MAIN, font=font(11))
        self.title_entry.pack(fill="x", pady=(2, 8))

        ctk.CTkLabel(form, text=tr("Text odpovede"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x")
        self.text_box = ctk.CTkTextbox(form, height=90, fg_color=BG_INPUT,
                                       border_width=1, border_color=BORDER,
                                       corner_radius=RADIUS_SM,
                                       text_color=TEXT_MAIN, font=font(11),
                                       wrap="word")
        self.text_box.pack(fill="x", pady=(2, 8))

        ctk.CTkButton(form, text=tr("Pridať odpoveď"), height=38,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"),
                      corner_radius=RADIUS_SM,
                      command=self.add).pack(fill="x")

        self.list_box = ctk.CTkScrollableFrame(self, fg_color=BG_DARK,
                                                corner_radius=0)
        self.list_box.pack(fill="both", expand=True, padx=(24, 12),
                           pady=(10, 8))

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=28, pady=(0, 18))
        self.status = ctk.CTkLabel(footer, text="", font=font(9),
                                   text_color=TEXT_DIM, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(footer, text=tr("Zavrieť"), width=100, height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.destroy).pack(side="right")

        self.refresh()

    def add(self):
        text = self.text_box.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning(tr("Rýchle odpovede"), tr("Napíš správu."),
                                   parent=self)
            return
        try:
            quick_replies.add(self.title_entry.get().strip(), text)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e), parent=self)
            return
        self.title_entry.delete(0, "end")
        self.text_box.delete("1.0", "end")
        self.refresh()

    def remove(self, index):
        if not messagebox.askyesno(tr("Odstrániť odpoveď"),
                                   tr("Naozaj odstrániť túto odpoveď?"),
                                   parent=self):
            return
        quick_replies.remove(index)
        self.refresh()

    def refresh(self):
        for widget in self.list_box.winfo_children():
            widget.destroy()
        items = quick_replies.load()
        if not items:
            ctk.CTkLabel(self.list_box,
                         text=tr("Zatiaľ nemáš uloženú odpoveď."),
                         font=font(11), text_color=TEXT_DIM).pack(pady=30)
            self.status.configure(text="", text_color=TEXT_DIM)
            return
        for index, item in enumerate(items):
            card = ctk.CTkFrame(self.list_box, fg_color=BG_CARD,
                                corner_radius=RADIUS_SM)
            card.pack(fill="x", padx=8, pady=(6, 0))
            ctk.CTkLabel(card, text=item["title"], font=font(11, "bold"),
                         text_color=TEXT_MAIN, anchor="w").pack(
                fill="x", padx=12, pady=(8, 0))
            ctk.CTkLabel(card, text=item["text"], font=mono(9),
                         text_color=TEXT_DIM, anchor="w", justify="left",
                         wraplength=460).pack(fill="x", padx=12, pady=(2, 6))
            ctk.CTkButton(card, text=tr("Odstrániť"), width=90, height=26,
                          fg_color=BG_PANEL, hover_color=ERROR_RED,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_DIM, font=font(9),
                          corner_radius=RADIUS_SM,
                          command=lambda i=index: self.remove(i)).pack(
                side="right", padx=10, pady=(0, 8))
        self.status.configure(text=tr("Uložené odpovede: {count}",
                                      count=len(items)),
                              text_color=TEXT_FAINT)
