"""
Dexner BotForge - spoločná konfigurácia, cesty a systémoví pomocníci.
"""

import json
import os
import shutil
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlencode

from net import request as http_request

APP_NAME = "Dexner BotForge"
APP_VERSION = "v1.9.0"
GITHUB_REPO = "PU-Protected/dexner-botforge"
SETTINGS_SCHEMA = 2


def is_frozen() -> bool:
    """True, ak bežíme ako PyInstaller .exe."""
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    """Priečinok s .exe (alebo so zdrojovým kódom pri vývoji)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _portable_enabled() -> bool:
    """True, ak majú dáta zostať vedľa .exe (USB, cudzí počítač)."""
    if os.getenv("BOTFORGE_PORTABLE"):
        return True
    if is_frozen():
        try:
            return (Path(sys.executable).resolve().parent / "portable.flag").exists()
        except OSError:
            return False
    return False


def app_data_dir() -> Path:
    """Trvalé používateľské dáta - prežijú update aj spustenie odinakiaľ."""
    if _portable_enabled():
        path = app_dir() / "data"
        path.mkdir(parents=True, exist_ok=True)
        return path
    base = os.getenv("APPDATA") or os.getenv("LOCALAPPDATA")
    root = Path(base) if base else Path.home()
    path = root / "DexnerBotForge"
    path.mkdir(parents=True, exist_ok=True)
    return path


APP_DATA_DIR = app_data_dir()
UPDATE_PENDING = APP_DATA_DIR / "update.pending"
UPDATE_OK = APP_DATA_DIR / "update_ok.marker"


def begin_update_pending(new_version: str = "") -> None:
    """Označí, že sa práve inštaluje update (nový .exe musí potvrdiť štart)."""
    try:
        UPDATE_OK.unlink(missing_ok=True)
        UPDATE_PENDING.write_text(new_version or "1", encoding="utf-8")
    except OSError:
        pass


def mark_update_ok() -> bool:
    """Nový .exe potvrdí úspešný štart; inak ho PowerShell vráti späť."""
    if not UPDATE_PENDING.exists():
        return False
    try:
        UPDATE_OK.write_text(datetime.now().isoformat(timespec="seconds"),
                             encoding="utf-8")
        UPDATE_PENDING.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def atomic_write_text(path, text: str, encoding: str = "utf-8") -> None:
    """Zapíše súbor cez dočasný súbor, aby pád nezničil pôvodný obsah."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding=encoding, newline="") as handle:
        handle.write(text)
    os.replace(tmp, path)


_instance_mutex = None


def acquire_single_instance(name: str = "DexnerBotForge") -> bool:
    """Vráti False, ak už jedna inštancia na tomto počítači beží."""
    global _instance_mutex
    if os.name != "nt":
        return True
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.SetLastError(0)
        handle = kernel32.CreateMutexW(None, False, name)
        if not handle:
            return True
        if kernel32.GetLastError() == 183:      # ERROR_ALREADY_EXISTS
            return False
        _instance_mutex = handle
        return True
    except Exception:
        return True


