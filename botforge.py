import customtkinter as ctk
from tkinter import filedialog, messagebox, simpledialog
import os
import json
import zipfile
import psutil
import subprocess
import threading
import time
import sys
import queue
import re
import locale
import datetime
import webbrowser
from pathlib import Path
import ui_theme

try:
    import bot_history
    BOT_HISTORY_AVAILABLE = True
except Exception:
    bot_history = None
    BOT_HISTORY_AVAILABLE = False

try:
    import scheduler
    SCHEDULER_AVAILABLE = True
except Exception:
    scheduler = None
    SCHEDULER_AVAILABLE = False

try:
    import autostart
    AUTOSTART_AVAILABLE = autostart.supported()
except Exception:
    autostart = None
    AUTOSTART_AVAILABLE = False

try:
    import tray as tray_module
    TRAY_AVAILABLE = True
except Exception:
    tray_module = None
    TRAY_AVAILABLE = False

try:
    import admin_cloud
    ADMIN_CLOUD_AVAILABLE = True
except Exception:
    admin_cloud = None
    ADMIN_CLOUD_AVAILABLE = False

try:
    import report
    REPORT_AVAILABLE = True
except Exception:
    report = None
    REPORT_AVAILABLE = False

try:
    import notify
    NOTIFY_AVAILABLE = True
except Exception:
    notify = None
    NOTIFY_AVAILABLE = False

try:
    import crash_advisor
    CRASH_ADVISOR_AVAILABLE = True
except Exception:
    crash_advisor = None
    CRASH_ADVISOR_AVAILABLE = False

try:
    import fixes
    FIXES_AVAILABLE = True
except Exception:
    fixes = None
    FIXES_AVAILABLE = False

try:
    import smoke_test
    SMOKE_TEST_AVAILABLE = True
except Exception:
    smoke_test = None
    SMOKE_TEST_AVAILABLE = False

try:
    import token_vault
    TOKEN_VAULT_AVAILABLE = True
except Exception:
    token_vault = None
    TOKEN_VAULT_AVAILABLE = False

try:
    import outbox
    OUTBOX_AVAILABLE = True
except Exception:
    outbox = None
    OUTBOX_AVAILABLE = False

try:
    import telemetry
    TELEMETRY_AVAILABLE = True
except Exception:
    telemetry = None
    TELEMETRY_AVAILABLE = False

try:
    import security_audit
    SECURITY_AUDIT_AVAILABLE = True
except Exception:
    security_audit = None
    SECURITY_AUDIT_AVAILABLE = False
from i18n import (t, tr, load_saved_language, save_language,
                  get_language, LANGUAGES)
from app_config import (APP_NAME, APP_VERSION, resource_path,
                        app_data_dir, setup_crash_log, log_exception,
                        find_node, node_version, install_node_runtime,
                        read_env_value, validate_discord_token,
                        build_discord_invite_url, discord_bot_identity,
                        get_setting, save_setting, acquire_single_instance,
                        mark_update_ok)

# ---------- UPDATER IMPORT ----------
try:
    from updater import Updater
    from update_window import UpdateWindow
    UPDATER_AVAILABLE = True
except ImportError:
    UPDATER_AVAILABLE = False

# ---------- ADMIN IMPORT ----------
# Firebase Admin SDK potrebuje pri importe niekoľko sekúnd. Modul sa preto
# načíta až pri prvom použití (admin roly bežia na pozadí).
class _LazyAdminModule:
    """Importuje admin modul až vtedy, keď ho niekto naozaj zavolá."""

    def __init__(self):
        self._module = None
        self._tried = False
        self._lock = threading.Lock()

    def _load(self):
        if self._tried:
            return self._module
        with self._lock:
            if not self._tried:
                try:
                    import admin as module
                except ImportError:
                    module = None
                self._module = module
                self._tried = True
        return self._module

    def available(self):
        return self._load() is not None

    def __getattr__(self, name):
        module = self._load()
        if module is None:
            raise AttributeError(name)
        return getattr(module, name)


admin_module = _LazyAdminModule()

# ---------- BOT COMMANDS IMPORT ----------
try:
    import bot_commands
    BOT_COMMANDS_AVAILABLE = True
except ImportError:
    BOT_COMMANDS_AVAILABLE = False

# ---------- CODE EDITOR IMPORT ----------
try:
    import code_studio
    CODE_STUDIO_AVAILABLE = True
except ImportError:
    CODE_STUDIO_AVAILABLE = False

# ---------- MODULE LIBRARY IMPORT ----------
try:
    import bot_modules
    BOT_MODULES_AVAILABLE = True
except ImportError:
    BOT_MODULES_AVAILABLE = False

# ---------- BOT IMPORT ----------
try:
    import bot_import
    BOT_IMPORT_AVAILABLE = True
except ImportError:
    BOT_IMPORT_AVAILABLE = False

# ---------- BOT EXPORT ----------
try:
    import bot_export
    BOT_EXPORT_AVAILABLE = True
except ImportError:
    BOT_EXPORT_AVAILABLE = False

# ---------- HISTÓRIA, PÁDY, CLOUD, ODPOVEDE ----------
try:
    import history_window
    HISTORY_AVAILABLE = True
except ImportError:
    HISTORY_AVAILABLE = False

try:
    import crash_window
    CRASH_AVAILABLE = True
except ImportError:
    CRASH_AVAILABLE = False

try:
    import cloud_window
    CLOUD_AVAILABLE = True
except ImportError:
    CLOUD_AVAILABLE = False

try:
    import quick_window
    QUICK_AVAILABLE = True
except ImportError:
    QUICK_AVAILABLE = False

try:
    import quick_replies
    QUICK_REPLIES_AVAILABLE = True
except ImportError:
    QUICK_REPLIES_AVAILABLE = False

# ---------- TICKETS IMPORT ----------
try:
    import tickets
    TICKETS_AVAILABLE = True
except ImportError:
    TICKETS_AVAILABLE = False

# ---------- PRIVACY IMPORT ----------
try:
    import privacy
    PRIVACY_AVAILABLE = True
except ImportError:
    PRIVACY_AVAILABLE = False

# Kontrola nastavenia cloudu a export dát sú voliteľné moduly.
try:
    import cloud_status
    CLOUD_STATUS_AVAILABLE = True
except ImportError:
    CLOUD_STATUS_AVAILABLE = False

try:
    import data_export
    DATA_EXPORT_AVAILABLE = True
except ImportError:
    DATA_EXPORT_AVAILABLE = False

# ---------- PROCESS MANAGER IMPORT ----------
try:
    from process_manager import ProcessManager
    PROCESS_MANAGER_AVAILABLE = True
except ImportError:
    PROCESS_MANAGER_AVAILABLE = False

# ---------- UI THEME ----------
from ui_theme import (ACCENT, ACCENT_HOVER, ACCENT_SOFT, BG_CARD,
                      BG_CARD_HOVER, BG_DARK, BG_INPUT, BG_PANEL, BORDER,
                      BORDER_SOFT, DANGER_BG, DANGER_BORDER, DANGER_HOVER,
                      ERROR_HOVER, ERROR_RED, ON_ACCENT, ON_ERROR,
                      ON_SUCCESS, RADIUS, RADIUS_SM, SUCCESS_GREEN,
                      SUCCESS_HOVER, TEXT_DIM, TEXT_FAINT, TEXT_MAIN,
                      WARNING, WARNING_BG, WARNING_BORDER, WARNING_HOVER,
                      animate_progress, apply_theme, center_window,
                      enable_touchpad_scroll, fade_in, font, mono,
                      page_header)

apply_theme()

# ---------- TEMPLATES ----------
TEMPLATES = {
    "Discord Bot — Základ": {
        "lang": "python",
        "files": {
            "bot.py": '''import discord
from discord.ext import commands
import os
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("PREFIX", "!")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

@bot.event
async def on_ready():
    print(f"[OK] {bot.user} je online!")
    await bot.change_presence(activity=discord.Game(name=f"{PREFIX}help"))

@bot.command()
async def ping(ctx):
    await ctx.send(f"🏓 Pong! `{round(bot.latency * 1000)}ms`")

@bot.command()
async def hello(ctx):
    await ctx.send(f"Ahoj {ctx.author.mention}! 👋")

if __name__ == "__main__":
    if not TOKEN:
        print("[CHYBA] Chýba DISCORD_TOKEN v .env súbore!")
    else:
        bot.run(TOKEN)
''',
            ".env": "DISCORD_TOKEN=YOUR_TOKEN_HERE\nPREFIX=!\n",
            "requirements.txt": "discord.py\npython-dotenv\n",
        }
    },
    "Discord Music Bot": {
        "lang": "python",
        "files": {
            "bot.py": '''import discord
from discord.ext import commands
import os
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("PREFIX", "!")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

@bot.event
async def on_ready():
    print(f"[OK] Music bot {bot.user} online!")

@bot.command()
async def play(ctx, *, query: str):
    await ctx.send(f"🎵 Prehrávam: `{query}`")

@bot.command()
async def skip(ctx):
    await ctx.send("⏭️ Preskočené!")

if __name__ == "__main__":
    bot.run(TOKEN)
''',
            ".env": "DISCORD_TOKEN=YOUR_TOKEN_HERE\nPREFIX=!\n",
            "requirements.txt": "discord.py\npython-dotenv\nyt-dlp\nPyNaCl\n",
        }
    },
    "Discord Moderation Bot": {
        "lang": "python",
        "files": {
            "bot.py": '''import discord
from discord.ext import commands
import os
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("PREFIX", "!")

intents = discord.Intents.all()
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

@bot.event
async def on_ready():
    print(f"[OK] Mod bot {bot.user} online!")

@bot.command()
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason="Bez dôvodu"):
    await member.kick(reason=reason)
    await ctx.send(f"👢 {member.mention} bol vykopnutý. Dôvod: {reason}")

@bot.command()
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason="Bez dôvodu"):
    await member.ban(reason=reason)
    await ctx.send(f"🔨 {member.mention} bol zabanovaný. Dôvod: {reason}")

if __name__ == "__main__":
    bot.run(TOKEN)
''',
            ".env": "DISCORD_TOKEN=YOUR_TOKEN_HERE\nPREFIX=!\n",
            "requirements.txt": "discord.py\npython-dotenv\n",
        }
    },
}

COMMON_FILES = {
    ".gitignore": ".env\n__pycache__/\n*.pyc\nvenv/\n.venv/\n*.log\n",
    "README.md": '''# {name}

Vygenerované cez **Dexner BotForge**

## Ako spustiť

1. Nainštaluj Python 3.10+
2. `pip install -r requirements.txt`
3. Vytvor `.env` s tokenom
4. `python bot.py`
''',
    "Dockerfile": '''FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "bot.py"]
''',
    "start.bat": "@echo off\necho Spustam bota...\npython bot.py\npause\n",
}


# ---------- TICKETS POMOCNÉ ----------
_TICKET_STATUS_COLORS = {"open": ACCENT, "answered": SUCCESS_GREEN,
                         "closed": TEXT_DIM}

_THEME_COLOR_NAMES = (
    "BG_DARK", "BG_PANEL", "BG_CARD", "BG_CARD_HOVER", "BG_INPUT", "BORDER",
    "BORDER_SOFT", "ACCENT", "ACCENT_HOVER", "ACCENT_SOFT", "TEXT_MAIN",
    "TEXT_DIM", "TEXT_FAINT", "SUCCESS_GREEN", "SUCCESS_HOVER",
    "SUCCESS_SOFT", "ERROR_RED", "ERROR_HOVER", "WARNING", "OWNER",
    "DANGER_BG", "DANGER_HOVER", "DANGER_BORDER", "WARNING_BG",
    "WARNING_BORDER", "WARNING_HOVER", "ON_ACCENT", "ON_SUCCESS", "ON_ERROR",
)
_THEME_MODULES = ("login_window", "update_window", "tutorial", "ai_builder",
                  "code_studio", "modules_window")


def _sync_theme_globals():
    """Po prepnutí témy prevezme nové farby každý už importovaný UI modul."""
    for name in _THEME_COLOR_NAMES:
        globals()[name] = getattr(ui_theme, name)
    for module_name in _THEME_MODULES:
        other = sys.modules.get(module_name)
        if other is None:
            continue
        for name in _THEME_COLOR_NAMES:
            if hasattr(other, name):
                setattr(other, name, getattr(ui_theme, name))
    _TICKET_STATUS_COLORS.update({"open": ACCENT,
                                  "answered": SUCCESS_GREEN,
                                  "closed": TEXT_DIM})

_TICKET_SORTS = ("newest", "oldest", "category", "status")
_TICKET_SORT_KEYS = {
    "newest": "Najnovšia aktivita",
    "oldest": "Najstaršie",
    "category": "Podľa kategórie",
    "status": "Podľa stavu",
}
_TICKET_STATUS_ORDER = {"open": 0, "answered": 1, "closed": 2}
_OLDEST_TIME = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)


def _count_tickets_by_category(items) -> dict:
    """Počet ticketov v každej kategórii; kľúč 'all' = všetky dokopy."""
    counts = {"all": len(items or [])}
    for code in tickets.CATEGORIES:
        counts[code] = 0
    for item in items or []:
        counts[tickets.normalize_category(item.get("category"))] += 1
    return counts


def _window_alive(window) -> bool:
    """True, kým okno existuje - callbacks z pozadia nesmú siahať naň."""
    try:
        return bool(window.winfo_exists())
    except Exception:
        return False


class NavItem(ctk.CTkFrame):
    """Položka menu: ikona, názov, skratka a aktívny/hover stav.

    Zámerne drží rovnaké API ako CTkButton (configure(fg_color=,
    text_color=, font=)), lebo switch_page() tak nastavuje aktívnu položku.
    """

    def __init__(self, master, icon, label, shortcut="", command=None):
        super().__init__(master, fg_color="transparent",
                         corner_radius=RADIUS_SM, height=44)
        self.pack_propagate(False)
        self._on = False
        self._alert = 0
        self._command = command

        # Pruh aktívnej položky prekresľuje _paint().
        self.bar = ctk.CTkFrame(self, width=3, height=20, fg_color=ACCENT,
                                corner_radius=2)

        self.icon = ctk.CTkLabel(self, text=icon, width=26, height=26,
                                 font=font(13), text_color=TEXT_DIM,
                                 corner_radius=8)
        self.icon.pack(side="left", padx=(10, 9))
        self.name = ctk.CTkLabel(self, text=label, font=font(13),
                                 text_color=TEXT_DIM, anchor="w")
        self.name.pack(side="left", fill="x", expand=True)
        self.shortcut = shortcut
        self.hint = ctk.CTkLabel(self, text=shortcut, font=mono(8),
                                 text_color=TEXT_FAINT, fg_color=BG_INPUT,
                                 corner_radius=6, height=18)
        self.hint.pack(side="right", padx=(0, 10))

        for widget in (self, self.icon, self.name, self.hint):
            widget.bind("<Button-1>", self._click)
            widget.bind("<Enter>", self._hover_in)
            widget.bind("<Leave>", self._hover_out)
            try:
                widget.configure(cursor="hand2")
            except Exception:
                pass

    def _click(self, _event=None):
        if self._command:
            self._command()

    def _paint(self, active=False, hover=False):
        """Aktívny stav = farebný pruh, podsvietená ikona, tučné meno."""
        try:
            super().configure(
                fg_color=ACCENT_SOFT if active else
                (BG_CARD_HOVER if hover else "transparent"))
            self.icon.configure(
                text_color=ACCENT if active else TEXT_DIM,
                fg_color=ACCENT_SOFT if active else
                (BG_INPUT if hover else "transparent"))
            self.name.configure(
                text_color=ACCENT if active else
                (TEXT_MAIN if hover else TEXT_DIM),
                font=font(13, "bold") if active else font(13))
            self.hint.configure(
                text_color=(WARNING if self._alert else
                            (ACCENT if active else TEXT_FAINT)),
                fg_color=ACCENT_SOFT if active else BG_INPUT)
            if active:
                self.bar.place(x=3, y=12, width=3, height=20)
            else:
                self.bar.place_forget()
        except Exception:
            pass

    def _hover_in(self, _event=None):
        if self._on:
            return
        self._paint(active=False, hover=True)

    def _hover_out(self, _event=None):
        if self._on:
            return
        self._paint(active=False, hover=False)

    def set_active(self, active):
        """Zapne/vypne aktívny stav položky menu."""
        self._on = bool(active)
        self._paint(active=self._on)

    def configure(self, **kwargs):
        """Prekladá nastavenia pre CTkButton na vnútorné labely."""
        weight = kwargs.pop("font", None)
        color = kwargs.pop("text_color", None)
        fg_color = kwargs.pop("fg_color", None)
        if fg_color is not None:
            self._on = fg_color != "transparent"
            self._paint(active=self._on)
        if weight:
            try:
                self.name.configure(font=weight)
            except Exception:
                pass
        if color:
            try:
                self.icon.configure(text_color=color)
                self.name.configure(text_color=color)
            except Exception:
                pass
        if not kwargs:
            return
        return super().configure(**kwargs)

    def set_alert(self, count=0):
        """Namiesto skratky ukáže počet watchdog udalostí."""
        self._alert = int(count or 0)
        try:
            if count:
                self.hint.configure(text=f"⚠ {count}", text_color=WARNING)
            else:
                self.hint.configure(text=self.shortcut, text_color=TEXT_FAINT)
        except Exception:
            pass


# ---------- APP ----------
DANGEROUS_CONSOLE = re.compile(
    r"(?i)\b(rm|del|erase|rd|rmdir|format|shutdown|taskkill|"
    r"takeown|icacls|attrib|reg\s+(add|delete|copy|save|restore)|"
    r"sc\s+(stop|delete|config)|net\s+user|net\s+localgroup|"
    r"wmic|diskpart|bcdedit|vssadmin|bcdboot|bootsect|"
    r"powercfg|subst|mountvol|chkdsk|sfc|dism|"
    r"cipher|fsutil|defrag|recover|replace)\b")


def _is_dangerous_command(cmd: str) -> bool:
    return bool(DANGEROUS_CONSOLE.search(cmd or ""))


