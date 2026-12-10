"""
Dexner BotForge - Update Window
Okno s progress barom pri aktualizácii.
"""

import customtkinter as ctk
import threading
from tkinter import messagebox

from updater import Updater
import rollback
from i18n import tr
from app_config import APP_NAME, resource_path
from ui_theme import (ACCENT, ACCENT_HOVER, ACCENT_SOFT, BG_CARD, BG_DARK,
                      BG_INPUT, BG_PANEL, BORDER, BORDER_SOFT, ERROR_RED,
                      RADIUS, RADIUS_SM, SUCCESS_GREEN, SUCCESS_HOVER,
                      TEXT_DIM, TEXT_FAINT, TEXT_MAIN, apply_theme,
                      center_window, fade_in, font, mono)

apply_theme()


class UpdateWindow(ctk.CTkToplevel):
    """Okno s informáciou o novej verzii a progress barom."""

    def __init__(self, parent, updater: Updater):
        super().__init__(parent)
        self.updater = updater

        self.title(tr("Aktualizácia — Dexner BotForge"))
        self.configure(fg_color=BG_DARK)
        self.resizable(False, False)
        self.withdraw()

        try:
            self.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass

        # Vždy navrchu + modal
        self.transient(parent)
        self.attributes("-topmost", True)

        center_window(self, 540, 700, parent)

        self.build_ui()
        self.after(10, self._show)

    def _show(self):
        fade_in(self, 160)
        try:
            self.grab_set()
        except Exception:
            pass

    def build_ui(self):
        # Brand
        brand = ctk.CTkFrame(self, fg_color="transparent")
        brand.pack(fill="x", padx=30, pady=(24, 0))

        logo = ctk.CTkFrame(brand, width=36, height=36, fg_color=ACCENT_SOFT,
                            corner_radius=10, border_width=1, border_color=BORDER)
        logo.pack(side="left")
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="⚡", font=font(17),
                     text_color=ACCENT).pack(expand=True)

        ctk.CTkLabel(brand, text="DEXNER  ·  UPDATER", font=mono(9, "bold"),
                     text_color=TEXT_FAINT).pack(side="left", padx=(10, 0))

        ctk.CTkLabel(self, text=tr("Nová verzia je pripravená."),
                     font=font(23, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=30, pady=(18, 2))
        ctk.CTkLabel(self, text=tr("Stiahni a nainštaluj ju priamo odtiaľto."),
                     font=font(11), text_color=TEXT_DIM,
                     anchor="w").pack(fill="x", padx=30, pady=(0, 16))

        if self.updater.manifest_error:
            ctk.CTkLabel(self, text=self.updater.manifest_error,
                         font=font(9), text_color=ERROR_RED, anchor="w",
                         justify="left", wraplength=470).pack(
                fill="x", padx=30, pady=(0, 12))

        # Verzie
        versions = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=RADIUS,
                                border_width=1, border_color=BORDER_SOFT)
        versions.pack(fill="x", padx=30)

        for label, value, color in [
            (tr("AKTUÁLNA"), self.updater.get_current_version(), TEXT_DIM),
            (tr("NOVÁ"), self.updater.get_latest_version(), SUCCESS_GREEN),
        ]:
            block = ctk.CTkFrame(versions, fg_color="transparent")
            block.pack(side="left", fill="both", expand=True, padx=18, pady=14)
            ctk.CTkLabel(block, text=label, font=mono(8, "bold"),
                         text_color=TEXT_FAINT, anchor="w").pack(fill="x")
            ctk.CTkLabel(block, text=value, font=mono(17, "bold"),
                         text_color=color, anchor="w").pack(fill="x", pady=(2, 0))

        ctk.CTkLabel(versions, text="→", font=font(18),
                     text_color=TEXT_FAINT).pack(side="left")

        # Release notes
        ctk.CTkLabel(self, text=tr("ČO JE NOVÉ"), font=mono(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=32, pady=(18, 6))

        notes_card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=RADIUS,
                                  border_width=1, border_color=BORDER_SOFT)
        notes_card.pack(fill="both", expand=True, padx=30)

        notes_box = ctk.CTkTextbox(notes_card, height=210, fg_color=BG_INPUT,
                                   border_width=0, corner_radius=RADIUS_SM,
                                   text_color=TEXT_DIM, font=font(10),
                                   wrap="word")
        notes_box.pack(fill="both", expand=True, padx=12, pady=12)
        notes_box.insert("1.0", self.updater.get_release_notes())
        notes_box.configure(state="disabled")

        # Progress (skrytý na začiatok)
        self.progress_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.progress_frame.pack(fill="x", padx=30, pady=(14, 0))

        self.progress_label = ctk.CTkLabel(self.progress_frame, text="",
                                            font=font(10), text_color=TEXT_DIM,
                                            anchor="w")
        self.progress_label.pack(fill="x")

        self.progress_bar = ctk.CTkProgressBar(self.progress_frame, height=8,
                                                corner_radius=4,
                                                progress_color=ACCENT,
                                                fg_color=BG_INPUT)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", pady=(6, 0))
        self.progress_frame.pack_forget()

        # Tlačidlá
        self.buttons = ctk.CTkFrame(self, fg_color="transparent")
        self.buttons.pack(fill="x", padx=30, pady=(20, 26))

        self.update_btn = ctk.CTkButton(
            self.buttons, text=tr("Aktualizovať teraz  →"), height=46,
            font=font(12, "bold"), fg_color=ACCENT,
            hover_color=ACCENT_HOVER, text_color=BG_DARK,
            corner_radius=RADIUS_SM, command=self.start_update)
        self.update_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))
        if self.updater.manifest_error:
            self.update_btn.configure(state="disabled",
                                      text=tr("Aktualizácia zablokovaná"))

        self.later_btn = ctk.CTkButton(
            self.buttons, text=tr("Neskôr"), width=100, height=46,
            font=font(11), fg_color=BG_CARD, hover_color=BG_PANEL,
            border_width=1, border_color=BORDER, text_color=TEXT_DIM,
            corner_radius=RADIUS_SM, command=self.destroy)
        self.later_btn.pack(side="right", padx=(6, 0))

        if rollback.available():
            ctk.CTkButton(
                self, text=tr("Vrátiť predošlú verziu {version}",
                              version=rollback.version() or ""),
                height=32, fg_color="transparent", hover_color=BG_CARD,
                text_color=WARNING, font=font(9),
                corner_radius=RADIUS_SM,
                command=self._rollback).pack(fill="x", padx=30, pady=(0, 4))

        ctk.CTkLabel(self, text=tr("{name} — bezpečná aktualizácia z GitHubu",
                                  name=APP_NAME),
                     font=font(9), text_color=TEXT_FAINT).pack(pady=(0, 16))

    def _rollback(self):
        """Vráti .exe z predošlej verzie (až po zavretí appky)."""
        if not messagebox.askyesno(
                tr("Vrátiť predošlú verziu"),
                tr("Appka sa zavrie a spustí sa predošlá verzia. "
                   "Pokračovať?"), parent=self):
            return
        try:
            rollback.apply_rollback()
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e), parent=self)

    # ---------- UPDATE PROCES ----------
    def start_update(self):
        self.update_btn.configure(state="disabled", text=tr("Sťahujem…"))
        self.later_btn.configure(state="disabled")

        self.progress_frame.pack(fill="x", padx=30, pady=(14, 0))
        self.progress_label.configure(text=tr("Pripravujem sťahovanie…"),
                                      text_color=TEXT_DIM)

        threading.Thread(target=self.do_download, daemon=True).start()

    def do_download(self):
        def progress(percent):
            self.after(0, lambda: self.update_progress(percent))

        try:
            path = self.updater.download_update(progress_callback=progress)
            self.after(0, lambda: self.install(path))
        except Exception as e:
            self.after(0, lambda: messagebox.showerror(
                tr("Chyba"), tr("Sťahovanie zlyhalo:\n{e}", e=e), parent=self))
            self.after(0, lambda: self.update_btn.configure(
                state="normal", text=tr("Aktualizovať teraz  →")))

    def update_progress(self, percent):
        self.progress_bar.set(percent / 100)
        if self.updater.delta_planned:
            text = tr("Sťahujem len zmeny… {percent}%", percent=percent)
        else:
            text = tr("Sťahujem… {percent}%", percent=percent)
        self.progress_label.configure(text=text, text_color=TEXT_DIM)

    def install(self, path):
        self.progress_label.configure(text=tr("✓ Hotovo! Reštartujem aplikáciu…"),
                                       text_color=SUCCESS_GREEN)
        self.progress_bar.set(1)
        self.update_idletasks()
        self.after(1500, lambda: self._apply(path))

    def _apply(self, path):
        try:
            self.updater.apply_update(path)
        except Exception as e:
            messagebox.showerror(tr("Chyba"),
                                 tr("Aktualizáciu sa nepodarilo spustiť:\n{e}", e=e),
                                 parent=self)
