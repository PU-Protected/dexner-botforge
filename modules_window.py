"""Dexner BotForge - knižnica hotových modulov.

Okno vyberie bota, ponúkne hotové moduly (moderácia, uvítanie, tickety) a pred
zápisom ukáže diff. Zápis ide cez `project_write` (validácia, snapshot, undo),
takže sa dá vrátiť. Žiadne AI, žiadna sieť.
"""

import os

import customtkinter as ctk
from tkinter import messagebox

import bot_modules
import project_write
from i18n import tr
from ui_theme import (ACCENT, ACCENT_HOVER, BG_CARD, BG_CARD_HOVER, BG_DARK,
                      BG_INPUT, BG_PANEL, BORDER, BORDER_SOFT, ERROR_RED,
                      RADIUS, RADIUS_SM, SUCCESS_GREEN, TEXT_DIM, TEXT_FAINT,
                      TEXT_MAIN, center_window, font, mono)

WINDOW_W = 900
WINDOW_H = 760


class ModuleLibraryWindow(ctk.CTkToplevel):
    """Výber hotových modulov a náhľad zmien pred zápisom."""

    def __init__(self, parent, process_manager=None, on_done=None,
                 bot_name: str = ""):
        super().__init__(parent)
        self.process_manager = process_manager
        self.on_done = on_done
        self.wanted_bot = str(bot_name or "")
        self.selected = {}
        self.last_rows = []

        self.title(tr("Knižnica modulov") + " — Dexner BotForge")
        self.configure(fg_color=BG_DARK)
        self.transient(parent)
        self.minsize(780, 600)
        center_window(self, WINDOW_W, WINDOW_H, parent)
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
        messagebox.showinfo(tr("Knižnica modulov"), tr("Zatiaľ žiadni boti."),
                            parent=self)
        self.destroy()

    # ---------- POMOCNÉ ----------
    def _bot_names(self):
        try:
            bots = self.process_manager.get_all() if self.process_manager else []
            return [bot.name for bot in bots]
        except Exception:
            return []

    def _bot(self):
        name = self.bot_var.get() if hasattr(self, "bot_var") else ""
        if not self.process_manager or not name:
            return None
        try:
            return self.process_manager.get_bot(name)
        except Exception:
            return None

    def _selected(self):
        return [module_id for module_id, var in self.selected.items() if var.get()]

    # ---------- UI ----------
    def build_ui(self, names):
        header = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text="🧩  " + tr("Knižnica modulov"),
                     font=font(19, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=24, pady=(16, 0))
        ctk.CTkLabel(header,
                     text=tr("Hotové moduly bez AI. Vyber moduly a pozri si "
                             "zmeny pred zápisom."),
                     font=font(10), text_color=TEXT_DIM, anchor="w",
                     justify="left", wraplength=780).pack(
            fill="x", padx=24, pady=(2, 14))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=12)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(body, fg_color=BG_CARD, corner_radius=RADIUS,
                           border_width=1, border_color=BORDER_SOFT)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        pick_row = ctk.CTkFrame(top, fg_color="transparent")
        pick_row.pack(fill="x", padx=16, pady=(12, 4))
        ctk.CTkLabel(pick_row, text=tr("Bot"), font=font(10, "bold"),
                     text_color=TEXT_DIM).pack(side="left")
        default = self.wanted_bot if self.wanted_bot in names else names[0]
        self.bot_var = ctk.StringVar(value=default)
        ctk.CTkOptionMenu(pick_row, variable=self.bot_var, values=names,
                          height=32, width=260, fg_color=BG_INPUT,
                          button_color=BG_INPUT,
                          button_hover_color=BG_CARD_HOVER,
                          text_color=TEXT_MAIN, font=font(10),
                          dropdown_fg_color=BG_CARD,
                          dropdown_text_color=TEXT_MAIN,
                          command=lambda _value: self.refresh_preview()).pack(
            side="left", padx=(10, 0))

        self.path_label = ctk.CTkLabel(top, text="", font=mono(8),
                                       text_color=TEXT_FAINT, anchor="w",
                                       justify="left", wraplength=800)
        self.path_label.pack(fill="x", padx=16, pady=(0, 10))

        middle = ctk.CTkFrame(body, fg_color="transparent")
        middle.grid(row=1, column=0, sticky="nsew")
        middle.grid_columnconfigure(0, weight=1)
        middle.grid_columnconfigure(1, weight=1)
        middle.grid_rowconfigure(0, weight=1)

        self.modules_box = ctk.CTkScrollableFrame(
            middle, fg_color=BG_CARD, corner_radius=RADIUS, border_width=1,
            border_color=BORDER_SOFT)
        self.modules_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        for module in bot_modules.MODULES:
            self._module_card(module)

        options = ctk.CTkFrame(middle, fg_color=BG_CARD, corner_radius=RADIUS,
                               border_width=1, border_color=BORDER_SOFT)
        options.grid(row=0, column=1, sticky="nsew")

        ctk.CTkLabel(options, text=tr("Uvítacia správa"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=14, pady=(14, 2))
        self.welcome_entry = ctk.CTkEntry(
            options, height=32, fg_color=BG_INPUT, border_color=BORDER,
            border_width=1, corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
            font=font(10))
        self.welcome_entry.pack(fill="x", padx=14)
        self.welcome_entry.insert(0, tr("Vitaj na serveri, {member}!"))

        ctk.CTkLabel(options, text=tr("Názov panelu ticketov"),
                     font=font(10, "bold"), text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=14, pady=(10, 2))
        self.ticket_entry = ctk.CTkEntry(
            options, height=32, fg_color=BG_INPUT, border_color=BORDER,
            border_width=1, corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
            font=font(10))
        self.ticket_entry.pack(fill="x", padx=14)
        self.ticket_entry.insert(0, tr("Podpora"))

        ctk.CTkLabel(options,
                     text=tr("Moduly používajú texty v angličtine, aby fungovali "
                             "na každom serveri. Tieto dve polia sa vložia do kódu."),
                     font=font(9), text_color=TEXT_FAINT, anchor="w",
                     justify="left", wraplength=360).pack(
            fill="x", padx=14, pady=(10, 12))

        ctk.CTkLabel(body, text=tr("NÁHĽAD"), font=mono(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").grid(
            row=2, column=0, sticky="ew", pady=(10, 4))

        self.preview_box = ctk.CTkTextbox(
            body, height=180, fg_color=BG_INPUT, border_width=1,
            border_color=BORDER_SOFT, corner_radius=RADIUS_SM,
            text_color=TEXT_DIM, font=mono(9), wrap="none")
        self.preview_box.grid(row=3, column=0, sticky="nsew")
        body.grid_rowconfigure(3, weight=1)

        self.status = ctk.CTkLabel(self, text="", font=font(9),
                                   text_color=TEXT_DIM, anchor="w")
        self.status.pack(fill="x", padx=24, pady=(2, 0))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=20, pady=(8, 16))

        ctk.CTkButton(buttons, text=tr("Náhľad zmien"), height=38, width=150,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.refresh_preview).pack(side="left")

        ctk.CTkButton(buttons, text=tr("Pridať moduly"), height=38,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"),
                      corner_radius=RADIUS_SM,
                      command=self.apply).pack(side="left", padx=(8, 0),
                                               fill="x", expand=True)

        ctk.CTkButton(buttons, text=tr("Vrátiť poslednú generáciu"), height=38,
                      width=190, fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(9),
                      corner_radius=RADIUS_SM,
                      command=self.undo_last).pack(side="left", padx=(8, 0))

        ctk.CTkButton(buttons, text=tr("Zavrieť"), height=38, width=100,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.destroy).pack(side="right")

        self.refresh_preview()

    def _module_card(self, module):
        card = ctk.CTkFrame(self.modules_box, fg_color=BG_PANEL,
                            corner_radius=RADIUS_SM)
        card.pack(fill="x", padx=10, pady=(10, 0))

        variable = ctk.BooleanVar(value=False)
        self.selected[module["id"]] = variable

        ctk.CTkCheckBox(card, text=f"{module['emoji']}  {tr(module['name'])}",
                        variable=variable, font=font(12, "bold"),
                        text_color=TEXT_MAIN, border_color=BORDER,
                        fg_color=ACCENT, hover_color=ACCENT_HOVER,
                        checkmark_color=BG_DARK,
                        command=self.refresh_preview).pack(
            anchor="w", padx=12, pady=(10, 0))

        ctk.CTkLabel(card, text=tr(module["description"]), font=font(9),
                     text_color=TEXT_DIM, anchor="w", justify="left",
                     wraplength=360).pack(fill="x", padx=14, pady=(2, 0))

        ctk.CTkLabel(card, text=" ".join(module["commands"]), font=mono(8),
                     text_color=TEXT_FAINT, anchor="w", justify="left",
                     wraplength=360).pack(fill="x", padx=14, pady=(4, 0))

        ctk.CTkLabel(card, text=module["permissions"], font=mono(8),
                     text_color=TEXT_FAINT, anchor="w", justify="left",
                     wraplength=360).pack(fill="x", padx=14, pady=(0, 10))

    # ---------- NÁHĽAD ----------
    def _collect(self):
        bot = self._bot()
        if bot is None:
            return None
        root = str(getattr(bot, "project_dir", "") or "")
        language = bot_modules.bot_language(root) if os.path.isdir(root) else "py"
        files = bot_modules.build_files(self._selected(),
                                        self.welcome_entry.get().strip(),
                                        self.ticket_entry.get().strip(),
                                        language=language)
        return bot, files, root

    def _show(self, text, color=TEXT_DIM):
        self.preview_box.configure(state="normal")
        self.preview_box.delete("1.0", "end")
        self.preview_box.insert("end", text)
        self.preview_box.configure(state="disabled")
        self.status.configure(text=text.splitlines()[0][:120] if text else "",
                              text_color=color)

    def refresh_preview(self):
        if not hasattr(self, "preview_box"):
            return
        collected = self._collect()
        if collected is None:
            return
        bot, files, root = collected
        self.path_label.configure(text=root)
        self.last_rows = []

        if not os.path.isdir(root):
            self._show(tr("Priečinok {path} neexistuje.", path=root), ERROR_RED)
            return
        if not files:
            self._show(tr("Vyber aspoň jeden modul."))
            return

        rows = project_write.diff_project(root, files)
        problems = project_write.validate_files(files)
        self.last_rows = rows

        counts = project_write.summarize_diff(rows)
        lines = [tr("Nové: {added} · zmenené: {changed} · bez zmeny: {unchanged}",
                    added=counts["added"], changed=counts["changed"],
                    unchanged=counts["unchanged"]), ""]
        lines.append(project_write.format_diff(rows))
        if problems:
            lines.append("")
            lines.append(tr("Problémy:"))
            lines.extend(f"• {item['path']}: {item['problem']}" for item in problems)
        detail = project_write.unified_preview(root, files, limit=80)
        if detail:
            lines.append("")
            lines.append(detail)
        self._show("\n".join(lines),
                   ERROR_RED if problems else SUCCESS_GREEN)

    # ---------- ZÁPIS ----------
    def apply(self):
        collected = self._collect()
        if collected is None:
            return
        bot, files, root = collected
        name = str(getattr(bot, "name", "") or os.path.basename(root))
        if not files:
            messagebox.showwarning(tr("Knižnica modulov"),
                                   tr("Vyber aspoň jeden modul."), parent=self)
            return
        if not os.path.isdir(root):
            messagebox.showerror(tr("Chyba"),
                                 tr("Priečinok {path} neexistuje.", path=root),
                                 parent=self)
            return
        rows = project_write.diff_project(root, files)
        problems = project_write.validate_files(files)
        counts = project_write.summarize_diff(rows)
        summary = tr("Nové: {added} · zmenené: {changed} · bez zmeny: {unchanged}",
                     added=counts["added"], changed=counts["changed"],
                     unchanged=counts["unchanged"])
        preview = project_write.format_diff(rows)
        if problems:
            listing = "\n".join(f"• {item['path']}: {item['problem']}"
                                for item in problems)
            summary += "\n\n" + tr("Problémy:") + "\n" + listing
        if not messagebox.askyesno(tr("Náhľad zmien"),
                                   summary + "\n\n" + preview, parent=self):
            return

        try:
            result = project_write.apply_to_root(root, name, files)
        except Exception as e:
            messagebox.showerror(tr("Chyba"),
                                 tr("Zápis zlyhal: {e}", e=e), parent=self)
            return

        written = len(result.get("written") or [])
        self.status.configure(
            text=tr("Moduly pridané do {path}.", path=root) +
                 f" ({written})",
            text_color=SUCCESS_GREEN)
        self.refresh_preview()
        if self.on_done:
            try:
                self.on_done()
            except Exception:
                pass
        messagebox.showinfo(
            "Dexner BotForge",
            tr("Moduly pridané do {path}.", path=root) + "\n\n" +
            tr("Spusti bota znova, aby sa nové príkazy načítali."),
            parent=self)

    def undo_last(self):
        bot = self._bot()
        if bot is None:
            return
        name = str(getattr(bot, "name", "") or "")
        if not name:
            return
        if not messagebox.askyesno(
                tr("Vrátiť poslednú generáciu"),
                tr("Vrátiť projekt {name} do stavu pred posledným zápisom?",
                   name=name), parent=self):
            return
        try:
            result = project_write.undo_last(name)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e), parent=self)
            return
        self.status.configure(
            text=tr("Vrátené: {restored} obnovených, {removed} zmazaných.",
                    restored=result["restored"], removed=result["removed"]),
            text_color=SUCCESS_GREEN)
        self.refresh_preview()
