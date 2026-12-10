"""Dexner BotForge - cloud záloha botov.

Nahráva a sťahuje šifrované .bfpack z Firebase Storage. Sťahovanie vždy
končí v ``import_package``, takže sa obnovia aj boti do zoznamu.
"""

import os
import queue
import tempfile
import threading
from datetime import datetime

import customtkinter as ctk
from tkinter import filedialog, messagebox, simpledialog

import backup as backup_module
import cloud_backup
from i18n import tr
from ui_theme import (ACCENT, ACCENT_HOVER, BG_CARD, BG_CARD_HOVER, BG_DARK,
                      BG_PANEL, BORDER, ERROR_RED, RADIUS_SM, TEXT_DIM,
                      TEXT_FAINT, TEXT_MAIN, center_window, font, mono)


def _size_label(size) -> str:
    try:
        value = int(size or 0)
    except (TypeError, ValueError):
        value = 0
    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.1f} MB"
    return f"{max(1, value // 1024)} kB"


class CloudBackupWindow(ctk.CTkToplevel):
    """Zoznam cloudových záloh a nahranie novej."""

    def __init__(self, parent, process_manager=None, on_restored=None):
        super().__init__(parent)
        self.process_manager = process_manager
        self.on_restored = on_restored
        self.selected = ""

        self.title(tr("Cloud záloha") + " — Dexner BotForge")
        self.configure(fg_color=BG_DARK)
        self.transient(parent)
        self.minsize(620, 480)
        center_window(self, 760, 620, parent)
        try:
            self.grab_set()
        except Exception:
            pass

        header = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text=tr("Cloud záloha"), font=font(20, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=28, pady=(20, 0))
        ctk.CTkLabel(
            header,
            text=tr("Záloha je zašifrovaná heslom a patrí len tvojmu účtu."),
            font=font(10), text_color=TEXT_DIM, anchor="w",
            justify="left", wraplength=620).pack(fill="x", padx=28,
                                                 pady=(0, 14))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=28, pady=(14, 4))
        ctk.CTkButton(actions, text=tr("Nahrať zálohu do cloudu"), height=38,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"),
                      corner_radius=RADIUS_SM,
                      command=self.upload).pack(side="left", fill="x",
                                                expand=True, padx=(0, 6))
        ctk.CTkButton(actions, text=tr("Obnoviť zo zálohy"), width=170,
                      height=38, fg_color=BG_CARD,
                      hover_color=BG_CARD_HOVER, border_width=1,
                      border_color=BORDER, text_color=TEXT_MAIN,
                      font=font(10), corner_radius=RADIUS_SM,
                      command=self.restore).pack(side="left", padx=(0, 6))
        ctk.CTkButton(actions, text=tr("Obnoviť zoznam"), width=130, height=38,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.refresh).pack(side="right")

        self.list_box = ctk.CTkScrollableFrame(self, fg_color=BG_DARK,
                                                corner_radius=0)
        self.list_box.pack(fill="both", expand=True, padx=(24, 12),
                           pady=(10, 6))

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=28, pady=(0, 18))
        self.status = ctk.CTkLabel(footer, text="", font=font(9),
                                   text_color=TEXT_DIM, anchor="w",
                                   justify="left", wraplength=520)
        self.status.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(footer, text=tr("Zavrieť"), width=100, height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.destroy).pack(side="right")

        self.refresh()

    # ---------- POMOCNÉ ----------
    def _run(self, work, done):
        """Spustí prácu v threade a výsledok vráti v hlavnom vlákne."""
        results = queue.Queue()

        def runner():
            try:
                results.put((work(), ""))
            except Exception as e:
                results.put((None, str(e)))

        threading.Thread(target=runner, daemon=True).start()

        def poll():
            try:
                result, error = results.get_nowait()
            except queue.Empty:
                try:
                    self.after(100, poll)
                except Exception:
                    pass
                return
            try:
                done(result, error)
            except Exception:
                pass

        self.after(100, poll)

    def _say(self, text, color=TEXT_DIM):
        try:
            self.status.configure(text=text, text_color=color)
        except Exception:
            pass

    def _ask_password(self):
        password = simpledialog.askstring(
            tr("Heslo zálohy"),
            tr("Zadaj heslo zálohy (min. {count} znakov):",
               count=backup_module.MIN_PASSWORD),
            parent=self, show="*")
        if password is None:
            return None
        return password

    # ---------- AKCIE ----------
    def upload(self):
        if not self.process_manager:
            messagebox.showerror(tr("Chyba"),
                                 tr("Správca botov nie je dostupný."),
                                 parent=self)
            return
        password = self._ask_password()
        if password is None:
            return
        confirm = simpledialog.askstring(tr("Potvrdenie hesla"),
                                         tr("Zadaj heslo ešte raz:"),
                                         parent=self, show="*")
        if confirm != password:
            messagebox.showerror(tr("Chyba"), tr("Heslá sa nezhodujú."),
                                 parent=self)
            return

        self._say(tr("Nahrávam zálohu…"))

        def work():
            folder = tempfile.mkdtemp(prefix="botforge-cloud-")
            target = os.path.join(
                folder, f"botforge-backup-{datetime.now():%Y%m%d-%H%M}.bfpack")
            try:
                count, _manifest = self.process_manager.export_package(
                    target, password)
                cloud_backup.upload(target)
                return count
            finally:
                try:
                    os.unlink(target)
                    os.rmdir(folder)
                except OSError:
                    pass

        def done(count, error):
            if error:
                self._say(tr("Nahrávanie zlyhalo."), ERROR_RED)
                messagebox.showerror(tr("Cloud záloha"), error, parent=self)
                return
            self._say(tr("Záloha s {count} botmi je v cloude.", count=count),
                      ACCENT)
            messagebox.showinfo(tr("Cloud záloha"),
                                tr("Záloha s {count} botmi je v cloude.",
                                   count=count), parent=self)
            self.refresh()

        self._run(work, done)

    def restore(self):
        if not self.selected:
            messagebox.showwarning(tr("Cloud záloha"),
                                   tr("Vyber zálohu zo zoznamu."),
                                   parent=self)
            return
        if not self.process_manager:
            messagebox.showerror(tr("Chyba"),
                                 tr("Správca botov nie je dostupný."),
                                 parent=self)
            return
        password = self._ask_password()
        if password is None:
            return
        target = filedialog.askdirectory(
            parent=self, title=tr("Vyber priečinok, kam obnoviť botov"))
        if not target:
            return
        self._say(tr("Sťahujem zálohu…"))
        name = self.selected

        def work():
            folder = tempfile.mkdtemp(prefix="botforge-cloud-")
            temp = os.path.join(folder, "restore.bfpack")
            try:
                cloud_backup.download(name, temp)
                return self.process_manager.import_package(temp, target,
                                                           password)
            finally:
                try:
                    os.unlink(temp)
                    os.rmdir(folder)
                except OSError:
                    pass

        def done(result, error):
            if error:
                self._say(tr("Sťahovanie zlyhalo."), ERROR_RED)
                messagebox.showerror(tr("Cloud záloha"), error, parent=self)
                return
            imported, skipped = result
            self._say(tr("Obnovených {count} botov, preskočených {skipped}.",
                         count=imported, skipped=skipped), ACCENT)
            if self.on_restored:
                try:
                    self.on_restored()
                except Exception:
                    pass
            messagebox.showinfo(
                tr("Cloud záloha"),
                tr("Obnovených {count} botov, preskočených {skipped}.",
                   count=imported, skipped=skipped), parent=self)

        self._run(work, done)

    def select(self, name):
        self.selected = name
        self.refresh()

    def refresh(self):
        for widget in self.list_box.winfo_children():
            widget.destroy()
        self._say(tr("Načítavam zoznam…"))

        def work():
            return cloud_backup.list_backups()

        def done(rows, error):
            if error:
                self._say(tr("Zoznam sa nedá načítať."), ERROR_RED)
                messagebox.showerror(tr("Cloud záloha"), error, parent=self)
                return
            for widget in self.list_box.winfo_children():
                widget.destroy()
            if not rows:
                ctk.CTkLabel(self.list_box,
                             text=tr("V cloude zatiaľ nie je žiadna záloha."),
                             font=font(11), text_color=TEXT_DIM).pack(pady=30)
                self._say("")
                return
            for row in rows:
                card = ctk.CTkFrame(
                    self.list_box, fg_color=BG_CARD,
                    corner_radius=RADIUS_SM, border_width=1,
                    border_color=ACCENT if row["name"] == self.selected
                    else BORDER)
                card.pack(fill="x", padx=8, pady=6)
                ctk.CTkLabel(card, text=row["file"], font=mono(9, "bold"),
                             text_color=TEXT_MAIN, anchor="w",
                             wraplength=430).pack(fill="x", padx=12,
                                                  pady=(8, 0))
                ctk.CTkLabel(
                    card,
                    text=f"{_size_label(row['size'])} · "
                         f"{row['updated'].replace('T', ' ')[:19]}",
                    font=mono(8), text_color=TEXT_FAINT, anchor="w").pack(
                    fill="x", padx=12, pady=(0, 8))
                ctk.CTkButton(card, text=tr("Vybrať"), width=90, height=28,
                              fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                              border_width=1, border_color=BORDER,
                              text_color=TEXT_MAIN, font=font(9),
                              corner_radius=RADIUS_SM,
                              command=lambda n=row["name"]: self.select(n)
                              ).pack(side="right", padx=10, pady=(0, 8))
            self._say(tr("Zálohy: {count}", count=len(rows)), TEXT_FAINT)

        self._run(work, done)
