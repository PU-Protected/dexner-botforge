"""AI Builder window: chat with an OpenAI-compatible model and create a project."""

import os
import threading

import customtkinter as ctk
from tkinter import filedialog, messagebox

import project_write
from ai_client import chat, extract_project, get_ai_config, save_ai_config
from i18n import t, tr
from ui_theme import (ACCENT, ACCENT_HOVER, BG_CARD, BG_CARD_HOVER, BG_DARK,
                      BG_INPUT, BG_PANEL, BORDER, BORDER_SOFT, ERROR_RED, RADIUS,
                      RADIUS_SM, SUCCESS_GREEN, TEXT_DIM, TEXT_FAINT,
                      TEXT_MAIN, center_window, font, mono)


class AIBuilderWindow(ctk.CTkToplevel):
    def __init__(self, parent, process_manager=None, on_created=None,
                 default_path=None, default_name="AIBot"):
        super().__init__(parent)
        self.process_manager = process_manager
        self.on_created = on_created
        self.history = []
        self.last_files = None
        self.last_explanation = ""
        self.busy = False
        self._last_api_call = 0.0
        self._min_call_interval = 2.0  # sekundy medzi API callmi

        self.title(t("ai_title") + " — Dexner BotForge")
        self.configure(fg_color=BG_DARK)
        self.transient(parent)
        self.minsize(760, 560)
        center_window(self, 900, 680, parent)
        self.grab_set()

        header = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text=t("ai_title"), font=font(21, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=24, pady=(18, 0))
        ctk.CTkLabel(header, text=t("ai_sub"), font=font(10),
                     text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=24, pady=(2, 14))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=14)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.chat_box = ctk.CTkTextbox(left, fg_color=BG_INPUT, border_width=0,
                                       text_color=TEXT_MAIN, font=mono(10),
                                       wrap="word")
        self.chat_box.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        self.chat_box.insert("end", "AI Builder\n" + "-" * 50 + "\n")
        self.chat_box.configure(state="disabled")

        prompt_row = ctk.CTkFrame(left, fg_color="transparent")
        prompt_row.pack(fill="x", padx=12, pady=(0, 12))
        self.prompt_box = ctk.CTkTextbox(prompt_row, height=70, fg_color=BG_INPUT,
                                         border_width=1, border_color=BORDER,
                                         corner_radius=RADIUS_SM,
                                         text_color=TEXT_MAIN, font=font(11),
                                         wrap="word")
        self.prompt_box.pack(fill="x")
        self.prompt_box.insert("1.0", t("ai_prompt"))

        send_row = ctk.CTkFrame(left, fg_color="transparent")
        send_row.pack(fill="x", padx=12, pady=(0, 12))
        self.status = ctk.CTkLabel(send_row, text="", font=font(9),
                                   text_color=TEXT_DIM, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        self.send_btn = ctk.CTkButton(send_row, text=t("ai_send"), width=100,
                                      height=34, fg_color=ACCENT,
                                      hover_color=ACCENT_HOVER,
                                      text_color=BG_DARK, font=font(11, "bold"),
                                      command=self.send_prompt)
        self.send_btn.pack(side="right")

        right = ctk.CTkScrollableFrame(body, fg_color=BG_CARD, corner_radius=RADIUS,
                                       border_width=1, border_color=BORDER_SOFT)
        right.grid(row=0, column=1, sticky="nsew")

        config = get_ai_config()
        ctk.CTkLabel(right, text=t("ai_token"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=14, pady=(14, 3))
        self.token_entry = ctk.CTkEntry(right, height=36, show="•",
                                        fg_color=BG_INPUT, border_color=BORDER,
                                        border_width=1, corner_radius=RADIUS_SM,
                                        text_color=TEXT_MAIN, font=mono(10))
        self.token_entry.pack(fill="x", padx=14)
        self.token_entry.insert(0, config["token"])

        ctk.CTkLabel(right, text=t("ai_base"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=14, pady=(10, 3))
        self.base_entry = ctk.CTkEntry(right, height=34, fg_color=BG_INPUT,
                                       border_color=BORDER, border_width=1,
                                       corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                       font=mono(9))
        self.base_entry.pack(fill="x", padx=14)
        self.base_entry.insert(0, config["base_url"])

        ctk.CTkLabel(right, text=t("ai_model"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=14, pady=(10, 3))
        self.model_entry = ctk.CTkEntry(right, height=34, fg_color=BG_INPUT,
                                        border_color=BORDER, border_width=1,
                                        corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                        font=mono(10))
        self.model_entry.pack(fill="x", padx=14)
        self.model_entry.insert(0, config["model"])
        ctk.CTkLabel(right, text=t("ai_token_hint"), font=font(9),
                     text_color=TEXT_FAINT, anchor="w", wraplength=290,
                     justify="left").pack(fill="x", padx=14, pady=(4, 8))

        ctk.CTkButton(right, text=t("ai_save"), height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
                      font=font(10), command=self.save_config).pack(
            fill="x", padx=14, pady=(0, 14))

        ctk.CTkLabel(right, text=t("ai_project"), font=font(11, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(fill="x", padx=14, pady=(8, 6))

        ctk.CTkLabel(right, text=t("ai_name"), font=font(9),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=14)
        self.name_entry = ctk.CTkEntry(right, height=34, fg_color=BG_INPUT,
                                       border_color=BORDER, border_width=1,
                                       corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                       font=font(10))
        self.name_entry.pack(fill="x", padx=14, pady=(2, 8))
        self.name_entry.insert(0, default_name)

        ctk.CTkLabel(right, text=t("ai_path"), font=font(9),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=14)
        path_row = ctk.CTkFrame(right, fg_color="transparent")
        path_row.pack(fill="x", padx=14, pady=(2, 8))
        self.path_entry = ctk.CTkEntry(path_row, height=34, fg_color=BG_INPUT,
                                       border_color=BORDER, border_width=1,
                                       corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                       font=mono(9))
        self.path_entry.pack(side="left", fill="x", expand=True)
        self.path_entry.insert(0, default_path or os.path.join(os.path.expanduser("~"), "Desktop"))
        ctk.CTkButton(path_row, text="…", width=34, height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      text_color=TEXT_MAIN, command=self.pick_path).pack(
            side="left", padx=(6, 0))

        self.bot_lang = ctk.StringVar(value="Python")
        ctk.CTkLabel(right, text=t("ai_language"), font=font(9),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=14)
        ctk.CTkOptionMenu(right, variable=self.bot_lang, values=["Python", "JavaScript"],
                          fg_color=BG_INPUT, button_color=BG_INPUT,
                          button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
                          font=font(10), dropdown_fg_color=BG_CARD,
                          dropdown_text_color=TEXT_MAIN).pack(
            fill="x", padx=14, pady=(2, 10))

        self.create_btn = ctk.CTkButton(right, text=t("ai_create"), height=38,
                                        fg_color=SUCCESS_GREEN, hover_color="#26b562",
                                        text_color=BG_DARK, font=font(11, "bold"),
                                        state="disabled", command=self.create_project)
        self.create_btn.pack(fill="x", padx=14, pady=(0, 8))

        ctk.CTkButton(right, text=tr("Vrátiť poslednú generáciu"), height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(9),
                      command=self.undo_last).pack(fill="x", padx=14, pady=(0, 8))

        ctk.CTkButton(right, text=t("ai_clear"), height=32,
                      fg_color="transparent", hover_color=BG_CARD_HOVER,
                      text_color=TEXT_DIM, font=font(9),
                      command=self.clear_chat).pack(fill="x", padx=14, pady=(0, 14))

    def undo_last(self):
        """Vráti projekt do stavu pred posledným zápisom (zo snapshotu)."""
        name = self.name_entry.get().strip()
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
            messagebox.showerror(tr("Vrátiť poslednú generáciu"), str(e),
                                 parent=self)
            return
        self.status.configure(
            text=tr("Vrátené: {restored} obnovených, {removed} zmazaných.",
                    restored=result["restored"], removed=result["removed"]),
            text_color=SUCCESS_GREEN)
        if self.on_created:
            try:
                self.on_created()
            except Exception:
                pass

    def pick_path(self):
        folder = filedialog.askdirectory(parent=self)
        if folder:
            self.path_entry.delete(0, "end")
            self.path_entry.insert(0, folder)

    def append_chat(self, role, text):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"\n[{role}]\n{text}\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def clear_chat(self):
        self.history.clear()
        self.last_files = None
        self.create_btn.configure(state="disabled")
        self.chat_box.configure(state="normal")
        self.chat_box.delete("1.0", "end")
        self.chat_box.insert("end", "AI Builder\n" + "-" * 50 + "\n")
        self.chat_box.configure(state="disabled")
        self.status.configure(text="")

    def save_config(self):
        save_ai_config(self.token_entry.get(), self.base_entry.get(),
                       self.model_entry.get())
        self.status.configure(text=tr("Uložené"), text_color=SUCCESS_GREEN)

    def send_prompt(self):
        if self.busy:
            return
        # Rate limiting: neposielaj API call rýchlejšie ako každé 2 sekundy
        import time
        now = time.time()
        if now - self._last_api_call < self._min_call_interval:
            self.status.configure(
                text=tr("Počkaj {seconds}s pred ďalšou správou.",
                       seconds=int(self._min_call_interval - (now - self._last_api_call))),
                text_color=TEXT_DIM)
            return
        self._last_api_call = now
        prompt = self.prompt_box.get("1.0", "end").strip()
        if not prompt or prompt == t("ai_prompt"):
            return

        token = self.token_entry.get().strip()
        if not token:
            messagebox.showwarning("AI", t("ai_no_token"), parent=self)
            return

        save_ai_config(token, self.base_entry.get(), self.model_entry.get())
        self.busy = True
        self.send_btn.configure(state="disabled")
        self.status.configure(text=t("ai_thinking"), text_color=TEXT_DIM)
        self.append_chat("you", prompt)
        messages = []
        for item in self.history[-6:]:
            messages.append(item)
        messages.append({"role": "user", "content": prompt})
        self.prompt_box.delete("1.0", "end")

        def work():
            try:
                # System prompt is added by ai_client.chat's caller prompt.
                from ai_client import SYSTEM_PROMPT
                full = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
                answer = chat(full, token=token,
                              base_url=self.base_entry.get().strip(),
                              model=self.model_entry.get().strip())
                files, explanation = extract_project(answer)
                self.after(0, lambda: self.on_answer(prompt, answer, files, explanation))
            except Exception as e:
                self.after(0, lambda: self.on_error(str(e)))

        threading.Thread(target=work, daemon=True).start()

    def on_answer(self, prompt, answer, files, explanation):
        self.busy = False
        self.send_btn.configure(state="normal")
        self.history.append({"role": "user", "content": prompt})
        self.history.append({"role": "assistant", "content": answer})

        if files:
            self.last_files = files
            self.last_explanation = explanation
            names = ", ".join(list(files.keys())[:10])
            self.append_chat("AI", f"{explanation}\n\n" + tr("Súbory: {names}", names=names))
            self.status.configure(text=t("ai_ready"), text_color=SUCCESS_GREEN)
            self.create_btn.configure(state="normal")
        else:
            self.append_chat("AI", answer)
            self.status.configure(text="", text_color=TEXT_DIM)
            if len(answer) > 1200:
                self.create_btn.configure(state="disabled")

    def on_error(self, message):
        self.busy = False
        self.send_btn.configure(state="normal")
        self.status.configure(text=t("ai_error"), text_color=ERROR_RED)
        self.append_chat("error", message)

    def create_project(self):
        if not self.last_files:
            return
        name = self.name_entry.get().strip()
        path = self.path_entry.get().strip()
        if not name or not path:
            messagebox.showerror("AI", tr("Vyplň názov aj priečinok."), parent=self)
            return

        try:
            root = project_write.project_root(path, name)
            rows = project_write.diff_project(root, self.last_files)
            problems = project_write.validate_files(self.last_files)
        except Exception as e:
            messagebox.showerror("AI", tr("Projekt sa nepodarilo vytvoriť: {e}", e=e),
                                 parent=self)
            return

        counts = project_write.summarize_diff(rows)
        preview = project_write.format_diff(rows)
        summary = tr("Nové: {added} · zmenené: {changed} · bez zmeny: {unchanged}",
                     added=counts["added"], changed=counts["changed"],
                     unchanged=counts["unchanged"])
        if problems:
            listing = "\n".join("• %s: %s" % (item["path"], item["problem"])
                                for item in problems)
            summary += "\n\n" + tr("Problémy:") + "\n" + listing
        if not messagebox.askyesno(tr("Náhľad zmien"),
                                   summary + "\n\n" + preview, parent=self):
            return

        try:
            result = project_write.apply_project(path, name, self.last_files)
            root = result["root"]
        except Exception as e:
            messagebox.showerror("AI", tr("Projekt sa nepodarilo vytvoriť: {e}", e=e),
                                 parent=self)
            return

        main_script = "bot.py"
        if "index.js" in self.last_files and "bot.py" not in self.last_files:
            main_script = "index.js"

        if self.process_manager:
            if name not in self.process_manager.processes:
                self.process_manager.add_bot(name, root, main_script)
            if self.on_created:
                try:
                    self.on_created()
                except Exception:
                    pass

        self.status.configure(text=tr("Projekt: {path}", path=root),
                              text_color=SUCCESS_GREEN)
        messagebox.showinfo("AI Builder",
                            tr("Projekt vytvorený v:\n{path}", path=root),
                            parent=self)
