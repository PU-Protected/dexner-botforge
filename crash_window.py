"""Dexner BotForge - prehľad pádov za posledné dni."""

import customtkinter as ctk

import bot_history
import crash_overview
from i18n import tr
from ui_theme import (BG_CARD, BG_DARK, BG_PANEL, BORDER, RADIUS_SM,
                      TEXT_DIM, TEXT_FAINT, TEXT_MAIN, WARNING, center_window,
                      font, mono)


class CrashWindow(ctk.CTkToplevel):
    """Jednoduchý prehľad: koľko pádov, prečo a kedy naposledy."""

    def __init__(self, parent, days: int = 7):
        super().__init__(parent)
        self.days = days

        self.title(tr("Prehľad pádov") + " — Dexner BotForge")
        self.configure(fg_color=BG_DARK)
        self.transient(parent)
        self.minsize(560, 420)
        center_window(self, 720, 560, parent)
        try:
            self.grab_set()
        except Exception:
            pass

        header = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text=tr("Prehľad pádov"),
                     font=font(20, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=28, pady=(20, 0))
        ctk.CTkLabel(header,
                     text=tr("Pády z histórie za posledných {days} dní. "
                             "Bez zbierania nových dát.",
                             days=days),
                     font=font(10), text_color=TEXT_DIM, anchor="w",
                     justify="left", wraplength=600).pack(
            fill="x", padx=28, pady=(0, 14))

        self.body = ctk.CTkScrollableFrame(self, fg_color=BG_DARK,
                                           corner_radius=0)
        self.body.pack(fill="both", expand=True, padx=(24, 12), pady=(8, 8))

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=28, pady=(0, 18))
        self.status = ctk.CTkLabel(footer, text="", font=font(9),
                                   text_color=TEXT_DIM, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(footer, text=tr("Zavrieť"), width=100, height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.destroy).pack(side="right")

        self.refresh()

    def refresh(self):
        for widget in self.body.winfo_children():
            widget.destroy()
        rows = crash_overview.summary(self.days)
        if not rows:
            ctk.CTkLabel(self.body,
                         text=tr("Za posledných {days} dní nebol žiadny pád.",
                                 days=self.days),
                         font=font(12), text_color=TEXT_DIM).pack(pady=40)
            self.status.configure(text=tr("Pády: 0"), text_color=TEXT_DIM)
            return

        for row in rows:
            card = ctk.CTkFrame(self.body, fg_color=BG_CARD,
                                corner_radius=RADIUS_SM, border_width=1,
                                border_color=BORDER)
            card.pack(fill="x", padx=8, pady=6)
            head = ctk.CTkFrame(card, fg_color="transparent")
            head.pack(fill="x", padx=14, pady=(10, 2))
            ctk.CTkLabel(head, text=row["bot"], font=font(13, "bold"),
                         text_color=TEXT_MAIN, anchor="w").pack(side="left")
            ctk.CTkLabel(head,
                         text=tr("Pády: {count}", count=row["crashes"]),
                         font=font(10, "bold"), text_color=WARNING).pack(
                side="left", padx=(12, 0))
            ctk.CTkLabel(head,
                         text=tr("Uptime: {value}",
                                 value=bot_history.format_duration(
                                     row.get("uptime", 0))),
                         font=mono(8), text_color=TEXT_FAINT).pack(
                side="right")
            reason = row.get("reason") or row.get("last_message") or ""
            if reason:
                ctk.CTkLabel(card, text=reason, font=mono(9),
                             text_color=TEXT_DIM, anchor="w",
                             justify="left", wraplength=620).pack(
                    fill="x", padx=14, pady=(0, 2))
            ctk.CTkLabel(card,
                         text=tr("Naposledy: {when}", when=row.get("last_at")
                                 .replace("T", " ")[:19]),
                         font=mono(8), text_color=TEXT_FAINT,
                         anchor="w").pack(fill="x", padx=14, pady=(0, 10))

        self.status.configure(
            text=tr("Spolu pádov: {count}",
                    count=crash_overview.total_crashes(rows)),
            text_color=WARNING)
