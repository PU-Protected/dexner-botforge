"""
Dexner BotForge - Process Manager
Správa bežiacich botov: spustenie, zastavenie, monitoring, limity, auto-restart.
"""

import atexit
import json
import os
import shutil
import subprocess
import threading
import time
from datetime import datetime

import psutil

from app_config import (APP_DATA_DIR, app_dir, node_command, npm_binary,
                       python_binary, python_command)
from i18n import tr

CONFIG_FILE = str(APP_DATA_DIR / "bots.json")
LOG_DIR = APP_DATA_DIR / "logs"
BACKUP_DIR = APP_DATA_DIR / "backups"
LOG_MAX_BYTES = 2 * 1024 * 1024
MAX_LOG_LINES = 500
MAX_RESTARTS = 5
RESTART_DELAY = 3
WATCHDOG_COOLDOWN = 90      # s - dva reštarty kvôli odpojeniu bližšie k sebe nemajú zmysel
DISCONNECT_GRACE = 4        # s - po tejto dobe od odpojenia watchdog zasiahne
CRASH_TAIL_LINES = 40       # koľko riadkov logu sa uloží k poslednému pádu
LOG_FLUSH_GRACE = 0.25      # s - kým čítanie výstupu dobehne, nech chýba posledný riadok
# Riadky, ktorými sa bot hlási ako odpojený od Discordu. Zámerne len
# transportné chyby - fatálne chyby (zlý token) sa reštartom nevyriešia.
DISCONNECT_PATTERNS = (
    "shard disconnected",
    "disconnected from discord",
    "websocket closed with",
    "connection reset by peer",
    "cannot connect to host",
    "event loop is closed",
)
DISK_CACHE_SECONDS = 15
CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _redact(text: str) -> str:
    """Nahradí tajomstvá hviezdičkami pred zápisom do logu / bots.json."""
    try:
        from diagnostics import redact
        return redact(text)
    except Exception:
        return text


def _sanitize_crash(crash) -> dict:
    """Očistí uložený pád (aj staré bots.json z disku)."""
    if not isinstance(crash, dict):
        return {}
    out = dict(crash)
    for key in ("reason", "signal", "tail"):
        if isinstance(out.get(key), str):
            out[key] = _redact(out[key])
    return out

DEFAULT_LIMITS = {"cpu": 80, "ram_mb": 512, "disk_mb": 2048}
LIMIT_ACTIONS = ("warn", "stop")
DISK_SKIP_DIRS = {
    ".git", ".idea", ".mypy_cache", ".pytest_cache", ".venv",
    "__pycache__", "env", "node_modules", "venv",
}


def _empty_stats() -> dict:
    return {
        "running": False,
        "cpu": 0,
        "ram_mb": 0,
        "disk_mb": 0,
        "disk_read_mbps": 0,
        "disk_write_mbps": 0,
        "uptime": "—",
        "threads": 0,
        "pid": None,
        "processes": 0,
        "restarts": 0,
        "limits": dict(DEFAULT_LIMITS),
        "limit_enabled": False,
        "limit_action": "stop",
        "over": {"cpu": False, "ram": False, "disk": False},
        "limit_hit": False,
    }


def _safe_filename(name: str) -> str:
    """Bezpečný názov log súboru."""
    cleaned = "".join(ch for ch in (name or "bot")
                      if ch.isalnum() or ch in "-_. ")
    return (cleaned.strip() or "bot")[:60]


def _clamp(value, low, high, fallback):
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return fallback


try:
    import bot_history
except Exception:          # história je voliteľná - boty musia bežať ďalej
    bot_history = None

try:
    from scheduler import gate as restart_gate
except Exception:          # bez plánovača sa použije pôvodný reštart
    restart_gate = None


class _ForeignProcess:
    """Proces z predošlého behu appky (Popen-like pre ``_terminate_tree``)."""

    def __init__(self, proc):
        self.pid = proc.pid
        self.stdout = None
        self._proc = proc

    def poll(self):
        try:
            if self._proc.is_running() and self._proc.status() != psutil.STATUS_ZOMBIE:
                return None
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
        return 1

    def wait(self, timeout=None):
        end = time.time() + (timeout or 0)
        while self.poll() is None and time.time() < end:
            time.sleep(0.1)
        return 0