def resource_path(name: str) -> str:
    """Cesta k súboru pribalenému do .exe cez PyInstaller."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return str(Path(base) / name)
    return str(app_dir() / name)


def _which_all(name: str) -> list[str]:
    """Vráti všetky výskyty spustiteľného súboru v PATH, nie len prvý."""
    result = []
    seen = set()
    names = (name + ".exe", name) if os.name == "nt" else (name,)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if not folder:
            continue
        for exe_name in names:
            path = os.path.join(folder, exe_name)
            if not os.path.isfile(path):
                continue
            key = os.path.normcase(os.path.abspath(path))
            if key in seen:
                continue
            seen.add(key)
            result.append(path)
    return result


def python_command(script: str) -> list[str]:
    """Príkaz na spustenie Python skriptu - bezpečný aj v .exe.

    V zamrznutom exe je ``sys.executable`` samotný BotForge, preto treba
    nájsť skutočný interpret v PATH. WindowsApps alias preskakujeme, ak
    existuje normálna inštalácia Pythonu.
    """
    from i18n import tr

    if not is_frozen():
        return [sys.executable, script]

    override = os.getenv("BOTFORGE_PYTHON")
    if override:
        path = Path(override)
        if path.exists():
            return [str(path), script]
        raise RuntimeError(tr(
            "BOTFORGE_PYTHON ukazuje na neexistujúci súbor: {path}",
            path=override,
        ))

    candidates = _which_all("python") + _which_all("python3")
    real = [c for c in candidates if "windowsapps" not in c.lower()]
    if real:
        return [real[0], script]
    if candidates:
        return [candidates[0], script]

    launcher = shutil.which("py")
    if launcher:
        return [launcher, "-3", script]

    raise RuntimeError(tr(
        "Python sa nenašiel. Nainštaluj Python 3.10+ alebo nastav BOTFORGE_PYTHON."
    ))


def python_binary() -> str:
    """Cesta k interpretu Pythonu (rovnaké pravidlá ako python_command)."""
    return python_command("")[0]


def node_runtime_dir() -> Path:
    return APP_DATA_DIR / "runtime" / "node"


def find_node() -> str:
    """Nájde Node.js: portable runtime, bežnú inštaláciu alebo PATH."""
    from i18n import tr

    candidates = []
    override = os.getenv("BOTFORGE_NODE")
    if override:
        candidates.append(override)
    candidates.append(str(node_runtime_dir() / "node.exe"))
    candidates.append(str(app_dir() / "runtime" / "node" / "node.exe"))

    program_files = os.getenv("ProgramFiles")
    if program_files:
        candidates.append(str(Path(program_files) / "nodejs" / "node.exe"))
    local_appdata = os.getenv("LOCALAPPDATA")
    if local_appdata:
        candidates.append(str(Path(local_appdata) / "Programs" / "nodejs" / "node.exe"))

    found = shutil.which("node")
    if found:
        candidates.append(found)

    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    raise RuntimeError(tr(
        "Node.js sa nenašiel. Nainštaluj ho v Nastaveniach (portable runtime) "
        "alebo nastav BOTFORGE_NODE."
    ))


def node_binary() -> str:
    """Cesta k node.exe."""
    return find_node()


def npm_binary() -> str:
    """Cesta k npm (leží vedľa portable node.exe)."""
    from i18n import tr
    node = find_node()
    folder = Path(node).parent
    for name in ("npm.cmd", "npm"):
        candidate = folder / name
        if candidate.exists():
            return str(candidate)
    found = shutil.which("npm")
    if found:
        return found
    raise RuntimeError(tr("npm sa nenašiel. Nainštaluj Node.js v Nastaveniach."))


def node_command(script: str) -> list[str]:
    """Príkaz na spustenie JavaScript bota cez Node.js."""
    return [find_node(), script]


def node_version(node: str | None = None) -> str:
    """Vráti verziu Node.js alebo '—'."""
    try:
        node = node or find_node()
        result = subprocess.run(
            [node, "--version"], capture_output=True, text=True, timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return (result.stdout or result.stderr).strip() or "—"
    except Exception:
        return "—"


def _node_zip_sha256(version: str, folder_name: str) -> str:
    """Stiahne SHASUMS256.txt a vráti hash pre zip (prázdny = neoverovať)."""
    import requests
    try:
        response = requests.get(
            f"https://nodejs.org/dist/{version}/SHASUMS256.txt", timeout=20)
        response.raise_for_status()
        wanted = f"{folder_name}.zip"
        for line in response.text.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].lstrip("*") == wanted:
                return parts[0].lower()
    except Exception:
        return ""
    return ""


def install_node_runtime(progress=None) -> tuple[bool, str]:
    """Stiahne portable Node.js LTS do AppData a vráti cestu k node.exe."""
    from i18n import tr

    if os.name != "nt":
        return False, tr("Automatická inštalácia Node.js je zatiaľ len pre Windows.")

    import tempfile
    import zipfile

    import requests

    def report(message):
        if progress:
            try:
                progress(message)
            except Exception:
                pass

    try:
        report(tr("Zisťujem najnovšiu Node.js LTS…"))
        index = http_request("GET", "https://nodejs.org/dist/index.json", timeout=20)
        index.raise_for_status()
        entries = index.json()
        entry = next((e for e in entries if e.get("lts")), None)
        if not entry:
            return False, tr("Nepodarilo sa nájsť Node.js LTS release.")

        version = entry.get("version")  # napr. v22.20.0
        folder_name = f"node-{version}-win-x64"
        url = f"https://nodejs.org/dist/{version}/{folder_name}.zip"
        report(tr("Sťahujem Node.js {version}…", version=version))

        runtime_root = APP_DATA_DIR / "runtime"
        runtime_root.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(dir=str(runtime_root)) as temp_dir:
            zip_path = Path(temp_dir) / "node.zip"
            response = http_request("GET", url, stream=True, timeout=120)
            response.raise_for_status()
            total = int(response.headers.get("content-length", 0))
            downloaded = 0
            with open(zip_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        report(tr("Sťahujem Node.js… {percent} %",
                                 percent=min(99, downloaded * 100 // total)))

            expected = _node_zip_sha256(version, folder_name)
            if expected:
                import hashlib
                digest = hashlib.sha256(zip_path.read_bytes()).hexdigest().lower()
                if digest != expected:
                    return False, tr(
                        "Kontrolný súčet Node.js nesedí. Inštalácia zrušená.")

            report(tr("Rozbaľujem Node.js…"))
            with zipfile.ZipFile(zip_path) as z:
                z.extractall(temp_dir)

            extracted = Path(temp_dir) / folder_name
            if not extracted.is_dir():
                return False, tr("V archíve sa nenašiel priečinok Node.js.")

            destination = node_runtime_dir()
            backup = destination.with_name("node.bak")
            if destination.exists():
                shutil.rmtree(backup, ignore_errors=True)
                try:
                    destination.rename(backup)
                except OSError:
                    shutil.rmtree(destination, ignore_errors=True)
            shutil.copytree(extracted, destination)
            shutil.rmtree(backup, ignore_errors=True)

        node_exe = destination / "node.exe"
        if not node_exe.exists():
            return False, tr("Node.exe sa po rozbalení nenašiel.")
        report(tr("Node.js {version} nainštalovaný.", version=version))
        return True, str(node_exe)
    except Exception as e:
        return False, tr("Inštalácia Node.js zlyhala: {e}", e=e)


def validate_discord_token(token: str) -> tuple[bool, str]:
    """Overí Discord bot token cez /users/@me."""
    from i18n import tr

    token = (token or "").strip().strip('"').strip("'")
    if not token:
        return False, tr("Token je prázdny.")
    import requests

    try:
        r = requests.get(
            "https://discord.com/api/v10/users/@me",
            headers={"Authorization": f"Bot {token}"},
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            return True, tr("Token je platný: {name}#{tag}",
                            name=data.get("username", "bot"),
                            tag=data.get("discriminator", "0"))
        if r.status_code == 401:
            return False, tr("Discord token je neplatný (401).")
        return False, tr("Discord vrátil HTTP {code}.", code=r.status_code)
    except Exception as e:
        return False, tr("Token sa nepodarilo overiť: {e}", e=e)


DISCORD_API = "https://discord.com/api/v10"
DISCORD_INVITE_URL = "https://discord.com/oauth2/authorize"


def discord_bot_identity(token: str) -> dict:
    """Vráti id a meno bota z Discord /users/@me (Client ID = bot user ID)."""
    token = (token or "").strip().strip('"').strip("'")
    if token.lower().startswith("bot "):
        token = token[4:].strip()
    if not token:
        raise ValueError("empty token")
    r = http_request(
        "GET",
        f"{DISCORD_API}/users/@me",
        headers={"Authorization": f"Bot {token}"},
        timeout=10,
    )
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    data = r.json()
    if not isinstance(data, dict) or not data.get("id"):
        raise RuntimeError("missing application id")
    return {
        "id": str(data["id"]),
        "username": str(data.get("username") or "bot"),
    }


def build_discord_invite_url(client_id: str, permissions: int = 0,
                             scopes=("bot", "applications.commands")) -> str:
    """Zostaví Discord OAuth2 URL na pridanie bota na server."""
    client_id = str(client_id or "").strip()
    if not client_id.isdigit():
        raise ValueError("invalid client id")
    params = {
        "client_id": client_id,
        "permissions": str(max(0, int(permissions))),
        "scope": " ".join(scopes),
    }
    return f"{DISCORD_INVITE_URL}?{urlencode(params, quote_via=quote)}"


def read_env_value(project_dir: str, key: str = "DISCORD_TOKEN") -> str:
    """Prečíta hodnotu z .env v projekte (bez načítania celého env)."""
    path = Path(project_dir) / ".env"
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == key:
                return value.strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


# ---------- NASTAVENIA ----------
SETTINGS_FILE = APP_DATA_DIR / "settings.json"


def load_settings() -> dict:
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_setting(key: str, value):
    data = load_settings()
    data[key] = value
    try:
        atomic_write_text(SETTINGS_FILE,
                          json.dumps(data, ensure_ascii=False, indent=2))
    except OSError:
        pass


def get_setting(key: str, default=None):
    return load_settings().get(key, default)


def _write_settings(data: dict) -> None:
    try:
        atomic_write_text(SETTINGS_FILE,
                          json.dumps(data, ensure_ascii=False, indent=2))
    except OSError:
        pass


def migrate_settings() -> dict:
    """Prevedie settings.json na aktuálnu schému (idempotentné)."""
    from secure_store import protect

    data = load_settings()
    changed = False

    if data.get("schema") != SETTINGS_SCHEMA:
        data["schema"] = SETTINGS_SCHEMA
        changed = True

    legacy = str(data.pop("ai_token", "") or "")
    if legacy:
        data["ai_token_enc"] = protect(legacy)
        changed = True

    for key, default in (("tutorial_done", False),
                         ("require_verified_email", False)):
        if key not in data:
            data[key] = default
            changed = True

    if changed:
        _write_settings(data)
    return data


LOG_MAX_BYTES = 2 * 1024 * 1024


def _redact(text: str) -> str:
    """Nahradí tajomstvá hviezdičkami (diagnostics.redact je voliteľný)."""
    try:
        from diagnostics import redact
        return redact(text)
    except Exception:
        return text


def _rotate_log(path: Path, limit: int = LOG_MAX_BYTES) -> None:
    """Veľký log presunie do .1, aby crash.log nerástol donekonečna."""
    try:
        if path.exists() and path.stat().st_size > limit:
            backup = path.with_name(path.name + ".1")
            backup.unlink(missing_ok=True)
            path.replace(backup)
    except OSError:
        pass


def _append_log(path: Path, text: str) -> None:
    _rotate_log(path)
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text)
    except OSError:
        pass


def log_exception(exc: BaseException, context: str = "") -> None:
    """Zapíše výnimku do crash.log (využívané aj Tk callbackmi)."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    body = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    _append_log(APP_DATA_DIR / "crash.log",
                f"\n[{stamp}] {context or 'výnimka'}\n{_redact(body)}")


def setup_crash_log() -> Path:
    """Nastaví globálny hook pre neodchytené výnimky."""
    log_path = APP_DATA_DIR / "crash.log"

    def _hook(exc_type, exc, tb):
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        body = "".join(traceback.format_exception(exc_type, exc, tb))
        _append_log(log_path,
                    f"\n[{stamp}] Neodchytená výnimka\n{_redact(body)}")
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook
    return log_path