# ---------- APP ----------
class BotForge(ctk.CTk):
    def __init__(self, user_email=None, offline=False):
        super().__init__()
        # True = appka beží bez cloudu (server pri štarte neodpovedal).
        self.offline_mode = bool(offline)
        self.withdraw()
        load_saved_language()
        # Malé okno, kým sa hlavné okno kreslí (inak je vidieť prázdna plocha).
        self._splash = ui_theme.show_splash(self, APP_NAME,
                                            tr("Načítavam…"))
        try:
            from app_config import migrate_settings
            migrate_settings()
        except Exception:
            pass
        self._ui_gen = 0
        # Pozícia scrollu jednotlivých stránok (prežije prepnutie aj prestavbu).
        self._scroll_memory = {}
        # Tkinter sa smie obsluhovať len z hlavného vlákna, preto pracovné
        # vlákna posielajú callbacky do fronty a hlavné vlákno ju vyprázdňuje.
        self._ui_queue = queue.Queue()
        self._ui_pump = None
        ui_theme.set_animations(bool(get_setting("animations", True)))
        self.user_email = user_email or "host"
        self.title(f"{APP_NAME} {APP_VERSION} — {self.user_email}")
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.geometry("1140x720")
        self.minsize(1000, 660)
        self.configure(fg_color=BG_DARK)
        self.resizable(True, True)

        try:
            self.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass
        center_window(self, 1140, 720)

        self.current_template = None
        self.selected_template = ctk.StringVar(value=list(TEMPLATES.keys())[0])
        self.project_name = ctk.StringVar(value="MojBot")
        self.project_path = ctk.StringVar(value=os.path.join(os.path.expanduser("~"), "Desktop"))

        # Admin info
        self.is_admin_user = False
        self.is_owner_user = False

        # DPI musí byť nastavené pred stavbou widgetov.
        try:
            ui_theme.apply_scaling(ui_theme.saved_scaling())
        except Exception:
            pass

        self._tray = None
        self.build_ui()
        self.start_monitor()
        self._pump_ui()
        if get_setting("tray_enabled", True):
            self.after(900, self._start_tray)

        # Pri prvom spustení ukáž tutoriál v jazyku, ktorý si používateľ vybral.
        if not get_setting("tutorial_done", False):
            self.after(700, self.start_tutorial)

        for index, page_name in enumerate(
                ["Templates", "Builder", "Code", "Runner", "Console",
                 "Monitor", "Tickets", "Settings"], 1):
            self.bind(f"<Control-Key-{index}>",
                      lambda e, n=page_name: self.switch_page(n))
        self.bind("<Control-r>", lambda e: self.refresh_bots_list())

        self.after(10, lambda: fade_in(self))
        self.after(340, self._refresh_indicator)
        # Upozornenia na odpovede: len online a v popredí, s nastaviteľným intervalom.
        self._tickets_last_poll = None      # None = ešte sa nikdy nekontrolovalo
        self.bind("<FocusIn>", self._tickets_focus_check, add="+")
        self.after(6000, self._tickets_poll_tick)

    def on_close(self):
        """Zavolá sa pri zatvorení okna (X)."""
        self._stop_tray()
        pm = getattr(self, "process_manager", None)
        running_bots = [b for b in pm.get_all() if b.is_running()] if pm else []

        if running_bots:
            count = len(running_bots)
            msg = ""
            for bot in running_bots:
                msg += f"  • {bot.name} (PID {bot.process.pid})\n"
            msg = tr("Máš {count} bežiacich botov:\n\n{list}\n\nChceš ich zastaviť pri zatvorení appky?",
                     count=count, list=msg)

            answer = messagebox.askyesnocancel(
                tr("Zatvoriť appku"),
                msg + tr("\n\nÁno = zastaviť botov a zavrieť\nNie = nechať botov bežať a zavrieť\nZrušiť = nevracať sa")
            )

            if answer is None:
                return

            if answer:
                pm.stop_all()
            else:
                pm.detach()      # používateľ chce botov nechať bežať

        self.destroy()

    def _ui_call(self, callback, *args):
        """Zavolá callback v UI vlákne - bezpečné aj z pracovného vlákna.

        Callback si nesie generáciu okna. Ak sa medzitým okno prestavalo
        (téma, jazyk), zahodí sa - inak by siahal na zničené widgety.
        """
        self._ui_queue.put((getattr(self, "_ui_gen", 0), callback, args))

    def _pump_ui(self):
        """Vyprázdni frontu callbackov; beží len v hlavnom vlákne."""
        self._ui_pump = None
        count = 0
        while True:
            try:
                item = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            count += 1
            if len(item) == 3:
                generation, callback, args = item
            else:                       # starší formát bez generácie
                generation, callback, args = None, item[0], item[1]
            if generation is not None and generation != self._ui_gen:
                continue
            try:
                callback(*args)
            except Exception as e:
                log_exception(e, "UI fronta")
        if _window_alive(self):
            # Dynamický interval: pri zaťažení polľaď častejšie
            if count > 10:
                self._ui_pump = self.after(10, self._pump_ui)
            elif count > 0:
                self._ui_pump = self.after(25, self._pump_ui)
            else:
                self._ui_pump = self.after(50, self._pump_ui)

    def build_ui(self):
        enable_touchpad_scroll(self)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ---------- SIDEBAR ----------
        self.sidebar = ctk.CTkFrame(self, width=248, fg_color=BG_PANEL, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=18, pady=(22, 18))

        logo = ctk.CTkFrame(brand, width=40, height=40, fg_color=ACCENT_SOFT,
                            corner_radius=11, border_width=1, border_color=BORDER)
        logo.pack(side="left")
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="⚡", font=font(19),
                     text_color=ACCENT).pack(expand=True)

        brand_text = ctk.CTkFrame(brand, fg_color="transparent")
        brand_text.pack(side="left", padx=(11, 0))
        ctk.CTkLabel(brand_text, text="DEXNER", font=font(16, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w")
        ctk.CTkLabel(brand_text, text="BotForge", font=font(11),
                     text_color=TEXT_DIM).pack(anchor="w")

        self.nav_wrap = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.nav_wrap.pack(fill="x", padx=10)

        self.nav_buttons = {}
        self._build_nav_group("PRACOVNÝ PRIESTOR", [
            ("Templates", "📦", t("nav_templates"), "Ctrl+1"),
            ("Builder", "🛠", t("nav_builder"), "Ctrl+2"),
        ])
        self._build_nav_group("VÝVOJ", [
            ("Code", "📝", tr("Kód"), "Ctrl+3"),
            ("Runner", "🤖", t("nav_runner"), "Ctrl+4"),
            ("Console", "⌨", t("nav_console"), "Ctrl+5"),
        ])
        self._build_nav_group("SLEDOVANIE", [
            ("Monitor", "📊", t("nav_monitor"), "Ctrl+6"),
            ("Tickets", "🎫", tr("Tickety"), "Ctrl+7"),
        ])

        # Sem pribudne Admin, keď sa potvrdí rola.
        self.nav_admin_wrap = ctk.CTkFrame(self.nav_wrap,
                                           fg_color="transparent")
        self.nav_admin_wrap.pack(fill="x")

        self._build_nav_group("SYSTÉM", [
            ("Settings", "⚙", t("nav_settings"), "Ctrl+8"),
        ])

        self._indicator_y = 0
        self.nav_indicator = ctk.CTkFrame(self.nav_wrap, width=3, height=24,
                                          fg_color=ACCENT, corner_radius=2)

        # ---------- SIDEBAR FOOTER ----------
        footer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=14, pady=14)

        user_card = ctk.CTkFrame(footer, fg_color=BG_CARD, corner_radius=RADIUS,
                                 border_width=1, border_color=BORDER_SOFT)
        user_card.pack(fill="x", pady=(0, 10))

        avatar = ctk.CTkFrame(user_card, width=32, height=32, fg_color=ACCENT_SOFT,
                              corner_radius=9)
        avatar.pack(side="left", padx=(10, 8), pady=10)
        avatar.pack_propagate(False)
        ctk.CTkLabel(avatar, text=(self.user_email[:1] or "?").upper(),
                     font=font(13, "bold"), text_color=ACCENT).pack(expand=True)

        user_text = ctk.CTkFrame(user_card, fg_color="transparent")
        user_text.pack(side="left", fill="x", expand=True, pady=9)
        short_email = self.user_email if len(self.user_email) <= 24 else self.user_email[:21] + "…"
        ctk.CTkLabel(user_text, text=short_email, font=font(11, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(anchor="w")
        ctk.CTkLabel(user_text,
                     text=tr("Offline režim") if self.offline_mode
                     else tr("Prihlásený"), font=font(9),
                     text_color=(WARNING if self.offline_mode
                                 else SUCCESS_GREEN),
                     anchor="w").pack(anchor="w")

        self.status_frame = ctk.CTkFrame(footer, fg_color=BG_CARD, corner_radius=RADIUS,
                                         border_width=1, border_color=BORDER_SOFT)
        self.status_frame.pack(fill="x", pady=(0, 10))

        header_row = ctk.CTkFrame(self.status_frame, fg_color="transparent")
        header_row.pack(fill="x", padx=12, pady=(9, 4))
        ctk.CTkLabel(header_row, text=tr("SYSTÉM"), font=font(9, "bold"),
                     text_color=TEXT_FAINT).pack(side="left")

        self.cpu_label = ctk.CTkLabel(header_row, text="CPU --%", font=mono(9),
                                      text_color=TEXT_DIM)
        self.cpu_label.pack(side="right")
        self.ram_label = ctk.CTkLabel(header_row, text="RAM --%", font=mono(9),
                                      text_color=TEXT_DIM)
        self.ram_label.pack(side="right", padx=(0, 8))
        self.disk_label = ctk.CTkLabel(header_row, text="Disk --%", font=mono(9),
                                       text_color=TEXT_DIM)
        self.disk_label.pack(side="right", padx=(0, 8))

        self.cpu_bar = ctk.CTkProgressBar(self.status_frame, height=4,
                                          fg_color=BG_INPUT, progress_color=ACCENT)
        self.cpu_bar.set(0)
        self.cpu_bar.pack(fill="x", padx=12, pady=(0, 10))

        ctk.CTkLabel(footer, text=f"{APP_NAME} {APP_VERSION}", font=font(9),
                     text_color=TEXT_FAINT).pack()

        # ---------- MAIN AREA ----------
        self.main_area = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        self.main_area.grid(row=0, column=1, sticky="nsew")

        self.pages = {}
        if getattr(self, "process_manager", None) is None:
            self.process_manager = (ProcessManager()
                                    if PROCESS_MANAGER_AVAILABLE else None)
        self.bot_widgets = {}
        self._toast = None
        self._toast_info = None
        self._bot_alerts = 0
        # Ostatné stránky sa stavajú až pri prvom otvorení. Nastavenia
        # samotné trvajú aj 5 s, takže štart je bez nich oveľa kratší.
        self.create_templates_page()
        # Admin roly sa overujú na pozadí, aby Firestore neblokoval štart.
        # Výsledok sa odovzdáva cez atribút a polluje z hlavného vlákna —
        # volanie self.after() z workera pred štartom mainloopu zlyháva.
        if (not self.offline_mode
                and not getattr(self, "_admin_init_done", False)):
            self._admin_init_done = True
            self._admin_roles = None
            # Až po prvom vykreslení - import Firebase Admin SDK je ťažký
            # a inak by spomalil stavbu okna.
            self.after(300, self._start_admin_check)

        if getattr(self, "is_admin_user", False):
            self._apply_admin_roles(self.is_admin_user, self.is_owner_user)

        self.switch_page("Templates", animate=False)

    def _build_nav_group(self, title, items, parent=None):
        """Sekcia menu: nadpis, jemná linka a položky."""
        parent = parent or self.nav_wrap
        group = ctk.CTkFrame(parent, fg_color="transparent")
        group.pack(fill="x", pady=(2, 4))

        head = ctk.CTkFrame(group, fg_color="transparent")
        head.pack(fill="x", padx=6, pady=(4, 5))
        ctk.CTkLabel(head, text=tr(title), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(side="left")
        ctk.CTkFrame(head, height=1,
                     fg_color=BORDER_SOFT).pack(side="left", fill="x",
                                                expand=True, padx=(8, 0))

        for name, icon, label, shortcut in items:
            item = NavItem(group, icon, label, shortcut,
                           command=lambda n=name: self.switch_page(n))
            item.pack(fill="x", padx=2, pady=1)
            self.nav_buttons[name] = item
        return group

    def _page_builder(self, name):
        """Funkcia, ktorá postaví stránku, keď ju treba po prvý raz."""
        return {
            "Templates": self.create_templates_page,
            "Builder": self.create_builder_page,
            "Code": self.create_code_page,
            "Runner": self.create_runner_page,
            "Console": self.create_console_page,
            "Monitor": self.create_monitor_page,
            "Tickets": self.create_tickets_page,
            "Settings": self.create_settings_page,
            "Admin": self.create_admin_page,
        }.get(name)

    def switch_page(self, name, animate=True):
        if (getattr(self, "_active_page", None) == "Code" and name != "Code"
                and not self._code_confirm_discard()):
            return
        current = getattr(self, "_active_page", None)
        page = self.pages.get(name)
        if page is None:
            builder = self._page_builder(name)
            if builder is None:
                return
            builder()
            page = self.pages.get(name)
            if page is None:
                return
        if current and current != name:
            self._remember_scroll(current)
        for other in self.pages.values():
            if other is not page:
                other.place_forget()

        page.place(x=16 if animate else 0, y=0, relwidth=1, relheight=1)
        if animate:
            self._slide_page(page)

        active_btn = None
        for n, btn in self.nav_buttons.items():
            active = n == name
            btn.set_active(active)
            if active:
                active_btn = btn
        self._active_page = name
        self._restore_scroll(name)
        if name == "Tickets":
            self._tickets_mark_seen()
        if name == "Runner":
            self._bot_alerts = 0
            self._set_runner_alert(0)
            self.refresh_bots_list()

        if name == "Console" and hasattr(self, "_console_log_refresh_bots"):
            self._console_log_refresh_bots()
            self._console_log_render()

        if active_btn is not None:
            if animate:
                self._move_indicator(active_btn)
            else:
                self.after(50, lambda b=active_btn: self._move_indicator(b, animate=False))

    def _slide_page(self, page):
        steps = 7
        try:
            # Zruši starú animáciu (ak existuje) aby neostal ghost obraz
            old_seq = getattr(page, "_slide_seq", 0)
            old_after = getattr(page, "_slide_after", None)
            if old_after is not None:
                try:
                    page.after_cancel(old_after)
                except Exception:
                    pass
            page._slide_seq = old_seq + 1
            seq = page._slide_seq
        except Exception:
            return

        def step(i=1):
            if getattr(page, "_slide_seq", 0) != seq:
                return
            try:
                page.place(x=int(16 * (1 - i / steps)), y=0,
                           relwidth=1, relheight=1)
                if i < steps:
                    after_id = page.after(16, lambda: step(i + 1))
                    page._slide_after = after_id
                else:
                    page.place(x=0, y=0, relwidth=1, relheight=1)
                    page._slide_after = None
            except Exception:
                pass

        page._slide_after = page.after(16, step)

    def _move_indicator(self, button, animate=True):
        indicator = getattr(self, "nav_indicator", None)
        if indicator is None:
            return
        try:
            self.update_idletasks()
            target = (button.winfo_rooty() - self.nav_wrap.winfo_rooty()
                      + max(0, (button.winfo_height() - 24) // 2))
        except Exception:
            return

        start = getattr(self, "_indicator_y", target)
        if not animate:
            self._indicator_y = target
            try:
                indicator.place(x=1, y=target)
            except Exception:
                pass
            return

        steps = 6
        self._indicator_seq = getattr(self, "_indicator_seq", 0) + 1
        seq = self._indicator_seq

        def step(i=0):
            if getattr(self, "_indicator_seq", 0) != seq:
                return
            try:
                y = start + (target - start) * i / steps
                self._indicator_y = y
                indicator.place(x=1, y=int(y))
                if i < steps:
                    indicator.after(14, lambda: step(i + 1))
            except Exception:
                pass

        step(0)

    def _refresh_indicator(self):
        btn = self.nav_buttons.get(getattr(self, "_active_page", ""))
        if btn is not None:
            self._move_indicator(btn, animate=False)

    def _start_admin_check(self):
        """Spustí kontrolu admin rolí až po vykreslení okna."""
        if getattr(self, "_admin_roles", None) is not None:
            return
        try:
            threading.Thread(target=self._load_admin_roles,
                              daemon=True).start()
            self._poll_admin_roles()
        except Exception as e:
            log_exception(e, "admin roles")

    def _load_admin_roles(self):
        """Overí admin roly mimo UI vlákna (žiadne Tk volania odtiaľto)."""
        try:
            is_admin = admin_module.is_admin(self.user_email)
            is_owner = admin_module.is_owner(self.user_email)
        except Exception:
            is_admin = False
            is_owner = False
        self._admin_roles = (bool(is_admin), bool(is_owner))

    def _poll_admin_roles(self):
        """Prevezme výsledok admin checku na hlavnom vlákne."""
        roles = getattr(self, "_admin_roles", None)
        if roles is None:
            try:
                self.after(150, self._poll_admin_roles)
            except Exception:
                pass
            return

        try:
            self._apply_admin_roles(*roles)
        except Exception as e:
            log_exception(e, "admin roles")

    def _apply_admin_roles(self, is_admin, is_owner):
        self.is_admin_user = bool(is_admin)
        self.is_owner_user = bool(is_owner)
        try:
            self._tickets_enable_admin_view()
        except Exception:
            pass
        if not self.is_admin_user or "Admin" in self.pages:
            return

        self.create_admin_page()
        self._build_nav_group("ADMIN",
                              [("Admin", "👥", tr("Admin"), "")],
                              parent=self.nav_admin_wrap)

    # ---------- TEMPLATES PAGE ----------
    def create_templates_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Templates"] = page

        page_header(page, tr("Bot Templates"),
                    tr("Vyber si základ a BotForge pripraví celú štruktúru projektu."),
                    icon="📦")

        scroll = ctk.CTkScrollableFrame(page, fg_color=BG_DARK, corner_radius=0)
        scroll.pack(fill="both", expand=True, padx=(24, 16), pady=(0, 24))
        scroll.grid_columnconfigure(0, weight=1)
        scroll.grid_columnconfigure(1, weight=1)

        cards = list(TEMPLATES.items()) + [(tr("Vlastný bot"), None)]
        for i, (name, data) in enumerate(cards):
            card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                                border_width=1, border_color=BORDER_SOFT)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=8, pady=8)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=18, pady=(16, 10))

            tile = ctk.CTkFrame(top, width=40, height=40, fg_color=ACCENT_SOFT,
                                corner_radius=10)
            tile.pack(side="left")
            tile.pack_propagate(False)
            ctk.CTkLabel(tile, text="🤖" if data else "✨", font=font(17),
                         text_color=ACCENT).pack(expand=True)

            ctk.CTkLabel(top, text=f"{i + 1:02d}", font=mono(10),
                         text_color=TEXT_FAINT).pack(side="right", pady=(2, 0))

            ctk.CTkLabel(card, text=tr(name), font=font(16, "bold"),
                         text_color=TEXT_MAIN, anchor="w",
                         wraplength=330, justify="left").pack(fill="x", padx=18)

            if data:
                desc = tr("Discord bot pripravený na úpravy.")
                meta = (f"{data['lang'].upper()}  ·  "
                        + tr("{files} súborov",
                             files=len(data['files']) + len(COMMON_FILES)))
            else:
                desc = tr("Začni na prázdno alebo si vyber príkazy vo wizarde.")
                meta = "WIZARD  ·  PYTHON / JAVASCRIPT"

            ctk.CTkLabel(card, text=desc, font=font(11), text_color=TEXT_DIM,
                         anchor="w", wraplength=330, justify="left").pack(
                fill="x", padx=18, pady=(4, 8))
            ctk.CTkLabel(card, text=meta, font=mono(9),
                         text_color=TEXT_FAINT, anchor="w").pack(fill="x", padx=18)

            if data:
                ctk.CTkButton(card, text=tr("Použiť šablónu  →"), height=36,
                              fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                              border_width=1, border_color=BORDER,
                              text_color=ACCENT, font=font(11, "bold"),
                              command=lambda n=name: self.select_template(n)
                              ).pack(fill="x", padx=18, pady=(14, 16))
            else:
                ctk.CTkButton(card, text=tr("Otvoriť wizard  →"), height=36,
                              fg_color=ACCENT, hover_color=ACCENT_HOVER,
                              text_color=BG_DARK, font=font(11, "bold"),
                              command=self.open_bot_wizard
                              ).pack(fill="x", padx=18, pady=(14, 16))

    def select_template(self, name):
        self.selected_template.set(name)
        self.project_name.set(name.replace(" ", "").replace("—", "").replace("-", "").strip())
        self.switch_page("Builder")
        self.builder_title.configure(text=tr("Builder — {name}", name=name))
        self.builder_hint.configure(text=tr("Šablóna: {name}", name=name))    # ---------- BUILDER PAGE ----------
    def create_builder_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Builder"] = page

        head = ctk.CTkFrame(page, fg_color="transparent")
        head.pack(fill="x", padx=32, pady=(28, 18))
        left = ctk.CTkFrame(head, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)
        self.builder_title = ctk.CTkLabel(left, text="Builder", font=font(24, "bold"),
                                          text_color=TEXT_MAIN)
        self.builder_title.pack(anchor="w")
        self.builder_hint = ctk.CTkLabel(left, text=tr("Nastav projekt a vytvor ho jedným kliknutím."),
                                         font=font(12), text_color=TEXT_DIM)
        self.builder_hint.pack(anchor="w", pady=(3, 0))

        ctk.CTkLabel(head, text=tr("01 — PROJEKT"), font=mono(9),
                     text_color=TEXT_FAINT).pack(side="right", pady=(6, 0))

        form = ctk.CTkFrame(page, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        form.pack(fill="x", padx=32)

        ctk.CTkLabel(form, text=tr("Názov projektu"), font=font(11, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=20, pady=(16, 4))
        ctk.CTkEntry(form, textvariable=self.project_name, height=42,
                     fg_color=BG_INPUT, border_color=BORDER, border_width=1,
                     text_color=TEXT_MAIN, corner_radius=RADIUS_SM,
                     font=font(13)).pack(fill="x", padx=20)

        ctk.CTkLabel(form, text=tr("Cieľový priečinok"), font=font(11, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=20, pady=(12, 4))
        path_row = ctk.CTkFrame(form, fg_color="transparent")
        path_row.pack(fill="x", padx=20, pady=(0, 16))
        ctk.CTkEntry(path_row, textvariable=self.project_path, height=42,
                     fg_color=BG_INPUT, border_color=BORDER, border_width=1,
                     text_color=TEXT_MAIN, corner_radius=RADIUS_SM,
                     font=mono(11)).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(path_row, text=tr("Prechádzať"), width=110, height=42,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(11),
                      command=self.pick_folder).pack(side="left", padx=(8, 0))

        opts_card = ctk.CTkFrame(page, fg_color=BG_CARD, corner_radius=RADIUS,
                                 border_width=1, border_color=BORDER_SOFT)
        opts_card.pack(fill="x", padx=32, pady=12)

        ctk.CTkLabel(opts_card, text=tr("Čo pridať do projektu"), font=font(11, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=20, pady=(14, 8))
        opts = ctk.CTkFrame(opts_card, fg_color="transparent")
        opts.pack(fill="x", padx=20, pady=(0, 14))

        self.opt_docker = ctk.BooleanVar(value=True)
        self.opt_gitignore = ctk.BooleanVar(value=True)
        self.opt_readme = ctk.BooleanVar(value=True)
        self.opt_bat = ctk.BooleanVar(value=True)
        self.opt_zip = ctk.BooleanVar(value=False)

        for text, var in [("Dockerfile", self.opt_docker), (".gitignore", self.opt_gitignore),
                          ("README.md", self.opt_readme), ("start.bat", self.opt_bat),
                          (tr("ZIP archív"), self.opt_zip)]:
            ctk.CTkCheckBox(opts, text=text, variable=var, font=font(11),
                            checkbox_width=18, checkbox_height=18,
                            corner_radius=5, border_width=2,
                            fg_color=ACCENT, hover_color=ACCENT_HOVER,
                            checkmark_color=BG_DARK, text_color=TEXT_MAIN,
                            border_color=BORDER).pack(side="left", padx=(0, 18))

        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.pack(fill="x", padx=32)

        ctk.CTkButton(actions, text=tr("✨  Wizard s výberom príkazov"), height=44,
                      fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(12),
                      command=self.open_bot_wizard
                      ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        ctk.CTkButton(actions, text="🤖  AI Builder", height=44,
                      fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=ACCENT,
                      text_color=ACCENT, font=font(12, "bold"),
                      command=self.open_ai_builder
                      ).pack(side="left", fill="x", expand=True, padx=4)

        ctk.CTkButton(actions, text=tr("Vytvoriť projekt  →"), height=44,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(12, "bold"),
                      command=self.build_project
                      ).pack(side="left", fill="x", expand=True, padx=(6, 0))

        log_head = ctk.CTkFrame(page, fg_color="transparent")
        log_head.pack(fill="x", padx=34, pady=(16, 6))
        ctk.CTkLabel(log_head, text=tr("VÝSTUP"), font=font(9, "bold"),
                     text_color=TEXT_FAINT).pack(side="left")
        ctk.CTkButton(log_head, text=tr("Vyčistiť"), width=70, height=24,
                      fg_color="transparent", hover_color=BG_CARD,
                      text_color=TEXT_DIM, font=font(10),
                      command=lambda: self.log_box.delete("1.0", "end")
                      ).pack(side="right")

        self.log_box = ctk.CTkTextbox(page, height=140, fg_color=BG_INPUT,
                                      border_width=1, border_color=BORDER_SOFT,
                                      text_color=TEXT_DIM, font=mono(10))
        self.log_box.pack(fill="both", expand=True, padx=32, pady=(0, 24))

    def open_ai_builder(self):
        win = getattr(self, "ai_window", None)
        try:
            if win is not None and win.winfo_exists():
                win.deiconify()
                win.lift()
                win.focus_force()
                return
        except Exception:
            pass

        try:
            from ai_builder import AIBuilderWindow
            self.ai_window = AIBuilderWindow(
                self, self.process_manager, self.refresh_bots_list,
                default_path=self.project_path.get(),
                default_name=self.project_name.get() or "AIBot",
            )
        except Exception as e:
            messagebox.showerror("AI Builder", tr("AI Builder sa nepodarilo otvoriť:\n{e}", e=e))

    def _open_module_library(self, bot_name: str = ""):
        """Okno s hotovými modulmi (bez AI) pre existujúceho bota."""
        if not BOT_MODULES_AVAILABLE:
            return
        win = getattr(self, "modules_window", None)
        try:
            if win is not None and win.winfo_exists():
                if bot_name:
                    try:
                        win.bot_var.set(bot_name)
                        win.refresh_preview()
                    except Exception:
                        pass
                win.deiconify()
                win.lift()
                win.focus_force()
                return
        except Exception:
            pass

        try:
            from modules_window import ModuleLibraryWindow
            self.modules_window = ModuleLibraryWindow(
                self, self.process_manager, self.refresh_bots_list,
                bot_name=bot_name)
        except Exception as e:
            messagebox.showerror(tr("Knižnica modulov"),
                                 tr("Knižnicu modulov sa nepodarilo otvoriť:\n{e}",
                                    e=e))

    def pick_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.project_path.set(folder)

    def log(self, msg):
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.update_idletasks()

    def build_project(self):
        template_name = self.selected_template.get()
        if template_name not in TEMPLATES:
            messagebox.showerror(tr("Chyba"), tr("Žiadny template nevybraný."))
            return

        project_dir = os.path.join(self.project_path.get(), self.project_name.get())
        try:
            os.makedirs(project_dir, exist_ok=True)
            self.log(tr("[OK] Priečinok: {path}", path=project_dir))

            tpl = TEMPLATES[template_name]
            for fname, content in tpl["files"].items():
                with open(os.path.join(project_dir, fname), "w", encoding="utf-8") as f:
                    f.write(content)
                self.log(f"[OK] {fname}")

            if self.opt_gitignore.get():
                with open(os.path.join(project_dir, ".gitignore"), "w", encoding="utf-8") as f:
                    f.write(COMMON_FILES[".gitignore"])
                self.log("[OK] .gitignore")

            if self.opt_readme.get():
                with open(os.path.join(project_dir, "README.md"), "w", encoding="utf-8") as f:
                    f.write(COMMON_FILES["README.md"].format(name=self.project_name.get()))
                self.log("[OK] README.md")

            if self.opt_docker.get():
                with open(os.path.join(project_dir, "Dockerfile"), "w", encoding="utf-8") as f:
                    f.write(COMMON_FILES["Dockerfile"])
                self.log("[OK] Dockerfile")

            if self.opt_bat.get():
                with open(os.path.join(project_dir, "start.bat"), "w", encoding="utf-8") as f:
                    f.write(COMMON_FILES["start.bat"])
                self.log("[OK] start.bat")

            if self.opt_zip.get():
                zip_path = project_dir + ".zip"
                with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
                    for root, _, files in os.walk(project_dir):
                        for file in files:
                            full = os.path.join(root, file)
                            z.write(full, os.path.relpath(full, project_dir))
                self.log(f"[OK] ZIP: {zip_path}")

            self.log("\n" + tr("✅ PROJEKT VYTVORENÝ!"))
            messagebox.showinfo(tr("Hotovo"), tr("Projekt vytvorený v:\n{path}", path=project_dir))
        except Exception as e:
            self.log(tr("[CHYBA] {e}", e=e))
            messagebox.showerror(tr("Chyba"), str(e))

    # ---------- BOT WIZARD ----------
    WIZARD_STEPS = ["Základ", "Príkazy", "Generovanie"]
    WIZARD_LANGS = {"sk": "Slovenčina", "en": "English", "cs": "Čeština",
                    "de": "Deutsch", "pl": "Polski", "ro": "Română",
                    "ru": "Русский"}
    WIZARD_CODE = {"py": "Python", "js": "JavaScript"}
    # Stav bota a aktivita: kódy idú do .env, popisky vidí používateľ.
    WIZARD_STATUS = {"online": "Online", "idle": "Nečinný",
                     "dnd": "Nerušiť", "invisible": "Neviditeľný"}
    WIZARD_ACTIVITY = {"playing": "Hrá", "watching": "Sleduje",
                       "listening": "Počúva", "competing": "Súťaží"}
    WIZARD_BASIC = ["help", "ping", "userinfo", "avatar"]
    WIZARD_BORDER = "#2a3350"
    WIZARD_GREEN_HOVER = "#26b562"

    @staticmethod
    def _wz_plural(n):
        if n == 1:
            return tr("1 príkaz")
        if 2 <= n <= 4:
            return tr("{n} príkazy", n=n)
        return tr("{n} príkazov", n=n)

    def open_bot_wizard(self):
        """Otvorí wizard pre vytvorenie bota."""
        if not BOT_COMMANDS_AVAILABLE:
            messagebox.showerror(tr("Chyba"), tr("bot_commands.py nie je dostupný!"))
            return

        # Ak už wizard beží, len ho vytiahni dopredu
        win = getattr(self, "wizard_window", None)
        try:
            if win is not None and win.winfo_exists():
                win.deiconify()
                win.lift()
                win.focus_force()
                return
        except Exception:
            pass

        # Reset stavu
        self.wizard_step = 1
        self.wizard_name = ctk.StringVar(value="MojBot")
        self.wizard_prefix = ctk.StringVar(value="!")
        self.wizard_lang = ctk.StringVar(value="sk")
        self.wizard_path = ctk.StringVar(value=os.path.join(os.path.expanduser("~"), "Desktop"))
        self.wizard_selected = set(["help", "ping"])  # predvolene
        self.wizard_vars = {}
        self._wizard_filter_job = None

        self.wizard_code = ctk.StringVar(value="py")
        self.wizard_token = ctk.StringVar(value="")
        self.wizard_status = ctk.StringVar(value="online")
        self.wizard_activity = ctk.StringVar(value="playing")
        self.wizard_status_text = ctk.StringVar(value="")
        self.wizard_opt_readme = ctk.BooleanVar(value=True)
        self.wizard_opt_docker = ctk.BooleanVar(value=True)
        self.wizard_opt_run = ctk.BooleanVar(value=True)

        self.create_bot_wizard()

    def create_bot_wizard(self):
        """Vytvorí wizard okno: hlavička (hore), pätka s tlačidlami (dole), obsah (stred)."""
        wizard = ctk.CTkToplevel(self)
        wizard.title(tr("Vytvoriť bota — Wizard"))
        wizard.configure(fg_color=BG_DARK)

        w = 760
        h = min(780, self.winfo_screenheight() - 120)
        self.update_idletasks()
        x = max(0, self.winfo_x() + (self.winfo_width() - w) // 2)
        y = max(0, self.winfo_y() + (self.winfo_height() - h) // 2)
        wizard.geometry(f"{w}x{h}+{x}+{y}")
        wizard.minsize(680, 600)
        wizard.transient(self)
        wizard.protocol("WM_DELETE_WINDOW", self.wizard_close)
        wizard.bind("<Escape>", lambda e: self.wizard_close())
        self.wizard_window = wizard

        # ----- HLAVIČKA -----
        header = ctk.CTkFrame(wizard, fg_color=BG_PANEL, corner_radius=0)
        header.pack(side="top", fill="x")

        self.wizard_title = ctk.CTkLabel(header, text="", font=("Segoe UI", 22, "bold"),
                                          text_color=TEXT_MAIN)
        self.wizard_title.pack(anchor="w", padx=30, pady=(22, 0))
        self.wizard_subtitle = ctk.CTkLabel(header, text="", font=("Segoe UI", 12),
                                             text_color=TEXT_DIM)
        self.wizard_subtitle.pack(anchor="w", padx=30, pady=(2, 12))

        stepper = ctk.CTkFrame(header, fg_color="transparent")
        stepper.pack(fill="x", padx=30, pady=(0, 14))
        self.wizard_step_pills = []
        for i, label in enumerate(self.WIZARD_STEPS, 1):
            pill = ctk.CTkLabel(stepper, text=f"  {i}  {label}  ", height=28, corner_radius=14,
                                 font=("Segoe UI", 11, "bold"),
                                 fg_color=BG_CARD, text_color=TEXT_DIM)
            pill.pack(side="left", padx=(0, 8))
            self.wizard_step_pills.append(pill)

        self.wizard_progress = ctk.CTkProgressBar(header, height=3, corner_radius=0,
                                                    fg_color=BG_CARD, progress_color=ACCENT)
        self.wizard_progress.pack(fill="x")
        self.wizard_progress.set(0)

        # ----- PÄTKA S TLAČIDLAMI -----
        footer = ctk.CTkFrame(wizard, fg_color=BG_PANEL, corner_radius=0, height=76)
        footer.pack(side="bottom", fill="x")
        footer.pack_propagate(False)

        self.wizard_cancel_btn = ctk.CTkButton(
            footer, text=tr("Zrušiť"), width=110, height=42,
            fg_color="transparent", hover_color=BG_CARD,
            border_width=1, border_color=self.WIZARD_BORDER,
            text_color=TEXT_DIM, font=("Segoe UI", 12),
            command=self.wizard_close)
        self.wizard_cancel_btn.pack(side="left", padx=(30, 0), pady=17)

        self.wizard_next_btn = ctk.CTkButton(
            footer, text=tr("Pokračovať →"), width=180, height=42,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=BG_DARK,
            font=("Segoe UI", 13, "bold"))
        self.wizard_next_btn.pack(side="right", padx=(10, 30), pady=17)

        self.wizard_back_btn = ctk.CTkButton(
            footer, text=tr("← Späť"), width=110, height=42,
            fg_color=BG_CARD, hover_color=self.WIZARD_BORDER,
            text_color=TEXT_MAIN, text_color_disabled=BG_PANEL,
            font=("Segoe UI", 12))
        self.wizard_back_btn.pack(side="right", pady=17)

        # ----- OBSAH -----
        self.wizard_content = ctk.CTkFrame(wizard, fg_color=BG_DARK, corner_radius=0)
        self.wizard_content.pack(side="top", fill="both", expand=True)

        wizard.after(150, self._wizard_grab)
        self.wizard_show_step_1()

    def _wizard_grab(self):
        try:
            self.wizard_window.grab_set()
            self.wizard_window.focus_force()
        except Exception:
            pass

    def wizard_close(self):
        if self._wizard_filter_job:
            try:
                self.after_cancel(self._wizard_filter_job)
            except Exception:
                pass
            self._wizard_filter_job = None
        try:
            self.wizard_window.grab_release()
        except Exception:
            pass
        try:
            self.wizard_window.destroy()
        except Exception:
            pass

    def wizard_clear(self):
        for w in self.wizard_content.winfo_children():
            w.destroy()

    def _wizard_set_step(self, step, subtitle, back_cmd, next_text, next_cmd, final=False):
        self.wizard_clear()
        self.wizard_step = step
        self.wizard_title.configure(text=tr("Vytvoriť bota — Krok {step}/3", step=step))
        self.wizard_subtitle.configure(text=subtitle)

        for i, pill in enumerate(self.wizard_step_pills, 1):
            label = tr(self.WIZARD_STEPS[i - 1])
            if i < step:
                pill.configure(text=f"  ✓  {label}  ", fg_color=SUCCESS_GREEN, text_color=BG_DARK)
            elif i == step:
                pill.configure(text=f"  {i}  {label}  ", fg_color=ACCENT, text_color=BG_DARK)
            else:
                pill.configure(text=f"  {i}  {label}  ", fg_color=BG_CARD, text_color=TEXT_DIM)
        self.wizard_progress.set(step / 3)

        if back_cmd:
            self.wizard_back_btn.configure(state="normal", command=back_cmd)
        else:
            self.wizard_back_btn.configure(state="disabled", command=lambda: None)

        self.wizard_next_btn.configure(
            text=next_text, command=next_cmd,
            fg_color=SUCCESS_GREEN if final else ACCENT,
            hover_color=self.WIZARD_GREEN_HOVER if final else ACCENT_HOVER,
            text_color=BG_DARK)

    def _wz_label(self, parent, text, first=False):
        ctk.CTkLabel(parent, text=text, font=("Segoe UI", 12, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=25, pady=((20 if first else 16), 4))

    def _wz_hint(self, parent, text):
        return ctk.CTkLabel(parent, text=text, font=("Segoe UI", 10),
                            text_color=TEXT_DIM, anchor="w")

    def _wz_error(self, msg):
        messagebox.showerror(tr("Chyba"), msg, parent=self.wizard_window)

    # ---------- KROK 1 ----------
    def wizard_show_step_1(self):
        self._wizard_set_step(1, tr("Základné nastavenia bota"), None,
                              tr("Pokračovať →"), self._wizard_step1_next)

        scroll = ctk.CTkScrollableFrame(self.wizard_content, fg_color=BG_DARK,
                                        corner_radius=0)
        scroll.pack(fill="both", expand=True)

        card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=14)
        card.pack(fill="x", padx=30, pady=(25, 10))

        self._wz_label(card, tr("Názov bota"), first=True)
        name_entry = ctk.CTkEntry(card, textvariable=self.wizard_name, height=42,
                                   fg_color=BG_PANEL, border_color=self.WIZARD_BORDER,
                                   border_width=1, text_color=TEXT_MAIN,
                                   font=("Segoe UI", 13))
        name_entry.pack(fill="x", padx=25)
        self._wz_hint(card, tr("Použije sa ako názov priečinka projektu.")).pack(
            fill="x", padx=27, pady=(4, 0))

        self._wz_label(card, tr("Prefix príkazov"))
        prefix_row = ctk.CTkFrame(card, fg_color="transparent")
        prefix_row.pack(fill="x", padx=25)

        prefix_entry = ctk.CTkEntry(prefix_row, textvariable=self.wizard_prefix, width=90,
                                     height=42, justify="center",
                                     fg_color=BG_PANEL, border_color=self.WIZARD_BORDER,
                                     border_width=1, text_color=TEXT_MAIN,
                                     font=("Consolas", 16, "bold"))
        prefix_entry.pack(side="left")

        def set_prefix(p):
            self.wizard_prefix.set(p)
            update_preview()

        for p in ["!", "?", ".", "$", "-", "+"]:
            ctk.CTkButton(prefix_row, text=p, width=40, height=42,
                          fg_color=BG_PANEL, hover_color=self.WIZARD_BORDER,
                          text_color=ACCENT, font=("Consolas", 15, "bold"),
                          command=lambda p=p: set_prefix(p)).pack(side="left", padx=(8, 0))

        preview = ctk.CTkLabel(card, text="", font=("Consolas", 12),
                                text_color=ACCENT, anchor="w")
        preview.pack(fill="x", padx=27, pady=(6, 0))

        def update_preview(_e=None):
            p = self.wizard_prefix.get()
            preview.configure(text=tr("Príklad:  {prefix}help    {prefix}ping    {prefix}userinfo",
                                      prefix=p))

        prefix_entry.bind("<KeyRelease>", update_preview)
        update_preview()

        self._wz_label(card, tr("Jazyk odpovedí bota"))
        names = list(self.WIZARD_LANGS.values())
        code_of = {v: k for k, v in self.WIZARD_LANGS.items()}
        seg = ctk.CTkOptionMenu(
            card, values=names,
            command=lambda v: self.wizard_lang.set(code_of[v]),
            height=38, font=("Segoe UI", 12),
            fg_color=BG_INPUT, button_color=BG_PANEL,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_CARD, dropdown_text_color=TEXT_MAIN,
            corner_radius=8, dynamic_resizing=False)
        seg.pack(fill="x", padx=25)
        seg.set(self.WIZARD_LANGS.get(self.wizard_lang.get(), names[0]))

        self._wz_label(card, tr("Programovací jazyk bota"))
        code_of_name = {v: k for k, v in self.WIZARD_CODE.items()}
        cseg = ctk.CTkSegmentedButton(
            card, values=list(self.WIZARD_CODE.values()),
            command=lambda v: self.wizard_code.set(code_of_name[v]),
            height=38, font=("Segoe UI", 12),
            fg_color=BG_PANEL, unselected_color=BG_PANEL,
            unselected_hover_color=self.WIZARD_BORDER,
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
            text_color=TEXT_MAIN)
        cseg.pack(fill="x", padx=25)
        cseg.set(self.WIZARD_CODE[self.wizard_code.get()])

        self._wz_label(card, tr("Discord token"))
        ctk.CTkEntry(card, textvariable=self.wizard_token, show="•", height=42,
                     fg_color=BG_PANEL, border_color=self.WIZARD_BORDER,
                     border_width=1, text_color=TEXT_MAIN,
                     font=("Consolas", 12)).pack(fill="x", padx=25)
        self._wz_hint(card, tr("Uloží sa do .env. Bez tokenu ho doplníš neskôr.")).pack(
            fill="x", padx=27, pady=(4, 24))

        # ----- STAV A AKTIVITA BOTA (zapisuje sa do .env) -----
        self._wz_label(card, tr("Stav bota"))
        presence = ctk.CTkFrame(card, fg_color="transparent")
        presence.pack(fill="x", padx=25)
        presence.grid_columnconfigure(0, weight=1)
        presence.grid_columnconfigure(1, weight=1)

        def pick_status(label):
            code = [k for k, v in self.WIZARD_STATUS.items() if tr(v) == label]
            if code:
                self.wizard_status.set(code[0])

        def pick_activity(label):
            code = [k for k, v in self.WIZARD_ACTIVITY.items() if tr(v) == label]
            if code:
                self.wizard_activity.set(code[0])

        status_menu = ctk.CTkOptionMenu(
            presence, values=[tr(v) for v in self.WIZARD_STATUS.values()],
            command=pick_status, height=38, font=("Segoe UI", 12),
            fg_color=BG_INPUT, button_color=BG_PANEL,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_CARD, dropdown_text_color=TEXT_MAIN,
            corner_radius=8, dynamic_resizing=False)
        status_menu.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        status_menu.set(tr(self.WIZARD_STATUS[self.wizard_status.get()]))

        activity_menu = ctk.CTkOptionMenu(
            presence, values=[tr(v) for v in self.WIZARD_ACTIVITY.values()],
            command=pick_activity, height=38, font=("Segoe UI", 12),
            fg_color=BG_INPUT, button_color=BG_PANEL,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_CARD, dropdown_text_color=TEXT_MAIN,
            corner_radius=8, dynamic_resizing=False)
        activity_menu.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        activity_menu.set(tr(self.WIZARD_ACTIVITY[self.wizard_activity.get()]))

        self._wz_label(card, tr("Text stavu"))
        ctk.CTkEntry(card, textvariable=self.wizard_status_text, height=42,
                     placeholder_text=tr("Napr. {prefix}help alebo vlastný text"),
                     fg_color=BG_PANEL, border_color=self.WIZARD_BORDER,
                     border_width=1, text_color=TEXT_MAIN,
                     font=("Segoe UI", 12)).pack(fill="x", padx=25)
        self._wz_hint(card, tr("Prázdne pole = {prefix}help.", prefix=self.wizard_prefix.get())).pack(
            fill="x", padx=27, pady=(4, 24))

        ctk.CTkLabel(scroll,
                     text=tr("Tip: v ďalšom kroku si vyberieš príkazy, ktoré bot dostane."),
                     font=("Segoe UI", 11), text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=34, pady=(6, 0))

        self.wizard_window.after(120, lambda: self._wz_focus(name_entry))

    def _wz_focus(self, entry):
        try:
            entry.focus_set()
            entry.select_range(0, "end")
        except Exception:
            pass

    def _wizard_step1_next(self):
        name = self.wizard_name.get().strip()
        prefix = self.wizard_prefix.get().strip()

        if not name:
            self._wz_error(tr("Zadaj názov bota."))
            return
        if any(c in '<>:"/\\|?*' for c in name):
            self._wz_error(tr('Názov nesmie obsahovať znaky  < > : " / \\ | ? *'))
            return
        if not prefix or len(prefix) > 3 or " " in prefix:
            self._wz_error(tr("Prefix musí mať 1 až 3 znaky a bez medzier."))
            return

        self.wizard_name.set(name)
        self.wizard_prefix.set(prefix)
        self.wizard_show_step_2()

    # ---------- KROK 2 ----------
    def wizard_show_step_2(self):
        self._wizard_set_step(2, tr("Vyber príkazy, ktoré bude bot obsahovať"),
                              self.wizard_show_step_1, tr("Pokračovať →"),
                              self._wizard_step2_next)

        top = ctk.CTkFrame(self.wizard_content, fg_color="transparent")
        top.pack(fill="x", padx=30, pady=(18, 8))

        self.wizard_search = ctk.CTkEntry(
            top, placeholder_text=tr("Hľadať príkaz alebo kategóriu…"), height=38,
            fg_color=BG_PANEL, border_color=self.WIZARD_BORDER, border_width=1,
            text_color=TEXT_MAIN, font=("Segoe UI", 12))
        self.wizard_search.pack(side="left", fill="x", expand=True)
        self.wizard_search.bind("<KeyRelease>", self._wizard_on_filter)

        self.wizard_count_label = ctk.CTkLabel(top, text="", font=("Segoe UI", 12, "bold"),
                                                text_color=ACCENT)
        self.wizard_count_label.pack(side="right", padx=(14, 0))

        quick = ctk.CTkFrame(self.wizard_content, fg_color="transparent")
        quick.pack(fill="x", padx=30, pady=(0, 6))
        for text, cmd in [(tr("Vybrať všetko"), self.wizard_select_all),
                          (tr("Odznačiť všetko"), self.wizard_deselect_all),
                          (tr("Len základné"), self.wizard_basic_only)]:
            ctk.CTkButton(quick, text=text, width=130, height=30,
                          fg_color=BG_CARD, hover_color=self.WIZARD_BORDER,
                          text_color=TEXT_MAIN, font=("Segoe UI", 11),
                          command=cmd).pack(side="left", padx=(0, 8))

        self.wizard_scroll = ctk.CTkScrollableFrame(self.wizard_content, fg_color=BG_DARK,
                                                     corner_radius=0)
        self.wizard_scroll.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 8))

        self._wizard_render_commands()
        self._wizard_update_count()

    def _wizard_var(self, cmd):
        if cmd not in self.wizard_vars:
            self.wizard_vars[cmd] = ctk.BooleanVar(value=(cmd in self.wizard_selected))
        return self.wizard_vars[cmd]

    def _wizard_all_commands(self):
        result = []
        for category in bot_commands.get_all_categories():
            result.extend(bot_commands.get_commands_by_category(category))
        return result

    def _wizard_update_count(self):
        try:
            self.wizard_count_label.configure(
                text=tr("Vybrané: {count}",
                        count=self._wz_plural(len(self.wizard_selected))))
        except Exception:
            pass

    def _wizard_on_filter(self, _event=None):
        if self._wizard_filter_job:
            try:
                self.after_cancel(self._wizard_filter_job)
            except Exception:
                pass
        self._wizard_filter_job = self.after(150, self._wizard_render_commands)

    def _wizard_render_commands(self):
        self._wizard_filter_job = None
        try:
            if not self.wizard_scroll.winfo_exists():
                return
        except Exception:
            return

        for w in self.wizard_scroll.winfo_children():
            w.destroy()

        query = self.wizard_search.get().strip().lower()
        prefix = self.wizard_prefix.get()
        shown = 0

        for category in bot_commands.get_all_categories():
            cat_info = bot_commands.CATEGORIES.get(category, {})
            emoji = cat_info.get("emoji", "")

            items = []
            for cmd in bot_commands.get_commands_by_category(category):
                info = bot_commands.get_command_info(cmd) or {}
                desc = info.get("description", "")
                if query and query not in cmd.lower() and query not in desc.lower() \
                        and query not in category.lower():
                    continue
                items.append((cmd, desc))
            if not items:
                continue
            shown += 1

            names = [c for c, _ in items]
            head = ctk.CTkFrame(self.wizard_scroll, fg_color="transparent")
            head.pack(fill="x", pady=(14, 4), padx=4)
            ctk.CTkLabel(head, text=f"{emoji} {tr(category)}".strip(),
                         font=("Segoe UI", 14, "bold"), text_color=ACCENT).pack(side="left")
            ctk.CTkButton(head, text=tr("nič"), width=46, height=24,
                          fg_color="transparent", hover_color=BG_CARD,
                          text_color=TEXT_DIM, font=("Segoe UI", 11),
                          command=lambda n=names: self._wizard_set_many(n, False)
                          ).pack(side="right", padx=(2, 4))
            ctk.CTkButton(head, text=tr("všetko"), width=56, height=24,
                          fg_color="transparent", hover_color=BG_CARD,
                          text_color=TEXT_DIM, font=("Segoe UI", 11),
                          command=lambda n=names: self._wizard_set_many(n, True)
                          ).pack(side="right")

            card = ctk.CTkFrame(self.wizard_scroll, fg_color=BG_CARD, corner_radius=10)
            card.pack(fill="x", padx=4, pady=2)
            for cmd, desc in items:
                row = ctk.CTkFrame(card, fg_color="transparent")
                row.pack(fill="x", padx=14, pady=4)
                ctk.CTkCheckBox(row, text=f"{prefix}{cmd}", variable=self._wizard_var(cmd),
                                width=170, checkbox_width=20, checkbox_height=20,
                                fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                checkmark_color=BG_DARK, text_color=TEXT_MAIN,
                                font=("Consolas", 12, "bold"),
                                command=lambda c=cmd: self.wizard_toggle_command(c)
                                ).pack(side="left")
                ctk.CTkLabel(row, text=tr(desc), font=("Segoe UI", 11), text_color=TEXT_DIM,
                             anchor="w", justify="left", wraplength=380
                             ).pack(side="left", fill="x", expand=True, padx=(6, 0))

        if not shown:
            ctk.CTkLabel(self.wizard_scroll, text=tr("Nič sa nenašlo."),
                         font=("Segoe UI", 12), text_color=TEXT_DIM).pack(pady=40)

    def wizard_toggle_command(self, cmd, var=None):
        var = var or self._wizard_var(cmd)
        if var.get():
            self.wizard_selected.add(cmd)
        else:
            self.wizard_selected.discard(cmd)
        self._wizard_update_count()

    def _wizard_set_many(self, cmds, state):
        for cmd in cmds:
            self._wizard_var(cmd).set(state)
            if state:
                self.wizard_selected.add(cmd)
            else:
                self.wizard_selected.discard(cmd)
        self._wizard_update_count()

    def wizard_select_all(self):
        self._wizard_set_many(self._wizard_all_commands(), True)

    def wizard_deselect_all(self):
        self._wizard_set_many(self._wizard_all_commands(), False)

    def wizard_basic_only(self):
        for cmd in self._wizard_all_commands():
            self._wizard_set_many([cmd], cmd in self.WIZARD_BASIC)

    def _wizard_step2_next(self):
        if not self.wizard_selected:
            self._wz_error(tr("Vyber aspoň jeden príkaz!"))
            return
        self.wizard_show_step_3()

    # ---------- KROK 3 ----------
    def wizard_show_step_3(self):
        self._wizard_set_step(3, tr("Posledné nastavenia a generovanie"),
                              self.wizard_show_step_2, tr("Vytvoriť bota"),
                              self.wizard_generate, final=True)

        prefix = self.wizard_prefix.get()

        card = ctk.CTkFrame(self.wizard_content, fg_color=BG_CARD, corner_radius=14)
        card.pack(fill="x", padx=30, pady=(22, 10))

        ctk.CTkLabel(card, text=tr("Zhrnutie"), font=("Segoe UI", 13, "bold"),
                     text_color=ACCENT, anchor="w").pack(fill="x", padx=22, pady=(16, 6))

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=22)
        grid.grid_columnconfigure(1, weight=1)
        rows = [(tr("Názov"), self.wizard_name.get()),
                (tr("Prefix"), prefix),
                (tr("Kód"), self.WIZARD_CODE[self.wizard_code.get()]),
                (tr("Jazyk"), self.WIZARD_LANGS.get(self.wizard_lang.get(),
                                                    self.wizard_lang.get())),
                (tr("Stav"), tr(self.WIZARD_STATUS[self.wizard_status.get()])),
                (tr("Aktivita"), tr(self.WIZARD_ACTIVITY[self.wizard_activity.get()])),
                (tr("Príkazy"), str(len(self.wizard_selected)))]
        for r, (k, v) in enumerate(rows):
            ctk.CTkLabel(grid, text=k, font=("Segoe UI", 12), text_color=TEXT_DIM,
                         anchor="w").grid(row=r, column=0, sticky="w", pady=2, padx=(0, 24))
            ctk.CTkLabel(grid, text=v, font=("Segoe UI", 12, "bold"),
                         text_color=SUCCESS_GREEN if k == tr("Príkazy") else TEXT_MAIN,
                         anchor="w").grid(row=r, column=1, sticky="w", pady=2)

        cmd_text = "  ".join(f"{prefix}{c}" for c in sorted(self.wizard_selected))
        if len(cmd_text) > 220:
            cmd_text = cmd_text[:220].rsplit("  ", 1)[0] + "  …"
        ctk.CTkLabel(card, text=cmd_text, font=("Consolas", 11), text_color=TEXT_DIM,
                     wraplength=640, justify="left", anchor="w").pack(
            fill="x", padx=22, pady=(8, 16))

        self._wz_label(self.wizard_content, tr("Uložiť do"), first=False)
        for w in self.wizard_content.winfo_children()[-1:]:
            w.pack_configure(padx=34, pady=(10, 4))

        path_frame = ctk.CTkFrame(self.wizard_content, fg_color="transparent")
        path_frame.pack(fill="x", padx=30)

        path_entry = ctk.CTkEntry(path_frame, textvariable=self.wizard_path, height=42,
                                   fg_color=BG_PANEL, border_color=self.WIZARD_BORDER,
                                   border_width=1, text_color=TEXT_MAIN,
                                   font=("Consolas", 11))
        path_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        target = ctk.CTkLabel(self.wizard_content, text="", font=("Consolas", 10),
                               text_color=TEXT_DIM, anchor="w")
        target.pack(fill="x", padx=34, pady=(4, 0))

        def update_target(_e=None):
            full = os.path.join(self.wizard_path.get().strip(), self.wizard_name.get())
            target.configure(text=f"→ {full}")

        path_entry.bind("<KeyRelease>", update_target)
        update_target()

        def pick_folder():
            folder = filedialog.askdirectory(parent=self.wizard_window,
                                              initialdir=self.wizard_path.get() or None)
            if folder:
                self.wizard_path.set(os.path.normpath(folder))
                update_target()

        ctk.CTkButton(path_frame, text=tr("Prechádzať…"), width=120, height=42,
                      fg_color=BG_CARD, hover_color=self.WIZARD_BORDER,
                      text_color=TEXT_MAIN, font=("Segoe UI", 12),
                      command=pick_folder).pack(side="left")

        self._wz_label(self.wizard_content, tr("Čo vygenerovať"))
        self.wizard_content.winfo_children()[-1].pack_configure(padx=34, pady=(18, 6))

        opts = ctk.CTkFrame(self.wizard_content, fg_color=BG_CARD, corner_radius=12)
        opts.pack(fill="x", padx=30)
        for c in range(3):
            opts.grid_columnconfigure(c, weight=1)

        options = [("README.md", self.wizard_opt_readme),
                   ("Dockerfile", self.wizard_opt_docker),
                   (tr("Spustiť po vytvorení"), self.wizard_opt_run)]
        for i, (text, var) in enumerate(options):
            ctk.CTkCheckBox(opts, text=text, variable=var,
                            fg_color=ACCENT, hover_color=ACCENT_HOVER,
                            checkmark_color=BG_DARK, text_color=TEXT_MAIN,
                            font=("Segoe UI", 12)).grid(
                row=i // 3, column=i % 3, sticky="w", padx=20, pady=12)

        ctk.CTkLabel(self.wizard_content, text=tr("Hlavný súbor, .env, závislosti a start.bat sa vytvoria vždy."),
                     font=("Segoe UI", 10), text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=34, pady=(6, 0))

    def wizard_generate(self):
        name = self.wizard_name.get().strip()
        prefix = self.wizard_prefix.get().strip() or "!"
        lang = self.wizard_lang.get()
        code = self.wizard_code.get()
        token = self.wizard_token.get().strip()
        status = self.wizard_status.get() or "online"
        activity = self.wizard_activity.get() or "playing"
        status_text = " ".join(self.wizard_status_text.get().split())
        path = self.wizard_path.get().strip()
        is_js = code == "js"
        entry = "index.js" if is_js else "bot.py"

        if not name or not path:
            self._wz_error(tr("Vyplň názov a cestu!"))
            return

        if not self.wizard_selected:
            self._wz_error(tr("Vyber aspoň jeden príkaz!"))
            return

        if any(c.isspace() for c in token):
            self._wz_error(tr("Token nesmie obsahovať medzery."))
            return

        if self.wizard_opt_run.get() and not token:
            self._wz_error(tr("Na spustenie treba token (vráť sa na krok 1)."))
            return

        project_dir = os.path.join(path, name)

        if os.path.exists(os.path.join(project_dir, entry)):
            if not messagebox.askyesno(
                    tr("Prepísať?"),
                    tr("V priečinku už existuje {entry}:\n{path}\n\nChceš ho prepísať?",
                       entry=entry, path=project_dir),
                    parent=self.wizard_window):
                return

        cmds = sorted(self.wizard_selected)
        slug = "".join(c if c.isascii() and c.isalnum() else "-" for c in name.lower()).strip("-") or "bot"
        run_cmd = "node index.js" if is_js else "python bot.py"
        install_cmd = "npm install" if is_js else "pip install -r requirements.txt"

        if is_js:
            main_code = bot_commands.generate_js_code(cmds, prefix, lang=lang)
            deps_name = "package.json"
            deps = json.dumps({"name": slug, "version": "1.0.0", "main": "index.js",
                               "dependencies": {"discord.js": "^14.16.0", "dotenv": "^16.4.0"}},
                              indent=2) + "\n"
            docker = ('FROM node:20-slim\nWORKDIR /app\nCOPY package*.json ./\n'
                      'RUN npm install --omit=dev\nCOPY . .\nCMD ["node", "index.js"]\n')
        else:
            main_code = bot_commands.generate_bot_code(selected_commands=cmds, prefix=prefix,
                                                       bot_name=name, lang=lang)
            deps_name = "requirements.txt"
            deps = "discord.py\npython-dotenv\n"
            docker = ('FROM python:3.11-slim\nWORKDIR /app\nCOPY requirements.txt ./\n'
                      'RUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nCMD ["python", "bot.py"]\n')

        files = {
            entry: main_code,
            ".env": (f"DISCORD_TOKEN={token or 'YOUR_TOKEN_HERE'}\nPREFIX={prefix}\n"
                     f"LANGUAGE={lang}\nSTATUS={status}\nACTIVITY_TYPE={activity}\n"
                     f"ACTIVITY_TEXT={status_text}\n"),
            ".gitignore": ".env\nnode_modules/\n__pycache__/\n",
            deps_name: deps,
            "start.bat": bot_commands.localize_bot_text(
                f"@echo off\ncd /d \"%~dp0\"\necho Instalujem zavislosti...\n{install_cmd}\n"
                f"echo Spustam bota...\n{run_cmd}\npause\n", lang),
        }
        if self.wizard_opt_readme.get():
            files["README.md"] = bot_commands.localize_bot_text(
                f"# {name}\n\nVygenerované cez **Dexner BotForge**\n\n## Príkazy\n\n"
                + "".join(f"- `{prefix}{c}`\n" for c in cmds)
                + f"\n## Ako spustiť\n\n1. `{install_cmd}`\n2. Token je v `.env`\n3. `{run_cmd}`\n",
                lang)
        if self.wizard_opt_docker.get():
            files["Dockerfile"] = docker

                    # ✅ Vytvor priečinok cogs/ a súbory pre každý príkaz
        if not is_js:
            try:
                created_cogs = bot_commands.generate_cog_files(cmds, project_dir, lang=lang)
                print(tr("[COGS] Vytvorené: {count}", count=created_cogs))
            except Exception as e:
                print(tr("[COGS] Chyba: {error}", error=e))

        try:
            os.makedirs(project_dir, exist_ok=True)
            for fname, content in files.items():
                with open(os.path.join(project_dir, fname), "w", encoding="utf-8") as f:
                    f.write(content)

            if self.wizard_opt_run.get():
                subprocess.Popen(["cmd", "/c", "start.bat"], cwd=project_dir,
                                 creationflags=subprocess.CREATE_NEW_CONSOLE)

            started = tr(" a spustený") if self.wizard_opt_run.get() else ""
            open_it = messagebox.askyesno(
                tr("Hotovo"),
                tr("✅ Bot vytvorený{started}!\n\n📁 {path}\n\n"
                   "📌 Príkazov: {count}\n🔧 Prefix: {prefix}\n"
                   "💻 Kód: {code}\n\nOtvoriť priečinok?",
                   started=started, path=project_dir, count=len(cmds),
                   prefix=prefix, code=self.WIZARD_CODE[code]),
                parent=self.wizard_window)

            self.wizard_close()

            if open_it:
                try:
                    os.startfile(project_dir)
                except Exception:
                    pass

        except Exception as e:
            self._wz_error(tr("Chyba pri generovaní:\n{e}", e=e))

    # ---------- CODE PAGE (editor priamo v appke) ----------
    def create_code_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Code"] = page

        page_header(page, tr("Editor kódu"),
                    tr("Uprav kód bota priamo v appke — chyby vidíš hneď "
                       "a vieš ich aj automaticky opraviť."),
                    icon="📝")

        self._code_project = None
        self._code_file = None
        self._code_saved_text = ""
        self._code_sig = None
        # Nová stránka zruší prípadný starý poll z kontroly kódu.
        self._code_check_seq = getattr(self, "_code_check_seq", 0) + 1

        bar = ctk.CTkFrame(page, fg_color="transparent")
        bar.pack(fill="x", padx=32, pady=(0, 10))

        self.code_path_entry = ctk.CTkEntry(
            bar, height=38, placeholder_text=tr("Priečinok projektu"),
            fg_color=BG_INPUT, border_color=BORDER, border_width=1,
            corner_radius=RADIUS_SM, text_color=TEXT_MAIN, font=mono(11))
        self.code_path_entry.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(bar, text=tr("Otvoriť priečinok"), width=140, height=38,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.code_pick_folder).pack(side="left", padx=(8, 0))

        ctk.CTkButton(bar, text=tr("Načítať"), width=110, height=38,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=self.code_load_project).pack(side="left", padx=(8, 0))

        body = ctk.CTkFrame(page, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=32, pady=(0, 24))
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body, width=240, fg_color=BG_CARD,
                            corner_radius=RADIUS, border_width=1,
                            border_color=BORDER_SOFT)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.grid_propagate(False)
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(left, text=tr("Súbory"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").grid(
            row=0, column=0, sticky="ew", padx=14, pady=(12, 6))

        self.code_files_frame = ctk.CTkScrollableFrame(
            left, fg_color="transparent", corner_radius=0)
        self.code_files_frame.grid(row=1, column=0, sticky="nsew",
                                   padx=4, pady=(0, 8))

        ctk.CTkLabel(self.code_files_frame,
                     text=tr("Vypíš súbory bota alebo vyber priečinok "
                             "projektu."),
                     font=font(9), text_color=TEXT_FAINT, wraplength=190,
                     justify="left").pack(anchor="w", padx=8, pady=6)

        right = ctk.CTkFrame(body, fg_color=BG_CARD, corner_radius=RADIUS,
                             border_width=1, border_color=BORDER_SOFT)
        right.grid(row=0, column=1, sticky="nsew")

        head = ctk.CTkFrame(right, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(10, 6))

        self.code_file_label = ctk.CTkLabel(
            head, text=tr("Vyber súbor vľavo."), font=mono(11, "bold"),
            text_color=TEXT_MAIN)
        self.code_file_label.pack(side="left")

        self.code_cursor_label = ctk.CTkLabel(head, text="", font=mono(9),
                                              text_color=TEXT_FAINT)
        self.code_cursor_label.pack(side="right")

        actions = ctk.CTkFrame(right, fg_color="transparent")
        actions.pack(fill="x", padx=14, pady=(0, 8))

        self.code_status_label = ctk.CTkLabel(
            actions, text="", font=font(10), text_color=TEXT_DIM,
            anchor="w", justify="left", wraplength=420)
        self.code_status_label.pack(side="left", fill="x", expand=True)

        for label, command in ((tr("Uložiť"), self.code_save),
                               (tr("Skontrolovať"), self.code_check),
                               (tr("Auto-opraviť"), self.code_autofix)):
            ctk.CTkButton(actions, text=label, width=112, height=32,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          corner_radius=RADIUS_SM,
                          command=command).pack(side="right", padx=(6, 0))

        self.code_editor = ctk.CTkTextbox(
            right, fg_color=BG_INPUT, corner_radius=RADIUS_SM,
            text_color=TEXT_MAIN, font=mono(11), wrap="none", border_width=0)
        self.code_editor.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        try:
            self.code_editor._textbox.configure(undo=True)
            self.code_editor._textbox.tag_configure("botforge_error",
                                                    background=DANGER_BG)
        except Exception:
            pass

        self.code_editor.bind("<KeyRelease>", self._code_cursor_moved)
        self.code_editor.bind("<Tab>", self._code_insert_tab)
        self.code_editor.bind("<Control-s>",
                              lambda e: (self.code_save(), "break")[1])

        issues_wrap = ctk.CTkFrame(right, fg_color=BG_PANEL,
                                   corner_radius=RADIUS_SM, border_width=1,
                                   border_color=BORDER_SOFT, height=136)
        issues_wrap.pack(fill="x", padx=12, pady=(0, 12))
        issues_wrap.pack_propagate(False)

        issues_head = ctk.CTkFrame(issues_wrap, fg_color="transparent")
        issues_head.pack(fill="x", padx=12, pady=(8, 2))
        ctk.CTkLabel(issues_head, text=tr("Chyby a upozornenia"),
                     font=font(9, "bold"),
                     text_color=TEXT_FAINT).pack(side="left")
        ctk.CTkLabel(issues_head,
                     text=tr("Klikni na chybu a skočíš na riadok."),
                     font=font(9), text_color=TEXT_FAINT).pack(side="right")

        self.code_issues_frame = ctk.CTkScrollableFrame(
            issues_wrap, fg_color="transparent", corner_radius=0)
        self.code_issues_frame.pack(fill="both", expand=True,
                                    padx=6, pady=(0, 6))

        # Ak už existuje bot v Runneri, otvor rovno jeho projekt.
        pm = getattr(self, "process_manager", None)
        bots = pm.get_all() if pm else []
        if bots:
            self.code_path_entry.insert(0, bots[0].project_dir)
            self.after(60, self.code_load_project)

    # ---------- CODE PAGE: NEULOŽENÉ ZMENY ----------
    def _code_has_unsaved(self):
        if not getattr(self, "_code_file", None):
            return False
        try:
            current = self.code_editor.get("1.0", "end-1c")
        except Exception:
            return False
        return current != getattr(self, "_code_saved_text", "")

    def _code_confirm_discard(self):
        """True, ak môžeme opustiť súbor (uložiť/zahodiť/zrušiť)."""
        if not self._code_has_unsaved():
            return True
        name = os.path.basename(self._code_file or "")
        answer = messagebox.askyesnocancel(
            tr("Neuložené zmeny"),
            tr("Súbor '{name}' má neuložené zmeny. Uložiť ich?", name=name))
        if answer is None:
            return False
        if answer:
            self.code_save()
            return not self._code_has_unsaved()
        try:
            self._code_saved_text = self.code_editor.get("1.0", "end-1c")
        except Exception:
            pass
        return True

    # ---------- CODE PAGE: AKCIE ----------
    def code_set_status(self, text, color=TEXT_DIM):
        try:
            self.code_status_label.configure(text=text, text_color=color)
        except Exception:
            pass

    def code_pick_folder(self):
        folder = filedialog.askdirectory()
        if not folder:
            return
        self.code_path_entry.delete(0, "end")
        self.code_path_entry.insert(0, folder)
        self.code_load_project()

    def code_load_project(self):
        if not self.winfo_exists():
            return
        path = self.code_path_entry.get().strip()
        if not CODE_STUDIO_AVAILABLE:
            self.code_set_status(tr("Editor kódu nie je dostupný."), ERROR_RED)
            return
        if not path or not os.path.isdir(path):
            self.code_set_status(tr("Priečinok {path} neexistuje.",
                                    path=path or "—"), ERROR_RED)
            return

        self._code_project = path
        for widget in list(self.code_files_frame.winfo_children()):
            widget.destroy()

        files = code_studio.project_files(path)
        if not files:
            ctk.CTkLabel(self.code_files_frame,
                         text=tr("Vypíš súbory bota alebo vyber priečinok "
                                 "projektu."),
                         font=font(9), text_color=TEXT_FAINT,
                         wraplength=190, justify="left").pack(
                anchor="w", padx=8, pady=6)
            self.code_set_status(tr("V tomto priečinku nie sú upraviteľné "
                                    "súbory."), WARNING)
            return

        for rel in files:
            ctk.CTkButton(self.code_files_frame, text=rel, anchor="w",
                          height=30, fg_color="transparent",
                          hover_color=BG_CARD_HOVER, text_color=TEXT_DIM,
                          font=mono(9),
                          command=lambda p=rel: self.code_open_file(p)
                          ).pack(fill="x", padx=2, pady=1)

        self.code_set_status(tr("Načítaných {count} súborov.",
                                count=len(files)), SUCCESS_GREEN)

    def code_open_file(self, rel):
        if not self._code_project or not CODE_STUDIO_AVAILABLE:
            return
        if not self._code_confirm_discard():
            return
        path = os.path.join(self._code_project, rel.replace("/", os.sep))
        try:
            text = code_studio.read_source(path)
        except Exception as e:
            self.code_set_status(tr("Nepodarilo sa načítať súbor: {e}", e=e),
                                 ERROR_RED)
            return

        self._code_file = path
        self.code_editor.delete("1.0", "end")
        self.code_editor.insert("1.0", text)
        self.code_file_label.configure(text=rel)
        self.code_cursor_label.configure(text="")
        self.code_show_issues([])
        self.code_set_status("", TEXT_DIM)
        self._code_saved_text = text
        self._code_sig = code_studio.file_signature(path)
        self._code_cursor_moved()

    def code_save(self):
        if not self._code_file or not CODE_STUDIO_AVAILABLE:
            self.code_set_status(tr("Vyber súbor vľavo."), WARNING)
            return
        text = self.code_editor.get("1.0", "end-1c")

        current_sig = code_studio.file_signature(self._code_file)
        if (getattr(self, "_code_sig", None) and current_sig
                and current_sig != self._code_sig):
            if not messagebox.askyesno(
                    tr("Neuložené zmeny"),
                    tr("Súbor sa medzitým zmenil na disku. Prepísať ho?")):
                return

        try:
            backup_path = code_studio.write_source(self._code_file, text)
        except Exception as e:
            self.code_set_status(tr("Nepodarilo sa uložiť súbor: {e}", e=e),
                                 ERROR_RED)
            return
        self._code_saved_text = text
        self._code_sig = code_studio.file_signature(self._code_file)
        if backup_path:
            self.code_set_status(tr("Uložené aj so zálohou."), SUCCESS_GREEN)
        else:
            self.code_set_status(tr("Uložené."), SUCCESS_GREEN)

    def code_check(self):
        if not self._code_file or not CODE_STUDIO_AVAILABLE:
            self.code_set_status(tr("Vyber súbor vľavo."), WARNING)
            return

        path = self._code_file
        text = self.code_editor.get("1.0", "end-1c")
        self.code_set_status(tr("Kontrolujem…"), TEXT_DIM)

        self._code_check_seq = getattr(self, "_code_check_seq", 0) + 1
        seq = self._code_check_seq
        result = {}

        def work():
            try:
                result["issues"] = code_studio.check_source(path, text)
            except Exception as e:
                result["error"] = e

        def poll():
            # Beží v hlavnom vlákne - výsledok z workera len čítame.
            if self._code_check_seq != seq or not self.winfo_exists():
                return
            if not result:
                self.after(60, poll)
                return
            if "error" in result:
                self.code_set_status(
                    tr("Kontrola zlyhala: {e}", e=result["error"]), ERROR_RED)
                return
            self.code_show_issues(result["issues"])

        threading.Thread(target=work, daemon=True).start()
        self.after(60, poll)

    def code_show_issues(self, issues):
        for widget in list(self.code_issues_frame.winfo_children()):
            widget.destroy()

        try:
            self.code_editor._textbox.tag_remove("botforge_error", "1.0", "end")
        except Exception:
            pass

        issues = list(issues or [])
        if not issues:
            self.code_set_status(tr("Bez chýb. Kód je v poriadku."),
                                 SUCCESS_GREEN)
            return

        errors = [issue for issue in issues if issue.kind == "error"]
        self.code_set_status(tr("Nájdených {count} chýb.", count=len(issues)),
                              ERROR_RED if errors else WARNING)

        for issue in issues:
            color = ERROR_RED if issue.kind == "error" else WARNING
            ctk.CTkButton(
                self.code_issues_frame, text=issue.as_text(), anchor="w",
                height=26, fg_color="transparent", hover_color=BG_CARD_HOVER,
                text_color=color, font=mono(9),
                command=lambda ln=issue.line, col=issue.column:
                    self.code_jump(ln, col)).pack(fill="x", padx=2, pady=1)

            if issue.line:
                try:
                    self.code_editor._textbox.tag_add(
                        "botforge_error", f"{issue.line}.0",
                        f"{issue.line}.0 lineend")
                except Exception:
                    pass

    def code_jump(self, line, column=1):
        if not line:
            return
        index = f"{line}.{max(column - 1, 0)}"
        try:
            textbox = self.code_editor._textbox
            textbox.mark_set("insert", index)
            textbox.see(index)
            textbox.focus_set()
        except Exception:
            pass

    def code_autofix(self):
        if not self._code_file or not CODE_STUDIO_AVAILABLE:
            self.code_set_status(tr("Vyber súbor vľavo."), WARNING)
            return

        path = self._code_file
        text = self.code_editor.get("1.0", "end-1c")
        try:
            fixed, fixes = code_studio.auto_fix(path, text)
        except Exception as e:
            self.code_set_status(tr("Auto-oprava zlyhala: {e}", e=e), ERROR_RED)
            return

        if not fixes:
            self.code_set_status(tr("Auto-oprava nič nezmenila."), TEXT_DIM)
            return

        self.code_editor.delete("1.0", "end")
        self.code_editor.insert("1.0", fixed)
        self.code_save()
        self.code_set_status(
            tr("Auto-oprava: {fixes}", fixes=code_studio.describe_fixes(fixes)),
            SUCCESS_GREEN)
        self.code_check()

    def _code_cursor_moved(self, _event=None):
        try:
            index = self.code_editor.index("insert")
        except Exception:
            return
        line, _, column = index.partition(".")
        try:
            column_number = int(column) + 1
        except ValueError:
            column_number = 1
        self.code_cursor_label.configure(
            text=f"Ln {line} · Col {column_number}")

    def _code_insert_tab(self, _event=None):
        self.code_editor.insert("insert", "    ")
        return "break"

    # ---------- RUNNER PAGE ----------
    def create_runner_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Runner"] = page

        def runner_actions(parent):
            ctk.CTkButton(parent, text=tr("＋  Pridať bota"), height=38,
                          fg_color=ACCENT, hover_color=ACCENT_HOVER,
                          text_color=BG_DARK, font=font(12, "bold"),
                          corner_radius=RADIUS_SM,
                          command=self.add_bot_dialog).pack(side="right", pady=4)
            if BOT_IMPORT_AVAILABLE:
                ctk.CTkButton(parent, text=tr("Importovať bota"), width=150,
                              height=38, fg_color=BG_CARD,
                              hover_color=BG_CARD_HOVER, border_width=1,
                              border_color=BORDER, text_color=TEXT_MAIN,
                              font=font(10), corner_radius=RADIUS_SM,
                              command=self.open_import_dialog).pack(
                    side="right", padx=(0, 8), pady=4)
            ctk.CTkButton(parent, text=tr("Export logov"), width=110, height=38,
                          fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          corner_radius=RADIUS_SM,
                          command=self.export_bot_logs).pack(
                side="right", padx=(0, 8), pady=4)

        page_header(
            page, "Runner", tr("Spravuj a sleduj svojich botov v reálnom čase."),
            icon="🤖", action=runner_actions)

        filter_row = ctk.CTkFrame(page, fg_color="transparent")
        filter_row.pack(fill="x", padx=34, pady=(0, 10))
        self.runner_filter_var = ctk.StringVar(value="")
        filter_entry = ctk.CTkEntry(
            filter_row, textvariable=self.runner_filter_var, height=36,
            placeholder_text=tr("Filtrovať botov podľa názvu…"),
            fg_color=BG_INPUT, border_color=BORDER, border_width=1,
            corner_radius=RADIUS_SM, text_color=TEXT_MAIN, font=font(11))
        filter_entry.pack(side="left", fill="x", expand=True)
        filter_entry.bind("<KeyRelease>", lambda e: self.refresh_bots_list())
        ctk.CTkLabel(filter_row, text=tr("Ctrl+1…6 prepína stránky · Ctrl+R obnoví"),
                     font=font(9), text_color=TEXT_FAINT).pack(side="right", padx=(12, 0))

        self.bots_container = ctk.CTkScrollableFrame(page, fg_color=BG_DARK, corner_radius=0)
        self.bots_container.pack(fill="both", expand=True, padx=(24, 16), pady=(0, 24))

        ctk.CTkLabel(self.bots_container,
                     text=tr("📭  Zatiaľ žiadni boti\n\nKlikni „Pridať bota“ a spusti svoj prvý projekt."),
                     font=font(13), text_color=TEXT_DIM,
                     justify="center").pack(pady=70)

        self.start_runner_update_loop()

    def add_bot_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Pridať bota"))
        dialog.configure(fg_color=BG_DARK)
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 520, 500, self)

        ctk.CTkLabel(dialog, text=tr("Pridať bota"), font=font(20, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=30, pady=(24, 2))
        ctk.CTkLabel(dialog, text=tr("BotForge spustí projekt z vybraného priečinka."),
                     font=font(11), text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=30, pady=(0, 18))

        def field(label_text):
            ctk.CTkLabel(dialog, text=label_text, font=font(11, "bold"),
                         text_color=TEXT_DIM, anchor="w").pack(
                fill="x", padx=30, pady=(10, 4))

        field(tr("Názov bota"))
        name_entry = ctk.CTkEntry(dialog, height=42, fg_color=BG_INPUT,
                                  border_color=BORDER, border_width=1,
                                  corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                  font=font(12))
        name_entry.pack(fill="x", padx=30)

        field(tr("Priečinok projektu"))
        path_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        path_frame.pack(fill="x", padx=30)

        path_entry = ctk.CTkEntry(path_frame, height=42, fg_color=BG_INPUT,
                                  border_color=BORDER, border_width=1,
                                  corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                  font=mono(11))
        path_entry.pack(side="left", fill="x", expand=True)

        def pick_dir():
            folder = filedialog.askdirectory()
            if folder:
                path_entry.delete(0, "end")
                path_entry.insert(0, folder)

        ctk.CTkButton(path_frame, text=tr("Prechádzať"), width=105, height=42,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(11),
                      command=pick_dir).pack(side="left", padx=(8, 0))

        field(tr("Hlavný súbor"))
        script_entry = ctk.CTkEntry(dialog, height=42, fg_color=BG_INPUT,
                                    border_color=BORDER, border_width=1,
                                    corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                    font=mono(11))
        script_entry.insert(0, "bot.py")
        script_entry.pack(fill="x", padx=30)

        self.auto_restart_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(dialog, text=tr("Automaticky reštartovať po páde"),
                        variable=self.auto_restart_var, font=font(11),
                        checkbox_width=18, checkbox_height=18,
                        corner_radius=5, border_width=2,
                        fg_color=ACCENT, hover_color=ACCENT_HOVER,
                        checkmark_color=BG_DARK, text_color=TEXT_MAIN,
                        border_color=BORDER).pack(anchor="w", padx=30, pady=(14, 4))

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(fill="x", padx=30, pady=(18, 24))

        def do_add():
            name = name_entry.get().strip()
            path = path_entry.get().strip()
            script = script_entry.get().strip() or "bot.py"

            if not name or not path:
                messagebox.showerror(tr("Chyba"), tr("Vyplň názov aj priečinok!"))
                return

            if not os.path.exists(os.path.join(path, script)):
                messagebox.showerror(tr("Chyba"), tr("Súbor '{script}' neexistuje v:\n{path}",
                                                script=script, path=path))
                return

            if self.process_manager:
                if name in self.process_manager.processes:
                    messagebox.showerror(tr("Chyba"), tr("Bot '{name}' už existuje!", name=name))
                    return
                self.process_manager.add_bot(
                    name, path, script,
                    auto_restart=self.auto_restart_var.get(),
                    watchdog_enabled=self.auto_restart_var.get()
                )
                dialog.destroy()
                self.refresh_bots_list()

        ctk.CTkButton(btn_frame, text=tr("➕ Pridať"), fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, text_color=BG_DARK,
                      font=("Segoe UI", 13, "bold"), height=42,
                      command=do_add).pack(side="left", fill="x", expand=True, padx=(0, 5))

        ctk.CTkButton(btn_frame, text=tr("Zrušiť"), fg_color=BG_CARD,
                      hover_color=BG_PANEL, text_color=TEXT_MAIN,
                      font=("Segoe UI", 12), height=42,
                      command=dialog.destroy).pack(side="right", padx=(5, 0))

    # ---------- MENU KARTY BOTA ----------
    def _close_bot_menu(self, _event=None):
        """Zavrie menu karty bota, ak je otvorené."""
        menu = getattr(self, "_bot_menu", None)
        self._bot_menu = None
        try:
            if menu is not None and menu.winfo_exists():
                menu.destroy()
        except Exception:
            pass

    def _bot_actions_menu(self, bot, anchor):
        """Malé menu pre menej časté akcie karty bota."""
        self._close_bot_menu()

        menu = ctk.CTkToplevel(self)
        menu.overrideredirect(True)
        menu.configure(fg_color=BORDER)
        try:
            menu.attributes("-topmost", True)
        except Exception:
            pass
        frame = ctk.CTkFrame(menu, fg_color=BG_CARD, corner_radius=RADIUS_SM)
        frame.pack(padx=1, pady=1)

        def run(action):
            self._close_bot_menu()
            try:
                action()
            except Exception as e:
                log_exception(e, "bot-actions")

        def item(text, action, color=TEXT_MAIN):
            ctk.CTkButton(frame, text=text, anchor="w", height=32,
                          width=200, fg_color="transparent",
                          hover_color=BG_CARD_HOVER, text_color=color,
                          font=font(10), corner_radius=RADIUS_SM,
                          command=lambda: run(action)).pack(fill="x", padx=4,
                                                             pady=1)

        item(tr("Závislosti"),
             lambda: self._install_bot_dependencies(bot))
        item(tr("Pozvať bota na server"),
             lambda: self.invite_bot_dialog(bot))
        item(tr("Exportovať logy botov"),
             lambda: self._export_bot_log(bot))
        if BOT_EXPORT_AVAILABLE:
            item(tr("Exportovať bota (ZIP)"),
                 lambda: self.export_bot_zip(bot))
        item(tr("Odstrániť bota"),
             lambda: self._confirm_remove_bot(bot), ERROR_RED)

        menu.update_idletasks()
        width = max(170, frame.winfo_reqwidth())
        height = max(40, frame.winfo_reqheight())
        x = anchor.winfo_rootx() + anchor.winfo_width() - width
        y = anchor.winfo_rooty() + anchor.winfo_height() + 4
        x = max(0, min(x, self.winfo_screenwidth() - width))
        y = max(0, min(y, self.winfo_screenheight() - height))
        menu.geometry(f"{width}x{height}+{x}+{y}")

        menu.bind("<Escape>", self._close_bot_menu)
        if not getattr(self, "_bot_menu_bound", False):
            # Klik kamkoľvek do appky menu zavrie.
            self.bind("<Button-1>", self._close_bot_menu, add="+")
            self._bot_menu_bound = True

        self._bot_menu = menu
        return menu

    def _confirm_remove_bot(self, bot):
        if not messagebox.askyesno(tr("Odstrániť"),
                                   tr("Naozaj odstrániť bota '{name}'?",
                                      name=bot.name)):
            return

        def run():
            try:
                self.process_manager.remove_bot(bot.name)
            finally:
                self._ui_call(self.refresh_bots_list)

        threading.Thread(target=run, daemon=True).start()

    # ---------- HISTÓRIA, PÁDY, CLOUD, ODPOVEDE ----------
    def _open_history(self):
        try:
            history_window.HistoryWindow(self, self.process_manager,
                                         on_done=self.refresh_bots_list)
        except Exception as e:
            messagebox.showerror(
                tr("Chyba"),
                tr("Históriu verzií sa nepodarilo otvoriť:\n{e}", e=e))

    def _open_crash_overview(self):
        try:
            crash_window.CrashWindow(self)
        except Exception as e:
            messagebox.showerror(
                tr("Chyba"),
                tr("Prehľad pádov sa nepodarilo otvoriť:\n{e}", e=e))

    def _open_cloud_backup(self):
        try:
            cloud_window.CloudBackupWindow(self, self.process_manager,
                                           on_restored=self.refresh_bots_list)
        except Exception as e:
            messagebox.showerror(
                tr("Chyba"),
                tr("Cloud zálohu sa nepodarilo otvoriť:\n{e}", e=e))

    def _open_quick_replies(self):
        try:
            quick_window.QuickRepliesWindow(self)
        except Exception as e:
            messagebox.showerror(
                tr("Chyba"),
                tr("Rýchle odpovede sa nepodarilo otvoriť:\n{e}", e=e))

    def export_bot_zip(self, bot):
        """Export bota do ZIPu bez tokenov."""
        root = str(getattr(bot, "project_dir", "") or "")
        name = str(getattr(bot, "name", "") or "bot")
        path = filedialog.asksaveasfilename(
            title=tr("Exportovať bota (ZIP)"), defaultextension=".zip",
            initialfile=f"{name}.zip", filetypes=[("ZIP", "*.zip")])
        if not path:
            return
        try:
            result = bot_export.export_zip(root, path, name)
        except Exception as e:
            messagebox.showerror(tr("Chyba"),
                                 tr("Export zlyhal: {e}", e=e))
            return
        message = tr("Bot '{name}' je v ZIPe:\n{path}", name=result["name"],
                     path=result["path"])
        if result.get("env_skipped"):
            message += ("\n\n" + tr(".env sa do ZIPu neukladá.") + " "
                        + tr("Token dopĺňa až import na novom PC."))
        if result.get("secrets"):
            message += "\n\n" + tr("Tajomstvá v kóde boli nahradené: {count}",
                                    count=result["secrets"])
        messagebox.showinfo(tr("Export bota"), message)

    def _prepare_imported(self, result):
        """Po importe doplní .env, závislosti a overí štart."""
        name = str(result.get("name") or "")
        path = str(result.get("project_dir") or "")
        entry = str(result.get("main_script") or "bot.py")
        self.log(tr("Import: pripravujem {name}", name=name))

        def work():
            try:
                steps = bot_import.prepare(path, entry)
            except Exception as e:
                steps = [{"step": tr("Pripravenie"), "ok": False,
                          "message": str(e)}]
            self._ui_call(lambda: self._show_prepare(name, path, steps))

        threading.Thread(target=work, daemon=True).start()

    def _show_prepare(self, name, path, steps):
        lines = [f"{'✓' if item['ok'] else '×'}  {item['step']}: "
                 f"{str(item['message'])[:300]}" for item in steps]
        messagebox.showinfo(
            tr("Import bota"),
            tr("Bot '{name}' importovaný do:\n{path}", name=name, path=path)
            + "\n\n" + "\n".join(lines))

    # ---------- IMPORT BOTA ----------
    def open_import_dialog(self):
        """Import existujúceho bota z priečinka alebo ZIPu."""
        if not BOT_IMPORT_AVAILABLE:
            messagebox.showerror(tr("Chyba"), tr("bot_import.py nie je dostupný!"))
            return
        if not self.process_manager:
            messagebox.showerror(tr("Chyba"), tr("Správca botov nie je dostupný."))
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Import bota"))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 660, 660, self)

        ctk.CTkLabel(dialog, text=tr("Importovať bota"), font=font(20, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=30, pady=(24, 2))
        ctk.CTkLabel(
            dialog,
            text=tr("BotForge skopíruje priečinok alebo ZIP do zvoleného "
                    "miesta a pridá bota do zoznamu."),
            font=font(11), text_color=TEXT_DIM, anchor="w", wraplength=600,
            justify="left").pack(fill="x", padx=30, pady=(0, 14))

        def field(text):
            ctk.CTkLabel(dialog, text=text, font=font(11, "bold"),
                         text_color=TEXT_DIM, anchor="w").pack(
                fill="x", padx=30, pady=(10, 4))

        source_var = ctk.StringVar(value="")
        name_var = ctk.StringVar(value="")
        target_var = ctk.StringVar(value=bot_import.default_target())

        field(tr("Zdroj (priečinok alebo ZIP)"))
        ctk.CTkEntry(dialog, textvariable=source_var, height=42,
                     fg_color=BG_INPUT, border_color=BORDER, border_width=1,
                     corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                     font=mono(10)).pack(fill="x", padx=30)

        preview = ctk.CTkTextbox(dialog, height=110, fg_color=BG_INPUT,
                                 border_color=BORDER, border_width=1,
                                 corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                 font=mono(10), wrap="word")
        preview.pack(fill="x", padx=30, pady=(8, 0))
        preview.configure(state="disabled")

        def show_preview(text):
            preview.configure(state="normal")
            preview.delete("1.0", "end")
            preview.insert("1.0", text)
            preview.configure(state="disabled")

        def inspect_source():
            try:
                data = bot_import.scan(source_var.get().strip())
            except Exception as e:
                show_preview(str(e))
                return
            lines = [tr("Hlavný súbor: {name}", name=data["main_script"]),
                     tr("Súbory: {count} · {size}", count=data["files"],
                        size=bot_import.format_size(data["size"]))]
            lines.extend(data.get("notes") or [])
            show_preview("\n".join(lines))
            if not name_var.get().strip():
                name_var.set(data["name"])

        def take_source(path):
            if not path:
                return
            source_var.set(os.path.normpath(path))
            inspect_source()

        pick_row = ctk.CTkFrame(dialog, fg_color="transparent")
        pick_row.pack(fill="x", padx=30, pady=(6, 0))
        ctk.CTkButton(pick_row, text=tr("Priečinok…"), width=130, height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=lambda: take_source(filedialog.askdirectory(
                          parent=dialog))).pack(side="left", padx=(0, 6))
        ctk.CTkButton(pick_row, text=tr("ZIP…"), width=100, height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM,
                      command=lambda: take_source(filedialog.askopenfilename(
                          parent=dialog, title=tr("Import bota"),
                          filetypes=[("ZIP", "*.zip")]))).pack(side="left")

        field(tr("Názov bota"))
        ctk.CTkEntry(dialog, textvariable=name_var, height=42,
                     fg_color=BG_INPUT, border_color=BORDER, border_width=1,
                     corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                     font=font(12)).pack(fill="x", padx=30)

        field(tr("Cieľový priečinok"))
        target_row = ctk.CTkFrame(dialog, fg_color="transparent")
        target_row.pack(fill="x", padx=30)
        ctk.CTkEntry(target_row, textvariable=target_var, height=42,
                     fg_color=BG_INPUT, border_color=BORDER, border_width=1,
                     corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                     font=mono(10)).pack(side="left", fill="x", expand=True,
                                         padx=(0, 8))

        def pick_target():
            folder = filedialog.askdirectory(parent=dialog)
            if folder:
                target_var.set(os.path.normpath(folder))

        ctk.CTkButton(target_row, text=tr("Prechádzať…"), width=120,
                      height=42, fg_color=BG_PANEL,
                      hover_color=BG_CARD_HOVER, border_width=1,
                      border_color=BORDER, text_color=TEXT_MAIN,
                      font=font(10), corner_radius=RADIUS_SM,
                      command=pick_target).pack(side="left")

        prepare_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            dialog,
            text=tr("Pripraviť bota po importe (.env, závislosti, rýchly "
                    "test)"),
            variable=prepare_var, font=font(10), checkbox_width=18,
            checkbox_height=18, corner_radius=5, border_width=2,
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            checkmark_color=BG_DARK, text_color=TEXT_MAIN,
            border_color=BORDER).pack(anchor="w", padx=30, pady=(12, 0))

        buttons = ctk.CTkFrame(dialog, fg_color="transparent")
        buttons.pack(fill="x", padx=30, pady=(22, 24))

        def do_import():
            source = source_var.get().strip()
            target = target_var.get().strip()
            name = name_var.get().strip()
            if not source:
                messagebox.showerror(tr("Chyba"),
                                     tr("Vyber priečinok bota alebo ZIP."),
                                     parent=dialog)
                return
            if not name or not target:
                messagebox.showerror(tr("Chyba"),
                                     tr("Vyplň názov aj priečinok!"),
                                     parent=dialog)
                return
            candidate = bot_import.clean_name(name)
            if candidate in self.process_manager.processes:
                messagebox.showerror(
                    tr("Chyba"),
                    tr("Bot '{name}' už je v zozname. Zmeň názov.",
                       name=candidate), parent=dialog)
                return
            try:
                result = bot_import.import_bot(source, target, name)
            except Exception as e:
                messagebox.showerror(tr("Chyba"),
                                     tr("Import zlyhal: {e}", e=e),
                                     parent=dialog)
                return
            bot_import.remember_target(target)
            self.process_manager.add_bot(result["name"],
                                         result["project_dir"],
                                         result["main_script"])
            dialog.destroy()
            self.refresh_bots_list()
            if prepare_var.get():
                self._prepare_imported(result)
            else:
                messagebox.showinfo(
                    tr("Import bota"),
                    tr("Bot '{name}' importovaný do:\n{path}",
                       name=result["name"], path=result["project_dir"]))

        ctk.CTkButton(buttons, text=tr("Importovať bota"), height=44,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(12, "bold"),
                      corner_radius=RADIUS_SM,
                      command=do_import).pack(side="left", fill="x",
                                              expand=True, padx=(0, 6))
        ctk.CTkButton(buttons, text=tr("Zrušiť"), width=110, height=44,
                      fg_color=BG_CARD, hover_color=BG_PANEL,
                      text_color=TEXT_MAIN, font=font(11),
                      corner_radius=RADIUS_SM,
                      command=dialog.destroy).pack(side="right")

    def refresh_bots_list(self):
        if not hasattr(self, "bots_container"):
            return
        if hasattr(self, "_console_log_refresh_bots"):
            self._console_log_refresh_bots()

        for widget in self.bots_container.winfo_children():
            widget.destroy()

        self.bot_widgets.clear()

        query = self.runner_filter_var.get().strip().lower()
        bots = self.process_manager.get_all() if self.process_manager else []
        if query:
            bots = [b for b in bots if query in b.name.lower()]

        if not bots:
            text = (tr("🔎  Žiadny bot nezodpovedá filtru.") if query else
                    tr("📭  Zatiaľ žiadni boti\n\nKlikni „Pridať bota“ a spusti svoj prvý projekt."))
            ctk.CTkLabel(self.bots_container, text=text,
                         font=font(13), text_color=TEXT_DIM,
                         justify="center").pack(pady=70)
            if hasattr(self, "refresh_monitor_bots"):
                self.refresh_monitor_bots()
            return

        for bot in bots:
            self.create_bot_card(bot)

        if hasattr(self, "refresh_monitor_bots"):
            self.refresh_monitor_bots()

    # ---------- PREDŠTARTOVÁ KONTROLA ----------
    def _preflight_then_start(self, bot, start=True):
        """Skontroluje bota a potom ho (ak treba) spustí."""
        result = {}

        def work():
            try:
                import preflight
                result["checks"] = preflight.run_checks(bot.project_dir,
                                                        bot.main_script)
            except Exception as e:
                result["error"] = e

        def poll():
            if not self.winfo_exists():
                return
            if not result:
                self.after(80, poll)
                return
            if "error" in result:
                if start:
                    self._start_bot_now(bot)
                return
            self._show_preflight_dialog(bot, result["checks"], start)

        threading.Thread(target=work, daemon=True).start()
        self.after(80, poll)

    def _start_bot_now(self, bot):
        ok, message = bot.start()
        if not ok:
            messagebox.showerror(tr("Chyba"), message)
        self.refresh_bots_list()

    def _show_preflight_dialog(self, bot, checks, start=True):
        try:
            import preflight
            overall = preflight.summary(checks)
        except Exception:
            overall = "warn"

        color = {"ok": SUCCESS_GREEN, "warn": WARNING}.get(overall, ERROR_RED)
        title = (tr("Kontrola nenašla problém.") if overall == "ok"
                 else tr("Bot môže mať problém pri štarte."))

        win = ctk.CTkToplevel(self)
        win.title(f"{tr('Predštartová kontrola')} — {bot.name}")
        win.configure(fg_color=BG_DARK)
        win.transient(self)
        win.geometry(f"600x560+{self.winfo_rootx() + 140}+{self.winfo_rooty() + 90}")
        win.grab_set()

        ctk.CTkLabel(win, text=title, font=font(16, "bold"),
                     text_color=color, anchor="w").pack(
            fill="x", padx=24, pady=(20, 2))
        ctk.CTkLabel(win, text=bot.project_dir, font=mono(9),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=24, pady=(0, 12))

        body = ctk.CTkScrollableFrame(win, fg_color=BG_CARD)
        body.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        for item in checks:
            row = ctk.CTkFrame(body, fg_color="transparent")
            row.pack(fill="x", pady=3)
            dot_color = {"ok": SUCCESS_GREEN, "warn": WARNING}.get(
                item.get("status"), ERROR_RED)
            ctk.CTkLabel(row, text="●", font=font(10), text_color=dot_color,
                         width=16).pack(side="left", anchor="n")
            text_box = ctk.CTkFrame(row, fg_color="transparent")
            text_box.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(text_box, text=item.get("title", ""), font=font(11, "bold"),
                         text_color=TEXT_MAIN, anchor="w").pack(fill="x")
            ctk.CTkLabel(text_box, text=item.get("detail", ""), font=font(9),
                         text_color=TEXT_DIM, anchor="w", justify="left",
                         wraplength=470).pack(fill="x")

        tools = ctk.CTkFrame(win, fg_color="transparent")
        tools.pack(fill="x", padx=20, pady=(0, 8))

        fixable = []
        if FIXES_AVAILABLE:
            for item in checks:
                action = fixes.action_for_check(item, bot.project_dir)
                if action:
                    fixable.append(action)

        def run_fixes():
            if not fixable:
                messagebox.showinfo(tr("Predštartová kontrola"),
                                    tr("Pre tieto problémy nie je "
                                       "automatická oprava."))
                return

            def work():
                results = []
                for action in fixable:
                    results.append(fixes.run(action, bot.project_dir))
                return results

            def done(results):
                failed = [message for ok, message in results if not ok]
                if failed:
                    messagebox.showwarning(tr("Oprava"),
                                           "\n\n".join(failed)[:1200])
                else:
                    messagebox.showinfo(tr("Oprava"),
                                        tr("Oprava dokončená."))
                try:
                    win.destroy()
                except Exception:
                    pass
                self._preflight_then_start(bot, start)

            self._tools_task(work, done,
                             lambda message: messagebox.showerror(
                                 tr("Oprava"), message))

        if fixable:
            ctk.CTkButton(tools, text=tr("Opraviť ({count})",
                                         count=len(fixable)), height=34,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          corner_radius=RADIUS_SM, command=run_fixes).pack(
                side="left", fill="x", expand=True, padx=(0, 6))

        if SMOKE_TEST_AVAILABLE:
            def run_smoke():
                def work():
                    return smoke_test.run(bot.project_dir, bot.main_script)

                def done(result):
                    text = smoke_test.describe(result)
                    detail = str(result.get("output") or "").strip()
                    if detail and not result.get("ok"):
                        text += "\n\n" + detail[-1200:]
                    if result.get("ok"):
                        messagebox.showinfo(tr("Rýchly test"), text)
                    else:
                        messagebox.showwarning(tr("Rýchly test"), text)

                self._tools_task(work, done,
                                 lambda message: messagebox.showerror(
                                     tr("Rýchly test"), message))

            ctk.CTkButton(tools, text=tr("Rýchly test"), height=34,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          corner_radius=RADIUS_SM,
                          command=run_smoke).pack(side="left", fill="x",
                                                  expand=True,
                                                  padx=(0, 6))

        if SECURITY_AUDIT_AVAILABLE:
            ctk.CTkButton(tools, text=tr("Kontrola závislostí"), height=34,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          corner_radius=RADIUS_SM,
                          command=self._open_audit_dialog).pack(
                side="left", fill="x", expand=True)

        actions = ctk.CTkFrame(win, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=(0, 18))

        def do_start():
            win.destroy()
            self._start_bot_now(bot)

        if start:
            ctk.CTkButton(actions, text=tr("Spustiť aj tak"), height=38,
                          fg_color=SUCCESS_GREEN, hover_color=SUCCESS_HOVER,
                          text_color=ON_SUCCESS, font=font(11, "bold"),
                          corner_radius=RADIUS_SM, command=do_start).pack(
                side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(actions, text=tr("Zavrieť"), height=38,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
                      font=font(11), corner_radius=RADIUS_SM,
                      command=win.destroy).pack(side="left", fill="x", expand=True,
                                                padx=(6 if start else 0, 0))

    def _install_bot_dependencies(self, bot):
        def work():
            ok, message = bot.install_dependencies()

            def done():
                if ok:
                    messagebox.showinfo(tr("Inštalácia závislostí"), message)
                else:
                    messagebox.showerror(tr("Inštalácia závislostí"), message)
                self.refresh_bots_list()

            self._ui_call(done)

        threading.Thread(target=work, daemon=True).start()

    def _export_bot_log(self, bot):
        path = filedialog.asksaveasfilename(
            title=tr("Exportovať log"), defaultextension=".log",
            initialfile=f"{bot.name}.log", filetypes=[("LOG", "*.log")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(bot.read_log_file())
            messagebox.showinfo(tr("Exportovať log"),
                                tr("Log uložený do {path}", path=path))
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e))

    def delete_account_dialog(self):
        """Dialóg na trvalé zmazanie účtu a všetkých používateľských dát.

        Chyby, ktoré vie používateľ opraviť sám (zlé heslo, blokovanie,
        výpadok siete, nenasadené Firestore pravidlá), dialóg nezatvárajú:
        vypíšu presný ďalší krok a tlačidlo sa zmení na „Skúsiť znova“.
        """
        if not PRIVACY_AVAILABLE:
            messagebox.showerror(
                tr("Chyba"), tr("Modul na mazanie údajov nie je dostupný."))
            return
        if self.offline_mode:
            messagebox.showinfo(
                tr("Zmazať účet"),
                tr("Mazanie účtu potrebuje pripojenie na server."))
            return

        win = ctk.CTkToplevel(self)
        win.title(tr("Zmazať účet"))
        win.configure(fg_color=BG_DARK)
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)
        center_window(win, 560, 620, self)

        ctk.CTkLabel(win, text=tr("Zmazať účet"), font=font(20, "bold"),
                     text_color=ERROR_RED, anchor="w").pack(
            fill="x", padx=26, pady=(20, 2))
        ctk.CTkLabel(
            win,
            text=tr("Naozaj zmazať účet {email}? Vymažú sa tvoje tickety, "
                    "správy, profil, boti, logy a nastavenia.",
                    email=self.user_email),
            font=font(10), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=500).pack(fill="x", padx=26, pady=(0, 12))

        ctk.CTkLabel(win, text=tr("Napíš svoj email na potvrdenie:"),
                     font=font(10, "bold"), text_color=TEXT_DIM,
                     anchor="w").pack(fill="x", padx=26, pady=(0, 4))
        email_entry = ctk.CTkEntry(
            win, height=40, fg_color=BG_INPUT, border_color=BORDER,
            border_width=1, corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
            font=font(11))
        email_entry.pack(fill="x", padx=26)

        ctk.CTkLabel(win, text=tr("Zadaj svoje heslo:"),
                     font=font(10, "bold"), text_color=TEXT_DIM,
                     anchor="w").pack(fill="x", padx=26, pady=(10, 4))
        password_entry = ctk.CTkEntry(
            win, height=40, show="•", fg_color=BG_INPUT, border_color=BORDER,
            border_width=1, corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
            font=font(11))
        password_entry.pack(fill="x", padx=26)

        confirm = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            win, text=tr("Rozumiem, že údaje sa nedajú obnoviť."),
            variable=confirm, font=font(10), checkbox_width=18,
            checkbox_height=18, corner_radius=5, border_width=2,
            fg_color=ERROR_RED, hover_color=ERROR_HOVER,
            checkmark_color=BG_DARK, text_color=TEXT_MAIN,
            border_color=BORDER).pack(fill="x", padx=26, pady=(12, 0))

        status = ctk.CTkLabel(win, text="", font=font(9), text_color=TEXT_DIM,
                              anchor="w", justify="left", wraplength=500)
        status.pack(fill="x", padx=26, pady=(8, 0))

        actions = ctk.CTkFrame(win, fg_color="transparent")
        actions.pack(fill="x", padx=26, pady=(12, 20))

        delete_btn = ctk.CTkButton(
            actions, text=tr("Zmazať účet"), height=42, font=font(11, "bold"),
            fg_color=DANGER_BG, hover_color=DANGER_HOVER, border_width=1,
            border_color=DANGER_BORDER, text_color=ERROR_RED,
            corner_radius=RADIUS_SM)
        delete_btn.pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            actions, text=tr("Zrušiť"), width=110, height=42,
            fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
            border_color=BORDER, text_color=TEXT_MAIN, font=font(10),
            corner_radius=RADIUS_SM, command=win.destroy).pack(side="right")

        def set_status(message, color=TEXT_DIM):
            try:
                if win.winfo_exists():
                    status.configure(text=message, text_color=color)
            except Exception:
                pass

        def close():
            try:
                if win.winfo_exists():
                    win.grab_release()
                    win.destroy()
            except Exception:
                pass

        def finish(ok, message):
            close()
            if ok:
                messagebox.showinfo(tr("Zmazať účet"), message, parent=self)
                self._restart_after_delete()
            else:
                messagebox.showerror(tr("Zmazať účet"), message, parent=self)

        def retry(message, clear_password=False):
            """Opraviteľná chyba: dialóg ostane otvorený a poradí ďalší krok."""
            def apply():
                try:
                    if not win.winfo_exists():
                        return
                except Exception:
                    return
                set_status(message, ERROR_RED)
                try:
                    delete_btn.configure(state="normal",
                                         text=tr("Skúsiť znova"))
                    if clear_password:
                        password_entry.delete(0, "end")
                        password_entry.focus_set()
                except Exception:
                    pass

            self._ui_call(apply)

        def reason(error):
            """Vysvetlenie chyby - pri 403 vrátane presného postupu."""
            return getattr(error, "details", "") or str(error)

        def work(password):
            from auth import FirebaseAuth
            client = FirebaseAuth()
            try:
                client.load_session()
            except Exception:
                pass
            if not client.id_token or not client.email:
                self._ui_call(lambda: finish(
                    False, tr("Prihlásenie vypršalo. Prihlás sa znova.")))
                return

            ok, message = client.reauthenticate(password)
            if not ok:
                # Zlé heslo, blokovanie alebo výpadok siete - heslo sa dá
                # zadať znova, takže dialóg ostáva otvorený.
                self._ui_call(lambda text=message: retry(text, True))
                return

            if (client.email or "").strip().lower() != (
                    self.user_email or "").strip().lower():
                self._ui_call(lambda: finish(
                    False, tr("Email sa nezhoduje s prihláseným účtom.")))
                return

            try:
                role = privacy.account_role(client.id_token, client.email)
            except privacy.RulesNotDeployed as error:
                self._ui_call(lambda text=reason(error): retry(text))
                return
            except Exception as error:
                self._ui_call(lambda text=tr(
                    "Účet sa nepodarilo zmazať: {error}",
                    error=error): retry(text))
                return
            if role == "owner":
                self._ui_call(lambda: finish(False, tr(
                    "OWNER účet sa nedá zmazať v aplikácii. Najprv preveď "
                    "OWNER rolu na iný účet.")))
                return

            try:
                privacy.delete_cloud_data(client.id_token, client.email,
                                          client.local_id or "", role)
            except privacy.RulesNotDeployed as error:
                # Pravidlá ešte nie sú nasadené - nič sa nezmazalo a používateľ
                # dostane presný príkaz na nasadenie.
                self._ui_call(lambda text=reason(error): retry(text))
                return
            except Exception as error:
                self._ui_call(lambda text=tr(
                    "Údaje sa nepodarilo zmazať: {error}",
                    error=error): retry(text))
                return

            ok, message = client.delete_account()
            if not ok:
                self._ui_call(lambda text=tr(
                    "Účet sa nepodarilo zmazať: {error}",
                    error=message): retry(text))
                return

            manager = getattr(self, "process_manager", None)
            if manager is not None:
                try:
                    manager.stop_all()
                except Exception:
                    pass

            local = privacy.delete_local_data()
            if local["failed"]:
                self._ui_call(lambda: finish(False, tr(
                    "Účet bol zmazaný, ale tieto súbory sa nepodarilo "
                    "vymazať: {error}", error=local["failed"][0][0])))
                return

            self._ui_call(lambda: finish(
                True, tr("Účet a údaje boli zmazané. Aplikácia sa reštartuje.")))

        def attempt():
            if not confirm.get():
                set_status(tr("Potvrď, že rozumieš, že údaje sa nedajú "
                              "obnoviť."), WARNING)
                return
            if (email_entry.get().strip().lower()
                    != (self.user_email or "").strip().lower()):
                set_status(tr("Email sa nezhoduje s prihláseným účtom."),
                           ERROR_RED)
                return
            password = password_entry.get()
            if not password:
                set_status(tr("Zadaj heslo."), ERROR_RED)
                return
            delete_btn.configure(state="disabled", text=tr("Mažem účet…"))
            set_status(tr("Mažem účet…"), TEXT_DIM)
            threading.Thread(target=work, args=(password,),
                             daemon=True).start()

        delete_btn.configure(command=attempt)

    def _restart_after_delete(self):
        """Spustí appku znova s prázdnymi dátami (bez uloženia starých)."""
        args = [sys.executable]
        if not getattr(sys, "frozen", False):
            args += sys.argv
        try:
            subprocess.Popen(args)
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        os._exit(0)

    def invite_bot_dialog(self, bot):
        token = read_env_value(bot.project_dir, "DISCORD_TOKEN")

        win = ctk.CTkToplevel(self)
        win.title(tr("Pozvať bota na server"))
        win.configure(fg_color=BG_DARK)
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)
        center_window(win, 580, 640, self)

        ctk.CTkLabel(win, text=tr("Pozvať bota na server"),
                     font=font(20, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=28, pady=(22, 2))
        ctk.CTkLabel(win,
                     text=tr("Bot sa pridá na server, ktorý si vyberieš v Discorde."),
                     font=font(10), text_color=TEXT_DIM, anchor="w",
                     justify="left", wraplength=520).pack(
            fill="x", padx=28, pady=(0, 14))

        ctk.CTkLabel(win, text=tr("Client ID"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=28, pady=(0, 4))

        id_row = ctk.CTkFrame(win, fg_color="transparent")
        id_row.pack(fill="x", padx=28)
        client_id_var = ctk.StringVar(value="")
        ctk.CTkEntry(id_row, textvariable=client_id_var, height=40,
                     fg_color=BG_INPUT, border_color=BORDER, border_width=1,
                     corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                     font=mono(11)).pack(side="left", fill="x", expand=True)

        status = ctk.CTkLabel(win, text="", font=font(9), text_color=TEXT_DIM,
                              anchor="w", justify="left", wraplength=520)
        status.pack(fill="x", padx=28, pady=(4, 0))

        def set_status(message, color=TEXT_DIM):
            try:
                if not win.winfo_exists():
                    return
                status.configure(text=message, text_color=color)
            except Exception:
                pass

        def apply_identity(info):
            try:
                if not win.winfo_exists():
                    return
                client_id_var.set(info["id"])
                set_status(tr("Nájdený bot: {name}", name=info["username"]),
                           SUCCESS_GREEN)
            except Exception:
                pass

        def lookup():
            if not token:
                self._ui_call(lambda: set_status(
                    tr("Bot nemá v .env DISCORD_TOKEN. Zadaj Client ID ručne."),
                    WARNING))
                return
            try:
                info = discord_bot_identity(token)
            except Exception as e:
                self._ui_call(lambda: set_status(
                    tr("Client ID sa nepodarilo zistiť: {error}", error=e),
                    WARNING))
                return
            self._ui_call(lambda: apply_identity(info))

        ctk.CTkButton(id_row, text=tr("Zistiť z tokenu"), width=130, height=40,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10), corner_radius=RADIUS_SM,
                      command=lambda: threading.Thread(
                          target=lookup, daemon=True).start()).pack(
            side="left", padx=(8, 0))

        if token:
            set_status(tr("Client ID sa doplní z tokenu bota."))
            threading.Thread(target=lookup, daemon=True).start()
        else:
            set_status(tr("Bot nemá v .env DISCORD_TOKEN. Zadaj Client ID ručne."),
                       WARNING)

        perms = ctk.CTkFrame(win, fg_color=BG_CARD, corner_radius=RADIUS,
                             border_width=1, border_color=BORDER_SOFT)
        perms.pack(fill="x", padx=28, pady=(12, 0))
        ctk.CTkLabel(perms, text=tr("Práva bota"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=14, pady=(12, 4))

        grid = ctk.CTkFrame(perms, fg_color="transparent")
        grid.pack(fill="x", padx=14, pady=(0, 12))
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        choices = [
            (tr("Zobraziť kanály"), 1 << 10, True),
            (tr("Posielať správy"), 1 << 11, True),
            (tr("Vkladať odkazy"), 1 << 14, True),
            (tr("Priložiť súbory"), 1 << 15, True),
            (tr("Čítať históriu správ"), 1 << 16, True),
            (tr("Pridať reakcie"), 1 << 6, False),
            (tr("Spravovať správy"), 1 << 13, False),
        ]
        perm_vars = []
        for index, (label, bit, default) in enumerate(choices):
            var = ctk.BooleanVar(value=default)
            ctk.CTkCheckBox(grid, text=label, variable=var,
                            font=font(10), checkbox_width=18,
                            checkbox_height=18, corner_radius=5,
                            border_width=2, fg_color=ACCENT,
                            hover_color=ACCENT_HOVER, checkmark_color=BG_DARK,
                            text_color=TEXT_MAIN, border_color=BORDER).grid(
                row=index // 2, column=index % 2, sticky="w",
                padx=(0, 16), pady=3)
            perm_vars.append((bit, var))

        actions = ctk.CTkFrame(win, fg_color="transparent")
        actions.pack(fill="x", padx=28, pady=(16, 20))

        def permissions_value():
            value = 0
            for bit, var in perm_vars:
                if var.get():
                    value |= bit
            return value

        def make_url():
            return build_discord_invite_url(client_id_var.get(),
                                            permissions_value())

        def open_invite():
            try:
                url = make_url()
            except (TypeError, ValueError):
                messagebox.showerror(tr("Chyba"), tr("Neplatný Client ID."),
                                     parent=win)
                return
            try:
                opened = webbrowser.open(url)
            except Exception as e:
                messagebox.showerror(
                    tr("Chyba"),
                    tr("Pozvánku sa nepodarilo otvoriť: {e}", e=e), parent=win)
                return
            if opened:
                set_status(tr("Pozvánka sa otvorila v prehliadači."),
                           SUCCESS_GREEN)
            else:
                set_status(tr("Prehliadač sa nepodarilo otvoriť. Skopíruj URL."),
                           WARNING)

        def copy_url():
            try:
                url = make_url()
            except (TypeError, ValueError):
                messagebox.showerror(tr("Chyba"), tr("Neplatný Client ID."),
                                     parent=win)
                return
            self.clipboard_clear()
            self.clipboard_append(url)
            set_status(tr("Skopírované do schránky."), SUCCESS_GREEN)

        ctk.CTkButton(actions, text=tr("Otvoriť pozvánku"),
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"), height=42,
                      corner_radius=RADIUS_SM, command=open_invite).pack(
            side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(actions, text=tr("Kopírovať URL"), width=130, height=42,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM, command=copy_url).pack(
            side="left", padx=(5, 5))
        ctk.CTkButton(actions, text=tr("Zavrieť"), width=90, height=42,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM, command=win.destroy).pack(
            side="left", padx=(5, 0))

    def create_bot_card(self, bot):
        card = ctk.CTkFrame(self.bots_container, fg_color=BG_CARD,
                            corner_radius=RADIUS, border_width=1,
                            border_color=BORDER_SOFT)
        card.pack(fill="x", padx=10, pady=7)

        stats = bot.get_stats()

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 6))
        top.grid_columnconfigure(0, weight=1)

        # Ľavá časť hlavičky: bodka, názov, stav, PID.
        head = ctk.CTkFrame(top, fg_color="transparent")
        head.grid(row=0, column=0, sticky="w")

        dot = ctk.CTkLabel(head, text="●", font=font(14),
                           text_color=SUCCESS_GREEN if stats["running"] else TEXT_FAINT)
        dot.pack(side="left", padx=(0, 7))

        name_label = ctk.CTkLabel(head, text=bot.name, font=font(15, "bold"),
                                  text_color=TEXT_MAIN)
        name_label.pack(side="left")

        status_label = ctk.CTkLabel(
            head, text=tr("BEŽÍ") if stats["running"] else tr("ZASTAVENÝ"),
            font=font(9, "bold"),
            text_color=SUCCESS_GREEN if stats["running"] else TEXT_DIM)
        status_label.pack(side="left", padx=(10, 0))

        pid_label = ctk.CTkLabel(head, text=f"PID {stats['pid']}" if stats['pid'] else "",
                                  font=mono(9), text_color=TEXT_FAINT)
        pid_label.pack(side="left", padx=(10, 0))

        btns = ctk.CTkFrame(top, fg_color="transparent")
        btns.grid(row=0, column=1, sticky="e")

        def place_buttons(_event=None):
            """Tlačidlá vpravo; pri úzkom okne pod názov, aby sa nezmenšili."""
            try:
                need = head.winfo_reqwidth() + btns.winfo_reqwidth() + 16
                narrow = top.winfo_width() < need
                if getattr(top, "_narrow", None) == narrow:
                    return
                top._narrow = narrow
                if narrow:
                    btns.grid_configure(row=1, column=0, columnspan=2,
                                        sticky="e", pady=(6, 0))
                else:
                    btns.grid_configure(row=0, column=1, columnspan=1,
                                        sticky="e", pady=0)
            except Exception:
                pass

        top.bind("<Configure>", place_buttons)

        def start_bot():
            self._preflight_then_start(bot)

        def check_bot():
            self._preflight_then_start(bot, start=False)

        def stop_bot():
            # Ukončovanie procesov môže trvať sekundy - nesmie blokovať UI.
            def run():
                bot.stop()
                self._ui_call(self.refresh_bots_list)
            threading.Thread(target=run, daemon=True).start()

        def restart_bot():
            def run():
                bot.restart()
                self._ui_call(self.refresh_bots_list)
            threading.Thread(target=run, daemon=True).start()

        if stats["running"]:
            ctk.CTkButton(btns, text="⏹  Stop", width=84, height=32,
                          fg_color=ERROR_RED, hover_color=ERROR_HOVER,
                          text_color=ON_ERROR, font=font(10, "bold"),
                          corner_radius=8, command=stop_bot).pack(side="left", padx=3)
        else:
            ctk.CTkButton(btns, text=tr("▶  Štart"), width=84, height=32,
                          fg_color=SUCCESS_GREEN, hover_color=SUCCESS_HOVER,
                          text_color=ON_SUCCESS, font=font(10, "bold"),
                          corner_radius=8, command=start_bot).pack(side="left", padx=3)

        ctk.CTkButton(btns, text="↻", width=36, height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(12),
                      corner_radius=8, command=restart_bot).pack(side="left", padx=3)

        ctk.CTkButton(btns, text="🧪", width=36, height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(11),
                      corner_radius=8, command=check_bot).pack(side="left", padx=3)

        if BOT_MODULES_AVAILABLE:
            ctk.CTkButton(btns, text="🧩  " + tr("Moduly"), width=104,
                          height=32, fg_color=BG_PANEL,
                          hover_color=BG_CARD_HOVER, border_width=1,
                          border_color=BORDER, text_color=TEXT_MAIN,
                          font=font(10, "bold"), corner_radius=8,
                          command=lambda b=bot: self._open_module_library(
                              b.name)).pack(side="left", padx=3)

        more_btn = ctk.CTkButton(btns, text="⋯  " + tr("Viac"), width=92,
                                 height=32, fg_color=BG_PANEL,
                                 hover_color=BG_CARD_HOVER, border_width=1,
                                 border_color=BORDER, text_color=TEXT_MAIN,
                                 font=font(10, "bold"), corner_radius=8)
        more_btn.pack(side="left", padx=3)
        more_btn.configure(
            command=lambda b=bot, a=more_btn: self._bot_actions_menu(b, a))

        ctk.CTkLabel(card, text=bot.project_dir, font=mono(9),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(0, 6))

        watchdog_row = ctk.CTkFrame(card, fg_color="transparent")
        watchdog_row.pack(fill="x", padx=18, pady=(0, 8))

        watchdog_var = ctk.BooleanVar(value=bot.watchdog_enabled)

        def toggle_watchdog():
            try:
                bot.set_watchdog(watchdog_var.get())
            except Exception as e:
                log_exception(e, "watchdog")

        ctk.CTkSwitch(watchdog_row, text=tr("Watchdog"), variable=watchdog_var,
                      font=font(10), width=36, progress_color=ACCENT,
                      button_color=TEXT_MAIN, button_hover_color=TEXT_MAIN,
                      text_color=TEXT_DIM, command=toggle_watchdog
                      ).pack(side="left")

        crash = bot.last_crash or {}
        if crash:
            reason = (tr("Odpojenie") if crash.get("reason") == "disconnect"
                      else tr("Pád"))
            ctk.CTkLabel(
                watchdog_row,
                text=f"{tr('Posledný pád')}: {crash.get('display', '')} · {reason}",
                font=mono(9), text_color=WARNING, anchor="w"
            ).pack(side="left", padx=(14, 0))
            ctk.CTkButton(watchdog_row, text=tr("Detail"), width=64, height=24,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(9),
                          command=lambda b=bot: self._show_crash_dialog(b)
                          ).pack(side="right")

        stats_frame = ctk.CTkFrame(card, fg_color=BG_INPUT,
                                   corner_radius=RADIUS_SM)
        stats_frame.pack(fill="x", padx=18, pady=(0, 10))

        cpu_label = None
        ram_label = None
        disk_label = None
        uptime_label = None
        proc_label = None

        for key, label, default, color in [
            ("cpu", "CPU", "0.0%", "#ff8a8a"),
            ("ram", "RAM", "0 MB", ACCENT),
            ("disk", "DISK", "0 MB", WARNING),
            ("uptime", tr("UPTIME"), "00:00:00", WARNING),
            ("processes", tr("PROCESY"), "0", "#b8a6ff"),
        ]:
            cell = ctk.CTkFrame(stats_frame, fg_color="transparent")
            cell.pack(side="left", expand=True, fill="x", padx=12, pady=9)
            ctk.CTkLabel(cell, text=label, font=font(8, "bold"),
                         text_color=TEXT_FAINT, anchor="w").pack(fill="x")
            val = ctk.CTkLabel(cell, text=default, font=mono(13, "bold"),
                               text_color=color, anchor="w")
            val.pack(anchor="w", pady=(2, 0))
            if key == "cpu":
                cpu_label = val
            elif key == "ram":
                ram_label = val
            elif key == "disk":
                disk_label = val
            elif key == "uptime":
                uptime_label = val
            elif key == "processes":
                proc_label = val

        log_head = ctk.CTkFrame(card, fg_color="transparent")
        log_head.pack(fill="x", padx=20, pady=(0, 4))
        ctk.CTkLabel(log_head, text=tr("POSLEDNÝ VÝSTUP"), font=font(8, "bold"),
                     text_color=TEXT_FAINT).pack(side="left")

        log_box = ctk.CTkTextbox(card, height=84, fg_color=BG_INPUT,
                                 border_width=1, border_color=BORDER_SOFT,
                                 corner_radius=RADIUS_SM,
                                 text_color=SUCCESS_GREEN, font=mono(9))
        log_box.pack(fill="x", padx=18, pady=(0, 14))
        log_box.configure(state="disabled")

        self.bot_widgets[bot.name] = {
            "card": card,
            "dot": dot,
            "status_label": status_label,
            "pid_label": pid_label,
            "cpu_label": cpu_label,
            "ram_label": ram_label,
            "disk_label": disk_label,
            "uptime_label": uptime_label,
            "proc_label": proc_label,
            "log_box": log_box,
        }

    def export_bot_logs(self):
        if not self.process_manager:
            messagebox.showerror(tr("Chyba"), tr("Správca botov nie je dostupný."))
            return
        bots = self.process_manager.get_all()
        if not bots:
            messagebox.showinfo(tr("Export logov"), tr("Nie sú žiadni boti na export."))
            return

        path = filedialog.asksaveasfilename(
            title=tr("Exportovať logy botov"),
            defaultextension=".txt",
            initialfile=f"botforge-logy-{time.strftime('%Y%m%d-%H%M')}.txt",
            filetypes=[("Text", "*.txt"), (tr("Všetky súbory"), "*.*")])
        if not path:
            return

        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(tr("Dexner BotForge {version} — export logov",
                           version=APP_VERSION) + "\n")
                f.write(tr("Vytvorené: {date}",
                           date=time.strftime('%Y-%m-%d %H:%M:%S')) + "\n")
                for bot in bots:
                    stats = bot.get_stats()
                    f.write("\n" + "=" * 72 + "\n")
                    f.write(f"{bot.name} | "
                            f"{tr('BEŽÍ') if stats['running'] else tr('ZASTAVENÝ')} | "
                            f"PID {stats.get('pid') or '—'} | CPU {stats.get('cpu', 0)} % | "
                            f"RAM {stats.get('ram_mb', 0)} MB | Disk {stats.get('disk_mb', 0)} MB\n")
                    f.write("=" * 72 + "\n")
                    f.write(bot.get_full_log() or tr("(žiadny výstup)"))
                    f.write("\n")
            messagebox.showinfo(tr("Export logov"), tr("Logy uložené do:\n{path}", path=path))
        except Exception as e:
            messagebox.showerror(tr("Chyba"), tr("Export zlyhal: {e}", e=e))

    def start_runner_update_loop(self):
        self._stats_queue = queue.Queue()
        self._stats_busy = False
        self.after(1000, lambda: self._runner_tick(self._ui_gen))

    def _runner_tick(self, gen=None):
        gen = self._ui_gen if gen is None else gen
        if gen != getattr(self, "_ui_gen", 0):
            return
        try:
            if ("Runner" in self.pages
                    and self.pages["Runner"].winfo_ismapped()
                    and self.process_manager
                    and not self._stats_busy):
                self._stats_busy = True
                threading.Thread(target=self._collect_bot_stats, daemon=True).start()

            while True:
                try:
                    data = self._stats_queue.get_nowait()
                except queue.Empty:
                    break
                self._apply_bot_stats(data)
        except Exception as e:
            log_exception(e, "runner")

        try:
            self.after(1000, lambda: self._runner_tick(gen))
        except Exception:
            pass

    def _collect_bot_stats(self):
        try:
            data = {}
            for bot in self.process_manager.get_all():
                try:
                    data[bot.name] = (bot.get_stats(), bot.get_log(last_n=5))
                except Exception:
                    continue
            self._stats_queue.put(data)
        finally:
            self._stats_busy = False

    def _apply_bot_stats(self, data):
        for name, (stats, log_text) in data.items():
            widgets = self.bot_widgets.get(name)
            if not widgets:
                continue

            try:
                if not widgets["card"].winfo_exists():
                    continue
            except Exception:
                continue

            try:
                if stats["running"]:
                    widgets["status_label"].configure(text=tr("BEŽÍ"), text_color=SUCCESS_GREEN)
                    widgets["dot"].configure(text_color=SUCCESS_GREEN)
                    widgets["pid_label"].configure(text=f"PID {stats['pid']}")
                else:
                    widgets["status_label"].configure(text=tr("ZASTAVENÝ"), text_color=TEXT_DIM)
                    widgets["dot"].configure(text_color=TEXT_FAINT)
                    widgets["pid_label"].configure(text="")

                widgets["cpu_label"].configure(
                    text=f"{stats['cpu']}%",
                    text_color=ERROR_RED if stats.get("over", {}).get("cpu") else "#ff8a8a")
                widgets["ram_label"].configure(
                    text=f"{stats['ram_mb']} MB",
                    text_color=ERROR_RED if stats.get("over", {}).get("ram") else ACCENT)
                widgets["disk_label"].configure(
                    text=f"{stats.get('disk_mb', 0):.0f} MB",
                    text_color=ERROR_RED if stats.get("over", {}).get("disk") else WARNING)
                widgets["uptime_label"].configure(text=stats["uptime"])
                widgets["proc_label"].configure(text=str(stats["processes"]))
                widgets["card"].configure(
                    border_color=ERROR_RED if stats.get("limit_hit") else BORDER_SOFT)

                widgets["log_box"].configure(state="normal")
                widgets["log_box"].delete("1.0", "end")
                widgets["log_box"].insert("1.0", log_text)
                widgets["log_box"].see("end")
                widgets["log_box"].configure(state="disabled")
            except Exception:
                continue

    # ---------- CONSOLE PAGE ----------
    def create_console_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Console"] = page

        page_header(page, tr("Konzola"),
                    tr("Spúšťaj príkazy priamo z prostredia aplikácie."), icon="⌨")

        self.console_tabs = ctk.CTkTabview(
            page, fg_color=BG_CARD, border_width=1, border_color=BORDER_SOFT,
            corner_radius=RADIUS, segmented_button_fg_color=BG_INPUT,
            segmented_button_selected_color=ACCENT,
            segmented_button_selected_hover_color=ACCENT_HOVER,
            segmented_button_unselected_color=BG_INPUT,
            segmented_button_unselected_hover_color=BG_CARD_HOVER,
            text_color=TEXT_MAIN, command=self._console_tab_changed)
        self.console_tabs.pack(fill="both", expand=True, padx=32, pady=(0, 24))
        shell_tab = self.console_tabs.add("Shell")
        logs_tab = self.console_tabs.add(tr("Logy botov"))

        quick = ctk.CTkFrame(shell_tab, fg_color="transparent")
        quick.pack(fill="x", pady=(0, 10))

        for label, cmd in [(tr("Python verzia"), "python --version"),
                           ("pip list", "pip list"),
                           ("dir", "dir"),
                           (tr("Vyčistiť"), "__CLEAR__")]:
            ctk.CTkButton(quick, text=label, fg_color=BG_CARD,
                          hover_color=BG_CARD_HOVER, border_width=1,
                          border_color=BORDER, text_color=TEXT_MAIN,
                          font=font(11), height=32, corner_radius=8,
                          command=lambda c=cmd: self.run_console(c)
                          ).pack(side="left", padx=(0, 8))

        terminal = ctk.CTkFrame(shell_tab, fg_color=BG_CARD, corner_radius=RADIUS,
                                border_width=1, border_color=BORDER_SOFT)
        terminal.pack(fill="both", expand=True)

        bar = ctk.CTkFrame(terminal, fg_color="transparent")
        bar.pack(fill="x", padx=14, pady=(10, 0))
        for color in (ERROR_RED, WARNING, SUCCESS_GREEN):
            ctk.CTkLabel(bar, text="●", font=font(9),
                         text_color=color).pack(side="left", padx=(0, 4))
        ctk.CTkLabel(bar, text="botforge — shell", font=mono(9),
                     text_color=TEXT_FAINT).pack(side="left", padx=8)

        self.console_output = ctk.CTkTextbox(terminal, fg_color=BG_INPUT,
                                             border_width=0,
                                             corner_radius=RADIUS_SM,
                                             text_color=SUCCESS_GREEN,
                                             font=mono(11))
        self.console_output.pack(fill="both", expand=True, padx=12, pady=(8, 0))
        self.console_output.insert("end", f"Dexner BotForge Console {APP_VERSION}\n")
        self.console_output.insert("end", tr("Napíš príkaz dole a stlač Enter.") + "\n")
        self.console_output.insert("end", "-" * 60 + "\n\n")
        self.console_output.configure(state="disabled")

        input_row = ctk.CTkFrame(terminal, fg_color="transparent")
        input_row.pack(fill="x", padx=12, pady=12)

        ctk.CTkLabel(input_row, text="$", font=mono(16, "bold"),
                     text_color=ACCENT).pack(side="left", padx=(2, 8))

        self.console_input = ctk.CTkEntry(
            input_row, height=40,
            placeholder_text=tr("Napíš príkaz… (napr. python --version)"),
            fg_color=BG_INPUT, border_color=BORDER, border_width=1,
            corner_radius=RADIUS_SM, text_color=TEXT_MAIN, font=mono(11))
        self.console_input.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.console_input.bind("<Return>", lambda e: self.run_console(self.console_input.get()))
        self.console_history = []
        self.console_history_index = 0
        self.console_input.bind("<Up>", self._console_history_prev)
        self.console_input.bind("<Down>", self._console_history_next)

        ctk.CTkButton(input_row, text=tr("Spustiť  ▶"), width=100, height=40,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"),
                      corner_radius=RADIUS_SM,
                      command=lambda: self.run_console(self.console_input.get())
                      ).pack(side="left")

        self._build_console_logs_tab(logs_tab)

    def _console_tab_changed(self):
        try:
            if self.console_tabs.get() == tr("Logy botov"):
                self._console_log_refresh_bots()
                self._console_log_render()
        except Exception:
            pass

    def _build_console_logs_tab(self, parent):
        self._console_log_job = None

        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(top, text=tr("Bot"), font=font(10, "bold"),
                     text_color=TEXT_DIM).pack(side="left", padx=(0, 6))

        self.console_log_bot = ctk.StringVar(value="")
        self.console_log_menu = ctk.CTkOptionMenu(
            top, variable=self.console_log_bot,
            values=[tr("Žiadny bot na výber.")],
            width=190, height=32, fg_color=BG_INPUT,
            button_color=BG_CARD, button_hover_color=BG_CARD_HOVER,
            text_color=TEXT_MAIN, font=font(10),
            command=lambda _value: self._console_log_render())
        self.console_log_menu.pack(side="left")

        ctk.CTkButton(top, text="↻", width=34, height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(12), corner_radius=8,
                      command=self._console_log_render).pack(
            side="left", padx=(6, 0))

        self.console_log_follow = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(top, text=tr("Sledovať"),
                      variable=self.console_log_follow,
                      font=font(10), width=36, progress_color=ACCENT,
                      button_color=TEXT_MAIN, button_hover_color=TEXT_MAIN,
                      text_color=TEXT_DIM,
                      command=self._console_log_follow_changed
                      ).pack(side="left", padx=(12, 0))

        ctk.CTkButton(top, text=tr("Exportovať log"), width=120, height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10), corner_radius=8,
                      command=self._console_log_export).pack(side="right")

        search_row = ctk.CTkFrame(parent, fg_color="transparent")
        search_row.pack(fill="x", pady=(0, 8))

        self.console_log_search = ctk.StringVar(value="")
        search_entry = ctk.CTkEntry(
            search_row, textvariable=self.console_log_search, height=34,
            placeholder_text=tr("Hľadať v logu…"),
            fg_color=BG_INPUT, border_color=BORDER, border_width=1,
            corner_radius=RADIUS_SM, text_color=TEXT_MAIN, font=mono(10))
        search_entry.pack(side="left", fill="x", expand=True)
        search_entry.bind("<KeyRelease>", lambda e: self._console_log_render())

        ctk.CTkButton(search_row, text="×", width=34, height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(12), corner_radius=8,
                      command=self._console_log_clear_search).pack(
            side="left", padx=(6, 0))

        self.console_log_output = ctk.CTkTextbox(
            parent, fg_color=BG_INPUT, border_width=1,
            border_color=BORDER_SOFT, corner_radius=RADIUS_SM,
            text_color=SUCCESS_GREEN, font=mono(9), wrap="none")
        self.console_log_output.pack(fill="both", expand=True)
        self.console_log_output.configure(state="disabled")

        self.console_log_status = ctk.CTkLabel(
            parent, text="", font=font(9), text_color=TEXT_FAINT, anchor="w")
        self.console_log_status.pack(fill="x", pady=(4, 0))

        self._console_log_refresh_bots()
        self._console_log_render()

    def _console_log_refresh_bots(self):
        menu = getattr(self, "console_log_menu", None)
        if menu is None:
            return
        bots = self.process_manager.get_all() if self.process_manager else []
        names = [bot.name for bot in bots]
        if not names:
            menu.configure(values=[tr("Žiadny bot na výber.")])
            self.console_log_bot.set(tr("Žiadny bot na výber."))
            return
        current = self.console_log_bot.get()
        menu.configure(values=names)
        if current not in names:
            self.console_log_bot.set(names[0])

    def _console_log_bot(self):
        if not self.process_manager:
            return None
        return self.process_manager.get_bot(self.console_log_bot.get())

    def _console_log_render(self, follow=False):
        output = getattr(self, "console_log_output", None)
        if output is None:
            return

        bot = self._console_log_bot()
        query = self.console_log_search.get().strip()
        status = ""

        if bot is None:
            text = tr("Log je prázdny.")
            status = tr("Žiadny bot na výber.")
        else:
            raw = bot.read_log_file() or bot.get_full_log()
            lines = raw.splitlines()
            if query:
                needle = query.casefold()
                lines = [line for line in lines if needle in line.casefold()]
            total = len(lines)
            shown = lines[-5000:]
            text = "\n".join(shown)
            status = tr("{count} riadkov", count=total)
            if not text:
                text = (tr("V logu sa nenašlo: {query}", query=query)
                        if query else tr("Log je prázdny."))

        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", text)
        output.configure(state="disabled")
        if follow or self.console_log_follow.get():
            output.see("end")
        self.console_log_status.configure(text=status)

    def _console_log_clear_search(self):
        self.console_log_search.set("")
        self._console_log_render()

    def _console_log_follow_changed(self):
        job = getattr(self, "_console_log_job", None)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
            self._console_log_job = None
        if self.console_log_follow.get():
            self._console_log_tick()

    def _console_log_tick(self):
        self._console_log_job = None
        if not self.console_log_follow.get() or not _window_alive(self):
            return
        try:
            if (getattr(self, "_active_page", "") == "Console"
                    and self.console_tabs.get() == tr("Logy botov")):
                self._console_log_render(follow=True)
        except Exception:
            pass
        self._console_log_job = self.after(1000, self._console_log_tick)

    def _console_log_export(self):
        bot = self._console_log_bot()
        if bot is None:
            messagebox.showinfo(tr("Exportovať log"), tr("Žiadny bot na výber."))
            return
        safe_name = re.sub(r'[<>:"/\\|?*]', "_", bot.name)
        path = filedialog.asksaveasfilename(
            parent=self, title=tr("Exportovať log"), defaultextension=".log",
            initialfile=f"{safe_name}-{time.strftime('%Y%m%d-%H%M')}.log",
            filetypes=[("LOG", "*.log"), (tr("Všetky súbory"), "*.*")])
        if not path:
            return
        try:
            text = self.console_log_output.get("1.0", "end-1c")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            messagebox.showinfo(tr("Exportovať log"),
                                tr("Log uložený do {path}", path=path))
        except Exception as e:
            messagebox.showerror(tr("Chyba"), tr("Export zlyhal: {e}", e=e))

    def _console_history_prev(self, event=None):
        if not self.console_history:
            return "break"
        self.console_history_index = max(0, self.console_history_index - 1)
        self.console_input.delete(0, "end")
        self.console_input.insert(0, self.console_history[self.console_history_index])
        return "break"

    def _console_history_next(self, event=None):
        if not self.console_history:
            return "break"
        self.console_history_index = min(len(self.console_history),
                                         self.console_history_index + 1)
        self.console_input.delete(0, "end")
        if self.console_history_index < len(self.console_history):
            self.console_input.insert(0, self.console_history[self.console_history_index])
        return "break"

    def console_print(self, text, color=TEXT_MAIN):
        self.console_output.configure(state="normal")
        self.console_output.insert("end", text + "\n")
        self.console_output.see("end")
        self.console_output.configure(state="disabled")

    @staticmethod
    def _decode_console(data: bytes) -> str:
        if not data:
            return ""
        encodings = ["utf-8", locale.getpreferredencoding(False), "cp852", "cp1250"]
        for enc in encodings:
            try:
                return data.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue
        return data.decode("utf-8", "replace")

    def run_console(self, cmd):
        if not cmd:
            return

        if cmd == "__CLEAR__":
            self.console_output.configure(state="normal")
            self.console_output.delete("1.0", "end")
            self.console_output.configure(state="disabled")
            self.console_print("Dexner BotForge Console", ACCENT)
            self.console_print("-" * 60, TEXT_DIM)
            return

        self.console_history.append(cmd)
        self.console_history_index = len(self.console_history)
        if _is_dangerous_command(cmd):
            if not messagebox.askyesno(
                    tr("Nebezpečný príkaz"),
                    tr("Tento príkaz môže zmazať alebo poškodiť súbory:\n\n"
                       "{cmd}\n\nNaozaj ho spustiť?", cmd=cmd)):
                return
        self.console_input.delete(0, "end")
        self.console_print(f"\n> {cmd}", ACCENT)

        def run():
            try:
                result = subprocess.run(
                    # Zámerný terminál: príkaz zadáva používateľ.
                    cmd, shell=True,  # nosec B602
                    capture_output=True, text=False, timeout=60,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                )
                out = self._decode_console(result.stdout)
                err = self._decode_console(result.stderr)
                if out:
                    self._ui_call(lambda t=out: self.console_print(t, TEXT_MAIN))
                if err:
                    self._ui_call(lambda t=err: self.console_print(t, ERROR_RED))
                if result.returncode == 0:
                    self._ui_call(lambda: self.console_print(
                        tr("[OK] Hotovo (exit code: 0)"), SUCCESS_GREEN))
                else:
                    self._ui_call(lambda: self.console_print(
                        tr("[CHYBA] exit code: {code}", code=result.returncode),
                        ERROR_RED))
            except subprocess.TimeoutExpired:
                self._ui_call(lambda: self.console_print(
                    tr("[!] Príkaz trval príliš dlho."), ERROR_RED))
            except Exception as e:
                self._ui_call(lambda: self.console_print(
                    tr("[!] Chyba: {e}", e=e), ERROR_RED))

        threading.Thread(target=run, daemon=True).start()

    # ---------- MONITOR PAGE ----------
    def create_monitor_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Monitor"] = page

        def header_action(parent):
            ctk.CTkButton(parent, text=tr("↻  Obnoviť"), width=100, height=32,
                          fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10), corner_radius=8,
                          command=self.refresh_monitor_bots).pack(side="right", pady=4)

        page_header(page, tr("Monitor botov"),
                    tr("Čo si tvoji boti berú zo systému — CPU, RAM, disk a ich limity."),
                    icon="📊", action=header_action)

        summary = ctk.CTkFrame(page, fg_color="transparent")
        summary.pack(fill="x", padx=32, pady=(0, 12))
        self.monitor_summary_labels = {}
        for key, title, color in [
            ("online", tr("BOTI ONLINE"), SUCCESS_GREEN),
            ("cpu", tr("CPU BOTOV"), "#ff8a8a"),
            ("ram", tr("RAM BOTOV"), ACCENT),
            ("disk", tr("DISK BOTOV"), WARNING),
        ]:
            c = ctk.CTkFrame(summary, fg_color=BG_CARD, corner_radius=RADIUS,
                             border_width=1, border_color=BORDER_SOFT)
            c.pack(side="left", expand=True, fill="x", padx=5)
            ctk.CTkLabel(c, text=title, font=mono(8, "bold"),
                         text_color=TEXT_FAINT, anchor="w").pack(
                fill="x", padx=16, pady=(12, 0))
            value = ctk.CTkLabel(c, text="—", font=font(20, "bold"),
                                 text_color=color, anchor="w")
            value.pack(fill="x", padx=16, pady=(2, 12))
            self.monitor_summary_labels[key] = value

        self.monitor_bots_frame = ctk.CTkScrollableFrame(
            page, fg_color=BG_DARK, corner_radius=0)
        self.monitor_bots_frame.pack(fill="both", expand=True,
                                     padx=(24, 16), pady=(0, 8))

        ctk.CTkLabel(page, text=tr("Disk = veľkosť projektu bez node_modules/.venv/cache. "
                                  "Limity sa ukladajú per bot a ochrana sa aktivuje zaškrtnutím."),
                     font=font(9), text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=34, pady=(0, 14))

        self.monitor_bot_widgets = {}
        self.monitor_limit_vars = {}
        self._monitor_queue = queue.Queue()
        self._monitor_stats_busy = False
        self.refresh_monitor_bots()
        self.after(400, lambda: self._monitor_bots_tick(self._ui_gen))

    def refresh_monitor_bots(self):
        frame = getattr(self, "monitor_bots_frame", None)
        if frame is None:
            return

        for widget in frame.winfo_children():
            widget.destroy()
        self.monitor_bot_widgets.clear()
        self.monitor_limit_vars.clear()

        bots = self.process_manager.get_all() if self.process_manager else []
        if not bots:
            ctk.CTkLabel(frame,
                         text=tr("📭  Zatiaľ žiadni boti\n\nPridaj bota v Runneri a jeho zdroje sa zjavia tu."),
                         font=font(12), text_color=TEXT_DIM,
                         justify="center").pack(pady=60)
            return

        for bot in bots:
            self._create_monitor_bot_card(bot)

    def _create_monitor_bot_card(self, bot):
        card = ctk.CTkFrame(self.monitor_bots_frame, fg_color=BG_CARD,
                            corner_radius=RADIUS, border_width=1,
                            border_color=BORDER_SOFT)
        card.pack(fill="x", padx=8, pady=7)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(12, 4))

        dot = ctk.CTkLabel(top, text="●", font=font(13), text_color=TEXT_FAINT)
        dot.pack(side="left", padx=(0, 7))
        ctk.CTkLabel(top, text=bot.name, font=font(14, "bold"),
                     text_color=TEXT_MAIN).pack(side="left")

        status = ctk.CTkLabel(top, text=tr("ZASTAVENÝ"), font=font(8, "bold"),
                              text_color=TEXT_DIM)
        status.pack(side="left", padx=(9, 0))

        restarts = ctk.CTkLabel(top, text="↻ 0", font=mono(9),
                                text_color=TEXT_FAINT)
        restarts.pack(side="right", padx=(10, 0))
        uptime = ctk.CTkLabel(top, text="—", font=mono(9), text_color=WARNING)
        uptime.pack(side="right", padx=(10, 0))

        metrics = ctk.CTkFrame(card, fg_color=BG_INPUT, corner_radius=RADIUS_SM)
        metrics.pack(fill="x", padx=18, pady=(4, 8))

        labels = {}
        bars = {}
        for col, (key, title, color) in enumerate([
            ("cpu", "CPU", "#ff8a8a"),
            ("ram", "RAM", ACCENT),
            ("disk", "DISK", WARNING),
        ]):
            cell = ctk.CTkFrame(metrics, fg_color="transparent")
            cell.grid(row=0, column=col, sticky="nsew", padx=10, pady=8)
            metrics.grid_columnconfigure(col, weight=1)

            ctk.CTkLabel(cell, text=title, font=font(8, "bold"),
                         text_color=TEXT_FAINT, anchor="w").pack(fill="x")
            value = ctk.CTkLabel(cell, text="0", font=mono(13, "bold"),
                                 text_color=color, anchor="w")
            value.pack(anchor="w", pady=(1, 0))
            sub = ctk.CTkLabel(cell, text="", font=font(8),
                               text_color=TEXT_FAINT, anchor="w")
            sub.pack(fill="x")
            bar = ctk.CTkProgressBar(cell, height=4, corner_radius=2,
                                     fg_color=BG_PANEL, progress_color=color)
            bar.set(0)
            bar.pack(fill="x", pady=(5, 0))
            labels[key] = (value, sub)
            bars[key] = bar

        limits = ctk.CTkFrame(card, fg_color="transparent")
        limits.pack(fill="x", padx=18, pady=(0, 4))

        head = ctk.CTkFrame(limits, fg_color="transparent")
        head.pack(fill="x", pady=(0, 3))

        enabled = ctk.BooleanVar(value=bot.limit_enabled)
        ctk.CTkCheckBox(head, text=tr("Obmedzovať zdroje"), variable=enabled,
                        font=font(10), checkbox_width=17, checkbox_height=17,
                        corner_radius=5, border_width=2, fg_color=ACCENT,
                        hover_color=ACCENT_HOVER, checkmark_color=BG_DARK,
                        text_color=TEXT_MAIN, border_color=BORDER).pack(side="left")

        action_var = ctk.StringVar(
            value=tr("Zastaviť") if bot.limit_action == "stop" else tr("Upozorniť"))
        ctk.CTkOptionMenu(head, variable=action_var, width=105, height=26,
                          values=[tr("Zastaviť"), tr("Upozorniť")],
                          fg_color=BG_INPUT, button_color=BG_INPUT,
                          button_hover_color=BG_CARD_HOVER,
                          text_color=TEXT_MAIN, font=font(10),
                          dropdown_font=font(10),
                          dropdown_fg_color=BG_CARD,
                          dropdown_text_color=TEXT_MAIN).pack(side="right")

        cpu_var = ctk.IntVar(value=bot.limits["cpu"])
        ram_var = ctk.IntVar(value=bot.limits["ram_mb"])
        disk_var = ctk.IntVar(value=bot.limits["disk_mb"])

        for label, var, low, high, step, suffix in [
            (tr("CPU limit"), cpu_var, 5, 100, 95, " %"),
            (tr("RAM limit"), ram_var, 64, 8192, 127, " MB"),
            (tr("Disk limit"), disk_var, 128, 16384, 127, " MB"),
        ]:
            row = ctk.CTkFrame(limits, fg_color="transparent")
            row.pack(fill="x", pady=1)
            ctk.CTkLabel(row, text=label, width=70, anchor="w",
                         font=font(9), text_color=TEXT_DIM).pack(side="left")
            value_label = ctk.CTkLabel(row, text=f"{var.get()}{suffix}",
                                       width=78, anchor="e", font=mono(9),
                                       text_color=TEXT_MAIN)
            value_label.pack(side="right")
            ctk.CTkSlider(
                row, from_=low, to=high, number_of_steps=step,
                variable=var, height=14, fg_color=BG_INPUT,
                progress_color=ACCENT, button_color=ACCENT,
                button_hover_color=ACCENT_HOVER,
                command=lambda v, lab=value_label, s=suffix:
                    lab.configure(text=f"{int(float(v))}{s}"),
            ).pack(side="left", fill="x", expand=True, padx=8)

        foot = ctk.CTkFrame(limits, fg_color="transparent")
        foot.pack(fill="x", pady=(4, 0))

        save_state = ctk.CTkLabel(foot, text="", font=font(9),
                                  text_color=SUCCESS_GREEN)
        save_state.pack(side="left")

        def save_limits():
            action = "stop" if action_var.get() == tr("Zastaviť") else "warn"
            bot.update_limits(
                enabled=enabled.get(), cpu=cpu_var.get(),
                ram_mb=ram_var.get(), disk_mb=disk_var.get(),
                action=action,
            )
            if self.process_manager:
                self.process_manager.save_bots()
            save_state.configure(text=tr("Uložené"))
            card.after(2500, lambda: save_state.configure(text=""))

        ctk.CTkButton(foot, text=tr("Uložiť limity"), width=108, height=28,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(10, "bold"),
                      corner_radius=8, command=save_limits).pack(side="right")

        self.monitor_bot_widgets[bot.name] = {
            "card": card, "dot": dot, "status": status,
            "uptime": uptime, "restarts": restarts,
            "labels": labels, "bars": bars,
        }
        self.monitor_limit_vars[bot.name] = {
            "enabled": enabled, "cpu": cpu_var,
            "ram": ram_var, "disk": disk_var, "action": action_var,
        }

    def _monitor_bots_tick(self, gen=None):
        gen = self._ui_gen if gen is None else gen
        if gen != getattr(self, "_ui_gen", 0):
            return
        try:
            if ("Monitor" in self.pages
                    and self.pages["Monitor"].winfo_ismapped()
                    and self.process_manager
                    and not self._monitor_stats_busy):
                self._monitor_stats_busy = True
                threading.Thread(target=self._collect_monitor_stats,
                                 daemon=True).start()

            while True:
                try:
                    data = self._monitor_queue.get_nowait()
                except queue.Empty:
                    break
                self._apply_monitor_stats(data)
        except Exception as e:
            log_exception(e, "monitor bots")

        try:
            self.after(1000, lambda: self._monitor_bots_tick(gen))
        except Exception:
            pass

    def _collect_monitor_stats(self):
        try:
            data = {}
            for bot in self.process_manager.get_all():
                try:
                    data[bot.name] = bot.get_stats()
                except Exception:
                    continue
            self._monitor_queue.put(data)
        finally:
            self._monitor_stats_busy = False

    def _apply_monitor_stats(self, data):
        total_cpu = 0.0
        total_ram = 0.0
        total_disk = 0.0
        online = 0

        for name, stats in data.items():
            total_cpu += stats.get("cpu", 0)
            total_ram += stats.get("ram_mb", 0)
            total_disk += stats.get("disk_mb", 0)
            if stats.get("running"):
                online += 1

            widgets = self.monitor_bot_widgets.get(name)
            if not widgets:
                continue

            try:
                running = stats.get("running")
                widgets["status"].configure(
                    text=tr("BEŽÍ") if running else tr("ZASTAVENÝ"),
                    text_color=SUCCESS_GREEN if running else TEXT_DIM)
                widgets["dot"].configure(
                    text_color=SUCCESS_GREEN if running else TEXT_FAINT)
                widgets["uptime"].configure(text=stats.get("uptime", "—"))
                widgets["restarts"].configure(text=f"↻ {stats.get('restarts', 0)}")

                limits = stats.get("limits", {})
                over = stats.get("over", {})
                values = {
                    "cpu": f"{stats.get('cpu', 0)} %",
                    "ram": f"{stats.get('ram_mb', 0):.0f} MB",
                    "disk": f"{stats.get('disk_mb', 0):.0f} MB",
                }
                subs = {
                    "cpu": tr("limit {value} %", value=limits.get('cpu', 0)),
                    "ram": tr("limit {value} MB", value=limits.get('ram_mb', 0)),
                    "disk": (f"R {stats.get('disk_read_mbps', 0):.2f} / "
                             f"W {stats.get('disk_write_mbps', 0):.2f} MB/s"),
                }
                ratios = {
                    "cpu": stats.get("cpu", 0) / max(1, limits.get("cpu", 100)),
                    "ram": stats.get("ram_mb", 0) / max(1, limits.get("ram_mb", 512)),
                    "disk": stats.get("disk_mb", 0) / max(1, limits.get("disk_mb", 2048)),
                }

                for key in ("cpu", "ram", "disk"):
                    label, sub = widgets["labels"][key]
                    label.configure(text=values[key])
                    sub.configure(text=subs[key])
                    color = ERROR_RED if over.get(key) else (
                        "#ff8a8a" if key == "cpu" else
                        ACCENT if key == "ram" else WARNING)
                    label.configure(text_color=color)
                    widgets["bars"][key].configure(progress_color=color)
                    animate_progress(widgets["bars"][key],
                                     min(1.0, ratios[key]))

                widgets["card"].configure(
                    border_color=ERROR_RED if stats.get("limit_hit") else BORDER_SOFT)
            except Exception:
                continue

        try:
            self.monitor_summary_labels["online"].configure(
                text=f"{online} / {len(data)}")
            self.monitor_summary_labels["cpu"].configure(text=f"{total_cpu:.0f} %")
            self.monitor_summary_labels["ram"].configure(text=f"{total_ram:.0f} MB")
            self.monitor_summary_labels["disk"].configure(text=f"{total_disk:.0f} MB")
        except Exception:
            pass

    @staticmethod
    def _usage_color(percent):
        if percent >= 90:
            return ERROR_RED
        if percent >= 75:
            return WARNING
        return ACCENT

    def start_monitor(self):
        self._monitor_tick(self._ui_gen)

    def _monitor_tick(self, gen=None):
        """Systémové čísla v sidebaru (samotný Monitor je per-bot)."""
        gen = self._ui_gen if gen is None else gen
        if gen != getattr(self, "_ui_gen", 0):
            return
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage(os.path.abspath(os.sep))

            self.cpu_label.configure(text=f"CPU {cpu:.0f}%")
            self.ram_label.configure(text=f"RAM {ram.percent:.0f}%")
            self.disk_label.configure(text=f"Disk {disk.percent:.0f}%")

            if hasattr(self, "cpu_bar"):
                self.cpu_bar.configure(progress_color=self._usage_color(cpu))
                animate_progress(self.cpu_bar, max(0.0, min(cpu / 100.0, 1.0)))
        except Exception as e:
            log_exception(e, "monitor")

        try:
            self._poll_bot_events()
        except Exception as e:
            log_exception(e, "watchdog")

        try:
            self._scheduler_tick()
        except Exception as e:
            log_exception(e, "scheduler")

        try:
            self.after(1000, lambda: self._monitor_tick(gen))
        except Exception:
            pass

    # ---------- WATCHDOG NOTIFIKÁCIE ----------
    def _show_toast(self, title, message, kind="warning", timeout=9000):
        """Oznámenie v okne + bliknutie na taskbare (aj pri appke na pozadí)."""
        if not _window_alive(self):
            return
        old = self._toast
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass

        color = {"warning": WARNING, "error": ERROR_RED}.get(kind, ACCENT)
        box = ctk.CTkFrame(self.main_area, fg_color=BG_CARD,
                           corner_radius=RADIUS, border_width=1,
                           border_color=color)
        box.place(relx=1.0, rely=1.0, anchor="se", x=-26, y=-22)

        ctk.CTkLabel(box, text=title, font=font(11, "bold"), text_color=color,
                     anchor="w").pack(fill="x", padx=14, pady=(10, 0))
        ctk.CTkLabel(box, text=message, font=font(10), text_color=TEXT_MAIN,
                     anchor="w", justify="left", wraplength=330
                     ).pack(fill="x", padx=14, pady=(3, 12))

        box.lift()
        self._toast = box
        self._toast_info = {"title": title, "message": message,
                            "kind": kind,
                            "expires": time.time() + timeout / 1000.0}

        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.user32.FlashWindow(int(self.wm_frame(), 16), True)
            except Exception:
                pass

        def close():
            if self._toast is box:
                self._toast = None
                self._toast_info = None
                try:
                    box.destroy()
                except Exception:
                    pass

        try:
            box.after(timeout, close)
        except Exception:
            pass

    def _set_runner_alert(self, count):
        """Odznak Runnera; počet si drží aj stav, aby ho prestavba vrátila."""
        self._bot_alerts = int(count or 0)
        try:
            self.nav_buttons["Runner"].set_alert(count)
        except Exception:
            pass

    def _poll_bot_events(self):
        """Watchdog udalosti -> toast + odznak (beží aj na pozadí)."""
        if not self.process_manager:
            return
        try:
            events = self.process_manager.pop_events()
        except Exception as e:
            log_exception(e, "watchdog")
            return
        if not events:
            return

        self._bot_alerts += sum(1 for e in events
                                if e.get("kind") in ("crashed", "gaveup"))

        titles = {"crashed": (tr("Watchdog"), "warning"),
                  "gaveup": (tr("Watchdog zastavený"), "error"),
                  "restarted": (tr("Bot reštartovaný"), "info"),
                  "stopped": (tr("Bot zastavený"), "info")}
        last = events[-1]
        message = last.get("message", "")
        if len(events) > 1:
            message += "  " + tr("(+{count} ďalších udalostí)",
                                 count=len(events) - 1)
        title, kind = titles.get(last.get("kind"), (tr("Watchdog"), "warning"))
        self._show_toast(title, message, kind)
        if NOTIFY_AVAILABLE:
            self._notify_events(events)

        visible = ("Runner" in self.pages
                   and self.pages["Runner"].winfo_ismapped())
        if visible:
            self._bot_alerts = 0
            self.refresh_bots_list()
        self._set_runner_alert(0 if visible else self._bot_alerts)

    def _show_crash_dialog(self, bot):
        """Detail posledného pádu: čas, dôvod a koniec logu."""
        crash = bot.last_crash or {}
        if not crash:
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Posledný pád"))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 720, 560, self)

        ctk.CTkLabel(dialog, text="⚠  " + tr("Posledný pád"),
                     font=font(16, "bold"), text_color=WARNING,
                     anchor="w").pack(fill="x", padx=24, pady=(20, 2))
        ctk.CTkLabel(dialog, text=bot.name, font=font(11),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=24)

        info = (f"{tr('Čas')}: {crash.get('display', '')}   ·   "
                f"{tr('Dôvod')}: "
                f"{tr('Odpojenie') if crash.get('reason') == 'disconnect' else tr('Pád')}"
                f"   ·   {tr('Kód')}: "
                f"{crash.get('code') if crash.get('code') is not None else '—'}")
        ctk.CTkLabel(dialog, text=info, font=mono(9), text_color=TEXT_FAINT,
                     anchor="w", justify="left", wraplength=660
                     ).pack(fill="x", padx=24, pady=(6, 10))

        ctk.CTkLabel(dialog, text=tr("Koniec logu"), font=font(9, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=24)

        body = ctk.CTkTextbox(dialog, fg_color=BG_INPUT, border_width=1,
                              border_color=BORDER, font=mono(10), wrap="none")
        body.pack(fill="both", expand=True, padx=24, pady=(4, 12))
        body.insert("1.0", crash.get("tail") or tr("Log je prázdny."))
        body.configure(state="disabled")

        row = ctk.CTkFrame(dialog, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 18))

        hint = ctk.CTkLabel(row, text="", font=font(9),
                            text_color=SUCCESS_GREEN)
        hint.pack(side="left")

        def copy():
            try:
                self.clipboard_clear()
                self.clipboard_append(crash.get("tail") or "")
                hint.configure(text=tr("Skopírované do schránky."))
            except Exception:
                pass

        ctk.CTkButton(row, text=tr("Zavrieť"), height=34, width=100,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(11),
                      command=dialog.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(row, text=tr("Kopírovať"), height=34, width=120,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"),
                      command=copy).pack(side="right")

    # ---------- ADMIN PAGE ----------
    def create_admin_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Admin"] = page

        def header_action(parent):
            ctk.CTkButton(parent, text=tr("↻  Obnoviť"), width=100, height=32,
                          fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          corner_radius=8,
                          command=self.refresh_admin_data).pack(side="right", pady=4)
            if self.is_owner_user:
                ctk.CTkLabel(parent, text="  OWNER  ", fg_color=WARNING_BG,
                             corner_radius=8, height=24, font=font(9, "bold"),
                             text_color=WARNING).pack(side="right", padx=(0, 8), pady=6)

        page_header(page, tr("Admin Panel"),
                    tr("Spravuj používateľov, roly a prístupy."), icon="👥",
                    action=header_action)

        status_row = ctk.CTkFrame(page, fg_color="transparent")
        status_row.pack(fill="x", padx=32, pady=(0, 10))

        self.admin_status_dot = ctk.CTkLabel(status_row, text="●",
                                             font=font(10), text_color=TEXT_FAINT)
        self.admin_status_dot.pack(side="left")

        self.admin_status_label = ctk.CTkLabel(
            status_row, text="", font=font(10), text_color=TEXT_DIM,
            anchor="w", justify="left", wraplength=520)
        self.admin_status_label.pack(side="left", padx=(7, 0))

        self.admin_progress = ctk.CTkProgressBar(
            status_row, width=120, height=4, mode="indeterminate",
            fg_color=BG_INPUT, progress_color=ACCENT)

        self.admin_retry_btn = ctk.CTkButton(
            status_row, text=tr("Skúsiť znova"), width=110, height=26,
            fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
            border_width=1, border_color=BORDER,
            text_color=TEXT_MAIN, font=font(10),
            command=self.refresh_admin_data)

        self._admin_progress_shown = False
        self._admin_retry_shown = False

        warning_box = ctk.CTkFrame(page, fg_color=WARNING_BG, corner_radius=RADIUS_SM,
                                   border_width=1, border_color=WARNING_BORDER)
        warning_box.pack(fill="x", padx=32, pady=(0, 12))
        ctk.CTkLabel(
            warning_box,
            text=tr("Admin kľúč je na tomto počítači. Kto ho získa, má plnú "
                   "kontrolu nad Firebase."),
            font=font(9), text_color=WARNING, anchor="w", justify="left",
            wraplength=780).pack(fill="x", padx=14, pady=(8, 2))
        ctk.CTkLabel(
            warning_box,
            text=tr("Admin operácie chráň serverom (pozri cloud/README.md)."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=780).pack(fill="x", padx=14, pady=(0, 8))

        stats_frame = ctk.CTkFrame(page, fg_color="transparent")
        stats_frame.pack(fill="x", padx=32, pady=(0, 20))

        self.admin_stats_labels = {}
        for key, icon, color in [
            ("total_users", tr("👥 Používatelia"), ACCENT),
            ("active_users", tr("🟢 Aktívni"), SUCCESS_GREEN),
            ("disabled_users", tr("🔴 Banovaní"), ERROR_RED),
            ("total_admins", tr("👑 Admini"), WARNING),
        ]:
            c = ctk.CTkFrame(stats_frame, fg_color=BG_CARD, corner_radius=10, height=90)
            c.pack(side="left", expand=True, fill="x", padx=5)
            c.pack_propagate(False)
            ctk.CTkLabel(c, text=icon, font=("Segoe UI", 11),
                         text_color=TEXT_DIM).pack(anchor="w", padx=15, pady=(12, 3))
            val = ctk.CTkLabel(c, text="--", font=("Segoe UI", 20, "bold"),
                                text_color=color)
            val.pack(anchor="w", padx=15)
            self.admin_stats_labels[key] = val

        scroll = ctk.CTkScrollableFrame(page, fg_color=BG_DARK)
        scroll.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        ctk.CTkLabel(scroll, text=tr("👑 Admini"), font=("Segoe UI", 16, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=10, pady=(10, 5))

        admins_frame = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=10)
        admins_frame.pack(fill="x", padx=10, pady=(0, 20))

        self.admins_list_frame = ctk.CTkFrame(admins_frame, fg_color="transparent")
        self.admins_list_frame.pack(fill="x", padx=15, pady=10)

        ctk.CTkButton(admins_frame, text=tr("➕ Pridať admina"), fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, text_color=BG_DARK,
                      font=("Segoe UI", 12, "bold"), height=38,
                      command=self.add_admin_dialog).pack(fill="x", padx=15, pady=(0, 15))

        ctk.CTkLabel(scroll, text=tr("👥 Používatelia"), font=("Segoe UI", 16, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=10, pady=(10, 5))

        users_frame = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=10)
        users_frame.pack(fill="x", padx=10, pady=(0, 10))

        self.users_list_frame = ctk.CTkFrame(users_frame, fg_color="transparent")
        self.users_list_frame.pack(fill="x", padx=15, pady=15)

        self._admin_roles = {}
        self.after(100, self.refresh_admin_data)

    def refresh_admin_data(self):
        if not admin_module.available():
            self._admin_set_error(tr("Admin modul nie je dostupný."))
            return
        if getattr(self, "_admin_busy", False):
            return

        self._admin_busy = True
        self._admin_seq = getattr(self, "_admin_seq", 0) + 1
        seq = self._admin_seq

        # Worker zapisuje do lokálneho dictu; novší refresh staré výsledky ignoruje.
        results = {}
        self._admin_results = results
        self._admin_deadline = time.time() + 15
        self._admin_set_loading()

        def worker(key, fn):
            try:
                ok, data, error = fn()
            except Exception as e:
                ok, data, error = False, None, admin_module.friendly_error(e)
            results[key] = (ok, data, error)

        threading.Thread(
            target=worker, args=("admins", admin_module.list_admins_result),
            daemon=True).start()
        threading.Thread(
            target=worker, args=("users", admin_module.list_users_result),
            daemon=True).start()

        self.after(80, lambda: self._poll_admin_data(seq))

    def _poll_admin_data(self, seq):
        if seq != getattr(self, "_admin_seq", 0):
            return

        results = getattr(self, "_admin_results", {})
        needed = {"admins", "users"}
        timed_out = time.time() > getattr(self, "_admin_deadline", 0)
        if not needed.issubset(results) and not timed_out:
            self.after(100, lambda: self._poll_admin_data(seq))
            return

        self._admin_busy = False
        errors = []
        parsed = {}

        for key in ("admins", "users"):
            ok, data, error = results.get(
                key, (False, None,
                       tr("Firestore neodpovedá (timeout). Skontroluj internet.")))
            if ok:
                parsed[key] = data
                continue

            message = error or tr("Firestore neodpovedal.")
            errors.append(message)
            frame = self.admins_list_frame if key == "admins" else self.users_list_frame
            self._render_admin_error(frame, message)

        admins = parsed.get("admins")
        users = parsed.get("users")

        if admins is not None:
            self._admin_roles = {
                str(a.get("email", "")).lower(): (a.get("role") or "admin")
                for a in admins if a.get("email")
            }
            self.render_admins(admins)
        if users is not None:
            self.render_users(users)

        stats = {}
        if users is not None:
            stats["total_users"] = len(users)
            stats["active_users"] = sum(1 for u in users if not u.get("disabled"))
            stats["disabled_users"] = sum(1 for u in users if u.get("disabled"))
        if admins is not None:
            stats["total_admins"] = len(admins)
        self.update_admin_stats(stats)

        if errors:
            unique = []
            for message in errors:
                if message not in unique:
                    unique.append(message)
            text = unique[0]
            if len(unique) > 1:
                text += tr("  (+{count} ďalšia chyba)", count=len(unique) - 1)
            self._admin_set_error(text)
        else:
            self._admin_set_loaded()

    def _admin_set_loading(self):
        try:
            self.admin_status_dot.configure(text_color=ACCENT)
            self.admin_status_label.configure(text=tr("Načítavam admin dáta…"),
                                              text_color=TEXT_DIM)
            self.admin_retry_btn.pack_forget()
            self._admin_retry_shown = False
            if not self._admin_progress_shown:
                self.admin_progress.pack(side="right", padx=(0, 10))
                self._admin_progress_shown = True
            self.admin_progress.start()
        except Exception:
            pass

    def _admin_set_error(self, message):
        try:
            self.admin_progress.stop()
            if self._admin_progress_shown:
                self.admin_progress.pack_forget()
                self._admin_progress_shown = False

            self.admin_status_dot.configure(text_color=ERROR_RED)
            self.admin_status_label.configure(text=f"⚠  {message}",
                                              text_color=ERROR_RED)
            if not self._admin_retry_shown:
                self.admin_retry_btn.pack(side="right")
                self._admin_retry_shown = True
        except Exception:
            pass

    def _admin_set_loaded(self):
        try:
            self.admin_progress.stop()
            if self._admin_progress_shown:
                self.admin_progress.pack_forget()
                self._admin_progress_shown = False

            self.admin_retry_btn.pack_forget()
            self._admin_retry_shown = False
            self.admin_status_dot.configure(text_color=SUCCESS_GREEN)
            self.admin_status_label.configure(text=tr("Dáta sú aktuálne."),
                                              text_color=SUCCESS_GREEN)
        except Exception:
            pass

    def _render_admin_error(self, frame, message):
        for widget in frame.winfo_children():
            widget.destroy()
        ctk.CTkLabel(frame, text=f"⚠  {message}", font=font(10),
                     text_color=ERROR_RED, anchor="w", justify="left",
                     wraplength=620).pack(fill="x", pady=8)

    def update_admin_stats(self, stats):
        for key, label in self.admin_stats_labels.items():
            if key in stats:
                label.configure(text=str(stats[key]))
            else:
                label.configure(text="--")

    def render_admins(self, admins):
        for widget in self.admins_list_frame.winfo_children():
            widget.destroy()

        if not admins:
            ctk.CTkLabel(self.admins_list_frame, text=tr("(žiadni admini)"),
                         font=("Segoe UI", 11), text_color=TEXT_DIM).pack(pady=10)
            return

        for a in admins:
            email = a.get("email", "?")
            role = a.get("role", "admin")

            row = ctk.CTkFrame(self.admins_list_frame, fg_color="transparent")
            row.pack(fill="x", pady=4)

            ctk.CTkLabel(row, text=f"📧 {email}", font=("Consolas", 11),
                         text_color=TEXT_MAIN, anchor="w").pack(side="left")

            if role == "owner":
                ctk.CTkLabel(row, text="👑 OWNER", font=("Segoe UI", 10, "bold"),
                             text_color=WARNING).pack(side="left", padx=(15, 0))
            else:
                ctk.CTkLabel(row, text="🛡️ ADMIN", font=("Segoe UI", 10, "bold"),
                             text_color=ACCENT).pack(side="left", padx=(15, 0))

            if role != "owner" and email.lower() != self.user_email.lower():
                ctk.CTkButton(row, text="🗑️", width=35, height=28,
                              fg_color=BG_PANEL, hover_color=DANGER_HOVER,
                              text_color=TEXT_MAIN, font=("Segoe UI", 12),
                              command=lambda e=email: self.do_remove_admin(e)).pack(side="right")

    def render_users(self, users):
        for widget in self.users_list_frame.winfo_children():
            widget.destroy()

        if not users:
            ctk.CTkLabel(self.users_list_frame, text=tr("(žiadni používatelia)"),
                         font=("Segoe UI", 11), text_color=TEXT_DIM).pack(pady=10)
            return

        for u in users:
            email = u.get("email", "?")
            uid = u.get("uid", "")
            disabled = u.get("disabled", False)
            is_self = bool(email) and email.lower() == (self.user_email or "").strip().lower()
            role = (getattr(self, "_admin_roles", {}) or {}).get(email.lower(), "")
            is_admin = bool(role)
            protected = is_self or is_admin

            row = ctk.CTkFrame(self.users_list_frame, fg_color=BG_PANEL, corner_radius=8)
            row.pack(fill="x", pady=4)

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, padx=12, pady=8)

            label = f"📧 {email}"
            if is_self:
                label += f"   {tr('(ty)')}"
            if role == "owner":
                label += "   👑 OWNER"
            elif is_admin:
                label += "   🛡️ ADMIN"
            ctk.CTkLabel(info, text=label, font=("Consolas", 11),
                         text_color=TEXT_MAIN, anchor="w").pack(anchor="w")

            status = tr("🔴 ZABANOVANÝ") if disabled else tr("🟢 AKTÍVNY")
            status_color = ERROR_RED if disabled else SUCCESS_GREEN
            ctk.CTkLabel(info, text=status, font=("Segoe UI", 9),
                         text_color=status_color, anchor="w").pack(anchor="w")

            btns = ctk.CTkFrame(row, fg_color="transparent")
            btns.pack(side="right", padx=10)

            if disabled and not is_self:
                ctk.CTkButton(btns, text=tr("✅ Unban"), width=80, height=30,
                              fg_color=SUCCESS_GREEN, hover_color=SUCCESS_HOVER,
                              text_color=BG_DARK, font=("Segoe UI", 10, "bold"),
                              command=lambda u=uid: self.do_enable_user(u)).pack(side="left", padx=2)
            elif not disabled and not protected:
                ctk.CTkButton(btns, text=tr("🚫 Ban"), width=80, height=30,
                              fg_color=WARNING, hover_color=WARNING_HOVER,
                              text_color=BG_DARK, font=("Segoe UI", 10, "bold"),
                              command=lambda u=uid: self.do_disable_user(u)).pack(side="left", padx=2)

            ctk.CTkButton(btns, text="📧", width=35, height=30,
                          fg_color=BG_CARD, hover_color=BG_DARK,
                          text_color=TEXT_MAIN, font=("Segoe UI", 12),
                          command=lambda e=email: self.do_reset_password(e)).pack(side="left", padx=2)

            if not protected:
                ctk.CTkButton(btns, text="🗑️", width=35, height=30,
                              fg_color=BG_CARD, hover_color=DANGER_HOVER,
                              text_color=TEXT_MAIN, font=("Segoe UI", 12),
                              command=lambda u=uid, e=email: self.do_delete_user(u, e)).pack(side="left", padx=2)

    def add_admin_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Pridať admina"))
        dialog.geometry("450x280")
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()

        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - 225
        y = (dialog.winfo_screenheight() // 2) - 140
        dialog.geometry(f"450x280+{x}+{y}")

        ctk.CTkLabel(dialog, text="👑 " + tr("Pridať admina"), font=("Segoe UI", 18, "bold"),
                     text_color=TEXT_MAIN).pack(pady=(25, 15))

        ctk.CTkLabel(dialog, text=tr("Email používateľa:"), font=("Segoe UI", 12),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=40, pady=(5, 3))

        email_entry = ctk.CTkEntry(dialog, height=40, fg_color=BG_PANEL,
                                     border_color=ACCENT, text_color=TEXT_MAIN,
                                     placeholder_text="email@gmail.com",
                                     font=("Segoe UI", 12))
        email_entry.pack(fill="x", padx=40, pady=(0, 15))

        role_var = ctk.StringVar(value="admin")
        role_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        role_frame.pack(fill="x", padx=40, pady=(0, 15))

        ctk.CTkLabel(role_frame, text=tr("Rola:"), font=("Segoe UI", 11),
                     text_color=TEXT_DIM).pack(side="left", padx=(0, 10))
        ctk.CTkRadioButton(role_frame, text="🛡️ Admin", variable=role_var,
                            value="admin", fg_color=ACCENT,
                            text_color=TEXT_MAIN).pack(side="left", padx=5)
        ctk.CTkRadioButton(role_frame, text="👑 Owner", variable=role_var,
                            value="owner", fg_color=WARNING,
                            text_color=TEXT_MAIN).pack(side="left", padx=5)

        def do_add():
            email = email_entry.get().strip()
            role = role_var.get()
            if not email:
                messagebox.showerror(tr("Chyba"), tr("Zadaj email!"))
                return
            try:
                ok, msg = admin_module.add_admin(email, role=role)
                if ok:
                    messagebox.showinfo("OK", msg)
                    dialog.destroy()
                    self.refresh_admin_data()
                else:
                    messagebox.showerror(tr("Chyba"), msg)
            except Exception as e:
                messagebox.showerror(tr("Chyba"), str(e))

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(fill="x", padx=40, pady=(5, 20))

        ctk.CTkButton(btn_frame, text=tr("➕ Pridať"), fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, text_color=BG_DARK,
                      font=("Segoe UI", 12, "bold"), height=40,
                      command=do_add).pack(side="left", fill="x", expand=True, padx=(0, 5))

        ctk.CTkButton(btn_frame, text=tr("Zrušiť"), fg_color=BG_CARD,
                      hover_color=BG_PANEL, text_color=TEXT_MAIN,
                      font=("Segoe UI", 12), height=40,
                      command=dialog.destroy).pack(side="right", padx=(5, 0))

    def do_remove_admin(self, email):
        if not messagebox.askyesno(tr("Odobrať admina"),
                                   tr("Naozaj odobrať admina {email}?", email=email)):
            return
        try:
            ok, msg = admin_module.remove_admin(email, by_email=self.user_email)
            if ok:
                messagebox.showinfo("OK", msg)
                self.refresh_admin_data()
            else:
                messagebox.showerror(tr("Chyba"), msg)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e))

    def do_disable_user(self, uid):
        if not messagebox.askyesno(tr("🚫 Ban"), tr("Naozaj zabanovať tohto používateľa?")):
            return
        try:
            ok, msg = admin_module.disable_user(uid, by_email=self.user_email)
            if ok:
                messagebox.showinfo("OK", msg)
                self.refresh_admin_data()
            else:
                messagebox.showerror(tr("Chyba"), msg)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e))

    def do_enable_user(self, uid):
        try:
            ok, msg = admin_module.enable_user(uid)
            if ok:
                messagebox.showinfo("OK", msg)
                self.refresh_admin_data()
            else:
                messagebox.showerror(tr("Chyba"), msg)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e))

    def do_delete_user(self, uid, email):
        if not messagebox.askyesno(
                tr("Zmazať používateľa"),
                tr("Naozaj zmazať účet {email}?\n\nTáto akcia sa nedá vrátiť!", email=email)):
            return
        try:
            ok, msg = admin_module.delete_user(uid, by_email=self.user_email)
            if ok:
                messagebox.showinfo("OK", msg)
                self.refresh_admin_data()
            else:
                messagebox.showerror(tr("Chyba"), msg)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e))

    def do_reset_password(self, email):
        try:
            ok, msg = admin_module.send_reset_email(email)
            if ok:
                messagebox.showinfo("OK", msg)
            else:
                messagebox.showerror(tr("Chyba"), msg)
        except Exception as e:
            messagebox.showerror(tr("Chyba"), str(e))

    # ---------- TICKETS PAGE ----------
    def create_tickets_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Tickets"] = page

        if self.offline_mode:
            self._build_offline_tickets(page)
            return

        page_header(page, tr("Tickety"),
                    tr("Napíš nám, ak niečo nefunguje alebo potrebuješ pomoc."),
                    icon="🎫")

        bar = ctk.CTkFrame(page, fg_color="transparent")
        bar.pack(fill="x", padx=(24, 16), pady=(0, 12))

        self.tickets_status = ctk.CTkLabel(bar, text="", font=font(10),
                                           text_color=TEXT_DIM)
        self.tickets_status.pack(side="left")

        ctk.CTkButton(bar, text=tr("➕  Nový ticket"), height=32, width=150,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"),
                      command=self.open_new_ticket_dialog).pack(side="right")

        filters = ctk.CTkFrame(page, fg_color="transparent")
        filters.pack(fill="x", padx=(24, 16), pady=(0, 8))

        self.tickets_scope = ctk.CTkSegmentedButton(
            filters, values=[tr("Moje tickety")],
            command=lambda _=None: self.refresh_tickets())
        self.tickets_scope.set(tr("Moje tickety"))
        self.tickets_scope.pack(side="left")

        self.tickets_filter = ctk.CTkOptionMenu(
            filters,
            values=[tr("Všetky stavy"), tr("Otvorený"),
                    tr("Odpovedané"), tr("Zavretý")],
            width=150, height=30, font=font(11),
            fg_color=BG_PANEL, button_color=BG_CARD,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_PANEL,
            command=lambda _=None: self.refresh_tickets())
        self.tickets_filter.set(tr("Všetky stavy"))
        self.tickets_filter.pack(side="left", padx=(10, 0))

        category_values = [tr("Všetky kategórie")]
        if TICKETS_AVAILABLE:
            category_values += [tickets.category_label(code)
                                for code in tickets.CATEGORIES]
        self.tickets_category = ctk.CTkOptionMenu(
            filters, values=category_values, width=170, height=30,
            font=font(11), fg_color=BG_PANEL, button_color=BG_CARD,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_PANEL,
            command=lambda _=None: self._apply_tickets_view())
        self.tickets_category.set(tr("Všetky kategórie"))
        self.tickets_category.pack(side="left", padx=(10, 0))

        self.tickets_sort = ctk.CTkOptionMenu(
            filters, values=[tr(_TICKET_SORT_KEYS[code])
                             for code in _TICKET_SORTS],
            width=190, height=30, font=font(11),
            fg_color=BG_PANEL, button_color=BG_CARD,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_PANEL,
            command=lambda _=None: self._apply_tickets_view())
        self.tickets_sort.set(tr(_TICKET_SORT_KEYS["newest"]))
        # Viditeľné len adminovi - zapína _tickets_enable_admin_view().

        self.tickets_counts = ctk.CTkFrame(page, fg_color="transparent")
        self.tickets_counts.pack(fill="x", padx=(24, 16), pady=(0, 8))

        self.tickets_list = ctk.CTkScrollableFrame(page, fg_color=BG_DARK,
                                                   corner_radius=0)
        self.tickets_list.pack(fill="both", expand=True,
                               padx=(24, 16), pady=(0, 20))

    def _build_offline_tickets(self, page):
        """Offline režim: tickety potrebujú server, vysvetli to namiesto chýb."""
        page_header(page, tr("Tickety"),
                    tr("Napíš nám, ak niečo nefunguje alebo potrebuješ pomoc."),
                    icon="🎫")
        card = ctk.CTkFrame(page, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        card.pack(fill="x", padx=24, pady=(0, 16))
        ctk.CTkLabel(card, text=tr("Tickety sú dostupné len online"),
                     font=font(13, "bold"), text_color=WARNING,
                     anchor="w").pack(fill="x", padx=18, pady=(16, 4))
        ctk.CTkLabel(
            card,
            text=tr("Si v offline režime, takže tickety, admin a cloudové "
                    "akcie sú vypnuté. Boty, kód a nastavenia fungujú ďalej."),
            font=font(10), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18)
        ctk.CTkButton(
            card, text=tr("Prihlásiť sa znova"), height=38,
            fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
            border_color=BORDER, text_color=TEXT_MAIN, font=font(10),
            corner_radius=RADIUS_SM, command=self._reconnect_online).pack(
            fill="x", padx=18, pady=(10, 16))

    def _reconnect_online(self):
        """Reštart appky, ktorý skúsi prihlásenie znova (koniec offline)."""
        args = [sys.executable]
        if not getattr(sys, "frozen", False):
            args += sys.argv
        try:
            subprocess.Popen(args)
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        os._exit(0)

    def _tickets_mark_seen(self):
        """Otvorenie ticketov zruší upozornenie na nové odpovede."""
        if self.offline_mode or not TICKETS_AVAILABLE:
            return
        try:
            save_setting("tickets_seen_at", tickets.now_iso())
            btn = self.nav_buttons.get("Tickets")
            if btn is not None:
                btn.set_alert(0)
        except Exception:
            pass

    def _update_tickets_alert(self):
        """Badge pri Ticketoch, keď od poslednej návštevy prišla odpoveď."""
        if self.offline_mode or not TICKETS_AVAILABLE:
            return
        try:
            seen = tickets.parse_iso(get_setting("tickets_seen_at", ""))
            unseen = tickets.unseen_replies(self._tickets_cached(),
                                            self.user_email, seen)
            btn = self.nav_buttons.get("Tickets")
            if btn is not None:
                btn.set_alert(len(unseen))
        except Exception:
            pass

    def _tickets_poll_seconds(self):
        """Nastavený interval kontroly v sekundách (0 = vypnuté)."""
        if not TICKETS_AVAILABLE:
            return 0
        return tickets.poll_interval_seconds(
            get_setting("tickets_poll_minutes", tickets.DEFAULT_POLL_MINUTES))

    def _tickets_foreground(self):
        """True len keď je okno viditeľné a appka má fokus (je v popredí)."""
        try:
            if self.state() in ("iconic", "withdrawn"):
                return False
            return self.focus_displayof() is not None
        except Exception:
            return False

    def _tickets_poll_due(self, seconds):
        if not seconds:
            return False
        last = getattr(self, "_tickets_last_poll", None)
        if last is None:        # ešte nikdy: prvú kontrolu pustíme hneď
            return True
        return (time.monotonic() - last) >= seconds

    def _tickets_poll_once(self):
        """Tichá kontrola nových odpovedí - len online, v popredí a po termine."""
        seconds = self._tickets_poll_seconds()
        if (not seconds or self.offline_mode
                or not hasattr(self, "_tickets_task")):
            return
        if not self._tickets_foreground() or not self._tickets_poll_due(seconds):
            return
        self._tickets_last_poll = time.monotonic()
        try:
            self._tickets_task(
                lambda: tickets.list_tickets(email=self.user_email),
                self._on_tickets_loaded, lambda _=None: None)
        except Exception:
            pass

    def _tickets_poll_tick(self):
        """Minútový budík: kontroluje, či už nastal čas a či je appka v popredí."""
        self._tickets_poll_once()
        if OUTBOX_AVAILABLE:
            self._flush_outbox(silent=True)
        try:
            self.after(30000, self._tickets_poll_tick)
        except Exception:
            pass

    def _tickets_focus_check(self, _event=None):
        """Návrat do popredia doplní kontrolu, ak už bol interval prekročený."""
        if self._tickets_poll_due(self._tickets_poll_seconds()):
            try:
                self.after(800, self._tickets_poll_once)
            except Exception:
                pass

    def _tickets_enable_admin_view(self):
        """Adminovi ponúkni aj pohľad na tickety všetkých používateľov."""
        if not self.is_admin_user:
            return
        self.tickets_scope.configure(values=[tr("Moje tickety"),
                                             tr("Všetky tickety")])
        self.tickets_scope.set(tr("Všetky tickety"))
        try:
            self.tickets_sort.pack(side="left", padx=(10, 0))
            self.tickets_sort.set(tr(_TICKET_SORT_KEYS["newest"]))
        except Exception:
            pass
        try:
            self._render_ticket_counts(self._tickets_cached())
        except Exception:
            pass

    def _tickets_set_status(self, text):
        try:
            self.tickets_status.configure(text=text, text_color=TEXT_DIM)
        except Exception:
            pass

    def _tickets_task(self, fn, on_done=None, on_error=None):
        """Spustí sieťovú operáciu na pozadí a výsledok vráti do UI vlákna."""
        if not TICKETS_AVAILABLE:
            messagebox.showerror(tr("Chyba"),
                                 tr("Ticket modul nie je dostupný."))
            return

        results = getattr(self, "_tickets_results", None)
        if results is None:
            results = self._tickets_results = {}
        job = getattr(self, "_tickets_job", 0) + 1
        self._tickets_job = job
        self._tickets_set_status(tr("Načítavam…"))

        def work():
            try:
                payload = ("ok", fn())
            except Exception as e:
                payload = ("err", str(e))
            # Výsledok staršej požiadavky už nikto nečíta - neukladáme ho.
            if job == self._tickets_job:
                results[job] = payload

        threading.Thread(target=work, daemon=True).start()
        deadline = time.time() + 25

        def poll():
            if job not in results:
                if time.time() <= deadline:
                    self.after(80, poll)
                    return
                # Po timeoute neskorý výsledok zahodíme, aby neostal vo fronte.
                if self._tickets_job == job:
                    self._tickets_job = job + 1
            kind, payload = results.pop(
                job, ("err",
                      tr("Firestore neodpovedá (timeout). Skontroluj internet.")))
            self._tickets_set_status("")
            if kind == "ok":
                if on_done:
                    on_done(payload)
            elif on_error:
                on_error(payload)
            else:
                messagebox.showerror(tr("Chyba"), payload)

        self.after(60, poll)

    def _tickets_status_filter(self):
        value = self.tickets_filter.get()
        for code in tickets.STATUSES:
            if tickets.status_label(code) == value:
                return code
        return None

    def _tickets_all_view(self):
        return (self.is_admin_user
                and self.tickets_scope.get() == tr("Všetky tickety"))

    def _tickets_category_filter(self):
        if not TICKETS_AVAILABLE:
            return None
        return tickets.category_from_label(self.tickets_category.get())

    def _tickets_sort_mode(self):
        menu = getattr(self, "tickets_sort", None)
        if menu is None:
            return "newest"
        value = menu.get()
        for code in _TICKET_SORTS:
            if tr(_TICKET_SORT_KEYS[code]) == value:
                return code
        return "newest"

    def _tickets_cached(self):
        return list(getattr(self, "_tickets_cache", None) or [])

    def refresh_tickets(self):
        # Kategoria sa filtruje lokalne, aby pocty sedeli s nacitanym zoznamom.
        status = self._tickets_status_filter()
        email = None if self._tickets_all_view() else self.user_email
        self._tickets_task(
            lambda: tickets.list_tickets(email=email, status=status),
            self._on_tickets_loaded)

    def _on_tickets_loaded(self, items):
        self._tickets_cache = list(items or [])
        self._render_ticket_counts(self._tickets_cache)
        self._apply_tickets_view()
        self._update_tickets_alert()

    def _apply_tickets_view(self):
        """Prekresli zoznam z nacitanych dat (bez dalsieho dotazu)."""
        items = self._tickets_cached()
        category = self._tickets_category_filter()
        if category:
            items = [item for item in items
                     if tickets.normalize_category(item.get("category"))
                     == category]
        self.render_tickets(self._sort_tickets(items))

    def _sort_tickets(self, items):
        mode = self._tickets_sort_mode()
        newest = sorted(items, key=lambda item: item.get("updated_at")
                        or _OLDEST_TIME, reverse=True)
        if mode == "oldest":
            return sorted(newest, key=lambda item: item.get("created_at")
                          or _OLDEST_TIME)
        if mode == "category":
            return sorted(newest, key=lambda item: tickets.CATEGORIES.index(
                tickets.normalize_category(item.get("category"))))
        if mode == "status":
            return sorted(newest, key=lambda item: _TICKET_STATUS_ORDER.get(
                item.get("status") or "open", 9))
        return newest

    def _render_ticket_counts(self, items):
        frame = getattr(self, "tickets_counts", None)
        if frame is None:
            return
        for widget in frame.winfo_children():
            widget.destroy()
        if not (getattr(self, "is_admin_user", False) and TICKETS_AVAILABLE):
            return

        counts = _count_tickets_by_category(items)
        chips = [(tr("Všetky kategórie"), counts["all"])]
        chips += [(tickets.category_label(code), counts[code])
                  for code in tickets.CATEGORIES]
        for label, count in chips:
            ctk.CTkLabel(frame, text=f"{label}  {count}", font=mono(9),
                         text_color=TEXT_DIM if count else TEXT_FAINT,
                         fg_color=BG_PANEL, corner_radius=6, height=22,
                         padx=8).pack(side="left", padx=(0, 6))

    def render_tickets(self, items):
        for widget in self.tickets_list.winfo_children():
            widget.destroy()

        if not items:
            ctk.CTkLabel(self.tickets_list,
                         text=tr("Žiadne tickety. Vytvor prvý."),
                         font=font(11), text_color=TEXT_DIM).pack(pady=30)
            return

        for item in items:
            card = ctk.CTkFrame(self.tickets_list, fg_color=BG_CARD,
                                corner_radius=RADIUS, border_width=1,
                                border_color=BORDER_SOFT)
            card.pack(fill="x", pady=6)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=16, pady=(12, 4))
            ctk.CTkLabel(top,
                         text="🎫 " + (item.get("subject") or tr("Bez predmetu")),
                         font=font(13, "bold"), text_color=TEXT_MAIN,
                         anchor="w").pack(side="left")

            ctk.CTkLabel(top, text=tickets.category_label(
                             item.get("category")).upper(),
                         font=mono(9), text_color=TEXT_FAINT,
                         fg_color=BG_PANEL, corner_radius=6, height=20,
                         padx=6).pack(side="left", padx=(10, 0))

            status = item.get("status") or "open"
            ctk.CTkLabel(top, text=tickets.status_label(status).upper(),
                         font=mono(9),
                         text_color=_TICKET_STATUS_COLORS.get(status, ACCENT)
                         ).pack(side="right")

            meta = tickets.format_time(item.get("updated_at"))
            if self.is_admin_user:
                meta = f"{item.get('user_email', '')}   ·   {meta}"
            ctk.CTkLabel(card, text=meta, font=mono(9), text_color=TEXT_FAINT,
                         anchor="w").pack(fill="x", padx=16)

            preview = (item.get("last_message") or "").replace("\n", " ").strip()
            if len(preview) > 120:
                preview = preview[:120] + "…"
            ctk.CTkLabel(card, text=preview, font=font(11), text_color=TEXT_DIM,
                         anchor="w", justify="left", wraplength=700
                         ).pack(fill="x", padx=16, pady=(4, 6))

            buttons = ctk.CTkFrame(card, fg_color="transparent")
            buttons.pack(fill="x", padx=16, pady=(0, 12))
            ctk.CTkButton(buttons, text=tr("Otvoriť ticket"), height=28,
                          width=130, fg_color=BG_PANEL,
                          hover_color=BG_CARD_HOVER, border_width=1,
                          border_color=BORDER, text_color=ACCENT,
                          font=font(10, "bold"),
                          command=lambda t=item.get("id"): self.open_ticket_dialog(t)
                          ).pack(side="left")
            ctk.CTkLabel(buttons, text=tr("{count} správ",
                                          count=int(item.get("message_count") or 0)),
                         font=mono(9), text_color=TEXT_FAINT
                         ).pack(side="right", pady=(6, 0))

    def open_new_ticket_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Nový ticket"))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 620, 610)

        ctk.CTkLabel(dialog, text="🎫 " + tr("Nový ticket"),
                     font=font(18, "bold"), text_color=TEXT_MAIN
                     ).pack(pady=(20, 4))
        ctk.CTkLabel(dialog,
                     text=tr("Napíš nám, ak niečo nefunguje alebo potrebuješ pomoc."),
                     font=font(11), text_color=TEXT_DIM).pack(pady=(0, 16))

        ctk.CTkLabel(dialog, text=tr("Kategória"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=28)
        category = ctk.CTkOptionMenu(
            dialog, values=[tickets.category_label(code)
                            for code in tickets.CATEGORIES],
            height=34, font=font(12), fg_color=BG_INPUT,
            button_color=BG_CARD, button_hover_color=BG_CARD_HOVER,
            text_color=TEXT_MAIN, dropdown_fg_color=BG_PANEL,
            dropdown_text_color=TEXT_MAIN)
        category.set(tickets.category_label(tickets.DEFAULT_CATEGORY))
        category.pack(fill="x", padx=28, pady=(4, 14))

        ctk.CTkLabel(dialog, text=tr("Predmet"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=28)
        subject = ctk.CTkEntry(dialog, height=36,
                               placeholder_text=tr("Krátky názov problému"),
                               fg_color=BG_INPUT, border_color=BORDER,
                               font=font(12))
        subject.pack(fill="x", padx=28, pady=(4, 14))

        ctk.CTkLabel(dialog, text=tr("Popis problému"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(fill="x", padx=28)
        body = ctk.CTkTextbox(dialog, height=180, fg_color=BG_INPUT,
                              border_width=1, border_color=BORDER,
                              font=font(12), wrap="word")
        body.pack(fill="both", expand=True, padx=28, pady=(4, 14))

        row = ctk.CTkFrame(dialog, fg_color="transparent")
        row.pack(fill="x", padx=28, pady=(0, 20))

        def submit():
            subject_value = subject.get().strip()
            category_value = (tickets.category_from_label(category.get())
                              or tickets.DEFAULT_CATEGORY)
            text = body.get("1.0", "end").strip()
            submit_btn.configure(state="disabled", text=tr("Odosielam…"))

            def done(_ticket_id):
                if not _window_alive(dialog):
                    return
                dialog.destroy()
                messagebox.showinfo(tr("Nový ticket"),
                                    tr("Ticket bol vytvorený."))
                self.refresh_tickets()

            def failed(message):
                if not _window_alive(dialog):
                    return
                submit_btn.configure(state="normal",
                                     text=tr("Vytvoriť ticket"))
                messagebox.showerror(tr("Chyba"), message)

            self._tickets_task(
                lambda: tickets.create_ticket(self.user_email, subject_value,
                                              text, category_value),
                done, failed)

        ctk.CTkButton(row, text=tr("Zrušiť"), height=36, width=100,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_DIM, font=font(11),
                      command=dialog.destroy).pack(side="right", padx=(8, 0))
        submit_btn = ctk.CTkButton(row, text=tr("Vytvoriť ticket"), height=36,
                                   width=160, fg_color=ACCENT,
                                   hover_color=ACCENT_HOVER,
                                   text_color=BG_DARK, font=font(11, "bold"),
                                   command=submit)
        submit_btn.pack(side="right")

    def open_ticket_dialog(self, ticket_id):
        if not ticket_id:
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Ticket"))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 760, 660)

        head = ctk.CTkFrame(dialog, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(18, 4))
        title = ctk.CTkLabel(head, text="🎫 " + tr("Načítavam…"),
                             font=font(16, "bold"), text_color=TEXT_MAIN,
                             anchor="w", justify="left", wraplength=600)
        title.pack(side="left", fill="x", expand=True)
        status_label = ctk.CTkLabel(head, text="", font=mono(9),
                                    text_color=TEXT_DIM)
        status_label.pack(side="right")

        meta = ctk.CTkLabel(dialog, text="", font=mono(9),
                            text_color=TEXT_FAINT, anchor="w")
        meta.pack(fill="x", padx=22, pady=(0, 10))

        messages_frame = ctk.CTkScrollableFrame(dialog, fg_color=BG_DARK,
                                                corner_radius=0)
        messages_frame.pack(fill="both", expand=True, padx=(22, 14),
                            pady=(0, 10))

        quick_row = None
        if QUICK_REPLIES_AVAILABLE and QUICK_AVAILABLE:
            quick_row = ctk.CTkFrame(dialog, fg_color="transparent")
            quick_row.pack(fill="x", padx=22, pady=(0, 4))

        reply_box = ctk.CTkTextbox(dialog, height=90, fg_color=BG_INPUT,
                                   border_width=1, border_color=BORDER,
                                   font=font(12), wrap="word")
        reply_box.pack(fill="x", padx=22, pady=(0, 8))

        def use_reply(text):
            reply_box.delete("1.0", "end")
            reply_box.insert("1.0", text)

        def save_reply():
            text = reply_box.get("1.0", "end").strip()
            if not text:
                messagebox.showwarning(tr("Rýchle odpovede"),
                                       tr("Napíš správu."), parent=dialog)
                return
            title = simpledialog.askstring(tr("Rýchle odpovede"),
                                           tr("Názov odpovede:"),
                                           parent=dialog)
            if title is None:
                return
            try:
                quick_replies.add(title, text)
            except Exception as e:
                messagebox.showerror(tr("Chyba"), str(e), parent=dialog)
                return
            reload_quick()

        def reload_quick():
            if quick_row is None:
                return
            for widget in quick_row.winfo_children():
                widget.destroy()
            for item in quick_replies.load()[:4]:
                ctk.CTkButton(quick_row, text=item["title"][:22], height=26,
                              width=118, fg_color=BG_PANEL,
                              hover_color=BG_CARD_HOVER, border_width=1,
                              border_color=BORDER, text_color=TEXT_DIM,
                              font=font(9), corner_radius=RADIUS_SM,
                              command=lambda t=item["text"]: use_reply(t)
                              ).pack(side="left", padx=(0, 6))
            ctk.CTkButton(quick_row, text=tr("＋ Uložiť odpoveď"),
                          height=26, width=150, fg_color=BG_PANEL,
                          hover_color=BG_CARD_HOVER, border_width=1,
                          border_color=BORDER, text_color=TEXT_MAIN,
                          font=font(9), corner_radius=RADIUS_SM,
                          command=save_reply).pack(side="left")
            ctk.CTkButton(quick_row, text=tr("Spravovať"), height=26,
                          width=100, fg_color="transparent",
                          hover_color=BG_CARD, text_color=TEXT_FAINT,
                          font=font(9), corner_radius=RADIUS_SM,
                          command=lambda: quick_window.QuickRepliesWindow(self)
                          ).pack(side="right")

        reload_quick()

        attach_row = ctk.CTkFrame(dialog, fg_color="transparent")
        attach_row.pack(fill="x", padx=22, pady=(0, 8))

        attachment_state = {"path": ""}
        attach_label = ctk.CTkLabel(attach_row, text=tr("Bez prílohy"),
                                    font=font(9), text_color=TEXT_FAINT,
                                    anchor="w")
        attach_label.pack(side="left", fill="x", expand=True)

        def choose_attachment():
            path = filedialog.askopenfilename(
                title=tr("Priložiť súbor"),
                filetypes=[(tr("Prílohy"),
                            "*.png *.jpg *.jpeg *.gif *.webp *.txt *.log "
                            "*.json *.zip *.pdf *.py *.js *.csv"),
                           (tr("Všetky súbory"), "*.*")])
            if not path:
                return
            problem = tickets.attachment_problem(path)
            if problem:
                messagebox.showwarning(tr("Príloha"), problem)
                return
            attachment_state["path"] = path
            try:
                size = os.path.getsize(path)
                attach_label.configure(
                    text=f"📎 {os.path.basename(path)} "
                         f"({tickets.attachment_size_label(size)})",
                    text_color=TEXT_MAIN)
            except Exception:
                pass

        ctk.CTkButton(attach_row, text=tr("Priložiť súbor"), width=130,
                      height=28, fg_color=BG_PANEL,
                      hover_color=BG_CARD_HOVER, border_width=1,
                      border_color=BORDER, text_color=TEXT_MAIN,
                      font=font(9), corner_radius=RADIUS_SM,
                      command=choose_attachment).pack(side="right")

        actions = ctk.CTkFrame(dialog, fg_color="transparent")
        actions.pack(fill="x", padx=22, pady=(0, 16))

        state = {"ticket": {}, "messages": []}
        is_admin = bool(getattr(self, "is_admin_user", False))

        status_btn = ctk.CTkButton(actions, text=tr("Zavrieť ticket"), height=32,
                                   width=150, fg_color=BG_PANEL,
                                   hover_color=BG_CARD_HOVER, border_width=1,
                                   border_color=BORDER, text_color=TEXT_MAIN,
                                   font=font(10, "bold"))
        status_btn.pack(side="left")
        send_btn = ctk.CTkButton(actions, text=tr("Poslať odpoveď"), height=32,
                                 width=150, fg_color=ACCENT,
                                 hover_color=ACCENT_HOVER, text_color=BG_DARK,
                                 font=font(10, "bold"))
        send_btn.pack(side="right")

        def reload():
            def fetch():
                return (tickets.get_ticket(ticket_id),
                        tickets.list_messages(ticket_id))

            def done(data):
                if not _window_alive(dialog):
                    return
                state["ticket"], state["messages"] = data
                render_detail()

            def failed(message):
                if not _window_alive(dialog):
                    return
                status_label.configure(text="⚠", text_color=ERROR_RED)
                messagebox.showerror(tr("Chyba"), message)

            self._tickets_task(fetch, done, failed)

        def save_attachment(reference, default_name):
            target = filedialog.asksaveasfilename(
                title=tr("Uložiť prílohu"), initialfile=default_name)
            if not target:
                return

            def work():
                return tickets.download_attachment(reference, target)

            def done(path):
                messagebox.showinfo(tr("Príloha"),
                                    tr("Príloha uložená do {path}", path=path))

            def failed(message):
                messagebox.showerror(tr("Príloha"), message)

            self._tickets_task(work, done, failed)

        def render_detail():
            ticket = state["ticket"]
            title.configure(text="🎫 " + (ticket.get("subject")
                                          or tr("Bez predmetu")))
            status = ticket.get("status") or "open"
            status_label.configure(text=tickets.status_label(status).upper(),
                                   text_color=_TICKET_STATUS_COLORS.get(status,
                                                                       ACCENT))
            meta.configure(
                text=f"{ticket.get('user_email', '')}   ·   "
                     f"{tickets.category_label(ticket.get('category'))}   ·   "
                     f"{tr('Vytvorené')}: "
                     f"{tickets.format_time(ticket.get('created_at'))}")
            status_btn.configure(text=tr("Znovu otvoriť") if status == "closed"
                                 else tr("Zavrieť ticket"))

            for widget in messages_frame.winfo_children():
                widget.destroy()

            for message in state["messages"]:
                staff = bool(message.get("is_staff"))
                bubble = ctk.CTkFrame(
                    messages_frame,
                    fg_color=ACCENT_SOFT if staff else BG_CARD,
                    corner_radius=10, border_width=1, border_color=BORDER_SOFT)
                bubble.pack(fill="x", pady=4)

                header = (f"{message.get('author_email', '')}   ·   "
                          f"{tickets.format_time(message.get('created_at'))}")
                if staff:
                    header += "   ·   " + tr("Podpora")
                ctk.CTkLabel(bubble, text=header, font=mono(9),
                             text_color=TEXT_FAINT, anchor="w"
                             ).pack(fill="x", padx=12, pady=(8, 2))
                ctk.CTkLabel(bubble, text=message.get("body") or "",
                             font=font(11), text_color=TEXT_MAIN, anchor="w",
                             justify="left", wraplength=630
                             ).pack(fill="x", padx=12, pady=(0, 8))

                for attachment in message.get("attachments") or []:
                    if not isinstance(attachment, dict):
                        continue
                    reference = attachment.get("name") or ""
                    if not reference:
                        continue
                    shown = tickets.attachment_display_name(reference)
                    label = (f"📎 {shown} "
                             f"({tickets.attachment_size_label(attachment.get('size'))})")
                    ctk.CTkButton(
                        bubble, text=label, height=26, anchor="w",
                        fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                        border_width=1, border_color=BORDER,
                        text_color=ACCENT, font=font(9),
                        corner_radius=RADIUS_SM,
                        command=lambda ref=reference, name=shown:
                        save_attachment(ref, name),
                    ).pack(fill="x", padx=12, pady=(0, 6))

        def send_reply():
            text = reply_box.get("1.0", "end").strip()
            if not text:
                messagebox.showwarning(tr("Odpoveď"), tr("Napíš správu."))
                return
            send_btn.configure(state="disabled", text=tr("Odosielam…"))

            def upload_and_send():
                attachments = []
                path = attachment_state.get("path")
                if path:
                    attachments.append(
                        tickets.upload_attachment(ticket_id, path))
                tickets.add_message(ticket_id, self.user_email, text,
                                    staff=is_admin, attachments=attachments)
                return True

            def done(_result):
                attachment_state["path"] = ""
                try:
                    attach_label.configure(text=tr("Bez prílohy"),
                                           text_color=TEXT_FAINT)
                except Exception:
                    pass
                self.refresh_tickets()
                if not _window_alive(dialog):
                    return
                reply_box.delete("1.0", "end")
                send_btn.configure(state="normal", text=tr("Poslať odpoveď"))
                reload()

            def failed(message):
                if not _window_alive(dialog):
                    return
                send_btn.configure(state="normal", text=tr("Poslať odpoveď"))
                if OUTBOX_AVAILABLE and ("internet" in str(message).lower()
                                         or "odpovedá" in str(message).lower()):
                    try:
                        outbox.enqueue(
                            "ticket_message",
                            {"ticket": ticket_id, "email": self.user_email,
                             "body": text, "staff": is_admin},
                            label=state["ticket"].get("subject") or ticket_id)
                        messagebox.showinfo(
                            tr("Odpoveď"),
                            tr("Server neodpovedá. Odpoveď je uložená "
                               "a odošle sa neskôr."))
                        return
                    except Exception:
                        pass
                messagebox.showerror(tr("Chyba"), message)

            self._tickets_task(upload_and_send, done, failed)

        def toggle_status():
            current = state["ticket"].get("status") or "open"
            target = "open" if current == "closed" else "closed"
            status_btn.configure(state="disabled")

            def done(_result):
                self.refresh_tickets()
                if not _window_alive(dialog):
                    return
                status_btn.configure(state="normal")
                reload()

            def failed(message):
                if not _window_alive(dialog):
                    return
                status_btn.configure(state="normal")
                messagebox.showerror(tr("Chyba"), message)

            self._tickets_task(
                lambda: tickets.set_status(ticket_id, target), done, failed)

        status_btn.configure(command=toggle_status)
        send_btn.configure(command=send_reply)
        self.after(120, reload)

    # ---------- SETTINGS PAGE ----------
    def create_settings_page(self):
        page = ctk.CTkFrame(self.main_area, fg_color=BG_DARK, corner_radius=0)
        self.pages["Settings"] = page

        page_header(page, tr("Nastavenia"),
                    tr("Informácie o účte, aplikácii a aktualizáciách."), icon="⚙")

        scroll = ctk.CTkScrollableFrame(page, fg_color=BG_DARK, corner_radius=0)
        scroll.pack(fill="both", expand=True, padx=(24, 16), pady=(0, 24))

        if self.offline_mode:
            offline_card = ctk.CTkFrame(scroll, fg_color=BG_CARD,
                                        corner_radius=RADIUS, border_width=1,
                                        border_color=WARNING)
            offline_card.pack(fill="x", padx=8, pady=(0, 12))
            ctk.CTkLabel(offline_card, text=tr("Offline režim"),
                         font=font(11, "bold"), text_color=WARNING,
                         anchor="w").pack(fill="x", padx=18, pady=(14, 2))
            ctk.CTkLabel(
                offline_card,
                text=tr("Server pri štarte neodpovedal. Boty a lokálne dáta "
                        "fungujú, tickety, admin a mazanie účtu nie."),
                font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
                wraplength=620).pack(fill="x", padx=18)
            ctk.CTkButton(
                offline_card, text=tr("Prihlásiť sa znova"), height=38,
                fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
                border_color=BORDER, text_color=TEXT_MAIN, font=font(10),
                corner_radius=RADIUS_SM, command=self._reconnect_online).pack(
                fill="x", padx=18, pady=(10, 16))

        account = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                               border_width=1, border_color=BORDER_SOFT)
        account.pack(fill="x", padx=8, pady=(0, 12))

        avatar = ctk.CTkFrame(account, width=44, height=44, fg_color=ACCENT_SOFT,
                              corner_radius=12)
        avatar.pack(side="left", padx=18, pady=18)
        avatar.pack_propagate(False)
        ctk.CTkLabel(avatar, text=(self.user_email[:1] or "?").upper(),
                     font=font(17, "bold"), text_color=ACCENT).pack(expand=True)

        account_text = ctk.CTkFrame(account, fg_color="transparent")
        account_text.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(account_text, text=self.user_email, font=font(14, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(anchor="w")
        ctk.CTkLabel(account_text, text=tr("Prihlásený účet"), font=font(10),
                     text_color=TEXT_DIM, anchor="w").pack(anchor="w")

        ctk.CTkLabel(account, text="FIREBASE AUTH", font=mono(8, "bold"),
                     fg_color=ACCENT_SOFT, corner_radius=7, height=22,
                     text_color=ACCENT).pack(side="right", padx=18)

        self.create_appearance_card(scroll)
        self.create_system_card(scroll)
        self.create_tools_card(scroll)
        self.create_schedule_card(scroll)

        # ---------- OVERENIE E-MAILU ----------
        email_card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                                  border_width=1, border_color=BORDER_SOFT)
        if not self.offline_mode:
            email_card.pack(fill="x", padx=8, pady=(0, 12))

        email_title = ctk.CTkLabel(email_card, text=tr("E-mail nie je overený"),
                                   font=font(11, "bold"), text_color=TEXT_MAIN,
                                   anchor="w")
        email_title.pack(fill="x", padx=18, pady=(14, 2))
        ctk.CTkLabel(
            email_card,
            text=tr("Over si e-mail, aby si mal prístup k účtu aj po obnovení hesla."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18)

        def auth_client():
            from auth import FirebaseAuth
            client = FirebaseAuth()
            client.load_session()
            return client

        def apply_email_status(verified):
            try:
                email_title.configure(
                    text=tr("E-mail je overený.") if verified
                    else tr("E-mail nie je overený"),
                    text_color=SUCCESS_GREEN if verified else WARNING)
            except Exception:
                pass

        def check_email():
            if self.offline_mode:
                return

            def work():
                verified = False
                try:
                    client = auth_client()
                    verified = client.is_email_verified() if client.id_token else False
                except Exception:
                    verified = False
                self._ui_call(lambda: apply_email_status(verified))
            threading.Thread(target=work, daemon=True).start()

        def resend_email():
            def work():
                try:
                    client = auth_client()
                    ok, message = client.resend_verification()
                except Exception as e:
                    message = str(e)
                self._ui_call(lambda: messagebox.showinfo(
                    tr("E-mail nie je overený"), message))
            threading.Thread(target=work, daemon=True).start()

        e_row = ctk.CTkFrame(email_card, fg_color="transparent")
        e_row.pack(fill="x", padx=18, pady=(8, 16))
        ctk.CTkButton(e_row, text=tr("Poslať overovací e-mail"),
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
                      height=38, font=font(10), corner_radius=RADIUS_SM,
                      command=resend_email).pack(side="left", fill="x",
                                                 expand=True, padx=(0, 5))
        ctk.CTkButton(e_row, text=tr("Skúsiť znova"), width=120,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
                      height=38, font=font(10), corner_radius=RADIUS_SM,
                      command=check_email).pack(side="left", padx=(5, 0))

        if not self.offline_mode:
            self.after(200, check_email)

        info = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        info.pack(fill="x", padx=8, pady=(0, 12))

        ctk.CTkLabel(info, text=tr("APLIKÁCIA"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 6))

        for label, value in [(tr("Verzia"), APP_VERSION),
                             (tr("Autor"), "Dexner.xyz"),
                             ("Python", sys.version.split()[0]),
                             ("GUI", "CustomTkinter")]:
            f = ctk.CTkFrame(info, fg_color="transparent")
            f.pack(fill="x", padx=18, pady=5)
            ctk.CTkLabel(f, text=label, width=100, anchor="w",
                         font=font(11), text_color=TEXT_DIM).pack(side="left")
            ctk.CTkLabel(f, text=value, anchor="w", font=mono(11),
                         text_color=TEXT_MAIN).pack(side="left")
        ctk.CTkLabel(info, text="", font=font(2)).pack(pady=2)

        def check_updates():
            if not UPDATER_AVAILABLE:
                messagebox.showerror(tr("Chyba"), tr("Updater nie je dostupný."))
                return

            def run_check():
                updater = Updater()
                has_update, msg = updater.check_for_updates()
                if has_update:
                    self._ui_call(lambda: UpdateWindow(self, updater))
                else:
                    self._ui_call(lambda: messagebox.showinfo(
                        tr("Aktualizácie"), f"OK: {msg}"))

            threading.Thread(target=run_check, daemon=True).start()

        actions = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                               border_width=1, border_color=BORDER_SOFT)
        actions.pack(fill="x", padx=8)

        ctk.CTkLabel(actions, text=tr("AKCIE"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 8))

        ctk.CTkButton(actions, text=tr("Skontrolovať aktualizácie"),
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, height=42,
                      font=font(11), corner_radius=RADIUS_SM,
                      command=check_updates).pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkButton(actions, text=tr("Zobraziť tutoriál"),
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, height=42,
                      font=font(11), corner_radius=RADIUS_SM,
                      command=self.start_tutorial).pack(fill="x", padx=18, pady=(0, 8))

        def do_logout():
            if messagebox.askyesno(tr("Odhlásiť sa"), tr("Naozaj sa chceš odhlásiť?")):
                from auth import FirebaseAuth
                auth = FirebaseAuth()
                auth.logout()
                self.destroy()
                args = [sys.executable]
                if not getattr(sys, "frozen", False):
                    args += sys.argv
                subprocess.Popen(args)

        ctk.CTkButton(actions, text=tr("Odhlásiť sa"),
                      fg_color=DANGER_BG, hover_color=DANGER_HOVER,
                      border_width=1, border_color=DANGER_BORDER,
                      text_color=ERROR_RED, height=42,
                      font=font(11, "bold"), corner_radius=RADIUS_SM,
                      command=do_logout).pack(fill="x", padx=18, pady=(0, 16))

        # ---------- SÚKROMIE A ÚDAJE ----------
        privacy_card = ctk.CTkFrame(scroll, fg_color=BG_CARD,
                                    corner_radius=RADIUS, border_width=1,
                                    border_color=BORDER_SOFT)
        privacy_card.pack(fill="x", padx=8, pady=(12, 0))

        ctk.CTkLabel(privacy_card, text=tr("Súkromie a údaje"),
                     font=font(9, "bold"), text_color=TEXT_FAINT,
                     anchor="w").pack(fill="x", padx=18, pady=(14, 4))
        ctk.CTkLabel(
            privacy_card,
            text=tr("Natrvalo vymaže tvoj účet, tickety, profil a lokálne "
                    "údaje (botov, logy, nastavenia)."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18)
        ctk.CTkLabel(
            privacy_card,
            text=tr("Export uloží profil, tickety s odpoveďami a nastavenia "
                    "do jedného ZIPu. Tajomstvá sú v ňom skryté."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18, pady=(4, 0))
        ctk.CTkButton(
            privacy_card, text=tr("Exportovať moje dáta"),
            fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
            border_color=BORDER, text_color=TEXT_MAIN, height=42,
            font=font(10), corner_radius=RADIUS_SM,
            command=self.export_user_data).pack(
            fill="x", padx=18, pady=(10, 8))
        ctk.CTkButton(
            privacy_card, text=tr("Zmazať účet a všetky údaje"),
            fg_color=DANGER_BG, hover_color=DANGER_HOVER, border_width=1,
            border_color=DANGER_BORDER, text_color=ERROR_RED, height=42,
            font=font(11, "bold"), corner_radius=RADIUS_SM,
            command=self.delete_account_dialog).pack(
            fill="x", padx=18, pady=(8, 16))

        self.create_cloud_status_card(scroll)
        self.create_tickets_poll_card(scroll)

        # ---------- NODE.JS / NÁSTROJE ----------
        tools = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                             border_width=1, border_color=BORDER_SOFT)
        tools.pack(fill="x", padx=8, pady=(12, 0))

        ctk.CTkLabel(tools, text="NODE.JS RUNTIME", font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 6))

        self.node_status_label = ctk.CTkLabel(
            tools, text=tr("Zisťujem Node.js…"), font=mono(10),
            text_color=TEXT_DIM, anchor="w", justify="left", wraplength=640)
        self.node_status_label.pack(fill="x", padx=18)

        self.node_install_btn = ctk.CTkButton(
            tools, text=tr("Nainštalovať / aktualizovať Node.js LTS"),
            fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
            border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
            height=38, font=font(10), corner_radius=RADIUS_SM)
        self.node_install_btn.pack(fill="x", padx=18, pady=(8, 16))

        def refresh_node():
            def work():
                try:
                    path = find_node()
                    ver = node_version(path)
                    text = tr("OK  {version}  ·  {path}", version=ver, path=path)
                    color = SUCCESS_GREEN
                except Exception as e:
                    text = tr("CHÝBA  ·  {error}", error=e)
                    color = WARNING
                self._ui_call(lambda: self.node_status_label.configure(
                    text=text, text_color=color))
            threading.Thread(target=work, daemon=True).start()

        def install_node():
            if getattr(self, "_node_installing", False):
                return
            self._node_installing = True
            self.node_install_btn.configure(state="disabled")

            def progress(message):
                try:
                    self._ui_call(lambda: self.node_status_label.configure(
                        text=message, text_color=TEXT_DIM))
                except Exception:
                    pass

            def work():
                ok, message = install_node_runtime(progress)
                def done():
                    self._node_installing = False
                    try:
                        self.node_install_btn.configure(state="normal")
                    except Exception:
                        pass
                    if ok:
                        messagebox.showinfo("Node.js",
                                            tr("Node.js je pripravený:\n{message}",
                                               message=message))
                        refresh_node()
                    else:
                        messagebox.showerror("Node.js", message)
                        refresh_node()
                self._ui_call(done)

            threading.Thread(target=work, daemon=True).start()

        self.node_install_btn.configure(command=install_node)
        self.after(150, refresh_node)

        # ---------- ZÁLOHY ----------
        backup = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                              border_width=1, border_color=BORDER_SOFT)
        backup.pack(fill="x", padx=8, pady=(12, 0))

        ctk.CTkLabel(backup, text=tr("ZÁLOHA BOTOV"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 6))

        def export_backup():
            if not self.process_manager:
                messagebox.showerror(tr("Chyba"), tr("Správca botov nie je dostupný."))
                return
            path = filedialog.asksaveasfilename(
                title=tr("Záloha vrátane kódu (.bfpack)"),
                defaultextension=".bfpack",
                initialfile=f"botforge-backup-{time.strftime('%Y%m%d-%H%M')}.bfpack",
                filetypes=[("BotForge backup", "*.bfpack")])
            if not path:
                return

            import backup as backup_module
            password = simpledialog.askstring(
                tr("Heslo zálohy"),
                tr("Záloha obsahuje tokeny botov. Zadaj heslo (min. {count} znakov):",
                   count=backup_module.MIN_PASSWORD),
                parent=self, show="*")
            if password is None:
                return
            confirm = simpledialog.askstring(
                tr("Potvrdenie hesla"),
                tr("Zadaj heslo ešte raz:"), parent=self, show="*")
            if confirm != password:
                messagebox.showerror(tr("Chyba"), tr("Heslá sa nezhodujú."))
                return

            try:
                count, _manifest = self.process_manager.export_package(path,
                                                                       password)
                messagebox.showinfo(
                    tr("Záloha"),
                    tr("Záloha obsahuje {count} botov.", count=count)
                    + "\n"
                    + tr("Nezabudni heslo — bez neho sa záloha nedá obnoviť.")
                    + f"\n{path}")
            except Exception as e:
                messagebox.showerror(tr("Chyba"),
                                     tr("Záloha sa nepodarila: {e}", e=e))

        def import_backup():
            if not self.process_manager:
                messagebox.showerror(tr("Chyba"), tr("Správca botov nie je dostupný."))
                return
            path = filedialog.askopenfilename(
                title=tr("Importovať zálohu (.bfpack)"),
                filetypes=[("BotForge backup", "*.bfpack"),
                           (tr("Všetky súbory"), "*.*")])
            if not path:
                return

            import backup as backup_module
            password = None
            if backup_module.is_encrypted(path):
                password = simpledialog.askstring(
                    tr("Heslo zálohy"), tr("Zadaj heslo k zálohe:"),
                    parent=self, show="*")
                if password is None:
                    return

            target = filedialog.askdirectory(
                title=tr("Vyber priečinok, kam obnoviť botov"))
            if not target:
                return
            try:
                imported, skipped = self.process_manager.import_package(path, target,
                                                                        password)
                self.refresh_bots_list()
                if hasattr(self, "refresh_monitor_bots"):
                    self.refresh_monitor_bots()
                messagebox.showinfo(
                    tr("Záloha"),
                    tr("Obnovených {count} botov, preskočených {skipped}.",
                       count=imported, skipped=skipped))
            except Exception as e:
                messagebox.showerror(tr("Chyba"),
                                     tr("Záloha sa nepodarila: {e}", e=e))

        def save_diagnostics():
            path = filedialog.asksaveasfilename(
                title=tr("Uložiť diagnostiku"), defaultextension=".zip",
                initialfile=f"botforge-diagnostics-{time.strftime('%Y%m%d-%H%M')}.zip",
                filetypes=[("ZIP", "*.zip")])
            if not path:
                return
            try:
                import diagnostics
                diagnostics.build_bundle(path)
                messagebox.showinfo(tr("Diagnostika"),
                                    tr("Diagnostika uložená do {path}", path=path))
            except Exception as e:
                messagebox.showerror(tr("Diagnostika"),
                                     tr("Diagnostika sa nepodarila: {e}", e=e))

        ctk.CTkButton(backup, text=tr("Uložiť diagnostiku"),
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
                      height=38, font=font(10), corner_radius=RADIUS_SM,
                      command=save_diagnostics).pack(fill="x", padx=18, pady=(0, 8))

        b_row = ctk.CTkFrame(backup, fg_color="transparent")
        b_row.pack(fill="x", padx=18, pady=(0, 16))
        ctk.CTkButton(b_row, text=tr("Exportovať zálohu"),
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
                      height=38, font=font(10), corner_radius=RADIUS_SM,
                      command=export_backup).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(b_row, text=tr("Obnoviť zo zálohy"),
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_MAIN,
                      height=38, font=font(10), corner_radius=RADIUS_SM,
                      command=import_backup).pack(side="left", fill="x", expand=True, padx=(5, 0))

        # ---------- JAZYK ----------
        lang_card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                                 border_width=1, border_color=BORDER_SOFT)
        lang_card.pack(fill="x", padx=8, pady=(12, 0))

        ctk.CTkLabel(lang_card, text=tr("JAZYK APLIKÁCIE"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 6))

        lang_labels = {f"{short}   {name}": code
                       for code, (name, short) in LANGUAGES.items()}
        current_label = next((label for label, code in lang_labels.items()
                              if code == get_language()),
                             list(lang_labels)[0])
        self.language_var = ctk.StringVar(value=current_label)
        ctk.CTkOptionMenu(
            lang_card, variable=self.language_var,
            values=list(lang_labels), height=38,
            command=lambda value: self._change_language(lang_labels.get(value)),
            fg_color=BG_INPUT, button_color=BG_INPUT,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            font=font(11), dropdown_font=font(11),
            dropdown_fg_color=BG_CARD, dropdown_text_color=TEXT_MAIN,
        ).pack(fill="x", padx=18, pady=(0, 16))

        # ---------- VZHLAD ----------
        look = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        look.pack(fill="x", padx=8, pady=(12, 0))
        self.animations_var = ctk.BooleanVar(
            value=bool(get_setting("animations", True)))
        ctk.CTkCheckBox(
            look, text=tr("Zapnúť animácie (fade, slide, progress)"),
            variable=self.animations_var, font=font(11),
            checkbox_width=18, checkbox_height=18, corner_radius=5,
            border_width=2, fg_color=ACCENT, hover_color=ACCENT_HOVER,
            checkmark_color=BG_DARK, text_color=TEXT_MAIN,
            border_color=BORDER,
            command=self._toggle_animations).pack(anchor="w", padx=18, pady=16)

        ctk.CTkLabel(scroll, text="dexner.xyz", font=font(10),
                     text_color=TEXT_FAINT).pack(pady=(18, 0))

    # ---------- SYSTÉM: TRAY, AUTOSTART, DPI, REPORT ----------
    def _start_tray(self) -> bool:
        # Zapne ikonu v lište, ak je pystray a používateľ ju chce.
        if getattr(self, "_tray", None) is not None or not TRAY_AVAILABLE:
            return False
        try:
            self._tray = tray_module.TrayIcon(
                on_show=self._tray_show,
                on_start_all=lambda: self._ui_call(self._start_all_bots),
                on_stop_all=lambda: self._ui_call(self._stop_all_bots),
                on_quit=lambda: self._ui_call(self.on_close))
            if not self._tray.start():
                self._tray = None
                return False
            return True
        except Exception as e:
            log_exception(e, "tray")
            self._tray = None
            return False

    def _stop_tray(self):
        icon = getattr(self, "_tray", None)
        self._tray = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass

    def _tray_show(self):
        def show():
            try:
                self.deiconify()
                self.lift()
                self.focus_force()
            except Exception:
                pass
        self._ui_call(show)

    def _start_all_bots(self):
        if not self.process_manager:
            return
        for bot in self.process_manager.get_all():
            if not bot.is_running():
                threading.Thread(target=bot.start, daemon=True).start()

    def _stop_all_bots(self):
        if not self.process_manager:
            return
        for bot in self.process_manager.get_all():
            if bot.is_running():
                threading.Thread(target=bot.stop, daemon=True).start()

    def _toggle_tray(self):
        enabled = bool(self.tray_var.get()) if getattr(self, "tray_var", None) else False
        save_setting("tray_enabled", enabled)
        if enabled:
            if not self._start_tray():
                self._show_toast(tr("Ikonka v lište"),
                                 tr("Ikonu v lište sa nepodarilo zapnúť."),
                                 "warning")
        else:
            self._stop_tray()

    def _apply_ui_scale(self, value):
        # Zmena DPI sa prejaví až na novo postavených widgetoch.
        percent = ui_theme.apply_scaling(value, save=True)
        self._rebuild_ui(getattr(self, "_active_page", "Settings"), "zmena DPI")
        self._show_toast(tr("Vzhľad"),
                         tr("Veľkosť rozhrania: {value} %", value=percent), "info")

    def _toggle_autostart(self):
        if not AUTOSTART_AVAILABLE or getattr(self, "autostart_var", None) is None:
            return
        enabled = bool(self.autostart_var.get())
        ok, message = autostart.set_enabled(enabled)
        if not ok:
            self.autostart_var.set(not enabled)
        self._show_toast(tr("Autostart"), message, "info" if ok else "error")

    def _save_functions_base(self):
        if not ADMIN_CLOUD_AVAILABLE or getattr(self, "functions_entry", None) is None:
            return
        url = admin_cloud.set_base_url(self.functions_entry.get())
        self._show_toast(
            tr("Server"),
            tr("Adresa servera uložená.") if url else tr("Adresa servera je prázdna."),
            "info")

    # ---------- PLÁN A HISTÓRIA ----------
    def _scheduler_tick(self):
        # Spustí/zastaví botov podľa plánu; súbor čítame max raz za 20 s.
        if not SCHEDULER_AVAILABLE or not self.process_manager:
            return
        now_ts = time.time()
        if now_ts - getattr(self, "_scheduler_last", 0.0) < 20:
            return
        self._scheduler_last = now_ts

        # Karta Plán sa musí obnoviť, keď pribudne bot alebo sa zmení plán.
        try:
            if (hasattr(self, "_schedule_signature")
                    and self._schedule_state() != self._schedule_signature
                    and getattr(self, "_active_page", "") == "Settings"):
                self._rebuild_ui("Settings", "obnova plánu")
                return
        except Exception:
            pass

        plans = scheduler.load()
        if not plans:
            return
        running = {bot.name for bot in self.process_manager.get_all()
                   if bot.is_running()}
        for action in scheduler.due_actions(plans, running):
            bot = self.process_manager.get_bot(action["bot"])
            if bot is None:
                continue
            if action["action"] == "start":
                threading.Thread(target=bot.start, daemon=True).start()
                self._show_toast(tr("Plán"),
                                 tr("Štartujem {bot} podľa plánu.",
                                    bot=bot.name), "info")
            else:
                threading.Thread(target=bot.stop, daemon=True).start()
                self._show_toast(tr("Plán"),
                                 tr("Zastavujem {bot} podľa plánu.",
                                    bot=bot.name), "info")

    def _schedule_state(self):
        # Podpis karty Plán: ktorí boti existujú a aké majú okná.
        bots = ()
        if self.process_manager:
            bots = tuple(sorted(bot.name for bot in self.process_manager.get_all()))
        plans = ()
        if SCHEDULER_AVAILABLE:
            plans = tuple(sorted(
                (item["bot"], item["start"], item["stop"],
                 tuple(item["days"]), bool(item["enabled"]))
                for item in scheduler.load()))
        return bots, plans

    def create_system_card(self, parent):
        # Karta Systém: DPI, ikona v lište, autostart, server a nahlásenie.
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        card.pack(fill="x", padx=8, pady=(0, 12))
        ctk.CTkLabel(card, text=tr("SYSTÉM"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 2))

        def row(title, hint=""):
            holder = ctk.CTkFrame(card, fg_color="transparent")
            holder.pack(fill="x", padx=18, pady=(8, 2))
            block = ctk.CTkFrame(holder, fg_color="transparent")
            block.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(block, text=title, font=font(11),
                         text_color=TEXT_MAIN, anchor="w").pack(fill="x")
            if hint:
                ctk.CTkLabel(block, text=hint, font=font(9),
                             text_color=TEXT_FAINT, anchor="w", justify="left",
                             wraplength=430).pack(fill="x")
            return holder

        dpi_row = row(tr("Veľkosť rozhrania (DPI)"))
        scale = ctk.CTkSegmentedButton(
            dpi_row, values=["100 %", "125 %", "150 %"], font=font(10),
            command=self._apply_ui_scale)
        current = f"{ui_theme.saved_scaling()} %"
        if current not in ("100 %", "125 %", "150 %"):
            current = "100 %"
        scale.set(current)
        scale.pack(side="right")

        tray_row = row(tr("Ikonka v systémovej lište"))
        self.tray_var = ctk.BooleanVar(
            value=bool(get_setting("tray_enabled", True)) and TRAY_AVAILABLE)
        tray_switch = ctk.CTkSwitch(
            tray_row, text="", width=44, variable=self.tray_var,
            command=self._toggle_tray, fg_color=BG_INPUT,
            progress_color=ACCENT, button_color=TEXT_MAIN)
        tray_switch.pack(side="right")
        if not TRAY_AVAILABLE:
            tray_switch.configure(state="disabled")

        auto_row = row(tr("Spustiť po prihlásení do Windows"))
        try:
            autostart_on = bool(AUTOSTART_AVAILABLE and autostart.is_enabled())
        except Exception:
            autostart_on = False
        self.autostart_var = ctk.BooleanVar(value=autostart_on)
        auto_switch = ctk.CTkSwitch(
            auto_row, text="", width=44, variable=self.autostart_var,
            command=self._toggle_autostart, fg_color=BG_INPUT,
            progress_color=ACCENT, button_color=TEXT_MAIN)
        auto_switch.pack(side="right")
        if not AUTOSTART_AVAILABLE:
            auto_switch.configure(state="disabled")

        if ADMIN_CLOUD_AVAILABLE:
            row(tr("Adresa servera (Cloud Functions)"),
                tr("Admin operácie potom bežia na serveri, nie v appke."))
            entry_row = ctk.CTkFrame(card, fg_color="transparent")
            entry_row.pack(fill="x", padx=18, pady=(2, 4))
            self.functions_entry = ctk.CTkEntry(
                entry_row, height=34, fg_color=BG_INPUT, border_color=BORDER,
                border_width=1, corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                font=mono(9),
                placeholder_text="https://…cloudfunctions.net/dexner-botforge")
            self.functions_entry.pack(side="left", fill="x", expand=True)
            self.functions_entry.insert(0, admin_cloud.base_url())
            ctk.CTkButton(
                entry_row, text=tr("Uložiť"), width=80, height=34,
                fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
                border_color=BORDER, text_color=TEXT_MAIN, font=font(10),
                command=self._save_functions_base).pack(side="left", padx=(8, 0))

        if REPORT_AVAILABLE and not self.offline_mode:
            ctk.CTkButton(
                card, text=tr("🛠  Nahlásiť problém"), height=38,
                fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
                border_color=BORDER, text_color=TEXT_MAIN, font=font(10),
                corner_radius=RADIUS_SM,
                command=self._open_report_dialog).pack(
                fill="x", padx=18, pady=(12, 16))
        else:
            ctk.CTkLabel(card, text="", height=6).pack()

    def create_schedule_card(self, parent):
        # Karta Plán a história: okná štartu/stopu a uptime pre každého bota.
        if not SCHEDULER_AVAILABLE:
            return
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        card.pack(fill="x", padx=8, pady=(0, 12))
        ctk.CTkLabel(card, text=tr("PLÁN A HISTÓRIA"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 2))
        ctk.CTkLabel(
            card,
            text=tr("Bot sa spustí a zastaví podľa okna; okno môže prechádzať "
                    "cez polnoc."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18, pady=(0, 8))

        bots = self.process_manager.get_all() if self.process_manager else []
        if not bots:
            self._schedule_signature = self._schedule_state()
            ctk.CTkLabel(card, text=tr("Zatiaľ žiadni boti."), font=font(10),
                         text_color=TEXT_DIM, anchor="w").pack(
                fill="x", padx=18, pady=(0, 16))
            return

        self._schedule_signature = self._schedule_state()
        plans = {item["bot"]: item for item in scheduler.load()}
        for bot in bots:
            line = ctk.CTkFrame(card, fg_color=BG_INPUT,
                                corner_radius=RADIUS_SM)
            line.pack(fill="x", padx=14, pady=(0, 6))
            info = ctk.CTkFrame(line, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, padx=12, pady=8)
            ctk.CTkLabel(info, text=bot.name, font=font(11, "bold"),
                         text_color=TEXT_MAIN, anchor="w").pack(fill="x")
            plan = plans.get(bot.name)
            detail = (scheduler.describe(plan) if plan
                      else tr("Bez plánu (spúšťaš ručne)"))
            ctk.CTkLabel(info, text=detail, font=font(9),
                         text_color=TEXT_DIM if plan else TEXT_FAINT,
                         anchor="w").pack(fill="x")
            ctk.CTkButton(
                line, text=tr("Plán…"), width=74, height=26,
                fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
                border_color=BORDER, text_color=TEXT_MAIN, font=font(9),
                corner_radius=8,
                command=lambda n=bot.name: self._open_schedule_dialog(n)).pack(
                side="right", padx=(0, 6), pady=8)
            ctk.CTkButton(
                line, text=tr("História…"), width=90, height=26,
                fg_color=BG_PANEL, hover_color=BG_CARD_HOVER, border_width=1,
                border_color=BORDER, text_color=TEXT_MAIN, font=font(9),
                corner_radius=8,
                command=lambda n=bot.name: self._open_history_dialog(n)).pack(
                side="right", padx=(0, 6), pady=8)
        ctk.CTkLabel(card, text="", height=6).pack()

    def _open_schedule_dialog(self, bot_name):
        plan = scheduler.get_for(bot_name) or {}
        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Plán pre {name}", name=bot_name))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 460, 470, self)

        ctk.CTkLabel(dialog, text=tr("Plán pre {name}", name=bot_name),
                     font=font(16, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=26, pady=(22, 10))

        times = ctk.CTkFrame(dialog, fg_color="transparent")
        times.pack(fill="x", padx=26)
        entries = {}
        for key, label in (("start", tr("Začiatok (HH:MM)")),
                           ("stop", tr("Koniec (HH:MM)"))):
            cell = ctk.CTkFrame(times, fg_color="transparent")
            cell.pack(side="left", expand=True, fill="x", padx=(0, 8))
            ctk.CTkLabel(cell, text=label, font=font(9),
                         text_color=TEXT_DIM, anchor="w").pack(fill="x")
            entry = ctk.CTkEntry(cell, height=36, fg_color=BG_INPUT,
                                 border_color=BORDER, border_width=1,
                                 corner_radius=RADIUS_SM,
                                 text_color=TEXT_MAIN, font=mono(11))
            entry.insert(0, plan.get(key, "08:00" if key == "start" else "22:00"))
            entry.pack(fill="x", pady=(3, 0))
            entries[key] = entry

        ctk.CTkLabel(dialog, text=tr("Dni"), font=font(9), text_color=TEXT_DIM,
                     anchor="w").pack(fill="x", padx=26, pady=(14, 4))
        days_row = ctk.CTkFrame(dialog, fg_color="transparent")
        days_row.pack(fill="x", padx=26)
        selected = set(plan.get("days") or range(7))
        day_vars = []
        for index, label in enumerate(("Po", "Ut", "St", "Št", "Pi", "So", "Ne")):
            var = ctk.BooleanVar(value=index in selected)
            day_vars.append(var)
            ctk.CTkCheckBox(
                days_row, text=tr(label), variable=var, width=52, height=26,
                font=font(9), checkbox_width=16, checkbox_height=16,
                corner_radius=4, border_width=2, fg_color=ACCENT,
                hover_color=ACCENT_HOVER, checkmark_color=BG_DARK,
                text_color=TEXT_MAIN).pack(side="left", padx=(0, 4))

        enabled = ctk.BooleanVar(value=bool(plan.get("enabled", True)))
        ctk.CTkCheckBox(
            dialog, text=tr("Zapnutý"), variable=enabled, font=font(10),
            checkbox_width=18, checkbox_height=18, corner_radius=5,
            border_width=2, fg_color=ACCENT, hover_color=ACCENT_HOVER,
            checkmark_color=BG_DARK, text_color=TEXT_MAIN).pack(
            anchor="w", padx=26, pady=(16, 10))

        def save():
            days = [index for index, var in enumerate(day_vars) if var.get()]
            saved = scheduler.set_for(
                bot_name, entries["start"].get().strip(),
                entries["stop"].get().strip(), days, bool(enabled.get()))
            if saved is None:
                messagebox.showerror(tr("Plán"),
                                     tr("Zadaj časy ako HH:MM (napr. 08:00)."),
                                     parent=dialog)
                return
            dialog.destroy()
            self._rebuild_ui(getattr(self, "_active_page", "Settings"), "plán")
            self._show_toast(tr("Plán"),
                             tr("Plán pre {name} uložený.", name=bot_name), "info")

        def remove():
            scheduler.remove_for(bot_name)
            dialog.destroy()
            self._rebuild_ui(getattr(self, "_active_page", "Settings"), "plán")

        ctk.CTkButton(dialog, text=tr("Uložiť plán"), height=38, fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, text_color=BG_DARK,
                      font=font(11, "bold"), corner_radius=RADIUS_SM,
                      command=save).pack(fill="x", padx=26, pady=(4, 6))
        ctk.CTkButton(dialog, text=tr("Odstrániť plán"), height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER, text_color=TEXT_DIM,
                      font=font(9), corner_radius=RADIUS_SM,
                      command=remove).pack(fill="x", padx=26, pady=(0, 16))

    def _open_history_dialog(self, bot_name):
        if not BOT_HISTORY_AVAILABLE:
            messagebox.showinfo(tr("História behu"),
                                tr("História behu nie je dostupná."))
            return
        summary = bot_history.summary(bot_name)
        rows = bot_history.events(bot_name, limit=80)

        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("História behu — {name}", name=bot_name))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 660, 660, self)

        ctk.CTkLabel(dialog, text=tr("História behu"), font=font(17, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=24, pady=(20, 0))
        ctk.CTkLabel(dialog, text=bot_name, font=font(10), text_color=TEXT_DIM,
                     anchor="w").pack(fill="x", padx=24, pady=(0, 10))

        stats = ctk.CTkFrame(dialog, fg_color=BG_CARD, corner_radius=RADIUS)
        stats.pack(fill="x", padx=24, pady=(0, 10))
        for label, value in (
                (tr("UPTIME CELKOM"),
                 bot_history.format_duration(summary["uptime"])),
                (tr("PÁDY"), str(summary["crashes"])),
                (tr("ŠTARTY"), str(summary["starts"]))):
            cell = ctk.CTkFrame(stats, fg_color="transparent")
            cell.pack(side="left", expand=True, fill="x", padx=14, pady=10)
            ctk.CTkLabel(cell, text=label, font=font(8, "bold"),
                         text_color=TEXT_FAINT, anchor="w").pack(fill="x")
            ctk.CTkLabel(cell, text=value, font=mono(13, "bold"),
                         text_color=ACCENT, anchor="w").pack(anchor="w")

        chart = ctk.CTkFrame(dialog, fg_color=BG_CARD, corner_radius=RADIUS)
        chart.pack(fill="x", padx=24, pady=(0, 10))
        ctk.CTkLabel(chart, text=tr("UPTIME ZA 30 DNÍ"), font=font(8, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=12, pady=(8, 0))
        canvas = ctk.CTkCanvas(chart, height=64, bg=BG_CARD,
                               highlightthickness=0)
        canvas.pack(fill="x", padx=12, pady=(4, 10))

        def draw_chart(_event=None):
            try:
                canvas.delete("all")
                width = max(180, canvas.winfo_width())
                height = 64
                rows_daily = bot_history.daily(bot_name, days=30)
                step = max(4, int(width / max(1, len(rows_daily))))
                bar = max(2, step - 2)
                for index, row in enumerate(rows_daily):
                    share = min(1.0, float(row.get("uptime") or 0) / 86400.0)
                    filled = int((height - 4) * share)
                    x0 = index * step
                    color = (ERROR_RED if row.get("crashes")
                             else (ACCENT if filled else BG_INPUT))
                    canvas.create_rectangle(x0, height - filled, x0 + bar,
                                            height, fill=color, outline="")
            except Exception:
                pass

        canvas.bind("<Configure>", draw_chart)
        self.after(150, draw_chart)

        box = ctk.CTkTextbox(dialog, fg_color=BG_INPUT, border_width=1,
                             border_color=BORDER_SOFT, corner_radius=RADIUS_SM,
                             text_color=TEXT_MAIN, font=mono(9), wrap="none")
        box.pack(fill="both", expand=True, padx=24, pady=(0, 12))
        labels = {"start": tr("Štart"), "stop": tr("Stop"), "crash": tr("Pád"),
                  "gaveup": tr("Vzdanie sa"), "restart": tr("Reštart")}
        if not rows:
            box.insert("end", tr("Zatiaľ žiadne udalosti."))
        for event in reversed(rows):
            stamp = str(event.get("at", "")).replace("T", " ")[:19]
            kind = labels.get(event.get("kind"), event.get("kind", ""))
            box.insert("end", f"{stamp}  {kind:<10}  {event.get('message', '')}\n")
        box.configure(state="disabled")

        buttons = ctk.CTkFrame(dialog, fg_color="transparent")
        buttons.pack(fill="x", padx=24, pady=(0, 18))

        def export_history():
            target = filedialog.asksaveasfilename(
                title=tr("Uložiť históriu"), defaultextension=".csv",
                initialfile=f"{bot_name}-historia.csv",
                filetypes=[("CSV", "*.csv")])
            if not target:
                return
            try:
                count = bot_history.export_csv(target, bot_name)
            except Exception as e:
                messagebox.showerror(tr("História behu"), str(e))
                return
            messagebox.showinfo(tr("História behu"),
                                tr("Uložených udalostí: {count}.",
                                   count=count))

        ctk.CTkButton(buttons, text=tr("Exportovať CSV"), height=36,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      command=export_history).pack(side="left", fill="x",
                                                   expand=True, padx=(0, 6))
        ctk.CTkButton(buttons, text=tr("Zavrieť"), height=36,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      command=dialog.destroy).pack(side="left", fill="x",
                                                   expand=True)

    # ---------- NÁSTROJE A BEZPEČNOSŤ ----------
    def _tools_task(self, fn, on_done=None, on_error=None):
        """Spustí operáciu na pozadí a výsledok vráti do UI vlákna."""
        result = {}

        def work():
            try:
                result["ok"] = fn()
            except Exception as e:
                result["error"] = e

        def poll():
            if not self.winfo_exists():
                return
            if not result:
                self.after(120, poll)
                return
            if "error" in result:
                if on_error:
                    on_error(str(result["error"]))
                return
            if on_done:
                on_done(result["ok"])

        threading.Thread(target=work, daemon=True).start()
        self.after(120, poll)

    def _bot_names(self):
        try:
            bots = self.process_manager.get_all() if self.process_manager else []
            return [bot.name for bot in bots]
        except Exception:
            return []

    def _bot_by_name(self, name):
        if not self.process_manager or not name:
            return None
        try:
            return self.process_manager.get_bot(name)
        except Exception:
            return None

    def _notify_events(self, events):
        """Watchdog udalosti -> Windows toast / webhook (aj mimo aplikácie)."""
        mapping = {"crashed": "crash", "gaveup": "crash",
                   "stopped": "disconnect", "restarted": "restart"}
        for event in events:
            kind = mapping.get(event.get("kind"))
            if not kind:
                continue
            name = str(event.get("bot") or event.get("name") or "")
            text = str(event.get("message") or "")[:300]
            notify.notify(kind, tr("Watchdog"),
                          f"{name}: {text}" if name else text, key=name)

    def _bot_picker_dialog(self, title, hint, action, button_text):
        """Dialog s výberom bota a textovým výstupom akcie."""
        names = self._bot_names()
        if not names:
            messagebox.showinfo(title, tr("Zatiaľ žiadni boti."))
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 640, 540, self)

        ctk.CTkLabel(dialog, text=title, font=font(15, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=24, pady=(18, 2))
        ctk.CTkLabel(dialog, text=hint, font=font(9), text_color=TEXT_DIM,
                     anchor="w", justify="left", wraplength=560).pack(
            fill="x", padx=24, pady=(0, 10))

        pick = ctk.StringVar(value=names[0])
        ctk.CTkOptionMenu(dialog, variable=pick, values=names, height=34,
                          fg_color=BG_INPUT, button_color=BG_INPUT,
                          button_hover_color=BG_CARD_HOVER,
                          text_color=TEXT_MAIN, font=font(10)).pack(
            fill="x", padx=24)

        output = ctk.CTkTextbox(dialog, fg_color=BG_INPUT, border_width=1,
                                border_color=BORDER_SOFT,
                                corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                font=mono(9), wrap="word")
        output.pack(fill="both", expand=True, padx=24, pady=(10, 8))

        def show(value):
            output.configure(state="normal")
            output.delete("1.0", "end")
            output.insert("end", value)
            output.configure(state="disabled")

        show(tr("Vyber bota a spusti nástroj."))

        def run():
            bot = self._bot_by_name(pick.get())
            if bot is None:
                return
            show(tr("Pracujem…"))

            def done(value):
                show(value or tr("Hotovo."))

            self._tools_task(lambda: action(bot), done,
                             lambda message: show(message))

        ctk.CTkButton(dialog, text=button_text, height=38, fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, text_color=BG_DARK,
                      font=font(11, "bold"), corner_radius=RADIUS_SM,
                      command=run).pack(fill="x", padx=24, pady=(0, 8))
        ctk.CTkButton(dialog, text=tr("Zavrieť"), height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      command=dialog.destroy).pack(fill="x", padx=24,
                                                   pady=(0, 16))

    def _open_smoke_dialog(self):
        if not SMOKE_TEST_AVAILABLE:
            return

        def action(bot):
            result = smoke_test.run(bot.project_dir, bot.main_script)
            text = smoke_test.describe(result)
            if result.get("output"):
                text += "\n\n" + str(result["output"])
            return text

        self._bot_picker_dialog(
            tr("Rýchly test"),
            tr("Naimportuje bota a odhalí chýbajúce moduly a chyby v kóde."),
            action, tr("Spustiť test"))

    def _open_audit_dialog(self):
        if not SECURITY_AUDIT_AVAILABLE:
            return

        def action(bot):
            result = security_audit.run(bot.project_dir)
            lines = [str(result.get("message") or "")]
            for row in result.get("rows") or []:
                lines.append(f"• {row.get('name')} {row.get('version')}  "
                             f"{row.get('id')}")
                hint = security_audit.fix_hint(row)
                if hint:
                    lines.append(f"   {hint}")
            return "\n".join(line for line in lines if line)

        self._bot_picker_dialog(
            tr("Kontrola závislostí"),
            tr("Skontroluje requirements.txt cez pip-audit. Nič neinštaluje."),
            action, tr("Skontrolovať"))

    def _open_crash_advisor_dialog(self):
        if not CRASH_ADVISOR_AVAILABLE:
            messagebox.showinfo(tr("AI poradca pri páde"),
                                tr("AI poradca nie je dostupný."))
            return
        names = self._bot_names()
        if not names:
            messagebox.showinfo(tr("AI poradca pri páde"),
                                tr("Zatiaľ žiadni boti."))
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("AI poradca pri páde"))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 700, 600, self)

        ctk.CTkLabel(dialog, text=tr("AI poradca pri páde"),
                     font=font(15, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=24, pady=(18, 2))
        ctk.CTkLabel(dialog, text=tr("Vysvetlí príčinu z logu a navrhne kroky. "
                                     "Do projektu nič nezapíše."),
                     font=font(9), text_color=TEXT_DIM, anchor="w",
                     justify="left", wraplength=600).pack(fill="x", padx=24,
                                                          pady=(0, 10))

        pick = ctk.StringVar(value=names[0])
        ctk.CTkOptionMenu(dialog, variable=pick, values=names, height=34,
                          fg_color=BG_INPUT, button_color=BG_INPUT,
                          button_hover_color=BG_CARD_HOVER,
                          text_color=TEXT_MAIN, font=font(10)).pack(
            fill="x", padx=24)

        output = ctk.CTkTextbox(dialog, fg_color=BG_INPUT, border_width=1,
                                border_color=BORDER_SOFT,
                                corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                                font=font(11), wrap="word")
        output.pack(fill="both", expand=True, padx=24, pady=(10, 8))

        state = {"known": None, "tail": "", "text": "", "name": ""}

        def show(value):
            output.delete("1.0", "end")
            output.insert("end", value)

        show(tr("Vyber bota a zisti príčinu."))

        def run():
            bot = self._bot_by_name(pick.get())
            if bot is None:
                return
            show(tr("Pracujem…"))

            def work():
                return crash_advisor.advise(bot.name, bot.project_dir,
                                            bot.main_script,
                                            crash=bot.last_crash)

            def done(result):
                if not result.get("ok"):
                    show(str(result.get("error") or tr("Nepodarilo sa.")))
                    return
                state["known"] = result.get("known")
                state["tail"] = result.get("tail") or ""
                state["text"] = result.get("explanation") or ""
                state["name"] = bot.name
                parts = []
                known = result.get("known")
                if known:
                    parts.append(f"• {known.get('title')} — {known.get('hint')}")
                parts.append(state["text"])
                show("\n\n".join(parts))

            self._tools_task(work, done,
                             lambda message: show(message))

        ctk.CTkButton(dialog, text=tr("Zistiť príčinu"), height=38,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      text_color=BG_DARK, font=font(11, "bold"),
                      corner_radius=RADIUS_SM, command=run).pack(
            fill="x", padx=24, pady=(0, 8))

        extra = ctk.CTkFrame(dialog, fg_color="transparent")
        extra.pack(fill="x", padx=24, pady=(0, 8))

        def copy_fix():
            if not state["text"]:
                messagebox.showinfo(tr("AI poradca pri páde"),
                                    tr("Najprv zisti príčinu."))
                return
            prompt = crash_advisor.fix_prompt(state["name"] or pick.get(),
                                              state["known"], state["tail"])
            try:
                self.clipboard_clear()
                self.clipboard_append(prompt)
            except Exception:
                pass
            messagebox.showinfo(tr("AI poradca pri páde"),
                                tr("Text pre AI Builder je v schránke. "
                                   "Vlož ho do AI Buildera."))

        def send_log():
            tail = state["tail"]
            if not tail:
                messagebox.showinfo(tr("AI poradca pri páde"),
                                    tr("Najprv zisti príčinu."))
                return
            prefill = tr("Bot {name} padá. Koniec logu:\n{tail}",
                         name=state["name"] or pick.get(),
                         tail=tail[-1500:])
            dialog.destroy()
            self._open_report_dialog(prefill=prefill)

        ctk.CTkButton(extra, text=tr("Poradiť opravu"), height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM, command=copy_fix).pack(
            side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(extra, text=tr("Poslať log do ticketu"), height=32,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      corner_radius=RADIUS_SM, command=send_log).pack(
            side="left", fill="x", expand=True)

        ctk.CTkButton(dialog, text=tr("Zavrieť"), height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      command=dialog.destroy).pack(fill="x", padx=24,
                                                   pady=(0, 16))

    def _open_vault_dialog(self):
        if not TOKEN_VAULT_AVAILABLE:
            messagebox.showinfo(tr("Trezor tokenov"),
                                tr("Trezor nie je dostupný."))
            return
        names = self._bot_names()
        if not names:
            messagebox.showinfo(tr("Trezor tokenov"), tr("Zatiaľ žiadni boti."))
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Trezor tokenov"))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 640, 560, self)

        ctk.CTkLabel(dialog, text=tr("Trezor tokenov"), font=font(15, "bold"),
                     text_color=TEXT_MAIN, anchor="w").pack(
            fill="x", padx=24, pady=(18, 2))
        ctk.CTkLabel(dialog, text=tr("Tokeny sú zašifrované (DPAPI) a pri "
                                     "štarte sa vložia do prostredia bota. "
                                     "V .env ostane ***."),
                     font=font(9), text_color=TEXT_DIM, anchor="w",
                     justify="left", wraplength=580).pack(fill="x", padx=24,
                                                          pady=(0, 10))

        body = ctk.CTkScrollableFrame(dialog, fg_color=BG_CARD)
        body.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        def refresh():
            for child in body.winfo_children():
                child.destroy()
            for name in self._bot_names():
                bot = self._bot_by_name(name)
                row = ctk.CTkFrame(body, fg_color="transparent")
                row.pack(fill="x", pady=4)
                block = ctk.CTkFrame(row, fg_color="transparent")
                block.pack(side="left", fill="x", expand=True)
                ctk.CTkLabel(block, text=name, font=font(11, "bold"),
                             text_color=TEXT_MAIN, anchor="w").pack(fill="x")
                count = len(token_vault.env_for(name))
                ctk.CTkLabel(block, text=tr("V trezore: {count}", count=count),
                             font=mono(9), text_color=TEXT_DIM,
                             anchor="w").pack(fill="x")

                def move(bot_name=name, widget=bot):
                    if widget is None:
                        return
                    moved, error = token_vault.move_from_env(
                        bot_name, widget.project_dir)
                    if error:
                        messagebox.showwarning(tr("Trezor tokenov"), error)
                    else:
                        messagebox.showinfo(tr("Trezor tokenov"),
                                            tr("Presunuté: {keys}",
                                               keys=", ".join(moved)))
                    refresh()

                def restore(bot_name=name, widget=bot):
                    if widget is None:
                        return
                    restored, error = token_vault.restore_to_env(
                        bot_name, widget.project_dir)
                    if error:
                        messagebox.showwarning(tr("Trezor tokenov"), error)
                    else:
                        messagebox.showinfo(tr("Trezor tokenov"),
                                            tr("Vrátené do .env: {keys}",
                                               keys=", ".join(restored)))
                    refresh()

                ctk.CTkButton(row, text=tr("Vrátiť do .env"), width=120,
                              height=28, fg_color=BG_PANEL,
                              hover_color=BG_CARD_HOVER, border_width=1,
                              border_color=BORDER, text_color=TEXT_MAIN,
                              font=font(9), corner_radius=RADIUS_SM,
                              command=restore).pack(side="right", padx=(6, 0))
                ctk.CTkButton(row, text=tr("Presunúť do trezora"), width=150,
                              height=28, fg_color=BG_PANEL,
                              hover_color=BG_CARD_HOVER, border_width=1,
                              border_color=BORDER, text_color=TEXT_MAIN,
                              font=font(9), corner_radius=RADIUS_SM,
                              command=move).pack(side="right")

        refresh()
        ctk.CTkButton(dialog, text=tr("Zavrieť"), height=34,
                      fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                      border_width=1, border_color=BORDER,
                      text_color=TEXT_MAIN, font=font(10),
                      command=dialog.destroy).pack(fill="x", padx=24,
                                                   pady=(0, 16))

    def _flush_outbox(self, silent=False):
        """Odošle odpovede uložené pri výpadku siete."""
        if not OUTBOX_AVAILABLE or getattr(self, "offline_mode", False):
            return

        def work():
            senders = {
                "ticket_message": lambda payload: tickets.add_message(
                    payload.get("ticket"), payload.get("email")
                    or self.user_email, payload.get("body") or "",
                    staff=bool(payload.get("staff"))),
            }
            return outbox.flush(senders)

        def done(result):
            if result.get("sent"):
                try:
                    self.refresh_tickets()
                except Exception:
                    pass
            if not silent:
                messagebox.showinfo(
                    tr("Odosielanie"),
                    tr("Odoslané: {sent}, zostáva: {remaining}.",
                       sent=result.get("sent", 0),
                       remaining=result.get("remaining", 0)))

        self._tools_task(work, done,
                         lambda message: (None if silent else
                                          messagebox.showerror(tr("Odosielanie"),
                                                               message)))

    def _toggle_notify_desktop(self):
        if NOTIFY_AVAILABLE:
            notify.save_settings(desktop=bool(self.notify_desktop_var.get()))

    def _toggle_notify_event(self, event, variable):
        if not NOTIFY_AVAILABLE:
            return
        events = set(notify.enabled_events())
        if variable.get():
            events.add(event)
        else:
            events.discard(event)
        notify.save_settings(events=events)

    def _save_webhook(self):
        if not NOTIFY_AVAILABLE:
            return
        notify.save_settings(webhook=self.webhook_entry.get().strip())
        self._show_toast(tr("Upozornenia"), tr("Webhook uložený."), "info")

    def _test_notify(self):
        if not NOTIFY_AVAILABLE:
            return

        def done(result):
            parts = []
            if result.get("desktop") is not None:
                parts.append(tr("Windows: {state}", state=tr("OK") if
                                result["desktop"] else tr("chyba")))
            if result.get("webhook") is not None:
                parts.append(tr("Webhook: {state}", state=tr("OK") if
                                result["webhook"] else tr("chyba")))
            message = "\n".join(parts) or tr("Notifikácie sú vypnuté.")
            if result.get("error"):
                message += "\n" + str(result["error"])
            messagebox.showinfo(tr("Test upozornenia"), message)

        self._tools_task(notify.send_test, done,
                         lambda message: messagebox.showerror(
                             tr("Test upozornenia"), message))

    def _toggle_telemetry(self):
        if TELEMETRY_AVAILABLE:
            telemetry.set_enabled(bool(self.telemetry_var.get()))
            self._show_toast(tr("Telemetria"), tr("Nastavenie uložené."), "info")

    def _send_telemetry(self):
        if not TELEMETRY_AVAILABLE:
            return

        def done(result):
            ok, message = result
            if ok:
                messagebox.showinfo(tr("Telemetria"), message)
            else:
                messagebox.showwarning(tr("Telemetria"), message)

        self._tools_task(telemetry.send, done,
                         lambda message: messagebox.showerror(
                             tr("Telemetria"), message))

    def _open_telemetry_summary(self):
        if not TELEMETRY_AVAILABLE:
            return

        def done(result):
            ok, data, error = result
            if not ok:
                messagebox.showerror(tr("Súhrn telemetrie"), error)
                return
            messagebox.showinfo(
                tr("Súhrn telemetrie"),
                json.dumps(data, ensure_ascii=False, indent=2)[:2500])

        self._tools_task(telemetry.summary, done,
                         lambda message: messagebox.showerror(
                             tr("Súhrn telemetrie"), message))

    def create_tools_card(self, parent):
        # Karta Nástroje: notifikácie, AI poradca, testy, trezor, telemetria.
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        card.pack(fill="x", padx=8, pady=(0, 12))
        ctk.CTkLabel(card, text=tr("NÁSTROJE A BEZPEČNOSŤ"),
                     font=font(9, "bold"), text_color=TEXT_FAINT,
                     anchor="w").pack(fill="x", padx=18, pady=(14, 2))

        def row(title, hint=""):
            holder = ctk.CTkFrame(card, fg_color="transparent")
            holder.pack(fill="x", padx=18, pady=(8, 2))
            block = ctk.CTkFrame(holder, fg_color="transparent")
            block.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(block, text=title, font=font(11),
                         text_color=TEXT_MAIN, anchor="w").pack(fill="x")
            if hint:
                ctk.CTkLabel(block, text=hint, font=font(9),
                             text_color=TEXT_FAINT, anchor="w",
                             justify="left", wraplength=430).pack(fill="x")
            return holder

        if NOTIFY_AVAILABLE:
            desktop_row = row(tr("Windows upozornenia"),
                              tr("Toast aj vtedy, keď je aplikácia "
                                 "minimalizovaná."))
            self.notify_desktop_var = ctk.BooleanVar(
                value=notify.desktop_enabled())
            ctk.CTkSwitch(desktop_row, text="", width=44,
                          variable=self.notify_desktop_var,
                          command=self._toggle_notify_desktop,
                          fg_color=BG_INPUT, progress_color=ACCENT,
                          button_color=TEXT_MAIN).pack(side="right")

            for event, label in (("crash", tr("Upozorniť pri páde")),
                                 ("disconnect", tr("Upozorniť pri odpojení")),
                                 ("restart", tr("Upozorniť pri reštarte"))):
                event_row = row(label)
                variable = ctk.BooleanVar(value=notify.event_enabled(event))
                ctk.CTkSwitch(
                    event_row, text="", width=44, variable=variable,
                    command=lambda e=event, v=variable:
                    self._toggle_notify_event(e, v),
                    fg_color=BG_INPUT, progress_color=ACCENT,
                    button_color=TEXT_MAIN).pack(side="right")

            row(tr("Webhook (Discord)"),
                tr("Voliteľné: upozornenia sa pošlú aj na webhook."))
            entry_row = ctk.CTkFrame(card, fg_color="transparent")
            entry_row.pack(fill="x", padx=18, pady=(2, 4))
            self.webhook_entry = ctk.CTkEntry(
                entry_row, height=34, fg_color=BG_INPUT,
                border_color=BORDER, border_width=1,
                corner_radius=RADIUS_SM, text_color=TEXT_MAIN, font=mono(9),
                placeholder_text="https://discord.com/api/webhooks/…")
            self.webhook_entry.pack(side="left", fill="x", expand=True)
            self.webhook_entry.insert(0, notify.webhook_url())
            ctk.CTkButton(entry_row, text=tr("Uložiť"), width=70, height=34,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          command=self._save_webhook).pack(side="left",
                                                           padx=(8, 0))
            ctk.CTkButton(entry_row, text=tr("Test"), width=60, height=34,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(10),
                          command=self._test_notify).pack(side="left",
                                                          padx=(6, 0))

        buttons = ctk.CTkFrame(card, fg_color="transparent")
        buttons.pack(fill="x", padx=18, pady=(6, 6))
        entries = [
            (tr("AI poradca pri páde"), self._open_crash_advisor_dialog),
            (tr("Rýchly test"), self._open_smoke_dialog),
            (tr("Kontrola závislostí"), self._open_audit_dialog),
            (tr("Trezor tokenov"), self._open_vault_dialog),
            (tr("História verzií"), self._open_history),
            (tr("Prehľad pádov"), self._open_crash_overview),
            (tr("Cloud záloha"), self._open_cloud_backup),
            (tr("Rýchle odpovede"), self._open_quick_replies),
        ]
        if BOT_MODULES_AVAILABLE:
            entries.append((tr("Knižnica modulov"), self._open_module_library))
        for label, command in entries:
            ctk.CTkButton(buttons, text=label, height=32, fg_color=BG_PANEL,
                          hover_color=BG_CARD_HOVER, border_width=1,
                          border_color=BORDER, text_color=TEXT_MAIN,
                          font=font(9), corner_radius=RADIUS_SM,
                          command=command).pack(side="left", padx=(0, 6))

        if OUTBOX_AVAILABLE:
            outbox_row = row(tr("Čaká na odoslanie: {count}",
                                count=outbox.count()),
                             tr("Odpovede v ticketoch uložené pri výpadku."))
            ctk.CTkButton(outbox_row, text=tr("Odoslať teraz"), width=120,
                          height=30, fg_color=BG_PANEL,
                          hover_color=BG_CARD_HOVER, border_width=1,
                          border_color=BORDER, text_color=TEXT_MAIN,
                          font=font(9), corner_radius=RADIUS_SM,
                          command=self._flush_outbox).pack(side="right")

        if TELEMETRY_AVAILABLE:
            tel_row = row(tr("Posielať anonymnú telemetriu"),
                          tr("Dobrovoľné. Posiela sa verzia, jazyk a počty "
                             "pádov, nikdy nie e-mail ani názvy botov."))
            self.telemetry_var = ctk.BooleanVar(value=telemetry.enabled())
            ctk.CTkSwitch(tel_row, text="", width=44,
                          variable=self.telemetry_var,
                          command=self._toggle_telemetry, fg_color=BG_INPUT,
                          progress_color=ACCENT,
                          button_color=TEXT_MAIN).pack(side="right")
            tel_buttons = ctk.CTkFrame(card, fg_color="transparent")
            tel_buttons.pack(fill="x", padx=18, pady=(2, 14))
            ctk.CTkButton(tel_buttons, text=tr("Poslať teraz"), height=30,
                          fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                          border_width=1, border_color=BORDER,
                          text_color=TEXT_MAIN, font=font(9),
                          corner_radius=RADIUS_SM,
                          command=self._send_telemetry).pack(side="left")
            if getattr(self, "is_owner_user", False) and ADMIN_CLOUD_AVAILABLE:
                ctk.CTkButton(
                    tel_buttons, text=tr("Súhrn telemetrie"), height=30,
                    fg_color=BG_PANEL, hover_color=BG_CARD_HOVER,
                    border_width=1, border_color=BORDER,
                    text_color=TEXT_MAIN, font=font(9),
                    corner_radius=RADIUS_SM,
                    command=self._open_telemetry_summary).pack(
                    side="left", padx=(6, 0))

    def _open_report_dialog(self, prefill=""):
        if not REPORT_AVAILABLE or self.offline_mode:
            messagebox.showinfo(
                tr("Nahlásiť problém"),
                tr("Nahlásenie problému potrebuje pripojenie k serveru."))
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(tr("Nahlásiť problém"))
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self)
        dialog.grab_set()
        center_window(dialog, 560, 560, self)

        ctk.CTkLabel(dialog, text=tr("Nahlásiť problém"),
                     font=font(17, "bold"), text_color=TEXT_MAIN,
                     anchor="w").pack(fill="x", padx=26, pady=(20, 0))
        ctk.CTkLabel(dialog, text=tr("Ticket uvidíš v záložke Tickety."),
                     font=font(9), text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=26, pady=(2, 10))

        ctk.CTkLabel(dialog, text=tr("Čo sa pokazilo?"), font=font(10, "bold"),
                     text_color=TEXT_DIM, anchor="w").pack(
            fill="x", padx=26, pady=(4, 3))
        description = ctk.CTkTextbox(dialog, height=110, fg_color=BG_INPUT,
                                     border_width=1, border_color=BORDER,
                                     corner_radius=RADIUS_SM,
                                     text_color=TEXT_MAIN, font=font(11),
                                     wrap="word")
        description.pack(fill="x", padx=26)
        if prefill:
            description.insert("1.0", prefill)

        ctk.CTkLabel(dialog, text=tr("Ako to zopakovať (nepovinné)"),
                     font=font(10, "bold"), text_color=TEXT_DIM,
                     anchor="w").pack(fill="x", padx=26, pady=(10, 3))
        steps = ctk.CTkTextbox(dialog, height=80, fg_color=BG_INPUT,
                               border_width=1, border_color=BORDER,
                               corner_radius=RADIUS_SM, text_color=TEXT_MAIN,
                               font=font(11), wrap="word")
        steps.pack(fill="x", padx=26)

        self.report_diag_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            dialog, text=tr("Priložiť diagnostiku (odporúčané)"),
            variable=self.report_diag_var, font=font(10),
            checkbox_width=18, checkbox_height=18, corner_radius=5,
            border_width=2, fg_color=ACCENT, hover_color=ACCENT_HOVER,
            checkmark_color=BG_DARK, text_color=TEXT_MAIN).pack(
            anchor="w", padx=26, pady=(12, 4))

        status = ctk.CTkLabel(dialog, text="", font=font(9),
                              text_color=TEXT_DIM, anchor="w")
        status.pack(fill="x", padx=26, pady=(2, 6))

        send = ctk.CTkButton(dialog, text=tr("Odoslať"), height=38,
                             fg_color=ACCENT, hover_color=ACCENT_HOVER,
                             text_color=BG_DARK, font=font(11, "bold"),
                             corner_radius=RADIUS_SM)
        send.pack(fill="x", padx=26, pady=(0, 16))

        def done(result):
            try:
                dialog.destroy()
            except Exception:
                pass
            messagebox.showinfo(
                tr("Problém nahlásený"),
                tr("Ticket {id} vytvorený.", id=str(result.get("ticket", ""))))

        def failed(error):
            try:
                send.configure(state="normal")
                status.configure(text=tr("Nahlásenie zlyhalo: {e}", e=error),
                                 text_color=ERROR_RED)
            except Exception:
                pass

        def work(text_body, steps_body, with_diag):
            try:
                result = report.submit(text_body, self.user_email,
                                       steps_body, with_diag)
                self._ui_call(lambda: done(result))
            except Exception as e:
                self._ui_call(lambda: failed(e))

        def start_send():
            body = description.get("1.0", "end").strip()
            if not body:
                messagebox.showerror(tr("Nahlásiť problém"),
                                     tr("Napíš, čo sa pokazilo."),
                                     parent=dialog)
                return
            send.configure(state="disabled")
            status.configure(text=tr("Odosielam…"), text_color=TEXT_DIM)
            threading.Thread(
                target=work,
                args=(body, steps.get("1.0", "end").strip(),
                      bool(self.report_diag_var.get())),
                daemon=True).start()

        send.configure(command=start_send)

    def create_appearance_card(self, parent):
        """Karta Vzhľad: palety pre celé GUI (svetlá, čierna, červená...)."""
        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        card.pack(fill="x", padx=8, pady=(0, 12))

        ctk.CTkLabel(card, text=tr("VZHĽAD"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 2))
        ctk.CTkLabel(
            card, text=tr("Téma sa uloží a hneď sa použije na celé okno."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18)

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=14, pady=(10, 16))
        for column in range(3):
            grid.grid_columnconfigure(column, weight=1, uniform="theme")

        self._theme_buttons = {}
        for index, key in enumerate(ui_theme.THEME_NAMES):
            palette = ui_theme.PALETTES[key]
            active = key == ui_theme.current_theme()
            button = ctk.CTkButton(
                grid, text=tr(palette["label"]), height=40,
                fg_color=ACCENT_SOFT if active else BG_PANEL,
                hover_color=BG_CARD_HOVER, border_width=1,
                border_color=ACCENT if active else BORDER,
                text_color=ACCENT if active else TEXT_MAIN,
                font=font(10, "bold" if active else "normal"),
                corner_radius=RADIUS_SM,
                command=lambda k=key: self.after(
                    10, lambda kk=k: self._apply_ui_theme(kk)))
            button.grid(row=index // 3, column=index % 3, sticky="ew",
                        padx=4, pady=4)
            self._theme_buttons[key] = button

    def _apply_ui_theme(self, key):
        """Prepne paletu a znovu postaví okno (farby sa čítajú pri tvorbe)."""
        if key not in ui_theme.PALETTES or key == ui_theme.current_theme():
            return
        page = getattr(self, "_active_page", "Templates")
        before_colors = ui_theme.palette_snapshot()
        ui_theme.apply_palette(key, save=True)
        try:
            ui_theme.apply_theme()
        except Exception:
            pass
        _sync_theme_globals()
        # Otvorené dialógy sú samostatné okná - prefarbíme ich na mieste.
        try:
            ui_theme.retheme_dialogs(self, before_colors,
                                     ui_theme.palette_snapshot())
        except Exception:
            pass
        if not self._rebuild_ui(page, "prestavba témy"):
            messagebox.showinfo(
                tr("Vzhľad"), tr("Tému uvidíš po reštarte aplikácie."))

    def create_cloud_status_card(self, parent):
        """Karta Stav cloudu: overí pravidlá skôr, než na ne narazí mazanie."""
        if self.offline_mode or not CLOUD_STATUS_AVAILABLE:
            return

        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        card.pack(fill="x", padx=8, pady=(12, 0))
        ctk.CTkLabel(card, text=tr("Stav cloudu"), font=font(9, "bold"),
                     text_color=TEXT_FAINT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 4))
        ctk.CTkLabel(
            card,
            text=tr("Overí prihlásenie a Firestore pravidlá (tickety, "
                    "mazanie dát, rola)."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18)

        rows = ctk.CTkFrame(card, fg_color="transparent")
        rows.pack(fill="x", padx=18, pady=(8, 0))

        def render(items):
            try:
                for widget in rows.winfo_children():
                    widget.destroy()
                for item in items or []:
                    row = ctk.CTkFrame(rows, fg_color="transparent")
                    row.pack(fill="x", pady=3)
                    status = item.get("status")
                    color = {"ok": SUCCESS_GREEN, "warn": WARNING}.get(
                        status, ERROR_RED)
                    mark = {"ok": "✓", "warn": "!", "fail": "✕"}.get(status, "?")
                    ctk.CTkLabel(row, text=mark, font=font(11, "bold"),
                                 text_color=color, width=18).pack(side="left")
                    title = item.get("title", "")
                    detail = item.get("detail", "")
                    label = f"{title} — {detail}" if detail else title
                    ctk.CTkLabel(row, text=label, font=font(9),
                                 text_color=TEXT_DIM, anchor="w",
                                 justify="left", wraplength=560).pack(
                        side="left", fill="x", expand=True)
            except Exception:
                pass

        def copy_command():
            try:
                self.clipboard_clear()
                self.clipboard_append(cloud_status.RULES_DEPLOY_COMMAND)
                messagebox.showinfo(tr("Stav cloudu"),
                                    tr("Príkaz skopírovaný do schránky."))
            except Exception:
                pass

        def run_check():
            try:
                button.configure(state="disabled", text=tr("Kontrolujem…"))
            except Exception:
                pass

            def work():
                from auth import FirebaseAuth
                client = FirebaseAuth()
                try:
                    client.load_session()
                except Exception:
                    pass
                items = cloud_status.check(client.id_token or "",
                                           client.email or self.user_email,
                                           client.local_id or "")
                self._ui_call(lambda result=items: done(result))

            def done(items):
                try:
                    button.configure(state="normal", text=tr("Skontrolovať"))
                except Exception:
                    pass
                render(items)

            threading.Thread(target=work, daemon=True).start()

        bar = ctk.CTkFrame(card, fg_color="transparent")
        bar.pack(fill="x", padx=18, pady=(10, 16))
        button = ctk.CTkButton(
            bar, text=tr("Skontrolovať"), fg_color=BG_PANEL,
            hover_color=BG_CARD_HOVER, border_width=1, border_color=BORDER,
            text_color=TEXT_MAIN, height=36, font=font(10),
            corner_radius=RADIUS_SM, command=run_check)
        button.pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(
            bar, text=tr("Kopírovať príkaz"), width=150, fg_color=BG_PANEL,
            hover_color=BG_CARD_HOVER, border_width=1, border_color=BORDER,
            text_color=TEXT_DIM, height=36, font=font(10),
            corner_radius=RADIUS_SM, command=copy_command).pack(
            side="left", padx=(5, 0))

        self.after(500, run_check)

    def create_tickets_poll_card(self, parent):
        """Karta Upozornenia: ako často sa hľadajú nové odpovede od podpory."""
        if self.offline_mode or not TICKETS_AVAILABLE:
            return

        card = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=RADIUS,
                            border_width=1, border_color=BORDER_SOFT)
        card.pack(fill="x", padx=8, pady=(12, 0))
        ctk.CTkLabel(card, text=tr("Upozornenia na odpovede"),
                     font=font(9, "bold"), text_color=TEXT_FAINT,
                     anchor="w").pack(fill="x", padx=18, pady=(14, 4))
        ctk.CTkLabel(
            card,
            text=tr("Nové odpovede sa hľadajú len vtedy, keď je okno "
                    "v popredí a si online. Na pozadí appka neposiela "
                    "žiadne dotazy."),
            font=font(9), text_color=TEXT_DIM, anchor="w", justify="left",
            wraplength=620).pack(fill="x", padx=18)

        labels = {0: tr("Vypnuté"), 1: tr("1 minúta"), 5: tr("5 minút"),
                  15: tr("15 minút"), 30: tr("30 minút")}
        code_of = {label: value for value, label in labels.items()}
        current = get_setting("tickets_poll_minutes",
                              tickets.DEFAULT_POLL_MINUTES)
        try:
            current = int(current)
        except (TypeError, ValueError):
            current = tickets.DEFAULT_POLL_MINUTES
        if current not in labels:
            current = tickets.DEFAULT_POLL_MINUTES
        self.tickets_poll_var = ctk.StringVar(value=labels[current])

        def changed(_value=None):
            value = code_of.get(self.tickets_poll_var.get(),
                                tickets.DEFAULT_POLL_MINUTES)
            save_setting("tickets_poll_minutes", value)
            if value:
                # Nové nastavenie sa má prejaviť hneď, nie až po starom termine.
                self._tickets_last_poll = None
                try:
                    self.after(600, self._tickets_poll_once)
                except Exception:
                    pass

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(10, 16))
        ctk.CTkLabel(row, text=tr("Interval kontroly"), font=font(10),
                     text_color=TEXT_DIM, anchor="w").pack(side="left")
        ctk.CTkOptionMenu(
            row, variable=self.tickets_poll_var,
            values=[labels[value] for value in tickets.POLL_OPTIONS],
            command=changed, width=150, height=34, font=font(10),
            fg_color=BG_INPUT, button_color=BG_PANEL,
            button_hover_color=BG_CARD_HOVER, text_color=TEXT_MAIN,
            dropdown_fg_color=BG_PANEL,
            dropdown_text_color=TEXT_MAIN).pack(side="right")

    def export_user_data(self):
        """Uloží profil, tickety a lokálne nastavenia do jedného ZIPu."""
        if not DATA_EXPORT_AVAILABLE:
            messagebox.showerror(tr("Chyba"), tr("Export dát nie je dostupný."))
            return
        path = filedialog.asksaveasfilename(
            title=tr("Exportovať moje dáta"), defaultextension=".zip",
            initialfile=f"botforge-data-{time.strftime('%Y%m%d-%H%M')}.zip",
            filetypes=[("ZIP", "*.zip")])
        if not path:
            return

        def work():
            from auth import FirebaseAuth
            client = FirebaseAuth()
            token = ""
            if not self.offline_mode:
                try:
                    client.load_session()
                    token = client.id_token or ""
                except Exception:
                    token = ""
            return data_export.export(path, token,
                                      client.email or self.user_email,
                                      client.local_id or "")

        def done(summary):
            messagebox.showinfo(
                tr("Export dát"),
                tr("Export uložený do {path}",
                   path=summary.get("path", path)) + "\n"
                + tr("Tickety: {count}", count=summary.get("tickets", 0)))

        def failed(message):
            messagebox.showerror(tr("Export dát"), message)

        def runner():
            try:
                summary = work()
            except Exception as e:
                self._ui_call(lambda msg=str(e): failed(msg))
                return
            self._ui_call(lambda result=summary: done(result))

        threading.Thread(target=runner, daemon=True).start()

    def _toggle_animations(self):
        enabled = bool(self.animations_var.get())
        ui_theme.set_animations(enabled)
        save_setting("animations", enabled)

    def _change_language(self, code):
        """Switch language and rebuild the whole window in that language."""
        if not code or code == get_language():
            return
        save_language(code)
        self._rebuild_ui()

    @staticmethod
    def _is_dialog(widget):
        """True pre samostatné okno (dialóg), ktoré prestavba nezavrie."""
        try:
            return widget.winfo_class() == "Toplevel"
        except Exception:
            return False

    @staticmethod
    def _find_scrollable(widget):
        """Prvý CTkScrollableFrame v strome widgetu (alebo None)."""
        queue_ = [widget]
        while queue_:
            node = queue_.pop(0)
            try:
                if isinstance(node, ctk.CTkScrollableFrame):
                    return node
                queue_.extend(node.winfo_children())
            except Exception:
                continue
        return None

    def _remember_scroll(self, name):
        """Zapamätá si pozíciu scrollu stránky pred skrytím."""
        page = getattr(self, "pages", {}).get(name)
        if page is None:
            return
        canvas = getattr(self._find_scrollable(page), "_parent_canvas", None)
        if canvas is None:
            return
        try:
            self._scroll_memory[name] = float(canvas.yview()[0])
        except Exception:
            pass

    def _restore_scroll(self, name):
        """Vráti stránke pozíciu scrollu, keď sa znova zobrazí."""
        value = getattr(self, "_scroll_memory", {}).get(name)
        if not value:
            return

        def apply():
            page = getattr(self, "pages", {}).get(name)
            if page is None:
                return
            canvas = getattr(self._find_scrollable(page),
                             "_parent_canvas", None)
            if canvas is None:
                return
            try:
                canvas.yview_moveto(value)
            except Exception:
                pass

        try:
            self.after(30, apply)
        except Exception:
            pass

    def _code_editor_text(self):
        """Text editora, aby ho prestavba okna nezmazala."""
        editor = getattr(self, "code_editor", None)
        if editor is None:
            return None
        try:
            return editor.get("1.0", "end-1c")
        except Exception:
            return None

    def _restore_code_text(self, text):
        editor = getattr(self, "code_editor", None)
        if text is None or editor is None:
            return
        try:
            editor.delete("1.0", "end")
            editor.insert("1.0", text)
        except Exception:
            pass

    def _restore_toast(self, info):
        """Obnoví toast so zvyšným časom (prestavba ho nesmie zhodiť)."""
        if not info:
            return
        remaining = info.get("expires", 0) - time.time()
        if remaining <= 0.2:
            return
        try:
            self._show_toast(info["title"], info["message"], info["kind"],
                             int(remaining * 1000))
        except Exception:
            pass

    def _rebuild_ui(self, page=None, reason="prestavba okna"):
        """Znovu postaví okno (téma/jazyk) bez straty stavu.

        Otvorené dialógy sú samostatné okná, takže zostávajú; toast sa
        obnoví, badge a scroll sa vrátia a callbacky z pozadia so starou
        generáciou sa pri vyprázdnení fronty zahodia.
        """
        page = page or getattr(self, "_active_page", None) or "Templates"
        editor_text = self._code_editor_text()
        toast = getattr(self, "_toast_info", None)
        alerts = getattr(self, "_bot_alerts", 0)
        if getattr(self, "_active_page", None):
            self._remember_scroll(self._active_page)

        self._ui_gen = getattr(self, "_ui_gen", 0) + 1
        self._active_page = None
        for widget in list(self.winfo_children()):
            if self._is_dialog(widget):
                continue
            try:
                widget.destroy()
            except Exception:
                pass
        self.pages = {}
        self.bot_widgets = {}
        self.nav_buttons = {}
        self._theme_buttons = {}
        self._toast = None
        try:
            self.build_ui()
            self._restore_code_text(editor_text)
            if page == "Admin" and not getattr(self, "is_admin_user", False):
                page = "Templates"
            if page and page != getattr(self, "_active_page", None):
                self.switch_page(page, animate=False)
            # Badge a notifikácie patria novým widgetom.
            self._bot_alerts = alerts
            self._set_runner_alert(alerts)
            if not self.offline_mode:
                self._update_tickets_alert()
            # Nové widgety potrebujú nový tick, inak sidebar zamrzne a
            # watchdog notifikácie prestanú chodiť.
            self.start_monitor()
            if getattr(self, "is_admin_user", False):
                self._apply_admin_roles(self.is_admin_user,
                                        self.is_owner_user)
            self._restore_toast(toast)
            return True
        except Exception as e:
            log_exception(e, reason)
            return False

    # ---------- TUTORIÁL ----------
    def start_tutorial(self):
        """Otvorí krátky sprievodcu v aktuálnom jazyku appky."""
        try:
            from tutorial import show_tutorial
            show_tutorial(self)
        except Exception as e:
            log_exception(e, "tutoriál")
            messagebox.showerror(APP_NAME,
                                 tr("Tutoriál sa nepodarilo otvoriť: {e}", e=e))