class BotProcess:
    """Reprezentuje jedného bežiaceho bota."""

    def __init__(self, name: str, project_dir: str, main_script: str = "bot.py",
                 auto_restart: bool = True, limits: dict | None = None,
                 limit_enabled: bool = False, limit_action: str = "stop",
                 watchdog_enabled: bool = True, last_crash: dict | None = None):
        self.name = name
        self.project_dir = project_dir
        self.main_script = main_script
        self.auto_restart = auto_restart
        self.watchdog_enabled = bool(watchdog_enabled)
        self.last_crash = _sanitize_crash(last_crash)
        self.persist_callback = None
        self._events = []
        self._disconnect_at = 0.0
        self._disconnect_line = ""
        self._last_watchdog_at = 0.0

        self.limits = dict(DEFAULT_LIMITS)
        if isinstance(limits, dict):
            self.limits["cpu"] = _clamp(limits.get("cpu"), 5, 100, self.limits["cpu"])
            self.limits["ram_mb"] = _clamp(limits.get("ram_mb"), 64, 32768,
                                           self.limits["ram_mb"])
            self.limits["disk_mb"] = _clamp(limits.get("disk_mb"), 16, 1048576,
                                            self.limits["disk_mb"])
        self.limit_enabled = bool(limit_enabled)
        self.limit_action = limit_action if limit_action in LIMIT_ACTIONS else "stop"

        self.process = None
        self.started_at = None
        self.log_buffer = []
        self.log_path = LOG_DIR / f"{_safe_filename(name)}.log"

        self._lock = threading.Lock()
        self._children = set()      # PIDy potomkov (aj po osirení)
        # Záznam o spustenom procese - podľa neho spoznáme po reštarte appky
        # vlastného bota a nič cudzie neukončíme.
        self._pid = None
        self._pid_created = 0.0
        self._pid_cmdline = []
        self.detached = False       # nechaný bežať po zatvorení appky
        self._restart_count = 0
        self._manual_stop = False
        self._stop_event = threading.Event()
        self._monitor_thread = None
        self._disk_cache_mb = 0.0
        self._disk_cache_at = 0.0
        self._io_prev = None
        self._limit_hits = {}
        self._warn_at = {}
        self._sanitize_log_file()

    # ---------- PRÍKAZ ----------
    def _command(self) -> list[str]:
        if self.main_script.lower().endswith(".js"):
            return node_command(self.main_script)
        return python_command(self.main_script)

    def dependency_command(self) -> list[str] | None:
        """Príkaz na doinštalovanie závislostí projektu (alebo None)."""
        is_js = self.main_script.lower().endswith((".js", ".mjs", ".cjs"))
        package = os.path.join(self.project_dir, "package.json")
        requirements = os.path.join(self.project_dir, "requirements.txt")
        if is_js:
            if not os.path.exists(package):
                return None
            return [npm_binary(), "install"]
        if not os.path.exists(requirements):
            return None
        return [python_binary(), "-m", "pip", "install", "-r", "requirements.txt"]

    def install_dependencies(self) -> tuple[bool, str]:
        """Nainštaluje requirements.txt / package.json a výstup píše do logu."""
        try:
            command = self.dependency_command()
        except Exception as e:
            return False, str(e)
        if not command:
            return False, tr("Projekt nemá requirements.txt ani package.json.")

        self._log(tr("[BOTFORGE] Inštalácia závislostí: {command}",
                     command=" ".join(command)))
        try:
            proc = subprocess.Popen(
                command,
                cwd=self.project_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                creationflags=CREATE_NO_WINDOW,
            )
            for line in iter(proc.stdout.readline, ""):
                if line:
                    self._log(line.rstrip("\r\n"))
            code = proc.wait(timeout=900)
        except Exception as e:
            return False, tr("Inštalácia zlyhala: {e}", e=e)

        if code == 0:
            return True, tr("Závislosti nainštalované.")
        return False, tr("Inštalácia zlyhala (kód {code}).", code=code)

    # ---------- ZÁZNAM O PROCESE ----------
    def _remember_pid(self):
        """Zapamätá si PID, čas vytvorenia a príkaz procesu (pre sweep)."""
        try:
            info = psutil.Process(self.process.pid)
            self._pid = self.process.pid
            self._pid_created = info.create_time()
            self._pid_cmdline = info.cmdline()
        except Exception:
            self._forget_pid()

    def _forget_pid(self):
        """Zabudne záznam o procese (už nebeží alebo ho nahradil nový)."""
        self._pid = None
        self._pid_created = 0.0
        self._pid_cmdline = []

    def _orphan(self):
        """Vráti proces z predošlého behu, len ak presne sedí so záznamom.

        Zhoda musí byť na PID, čas vytvorenia procesu, príkaz aj pracovný
        priečinok - inak ide o cudzí proces (napr. po znovupoužití PID).
        """
        if not self._pid or self.process is not None:
            return None
        try:
            proc = psutil.Process(self._pid)
            if abs(proc.create_time() - self._pid_created) > 1.0:
                return None
            if proc.cmdline() != self._pid_cmdline:
                return None
            if proc.cwd() != self.project_dir:
                return None
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            return None
        return proc

    def _running_target(self):
        """Popen tohto behu alebo overený proces z predošlého behu."""
        if self.process is not None:
            return self.process
        orphan = self._orphan()
        return _ForeignProcess(orphan) if orphan is not None else None

    def _spawn(self):
        env = None
        try:
            import token_vault
            secrets = token_vault.env_for(self.name)
            if secrets:
                env = dict(os.environ)
                env.update(secrets)
        except Exception:
            env = None
        return subprocess.Popen(
            self._command(),
            cwd=self.project_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env,
            creationflags=CREATE_NO_WINDOW,
        )

    # ---------- SPUSTENIE ----------
    def start(self):
        """Spustí bota ako subprocess."""
        if self.is_running():
            return False, tr("Bot už beží.")

        other = self._orphan()
        if other is not None:
            return False, tr("Bot '{name}' už beží z predošlého spustenia "
                             "(PID {pid}).", name=self.name, pid=other.pid)

        if not os.path.isdir(self.project_dir):
            return False, tr("Priečinok {path} neexistuje.", path=self.project_dir)

        script_path = os.path.join(self.project_dir, self.main_script)
        if not os.path.exists(script_path):
            return False, tr("Súbor {name} neexistuje.", name=self.main_script)

        try:
            self._manual_stop = False
            self._stop_event.clear()
            self._restart_count = 0
            self._disconnect_at = 0.0
            self._disconnect_line = ""
            self._limit_hits = {}
            self._warn_at = {}
            self._io_prev = None
            self._disk_cache_at = 0.0
            self.detached = False

            self._rotate_log()
            self.process = self._spawn()
            self._remember_pid()
            self._persist()
            self.started_at = datetime.now()
            with self._lock:
                self.log_buffer = []
            self._log(tr("[BOTFORGE] Bot '{name}' spustený (PID {pid})",
                         name=self.name, pid=self.process.pid))
            self._history("start", tr("Bot '{name}' spustený.", name=self.name),
                          pid=self.process.pid)
            if restart_gate is not None:
                restart_gate.reset(self.name)

            threading.Thread(
                target=self._read_output, args=(self.process,), daemon=True
            ).start()

            # Monitor beží vždy: sleduje pád, auto-restart aj limity.
            if self._monitor_thread is None or not self._monitor_thread.is_alive():
                self._monitor_thread = threading.Thread(target=self._monitor, daemon=True)
                self._monitor_thread.start()

            return True, tr("Bot {name} spustený (PID {pid})",
                            name=self.name, pid=self.process.pid)

        except RuntimeError as e:
            return False, str(e)
        except Exception as e:
            return False, tr("Chyba pri spustení: {e}", e=e)

    # ---------- ČÍTANIE VÝSTUPU ----------
    def _read_output(self, process):
        """Číta stdout/stderr konkrétneho procesu riadok po riadku."""
        if not process or not process.stdout:
            return
        try:
            for line in iter(process.stdout.readline, ""):
                if line:
                    self._log(line.rstrip("\r\n"))
        except Exception:
            pass

    def _log(self, text: str):
        # Tokeny a API kľúče sa do logu nikdy nesmú dostať v plaintext-e.
        text = _redact(text)
        with self._lock:
            self.log_buffer.append(text)
            if len(self.log_buffer) > MAX_LOG_LINES:
                self.log_buffer = self.log_buffer[-MAX_LOG_LINES:]
            try:
                LOG_DIR.mkdir(parents=True, exist_ok=True)
                with open(self.log_path, "a", encoding="utf-8",
                          errors="replace") as f:
                    f.write(text + "\n")
            except OSError:
                pass
        self._detect_disconnect(text)

    def _rotate_log(self):
        """Veľký log presunie nabok, aby nerástol donekonečna."""
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            if self.log_path.exists() and self.log_path.stat().st_size > LOG_MAX_BYTES:
                backup = self.log_path.with_name(self.log_path.stem + ".1.log")
                if backup.exists():
                    backup.unlink()
                self.log_path.rename(backup)
        except OSError:
            pass

    def _sanitize_log_file(self):
        """Prepíše starý log bez tajomstiev (platí aj pre logy spred redakcie)."""
        try:
            if not self.log_path.exists():
                return
            if self.log_path.stat().st_size > LOG_MAX_BYTES:
                return
            raw = self.log_path.read_text(encoding="utf-8", errors="replace")
            cleaned = _redact(raw)
            if cleaned == raw:
                return
            tmp = self.log_path.with_name(self.log_path.name + ".tmp")
            tmp.write_text(cleaned, encoding="utf-8")
            os.replace(tmp, self.log_path)
        except OSError:
            pass

    # ---------- WATCHDOG ----------
    def _event(self, kind: str, message: str, **extra):
        """Udalosť pre UI (toast, odznak). Drží sa len posledných 50."""
        event = {
            "kind": kind,
            "bot": self.name,
            "message": message,
            "at": datetime.now().isoformat(timespec="seconds"),
        }
        event.update(extra)
        with self._lock:
            self._events.append(event)
            # Držíme len posledných 50 - inak by pri dlhom behu rástla pamäť.
            del self._events[:-50]

    def _history(self, kind: str, message: str = "", **extra):
        # Zapíše udalosť do histórie behu (z nej sa počíta uptime).
        if bot_history is None:
            return
        try:
            bot_history.record(self.name, kind, message, **extra)
        except Exception:
            pass

    def pop_events(self) -> list:
        """Vráti a vymaže udalosti watchdoga (volá UI vlákno)."""
        with self._lock:
            events, self._events = self._events, []
        return events

    def _persist(self):
        """Uloží zmenu stavu bota (posledný pád, watchdog) na disk."""
        try:
            if self.persist_callback:
                self.persist_callback()
        except Exception:
            pass

    def _record_crash(self, reason: str, code=None, signal: str = ""):
        """Uloží posledný pád: čas, dôvod a koniec logu (prežije reštart appky)."""
        at = datetime.now()
        self._history("crash", _redact(reason)[:300], code=code)
        self.last_crash = {
            "at": at.isoformat(timespec="seconds"),
            "display": at.strftime("%d.%m.%Y %H:%M:%S"),
            "reason": _redact(reason),
            "code": code,
            "signal": _redact((signal or "")[:200]),
            "tail": _redact(self.get_log(last_n=CRASH_TAIL_LINES)[-6000:]),
        }
        self._persist()

    def _wait_backoff(self, seconds: float) -> bool:
        """Čaká na backoff, ale Stop preruší okamžite."""
        end = time.time() + max(0.0, seconds)
        while time.time() < end:
            if self._manual_stop:
                return False
            time.sleep(0.1)
        return not self._manual_stop

    def _track_children(self, proc):
        """Zapamätá si potomkov bota, aby sa dali ukončiť aj po páde.

        Po smrti rodiča sa z jeho detí stanú siroty, ktoré už cez
        ``children()`` nenájdeme - preto si ich držíme priebežne.
        """
        try:
            alive = {c.pid for c in psutil.Process(proc.pid).children(recursive=True)}
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            alive = set()
        self._children = alive | {pid for pid in self._children
                                  if psutil.pid_exists(pid)}

    def _terminate_tree(self, proc, timeout: float = 5.0) -> bool:
        """Ukončí proces, jeho potomkov aj deti, ktoré ostali po páde.

        Vráti True, keď ešte niečo bežalo a bolo to ukončené.
        """
        running = proc is not None and proc.poll() is None
        parent = None
        targets = []
        if running:
            try:
                parent = psutil.Process(proc.pid)
                targets = parent.children(recursive=True)
            except psutil.NoSuchProcess:
                pass
        for pid in list(self._children):
            if all(p.pid != pid for p in targets):
                try:
                    targets.append(psutil.Process(pid))
                except psutil.NoSuchProcess:
                    pass
        if parent is not None:
            targets.append(parent)          # rodič až po svojich deťoch
        if not targets:
            self._children = set()
            return False

        for p in targets:
            try:
                p.terminate()
            except Exception:
                pass
        deadline = time.time() + timeout
        while running and time.time() < deadline and proc.poll() is None:
            time.sleep(0.1)
        for p in targets:                   # čo prežilo terminate, dostane kill
            try:
                if p.is_running():
                    p.kill()
            except Exception:
                pass

        self._children = set()
        if proc is not None:
            try:
                proc.wait(timeout=2)
            except Exception:
                pass
            try:
                if proc.stdout:
                    proc.stdout.close()     # ukončí aj čítacie vlákno
            except Exception:
                pass
        return True

    def _spawn_restarted(self) -> bool:
        """Spustí nový proces a napojí naň čítanie výstupu."""
        try:
            self._rotate_log()
            self.process = self._spawn()
            self._remember_pid()
            self.started_at = datetime.now()
            self._io_prev = None
            self._disk_cache_at = 0.0
            self._disconnect_at = 0.0
            self._disconnect_line = ""
            threading.Thread(target=self._read_output,
                             args=(self.process,), daemon=True).start()
            return True
        except Exception as e:
            self._log(tr("[BOTFORGE] ❌ Chyba pri reštarte: {e}", e=e))
            self.process = None
            self.started_at = None
            return False

    def _handle_failure(self, reason: str, code=None, signal: str = "") -> bool:
        """Po páde / odpojení uloží crash a podľa nastavenia reštartuje.

        True = beží nový proces a monitor má pokračovať, False = skončiť.
        """
        started = self.started_at
        runtime = (datetime.now() - started).total_seconds() if started else 0
        # Pri odpojení proces stále žije. Musí zomrieť skôr, než spustíme nový,
        # inak by po reštarte bežali dve inštancie bota (a dve pripojenia).
        if self._terminate_tree(self.process):
            self._log(tr("[BOTFORGE] Bot '{name}' zastavený.", name=self.name))
        # Proces mohol skončiť skôr, než čítacie vlákno stihlo posledné riadky.
        time.sleep(LOG_FLUSH_GRACE)
        self._forget_pid()
        self._record_crash(reason, code=code, signal=signal)
        self.process = None
        self.started_at = None
        self._disconnect_at = 0.0
        self._disconnect_line = ""
        self._last_watchdog_at = time.time()

        if not self.watchdog_enabled:
            message = tr(
                "[BOTFORGE] ⚠️ Bot '{name}' sa odpojil od Discordu ({detail}). "
                "Watchdog je vypnutý."
                if reason == "disconnect" else
                "[BOTFORGE] ⚠️ Bot '{name}' spadol (kód: {code}). "
                "Watchdog je vypnutý.",
                name=self.name, code=code, detail=(signal or "?")[:120])
            self._log(message)
            self._event("stopped" if reason == "disconnect" else "crashed",
                        message, reason=reason, code=code)
            return False

        if runtime >= 60:
            self._restart_count = 0
        self._restart_count += 1

        gate_delay = None
        if restart_gate is not None:
            allowed, gate_delay = restart_gate.allow(self.name)
            if not allowed:
                message = tr(
                    "[BOTFORGE] ❌ Bot '{name}' sa reštartoval príliš často. "
                    "Auto-restart zastavený.", name=self.name)
                self._log(message)
                self._event("gaveup", message, reason=reason, code=code)
                self._history("gaveup", message)
                return False

        if self._restart_count > MAX_RESTARTS:
            message = tr(
                "[BOTFORGE] ❌ Bot '{name}' spadol {count}x. "
                "Auto-restart zastavený.",
                name=self.name, count=MAX_RESTARTS)
            self._log(message)
            self._event("gaveup", message, reason=reason, code=code)
            self._history("gaveup", message)
            return False

        delay = int(min(RESTART_DELAY * (2 ** (self._restart_count - 1)), 60))
        if gate_delay is not None:
            delay = int(max(0, min(gate_delay, 300)))
        message = tr(
            "[BOTFORGE] ⚠️ Bot '{name}' sa odpojil ({detail}). "
            "Reštartujem ({current}/{max}) o {delay}s..."
            if reason == "disconnect" else
            "[BOTFORGE] ⚠️ Bot '{name}' spadol (kód: {code}). "
            "Reštartujem ({current}/{max}) o {delay}s...",
            name=self.name, code=code, detail=(signal or "?")[:120],
            current=self._restart_count, max=MAX_RESTARTS, delay=delay)
        self._log(message)
        self._event("crashed", message, reason=reason, code=code,
                    signal=signal, delay=delay)

        if not self._wait_backoff(delay):
            return False
        if not self._spawn_restarted():
            return False

        message = tr("[BOTFORGE] 🔄 Bot '{name}' reštartovaný (PID {pid})",
                     name=self.name, pid=self.process.pid)
        self._log(message)
        self._event("restarted",
                    tr("Bot '{name}' bol automaticky reštartovaný.",
                       name=self.name))
        self._history("restart",
                      tr("Bot '{name}' bol automaticky reštartovaný.",
                         name=self.name), pid=self.process.pid)
        return True

    def _detect_disconnect(self, text: str):
        """Z logu pozná odpojenie od Discordu a nechá zasiahnuť monitor."""
        if not self.watchdog_enabled or self._manual_stop:
            return
        line = (text or "").strip()
        if not line or len(line) > 400 or self._disconnect_at:
            return
        lower = line.lower()
        if not any(pattern in lower for pattern in DISCONNECT_PATTERNS):
            return
        if time.time() - self._last_watchdog_at < WATCHDOG_COOLDOWN:
            return
        if not self.is_running():
            return
        self._disconnect_at = time.time()
        self._disconnect_line = line

    # ---------- MONITOR / AUTO-RESTART / LIMITY ----------
    def _monitor(self):
        """Sleduje proces, rieši pád aj odpojenie a uplatňuje limity."""
        while not self._manual_stop:
            if self._stop_event.wait(timeout=0.5):
                break
            if self._manual_stop:
                break

            proc = self.process
            if proc is None:
                break

            if proc.poll() is None:
                self._track_children(proc)

            exited = proc.poll() is not None

            # Odpojenie: proces žije, ale bot vypadol z Discordu.
            if (not exited and self._disconnect_at
                    and time.time() - self._disconnect_at >= DISCONNECT_GRACE):
                line = self._disconnect_line
                self._disconnect_at = 0.0
                self._disconnect_line = ""
                if self._handle_failure("disconnect", None, line):
                    continue
                break

            if exited:
                if self._handle_failure("crash", proc.returncode, ""):
                    continue
                break

            if self.limit_enabled:
                self._check_limits()

    def _check_limits(self):
        """Uplatní CPU/RAM/disk limit. Krátke špičky ignoruje."""
        stats = self.get_stats()
        if not stats["running"]:
            return

        over = stats["over"]
        for key in ("cpu", "ram", "disk"):
            if not over.get(key):
                self._limit_hits[key] = 0
                continue

            self._limit_hits[key] = self._limit_hits.get(key, 0) + 1
            if self._limit_hits[key] < 2:
                continue

            limit = stats["limits"][key if key != "ram" else "ram_mb"]
            unit = "%" if key == "cpu" else " MB"
            value = stats["cpu"] if key == "cpu" else (
                stats["ram_mb"] if key == "ram" else stats["disk_mb"])

            if self.limit_action == "stop":
                self._log(tr(
                    "[BOTFORGE] ⛔ Limit {metric}: {value}{unit} "
                    "prekročil {limit}{unit}. Zastavujem bota.",
                    metric=key.upper(), value=value, unit=unit, limit=limit,
                ))
                self.stop()
                return

            now = time.time()
            if now - self._warn_at.get(key, 0) >= 30:
                self._warn_at[key] = now
                self._log(tr(
                    "[BOTFORGE] ⚠️ Limit {metric}: {value}{unit} "
                    "prekročil {limit}{unit} (režim upozornenie).",
                    metric=key.upper(), value=value, unit=unit, limit=limit,
                ))

    # ---------- ZASTAVENIE ----------
    def stop(self):
        """Zastaví bota, jeho potomkov aj siroty po predošlom páde."""
        self._manual_stop = True
        self._stop_event.set()
        self._disconnect_at = 0.0
        self._disconnect_line = ""
        try:
            if not self._terminate_tree(self._running_target()):
                return False, tr("Bot nebeží.")
            self._forget_pid()
            self.detached = False
            self._persist()
            self._log(tr("[BOTFORGE] Bot '{name}' zastavený.", name=self.name))
            self._history("stop", tr("Bot '{name}' zastavený.", name=self.name))
            return True, tr("Bot {name} zastavený.", name=self.name)
        except Exception as e:
            return False, tr("Chyba pri zastavení: {e}", e=e)
        finally:
            self.process = None
            self.started_at = None

    def restart(self, delay: float = 0.5):
        """Zastaví a znovu spustí bota. Volaj z pracovného vlákna."""
        if self.is_running():
            self.stop()
            time.sleep(delay)
        return self.start()

    # ---------- LIMITY ----------
    def update_limits(self, enabled=None, cpu=None, ram_mb=None, disk_mb=None,
                      action=None) -> dict:
        """Nastaví per-bot limity a vráti ich normalizovanú podobu."""
        if enabled is not None:
            self.limit_enabled = bool(enabled)
        if cpu is not None:
            self.limits["cpu"] = _clamp(cpu, 5, 100, self.limits["cpu"])
        if ram_mb is not None:
            self.limits["ram_mb"] = _clamp(ram_mb, 64, 32768, self.limits["ram_mb"])
        if disk_mb is not None:
            self.limits["disk_mb"] = _clamp(disk_mb, 16, 1048576,
                                            self.limits["disk_mb"])
        if action in LIMIT_ACTIONS:
            self.limit_action = action

        self._limit_hits = {}
        self._warn_at = {}
        return {
            "enabled": self.limit_enabled,
            "cpu": self.limits["cpu"],
            "ram_mb": self.limits["ram_mb"],
            "disk_mb": self.limits["disk_mb"],
            "action": self.limit_action,
        }

    def set_watchdog(self, enabled: bool) -> bool:
        """Zapne/vypne watchdog pre tohto bota (odpojenie + crash log)."""
        self.watchdog_enabled = bool(enabled)
        # Jeden vypínač pre celý watchdog: auto_restart držíme v súlade,
        # aby vypnutie watchdogu naozaj znamenalo žiadne reštarty.
        self.auto_restart = self.watchdog_enabled
        self._disconnect_at = 0.0
        self._disconnect_line = ""
        self._persist()
        return self.watchdog_enabled

    # ---------- STAV ----------
    def is_running(self) -> bool:
        proc = self.process
        return bool(proc and proc.poll() is None)

    # ---------- ŠTATISTIKY ----------
    def _disk_usage_mb(self) -> float:
        """Veľkosť projektu bez dependencies a cache (cached 15 s)."""
        now = time.time()
        if now - self._disk_cache_at < DISK_CACHE_SECONDS:
            return self._disk_cache_mb

        total = 0
        try:
            for root, dirs, files in os.walk(self.project_dir):
                dirs[:] = [d for d in dirs if d.lower() not in DISK_SKIP_DIRS]
                for filename in files:
                    try:
                        total += os.path.getsize(os.path.join(root, filename))
                    except OSError:
                        pass
        except OSError:
            pass

        self._disk_cache_mb = round(total / (1024 * 1024), 1)
        self._disk_cache_at = now
        return self._disk_cache_mb

    def get_stats(self) -> dict:
        """Vráti CPU %, RAM MB, disk, I/O, uptime a stav limitov."""
        stats = _empty_stats()
        stats["limits"] = dict(self.limits)
        stats["limit_enabled"] = self.limit_enabled
        stats["limit_action"] = self.limit_action
        stats["restarts"] = self._restart_count
        stats["disk_mb"] = self._disk_usage_mb()

        proc = self.process
        if not proc or proc.poll() is not None:
            return stats

        try:
            parent = psutil.Process(proc.pid)
            children = parent.children(recursive=True)
            all_procs = [parent] + children

            total_cpu = 0.0
            total_ram = 0
            total_threads = 0
            read_bytes = 0
            write_bytes = 0

            for p in all_procs:
                try:
                    total_cpu += p.cpu_percent(interval=None)
                    total_ram += p.memory_info().rss
                    total_threads += p.num_threads()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                try:
                    io = p.io_counters()
                    read_bytes += io.read_bytes
                    write_bytes += io.write_bytes
                except (psutil.NoSuchProcess, psutil.AccessDenied, AttributeError):
                    pass

            # Percento z celého systému, rovnako ako v Task Manageri.
            cpu = total_cpu / max(1, psutil.cpu_count() or 1)
            now = time.time()
            read_mbps = write_mbps = 0.0
            if self._io_prev:
                prev_at, prev_read, prev_write = self._io_prev
                delta = max(0.001, now - prev_at)
                read_mbps = max(0.0, (read_bytes - prev_read) / delta / (1024 * 1024))
                write_mbps = max(0.0, (write_bytes - prev_write) / delta / (1024 * 1024))
            self._io_prev = (now, read_bytes, write_bytes)

            if self.started_at:
                delta = datetime.now() - self.started_at
                hours, remainder = divmod(int(delta.total_seconds()), 3600)
                minutes, seconds = divmod(remainder, 60)
                uptime = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            else:
                uptime = "—"

            ram_mb = round(total_ram / (1024 * 1024), 1)
            disk_mb = stats["disk_mb"]
            over = {
                "cpu": cpu > self.limits["cpu"],
                "ram": ram_mb > self.limits["ram_mb"],
                "disk": disk_mb > self.limits["disk_mb"],
            }

            stats.update({
                "running": True,
                "cpu": round(cpu, 1),
                "ram_mb": ram_mb,
                "disk_read_mbps": round(read_mbps, 2),
                "disk_write_mbps": round(write_mbps, 2),
                "uptime": uptime,
                "threads": total_threads,
                "pid": proc.pid,
                "processes": len(all_procs),
                "over": over,
                "limit_hit": self.limit_enabled and any(over.values()),
            })
            return stats
        except Exception:
            return stats

    # ---------- LOG ----------
    def get_log(self, last_n: int = 100) -> str:
        with self._lock:
            return "\n".join(self.log_buffer[-last_n:])

    def get_full_log(self) -> str:
        with self._lock:
            return "\n".join(self.log_buffer)

    def read_log_file(self, last_bytes: int = 400_000) -> str:
        """Celý log z disku (prežije reštart appky)."""
        try:
            size = self.log_path.stat().st_size
            with open(self.log_path, "rb") as f:
                if size > last_bytes:
                    f.seek(size - last_bytes)
                # Staré log súbory mohli vzniknúť pred redakciou.
                return _redact(f.read().decode("utf-8", errors="replace"))
        except OSError:
            return self.get_full_log()

    # ---------- SERIALIZÁCIA ----------
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "project_dir": self.project_dir,
            "main_script": self.main_script,
            "auto_restart": self.auto_restart,
            "limits": dict(self.limits),
            "limit_enabled": self.limit_enabled,
            "limit_action": self.limit_action,
            "watchdog_enabled": self.watchdog_enabled,
            "last_crash": dict(self.last_crash),
            "detached": self.detached,
            "pid": self._pid,
            "pid_created": self._pid_created,
            "pid_cmdline": list(self._pid_cmdline),
        }


