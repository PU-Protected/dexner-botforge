"""
Dexner BotForge - Login & Register Window
"""

import customtkinter as ctk
import threading

from auth import FirebaseAuth, saved_session_email
from app_config import APP_VERSION, get_setting, resource_path
from i18n import LANGUAGES, load_saved_language, save_language, t, tr
from ui_theme import (ACCENT, ACCENT_HOVER, ACCENT_SOFT, BG_CARD,
                      BG_CARD_HOVER, BG_DARK,
                      BG_INPUT, BG_PANEL, BORDER, BORDER_SOFT, ERROR_RED,
                      RADIUS, RADIUS_SM, SUCCESS_GREEN, TEXT_DIM, TEXT_FAINT,
                      TEXT_MAIN, WARNING, apply_theme, center_window,
                      enable_touchpad_scroll, fade_in, font, mono,
                      show_splash)

apply_theme()


class LoginWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        enable_touchpad_scroll(self)

        # Jazyk sa vyberá len pri prvom spustení. Neskôr sa prihlasovacia
        # obrazovka ukáže hneď - menej klikania pri štarte.
        self.language_saved = bool(get_setting("language", ""))
        load_saved_language()
        # Malé okno, kým sa prihlasovacia obrazovka kreslí.
        self._splash = show_splash(self, "Dexner BotForge",
                                   tr("Načítavam…"))

        self.auth = FirebaseAuth()
        self.logged_in_user = None  # email prihláseného používateľa
        self.offline = False        # True = lokálny režim bez cloudu
        self.offline_email = ""
        self.mode = "login"

        self.title(f"Dexner BotForge — {t('login_title')}")
        self.geometry("900x600")
        self.resizable(False, False)
        self.configure(fg_color=BG_DARK)

        try:
            self.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.cancelled = False

        center_window(self, 900, 600)

        if self.language_saved:
            self.build_ui()
            self.try_auto_login()
        else:
            self.show_language_screen()
        self.after(10, lambda: fade_in(self))

    # ---------- LANGUAGE ----------
    def show_language_screen(self):
        for widget in self.winfo_children():
            widget.destroy()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        wrap = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        wrap.grid(row=0, column=0, sticky="nsew")

        panel = ctk.CTkFrame(wrap, fg_color=BG_PANEL, corner_radius=20,
                             border_width=1, border_color=BORDER,
                             width=560, height=430)
        panel.pack(expand=True)
        panel.pack_propagate(False)

        ctk.CTkLabel(panel, text="⚡", font=font(26),
                     text_color=ACCENT).pack(pady=(28, 4))
        ctk.CTkLabel(panel, text=t("choose_language"),
                     font=font(23, "bold"), text_color=TEXT_MAIN).pack()
        ctk.CTkLabel(panel, text=t("choose_language_sub"),
                     font=font(10), text_color=TEXT_DIM).pack(pady=(4, 18))

        grid = ctk.CTkFrame(panel, fg_color="transparent")
        grid.pack(padx=26)
        current = load_saved_language()
        for index, (code, (name, short)) in enumerate(LANGUAGES.items()):
            row, col = divmod(index, 2)
            selected = code == current
            ctk.CTkButton(
                grid, text=f"{short}   {name}", width=232, height=44,
                fg_color=ACCENT_SOFT if selected else BG_CARD,
                hover_color=ACCENT if selected else BG_CARD_HOVER,
                border_width=1,
                border_color=ACCENT if selected else BORDER,
                text_color=ACCENT if selected else TEXT_MAIN,
                font=font(12, "bold" if selected else "normal"),
                corner_radius=RADIUS_SM,
                command=lambda c=code: self._choose_language(c),
            ).grid(row=row, column=col, padx=6, pady=6, sticky="nsew")

        ctk.CTkLabel(panel, text="Dexner BotForge  ·  dexner.xyz",
                     font=font(9), text_color=TEXT_FAINT).pack(side="bottom", pady=16)

    def _choose_language(self, code):
        save_language(code)
        for widget in self.winfo_children():
            widget.destroy()
        self.title(f"Dexner BotForge — {t('login_title')}")
        self.build_ui()
        self.try_auto_login()
        fade_in(self)

    # ---------- UI ----------
    def build_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # ---------- LEFT: BRAND PANEL ----------
        brand = ctk.CTkFrame(self, width=360, fg_color=BG_PANEL, corner_radius=0)
        brand.grid(row=0, column=0, sticky="nsew")
        brand.grid_propagate(False)

        logo_row = ctk.CTkFrame(brand, fg_color="transparent")
        logo_row.pack(fill="x", padx=32, pady=(30, 0))

        logo = ctk.CTkFrame(logo_row, width=40, height=40, fg_color=ACCENT_SOFT,
                            corner_radius=11, border_width=1, border_color=BORDER)
        logo.pack(side="left")
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="⚡", font=font(19),
                     text_color=ACCENT).pack(expand=True)

        logo_text = ctk.CTkFrame(logo_row, fg_color="transparent")
        logo_text.pack(side="left", padx=(11, 0))
        ctk.CTkLabel(logo_text, text="DEXNER", font=font(16, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w")
        ctk.CTkLabel(logo_text, text="BotForge", font=font(11),
                     text_color=TEXT_DIM).pack(anchor="w")

        middle = ctk.CTkFrame(brand, fg_color="transparent")
        middle.pack(fill="x", padx=32, pady=(0, 0))
        middle.pack_configure(pady=(76, 0))

        ctk.CTkLabel(middle, text="DISCORD BOT WORKSHOP", font=mono(9, "bold"),
                     text_color=ACCENT, anchor="w").pack(fill="x")

        ctk.CTkLabel(middle,
                     text=tr("Postav svojho\nbota za pár sekúnd."),
                     font=font(27, "bold"), text_color=TEXT_MAIN,
                     justify="left", anchor="w").pack(fill="x", pady=(10, 12))

        ctk.CTkLabel(middle,
                     text=tr("Šablóny, wizard s príkazmi a live runner — "
                             "všetko na jednom mieste."),
                     font=font(11), text_color=TEXT_DIM, justify="left",
                     anchor="w", wraplength=290).pack(fill="x")

        features = ctk.CTkFrame(brand, fg_color="transparent")
        features.pack(fill="x", padx=32, pady=(34, 0))
        for text in (tr("Hotové Discord šablóny"),
                     tr("Vizuálny výber príkazov"),
                     tr("Sledovanie CPU, RAM a logov")):
            row = ctk.CTkFrame(features, fg_color="transparent")
            row.pack(fill="x", pady=4)
            badge = ctk.CTkLabel(row, text="✓", width=20, height=20,
                                 fg_color=ACCENT_SOFT, corner_radius=6,
                                 font=font(10, "bold"), text_color=ACCENT)
            badge.pack(side="left")
            ctk.CTkLabel(row, text=text, font=font(11),
                         text_color=TEXT_DIM).pack(side="left", padx=(9, 0))

        ctk.CTkLabel(brand, text=f"dexner.xyz   ·   {APP_VERSION}",
                     font=font(9), text_color=TEXT_FAINT).pack(
            side="bottom", pady=24)

        # ---------- RIGHT: FORM ----------
        form_wrap = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        form_wrap.grid(row=0, column=1, sticky="nsew")
        form_wrap.grid_rowconfigure(0, weight=1)
        form_wrap.grid_columnconfigure(0, weight=1)

        self.card = ctk.CTkFrame(form_wrap, fg_color="transparent",
                                 width=400, height=470)
        self.card.grid(row=0, column=0)
        self.card.grid_propagate(False)

        ctk.CTkLabel(self.card, text=t("account"), font=mono(9, "bold"),
                     text_color=ACCENT, anchor="w").pack(fill="x")

        self.title_label = ctk.CTkLabel(self.card, text=t("login_title"),
                                         font=font(27, "bold"),
                                         text_color=TEXT_MAIN, anchor="w")
        self.title_label.pack(fill="x", pady=(6, 2))

        self.subtitle_label = ctk.CTkLabel(
            self.card, text=t("login_sub"),
            font=font(11), text_color=TEXT_DIM, anchor="w")
        self.subtitle_label.pack(fill="x", pady=(0, 18))

        # Email
        ctk.CTkLabel(self.card, text=t("email"), font=font(11, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", pady=(0, 5))
        self.email_entry = ctk.CTkEntry(
            self.card, height=44, placeholder_text="tvoj@email.com",
            fg_color=BG_INPUT, border_color=BORDER, border_width=1,
            corner_radius=RADIUS_SM, text_color=TEXT_MAIN, font=font(12))
        self.email_entry.pack(fill="x")

        # Password
        ctk.CTkLabel(self.card, text=t("password"), font=font(11, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", pady=(12, 5))

        pass_row = ctk.CTkFrame(self.card, fg_color="transparent")
        pass_row.pack(fill="x")

        self.pass_entry = ctk.CTkEntry(
            pass_row, height=44, show="•", placeholder_text="••••••••",
            fg_color=BG_INPUT, border_color=BORDER, border_width=1,
            corner_radius=RADIUS_SM, text_color=TEXT_MAIN, font=font(12))
        self.pass_entry.pack(side="left", fill="x", expand=True)
        self.pass_entry.bind("<Return>", lambda e: self.do_login())

        self.eye_btn = ctk.CTkButton(
            pass_row, text=t("show"), width=74, height=44,
            fg_color=BG_INPUT, hover_color=BG_CARD,
            border_width=1, border_color=BORDER,
            text_color=TEXT_DIM, font=font(10),
            command=self.toggle_password)
        self.eye_btn.pack(side="left", padx=(8, 0))

        # Remember / forgot
        row = ctk.CTkFrame(self.card, fg_color="transparent")
        row.pack(fill="x", pady=(10, 0))

        self.remember_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(row, text=t("remember"),
                        variable=self.remember_var,
                        checkbox_width=17, checkbox_height=17,
                        corner_radius=5, border_width=2,
                        fg_color=ACCENT, hover_color=ACCENT_HOVER,
                        checkmark_color=BG_DARK, border_color=BORDER,
                        text_color=TEXT_DIM, font=font(10)).pack(side="left")

        self.forgot_btn = ctk.CTkButton(
            row, text=t("forgot"), width=100, height=24,
            fg_color="transparent", hover_color=BG_CARD,
            text_color=TEXT_DIM, text_color_disabled=TEXT_FAINT,
            font=font(10), command=self.do_forgot)
        self.forgot_btn.pack(side="right")

        # Primary button
        self.main_btn = ctk.CTkButton(
            self.card, text=t("login_btn"), height=46,
            font=font(13, "bold"), fg_color=ACCENT,
            hover_color=ACCENT_HOVER, text_color=BG_DARK,
            corner_radius=RADIUS_SM, command=self.do_login)
        self.main_btn.pack(fill="x", pady=(18, 0))

        # Status
        self.status_label = ctk.CTkLabel(
            self.card, text="", font=font(10), text_color=TEXT_DIM,
            anchor="w", justify="left", wraplength=390)
        self.status_label.pack(fill="x", pady=(10, 0))

        # Zobrazí sa len vtedy, keď podpísaná session existuje, ale sieť
        # neodpovedá - vtedy sa dá pokračovať k lokálnym botom.
        self.offline_btn = ctk.CTkButton(
            self.card, text=tr("Pokračovať offline (bez cloudu)"), height=34,
            fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
            border_width=1, border_color=BORDER, text_color=WARNING,
            font=font(10), command=self.go_offline)

        # Switch mode
        switch_row = ctk.CTkFrame(self.card, fg_color="transparent")
        switch_row.pack(fill="x", side="bottom")

        ctk.CTkLabel(switch_row, text=t("no_account"), font=font(10),
                     text_color=TEXT_DIM).pack(side="left")
        self.switch_btn = ctk.CTkButton(
            switch_row, text=t("switch_register"), width=100, height=24,
            fg_color="transparent", hover_color=BG_CARD,
            text_color=ACCENT, font=font(10, "bold"),
            command=self.switch_mode)
        self.switch_btn.pack(side="left", padx=(4, 0))

        self.mode = "login"  # alebo "register"

    def toggle_password(self):
        if self.pass_entry.cget("show"):
            self.pass_entry.configure(show="")
            self.eye_btn.configure(text=t("hide"))
        else:
            self.pass_entry.configure(show="•")
            self.eye_btn.configure(text=t("show"))

    # ---------- LOGIN / REGISTER ----------
    def _main_text(self):
        return t("register_btn") if self.mode == "register" else t("login_btn")

    def do_login(self):
        email = self.email_entry.get().strip()
        password = self.pass_entry.get()

        if not email or not password:
            self.show_status(t("fill_credentials"), ERROR_RED)
            return

        self.main_btn.configure(state="disabled", text=t("logging_in"))
        self.switch_btn.configure(state="disabled")
        self.forgot_btn.configure(state="disabled")

        def run():
            ok, msg = self.auth.login(email, password)
            self.after(0, lambda: self.on_login_result(ok, msg))

        threading.Thread(target=run, daemon=True).start()

    def on_login_result(self, ok, msg):
        self.main_btn.configure(state="normal", text=self._main_text())
        self.switch_btn.configure(state="normal")
        self.forgot_btn.configure(state="normal")

        if ok:
            self.show_status(f"✓ {msg}", SUCCESS_GREEN)
            if self.remember_var.get():
                self.auth.save_session()
            self.logged_in_user = self.auth.email
            self.after(500, self.close_and_proceed)
        else:
            self.show_status(f"✕ {msg}", ERROR_RED)

    def do_register(self):
        email = self.email_entry.get().strip()
        password = self.pass_entry.get()

        if not email or not password:
            self.show_status(t("fill_credentials"), ERROR_RED)
            return
        problem = self.auth.password_problem(password)
        if problem:
            self.show_status(problem, ERROR_RED)
            return

        self.main_btn.configure(state="disabled", text=t("registering"))
        self.switch_btn.configure(state="disabled")
        self.forgot_btn.configure(state="disabled")

        def run():
            ok, msg = self.auth.register(email, password)
            self.after(0, lambda: self.on_register_result(ok, msg))

        threading.Thread(target=run, daemon=True).start()

    def on_register_result(self, ok, msg):
        self.main_btn.configure(state="normal", text=self._main_text())
        self.switch_btn.configure(state="normal")

        if ok:
            self.show_status(f"✓ {msg}", SUCCESS_GREEN)
            self.auth.save_session()
            self.logged_in_user = self.auth.email
            self.after(800, self.close_and_proceed)
        else:
            self.forgot_btn.configure(state="normal")
            self.show_status(f"✕ {msg}", ERROR_RED)

    # ---------- FORGOT PASSWORD ----------
    def do_forgot(self):
        email = self.email_entry.get().strip()
        if not email:
            self.show_status(t("enter_email"), ERROR_RED)
            return

        self.show_status(t("sending_reset"), TEXT_DIM)

        def run():
            ok, msg = self.auth.send_password_reset(email)
            self.after(0, lambda: self.show_status(
                ("✓ " if ok else "✕ ") + msg,
                SUCCESS_GREEN if ok else ERROR_RED
            ))

        threading.Thread(target=run, daemon=True).start()

    # ---------- SWITCH MODE ----------
    def switch_mode(self):
        if self.mode == "login":
            self.mode = "register"
            self.title_label.configure(text=t("register_title"))
            self.subtitle_label.configure(text=t("register_sub"))
            self.main_btn.configure(text=self._main_text(), command=self.do_register)
            self.switch_btn.configure(text=t("switch_login"))
            self.forgot_btn.configure(state="disabled")
        else:
            self.mode = "login"
            self.title_label.configure(text=t("login_title"))
            self.subtitle_label.configure(text=t("login_sub"))
            self.main_btn.configure(text=self._main_text(), command=self.do_login)
            self.switch_btn.configure(text=t("switch_register"))
            self.forgot_btn.configure(state="normal")

        self.show_status("", TEXT_DIM)

    # ---------- AUTO LOGIN ----------
    def try_auto_login(self):
        """Skús obnoviť session pri spustení; pri výpadku siete ponúkni offline."""
        def run():
            if self.auth.load_session():
                self.after(0, self.on_auto_login)
                return
            if getattr(self.auth, "session_error", "") == "network":
                email = saved_session_email()
                if email:
                    self.after(0, lambda: self.offer_offline(email))
        threading.Thread(target=run, daemon=True).start()

    def offer_offline(self, email):
        """Server je nedostupný - lokálne boty sa dajú spravovať aj tak."""
        self.offline_email = email
        self.show_status(
            tr("Server nie je dostupný. Môžeš pokračovať offline - boty, kód "
               "a nastavenia fungujú, tickety a admin nie."), WARNING)
        try:
            self.offline_btn.pack(fill="x", pady=(10, 0))
        except Exception:
            pass

    def go_offline(self):
        if not self.offline_email:
            return
        self.offline = True
        self.logged_in_user = self.offline_email
        self.close_and_proceed()

    def on_auto_login(self):
        self.show_status(t("welcome_back", email=self.auth.email), SUCCESS_GREEN)
        self.logged_in_user = self.auth.email
        # Krátka pauza stačí; 800 ms zdržiavalo štart pri každom spustení.
        self.after(250, self.close_and_proceed)

    # ---------- POMOCNÉ ----------
    def show_status(self, text, color=TEXT_DIM):
        self.status_label.configure(text=text, text_color=color)

    def _on_close(self):
        self.cancelled = True
        self.destroy()

    def close_and_proceed(self):
        self.destroy()