# ---------- ŠTART ----------
def _run_self_test() -> int:
    """Overí, že sa v exe načítajú všetky moduly a dáta."""
    ok = True
    lines = [f"{APP_NAME} {APP_VERSION}"]

    try:
        import platform
        lines.append(f"Python: {platform.python_version()}")
        lines.append(f"Frozen: {getattr(sys, 'frozen', False)}")
    except Exception as e:
        ok = False
        lines.append(f"Prostredie: CHYBA - {e}")

    for name in ("auth", "admin", "bot_commands", "process_manager", "updater",
                 "bot_history", "scheduler", "autostart", "tray", "report",
                 "project_write", "admin_cloud", "notify", "token_vault",
                 "outbox", "telemetry", "fixes", "smoke_test",
                 "security_audit", "crash_advisor", "bot_modules",
                 "bot_import", "bot_export", "secret_scan", "rollback",
                 "crash_overview", "quick_replies", "cloud_backup",
                 "update_manifest"):
        try:
            __import__(name)
            lines.append(f"{name}: OK")
        except Exception as e:
            ok = False
            lines.append(f"{name}: CHYBA - {e}")

    try:
        import bot_commands
        lines.append(f"Príkazy: {len(bot_commands.COMMANDS)}")
    except Exception:
        pass

    # Zašifrovaná záloha (overí aj cryptography v zbundlovanom exe).
    try:
        import shutil
        import tempfile
        import backup
        folder = tempfile.mkdtemp(prefix="bf-selftest-")
        target = os.path.join(folder, "zaloha.bfpack")
        try:
            backup.export_package(target, [], "self-test")
            encrypted = backup.is_encrypted(target)
            readable = backup.read_package(target, "self-test").get("format") == backup.FORMAT
            wrong_rejected = False
            try:
                backup.read_package(target, "zle-heslo")
            except ValueError:
                wrong_rejected = True
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        if encrypted and readable and wrong_rejected:
            lines.append("Záloha: OK (šifrovaná)")
        else:
            ok = False
            lines.append("Záloha: CHYBA - round-trip")
    except Exception as e:
        ok = False
        lines.append(f"Záloha: CHYBA - {e}")

    from app_config import node_command, python_command
    try:
        lines.append("Python: " + " ".join(python_command("bot.py")))
    except Exception as e:
        lines.append(f"Python: CHYBA - {e}")

    try:
        lines.append("Node: " + " ".join(node_command("index.js")))
    except Exception as e:
        lines.append(f"Node: CHYBA - {e}")

    key = app_data_dir() / "firebase_admin_key.json"
    lines.append(f"Admin kľúč: {'OK' if key.exists() else 'CHÝBA (AppData)'}")

    # Watchdog: posledny pad sa musi ulozit aj v zbundlovanom exe.
    try:
        import process_manager
        probe = process_manager.BotProcess("self-test", os.getcwd(), "bot.py")
        probe._record_crash("crash", code=1, signal="self-test")
        crash = probe.last_crash
        if crash.get("reason") == "crash" and crash.get("code") == 1:
            lines.append("Watchdog: OK")
        else:
            ok = False
            lines.append("Watchdog: CHYBA - crash sa neuložil")
    except Exception as e:
        ok = False
        lines.append(f"Watchdog: CHYBA - {e}")

    # UI smoke: skryté okno + widgety odhalia chýbajúcu CustomTkinter tému
    # (presne chyba blue.json), ktorú importy samotné nezachytia.
    try:
        import customtkinter as ctk_self
        root = ctk_self.CTk()
        root.withdraw()
        frame = ctk_self.CTkFrame(root)
        ctk_self.CTkButton(frame, text="ok").pack()
        ctk_self.CTkEntry(frame).pack()
        ctk_self.CTkLabel(frame, text="ok").pack()
        root.update_idletasks()
        root.destroy()
        lines.append("UI: OK")
    except Exception as e:
        message = str(e)
        headless = os.getenv("CI") and (
            "display" in message.lower() or "tcl" in message.lower())
        if headless:
            lines.append(f"UI: SKIP (bez displeja v CI) - {message}")
        else:
            ok = False
            lines.append(f"UI: CHYBA - {message}")

    icon = resource_path("icon.ico")
    lines.append(f"Ikona: {icon} ({'OK' if os.path.exists(icon) else 'CHÝBA'})")
    lines.append(f"Dáta: {app_data_dir()}")

    text = "\n".join(lines) + "\n"
    try:
        Path("self_test.log").write_text(text, encoding="utf-8")
    except OSError:
        pass
    print(text, end="")
    return 0 if ok else 1