class ProcessManager:
    """Spravuje všetkých botov a ich perzistenciu."""

    def __init__(self, config_file: str | None = None):
        self.processes: dict[str, BotProcess] = {}
        self._detached = False
        self.config_file = config_file or CONFIG_FILE
        atexit.register(self._on_exit)
        self._migrate_legacy_config()
        self.load_bots()
        # Po páde appky mohli botom ostať bežať procesy - uprac ich.
        self.swept_orphans = self.sweep_orphans()

    # ---------- PRIDÁVANIE ----------
    def _track(self, bot: BotProcess) -> BotProcess:
        """Po zmene stavu (pád, watchdog) sa bot hneď uloží na disk."""
        bot.persist_callback = self.save_bots
        return bot

    def add_bot(self, name: str, project_dir: str, main_script: str = "bot.py",
                auto_restart: bool = True, limits: dict | None = None,
                limit_enabled: bool = False,
                limit_action: str = "stop",
                watchdog_enabled: bool = True) -> BotProcess:
        bot = BotProcess(
            name, project_dir, main_script, auto_restart=auto_restart,
            limits=limits, limit_enabled=limit_enabled, limit_action=limit_action,
            watchdog_enabled=watchdog_enabled,
        )
        self.processes[name] = self._track(bot)
        self.save_bots()
        return bot

    def pop_events(self) -> list:
        """Udalosti watchdogu zo všetkých botov (pre UI notifikácie)."""
        events = []
        for bot in list(self.processes.values()):
            events.extend(bot.pop_events())
        events.sort(key=lambda item: item.get("at") or "")
        return events

    def remove_bot(self, name: str):
        bot = self.processes.get(name)
        if bot:
            bot.stop()
            del self.processes[name]
            self.save_bots()

    def get_all(self) -> list:
        return list(self.processes.values())

    def get_bot(self, name: str):
        return self.processes.get(name)

    def stop_all(self):
        """Zastaví všetkých botov aj siroty, ktoré po nich ostali."""
        for bot in list(self.processes.values()):
            try:
                bot.stop()
            except Exception:
                pass

    def stop_orphans(self):
        """Ukončí len osirelé deti botov (bežiacich sa nedotkne)."""
        for bot in list(self.processes.values()):
            if bot.is_running():
                continue
            try:
                bot._terminate_tree(None)
            except Exception:
                pass

    def sweep_orphans(self) -> list:
        """Ukončí botov, ktorí ostali bežať po páde appky.

        Zasiahne len proces, ktorý presne sedí s uloženým záznamom (PID, čas
        vytvorenia, príkaz aj priečinok), takže cudzí proces neohrozí.
        Bota, ktorého používateľ nechal bežať pri zatváraní, nechá tak.
        """
        swept = []
        for bot in list(self.processes.values()):
            proc = bot._orphan()
            if proc is None or bot.detached:
                continue
            bot._terminate_tree(_ForeignProcess(proc))
            bot._forget_pid()
            bot._log(tr("[BOTFORGE] Bot '{name}' zastavený.", name=bot.name))
            swept.append(bot.name)
        if swept:
            self.save_bots()
        return swept

    def detach(self):
        """Appka sa zatvára, ale botov nechávame bežať (voľba používateľa)."""
        self._detached = True
        for bot in self.processes.values():
            if bot.is_running():
                bot.detached = True
        self.save_bots()

    def _on_exit(self):
        """Po ukončení procesu appky nenechá visieť botov ani ich deti."""
        if self._detached:
            self.stop_orphans()
        else:
            self.stop_all()

    # ---------- PERZISTENCIA ----------
    def _migrate_legacy_config(self):
        """Skopíruje starý bots.json z priečinka appky, ak v AppData chýba."""
        legacy = app_dir() / "bots.json"
        try:
            if not os.path.exists(self.config_file) and legacy.exists():
                os.makedirs(os.path.dirname(self.config_file) or ".", exist_ok=True)
                shutil.copy2(legacy, self.config_file)
        except Exception:
            pass

    def save_bots(self):
        """Uloží zoznam botov do JSON (atomicky + .bak záloha)."""
        try:
            folder = os.path.dirname(self.config_file) or "."
            os.makedirs(folder, exist_ok=True)
            data = [bot.to_dict() for bot in self.processes.values()]

            if os.path.exists(self.config_file):
                try:
                    with open(self.config_file, "r", encoding="utf-8",
                              errors="replace") as current:
                        raw = current.read()
                    with open(self.config_file + ".bak", "w",
                              encoding="utf-8") as backup:
                        backup.write(_redact(raw))
                except OSError:
                    pass

            tmp = self.config_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.config_file)
        except Exception as e:
            print(f"[ProcessManager] Chyba pri ukladaní botov: {e}")

    def load_bots(self):
        """Načíta zoznam botov z JSON (bez spustenia)."""
        if not os.path.exists(self.config_file):
            return
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                return
            sanitized = False
            for item in data:
                if not isinstance(item, dict):
                    continue
                name = item.get("name")
                project_dir = item.get("project_dir")
                if not name or not project_dir or name in self.processes:
                    continue
                bot = BotProcess(
                    name=name,
                    project_dir=project_dir,
                    main_script=item.get("main_script", "bot.py"),
                    auto_restart=item.get("auto_restart", True),
                    limits=item.get("limits"),
                    limit_enabled=item.get("limit_enabled", False),
                    limit_action=item.get("limit_action", "stop"),
                    watchdog_enabled=item.get("watchdog_enabled", True),
                    last_crash=item.get("last_crash"),
                )
                bot.detached = bool(item.get("detached"))
                bot._pid = item.get("pid")
                bot._pid_created = float(item.get("pid_created") or 0.0)
                bot._pid_cmdline = list(item.get("pid_cmdline") or [])
                self.processes[name] = self._track(bot)
                if (isinstance(item.get("last_crash"), dict)
                        and bot.last_crash != item.get("last_crash")):
                    sanitized = True
            if sanitized:
                # Staré bots.json mohli mať v crash taili token - uložíme čistú verziu.
                self.save_bots()
        except Exception as e:
            print(f"[ProcessManager] Chyba pri načítavaní botov: {e}")

    # ---------- ZÁLOHY ----------
    def _auto_backup(self, label: str) -> str:
        """Pred deštruktívnou akciou uloží zoznam botov (posledných 10)."""
        try:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            path = BACKUP_DIR / f"{label}-{stamp}.json"
            self.export_bots(str(path))
            files = sorted(BACKUP_DIR.glob(f"{label}-*.json"))
            for old in files[:-10]:
                try:
                    old.unlink()
                except OSError:
                    pass
            return str(path)
        except Exception:
            return ""

    def export_package(self, path: str, password: str) -> tuple[int, dict]:
        """Zašifrovaná záloha vrátane kódu projektov (.bfpack)."""
        from backup import export_package
        return export_package(path, [bot.to_dict() for bot in self.processes.values()],
                              password)

    def import_package(self, path: str, target_root: str,
                       password: str | None = None) -> tuple[int, int]:
        """Obnoví botov zo .bfpack do zvoleného priečinka."""
        self._auto_backup("pre-import")
        from backup import restore_package
        restored = restore_package(path, target_root, password)
        imported = skipped = 0
        for item in restored:
            name = item.get("name") or os.path.basename(item.get("project_dir", ""))
            project_dir = item.get("project_dir") or ""
            main_script = item.get("main_script", "bot.py")
            if (not name or not project_dir or name in self.processes
                    or not os.path.exists(os.path.join(project_dir, main_script))):
                skipped += 1
                continue
            self.processes[name] = BotProcess(
                name=name,
                project_dir=project_dir,
                main_script=main_script,
                auto_restart=item.get("auto_restart", True),
                limits=item.get("limits"),
                limit_enabled=item.get("limit_enabled", False),
                limit_action=item.get("limit_action", "stop"),
            )
            imported += 1
        self.save_bots()
        return imported, skipped

    def export_bots(self, path: str) -> int:
        """Exportuje zoznam botov do zvoleného JSON súboru."""
        data = [bot.to_dict() for bot in self.processes.values()]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return len(data)

    def import_bots(self, path: str, replace: bool = True) -> tuple[int, int]:
        """Importuje botov. Vráti (importovaní, preskočení)."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(tr("Záloha musí obsahovať zoznam botov."))

        if replace:
            self._auto_backup("pre-import")
            self.stop_all()
            self.processes.clear()

        imported = skipped = 0
        for item in data:
            if not isinstance(item, dict):
                skipped += 1
                continue
            name = item.get("name")
            project_dir = item.get("project_dir")
            main_script = item.get("main_script", "bot.py")
            if (not name or not project_dir
                    or name in self.processes
                    or not os.path.isdir(project_dir)
                    or not os.path.exists(os.path.join(project_dir, main_script))):
                skipped += 1
                continue

            self.processes[name] = BotProcess(
                name=name,
                project_dir=project_dir,
                main_script=main_script,
                auto_restart=item.get("auto_restart", True),
                limits=item.get("limits"),
                limit_enabled=item.get("limit_enabled", False),
                limit_action=item.get("limit_action", "stop"),
            )
            imported += 1

        self.save_bots()
        return imported, skipped