def main() -> int:
    setup_crash_log()

    if "--self-test" in sys.argv:
        return _run_self_test()

    # Nový .exe potvrdí štart; updater inak vráti .bak.
    mark_update_ok()

    # Jedna inštancia naraz - dve by si prepisovali bots.json a spúšťali
    # duplicitné bot procesy.
    if not acquire_single_instance():
        messagebox.showwarning(APP_NAME, tr("Dexner BotForge už beží."))
        return 0

    try:
        from login_window import LoginWindow
    except Exception as e:
        log_exception(e, "import login_window")
        messagebox.showerror(APP_NAME,
                             tr("Aplikáciu sa nepodarilo spustiť:\n{e}", e=e))
        return 1

    login = LoginWindow()
    login.report_callback_exception = (
        lambda exc, val, tb: log_exception(val, "Tk callback (login)")
    )
    login.mainloop()

    if not login.logged_in_user:
        return 0

    try:
        app = BotForge(user_email=login.logged_in_user,
                       offline=getattr(login, "offline", False))
    except Exception as e:
        log_exception(e, "štart aplikácie")
        messagebox.showerror(APP_NAME,
                             tr("Aplikáciu sa nepodarilo spustiť:\n{e}", e=e))
        return 1

    app.report_callback_exception = (
        lambda exc, val, tb: log_exception(val, "Tk callback")
    )

    if UPDATER_AVAILABLE:
        def silent_update_check():
            time.sleep(2)
            try:
                updater = Updater()
                has_update, _ = updater.check_for_updates()
                if has_update:
                    app._ui_call(lambda: UpdateWindow(app, updater))
            except Exception:
                pass

        threading.Thread(target=silent_update_check, daemon=True).start()

    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
