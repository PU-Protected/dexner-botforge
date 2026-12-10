"""Dexner BotForge - opravy priamo z predštartovej kontroly.

Preflight a ``diagnose`` vedia povedať príčinu; tento modul k nej pridá
vykonateľnú akciu (doinštalovať závislosti, vytvoriť ``.env``, otvoriť portál)
a vie ju aj spustiť. Všetko je explicitné - nič sa nespúšťa samo.
"""

import os
import shutil
import subprocess
import webbrowser

from app_config import (node_binary, npm_binary, python_binary,
                        read_env_value)
from i18n import tr

DEV_PORTAL = "https://discord.com/developers/applications"
CREATE_NO_WINDOW = 0x08000000
MAX_OUTPUT = 2500


def _action(kind: str, label: str, **extra) -> dict:
    data = {"kind": kind, "label": label}
    data.update(extra)
    return data


def action_for_check(check: dict, project_dir: str = "") -> dict | None:
    """Akcia pre jednu položku preflightu (alebo None, ak sa nedá opraviť)."""
    if not isinstance(check, dict) or check.get("status") == "ok":
        return None
    check_id = str(check.get("id") or "")
    is_js = str(os.path.basename(project_dir or "")).lower() in ("",)
    try:
        from app_config import find_node
        is_js = bool(os.path.exists(os.path.join(project_dir or "",
                                                 "package.json")))
    except Exception:
        is_js = False

    if check_id == "deps":
        return _action("install_deps",
                       tr("Nainštalovať závislosti"))
    if check_id == "env":
        return _action("create_env", tr("Vytvoriť .env"))
    if check_id == "token":
        return _action("open_path", tr("Otvoriť .env"), path=".env")
    if check_id == "intents":
        return _action("open_url", tr("Otvoriť Discord portál"),
                       url=DEV_PORTAL)
    if check_id == "runtime":
        if is_js:
            return _action("install_node", tr("Stiahnuť Node.js"))
        return _action("settings", tr("Otvoriť Nastavenia"))
    if check_id == "prefix":
        return _action("open_path", tr("Otvoriť .env"), path=".env")
    return None


def action_for_diagnosis(result: dict | None, project_dir: str = "") -> dict | None:
    """Akcia pre výsledok ``diagnose.analyze``."""
    if not result:
        return None
    code = str(result.get("code") or "")
    if code in ("module", "import"):
        package = ""
        title = str(result.get("title") or "")
        if ": " in title:
            package = title.split(": ", 1)[1].strip()
        if not package:
            return None
        return _action("pip_install", tr("Nainštalovať {package}",
                                         package=package), package=package)
    if code == "npm":
        return _action("npm_install", tr("Spustiť npm install"))
    if code == "env":
        return _action("create_env", tr("Vytvoriť .env"))
    if code == "token":
        return _action("open_path", tr("Otvoriť .env"), path=".env")
    if code == "intents":
        return _action("open_url", tr("Otvoriť Discord portál"), url=DEV_PORTAL)
    if code == "port":
        return _action("open_path", tr("Otvoriť .env"), path=".env")
    return None


def _exec(command: list, cwd: str, timeout: int) -> tuple:
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except subprocess.TimeoutExpired:
        return False, tr("Príkaz prekročil {seconds} s.", seconds=timeout)
    except Exception as e:
        return False, tr("Chyba: {error}", error=e)
    output = (result.stdout or b"").decode("utf-8", "ignore")
    output += (result.stderr or b"").decode("utf-8", "ignore")
    output = output.strip()[-MAX_OUTPUT:]
    if result.returncode == 0:
        return True, output or tr("Hotovo.")
    return False, output or tr("Príkaz zlyhal (kód {code}).",
                               code=result.returncode)


def create_env(project_dir: str) -> tuple:
    """Vytvorí ``.env`` z ``.env.example`` alebo s prázdnym tokenom."""
    env_path = os.path.join(project_dir or "", ".env")
    if os.path.exists(env_path):
        return True, tr(".env už existuje.")
    example = os.path.join(project_dir or "", ".env.example")
    if os.path.exists(example):
        try:
            shutil.copyfile(example, env_path)
            return True, tr(".env vytvorené z .env.example.")
        except OSError as e:
            return False, tr("Nepodarilo sa vytvoriť .env: {error}", error=e)
    try:
        with open(env_path, "w", encoding="utf-8") as fh:
            fh.write("DISCORD_TOKEN=\nPREFIX=!\n")
        return True, tr(".env vytvorené. Doplň DISCORD_TOKEN.")
    except OSError as e:
        return False, tr("Nepodarilo sa vytvoriť .env: {error}", error=e)


def run(action: dict, project_dir: str, timeout: int = 240,
        open_settings=None, node_install=None) -> tuple:
    """Vykoná akciu. Vráti ``(ok, správa)``."""
    if not isinstance(action, dict):
        return False, tr("Neznáma akcia.")
    kind = str(action.get("kind") or "")

    if kind == "install_deps":
        if os.path.exists(os.path.join(project_dir or "", "package.json")):
            try:
                npm = npm_binary()
            except Exception as e:
                return False, str(e)
            return _exec([npm, "install"], project_dir, timeout)
        try:
            python = python_binary()
        except Exception as e:
            return False, str(e)
        return _exec([python, "-m", "pip", "install", "-r",
                      "requirements.txt"], project_dir, timeout)

    if kind == "pip_install":
        package = str(action.get("package") or "").strip()
        if not package:
            return False, tr("Chýba názov balíčka.")
        try:
            python = python_binary()
        except Exception as e:
            return False, str(e)
        return _exec([python, "-m", "pip", "install", package],
                     project_dir, timeout)

    if kind == "npm_install":
        try:
            npm = npm_binary()
        except Exception as e:
            return False, str(e)
        return _exec([npm, "install"], project_dir, timeout)

    if kind == "create_env":
        return create_env(project_dir)

    if kind == "open_path":
        path = os.path.join(project_dir or "", action.get("path") or ".env")
        if not os.path.exists(path):
            return False, tr("Súbor {name} neexistuje.", name=action.get("path"))
        try:
            os.startfile(path)  # noqa: S606 - otvára editor, nie shell
            return True, tr("Otváram {name}.", name=action.get("path"))
        except Exception as e:
            return False, tr("Nepodarilo sa otvoriť súbor: {error}", error=e)

    if kind == "open_url":
        url = str(action.get("url") or "").strip()
        if not url.startswith("https://"):
            return False, tr("Neplatná adresa.")
        try:
            webbrowser.open(url)
            return True, tr("Otváram prehliadač.")
        except Exception as e:
            return False, tr("Nepodarilo sa otvoriť prehliadač: {error}", error=e)

    if kind == "install_node":
        if node_install is None:
            try:
                from app_config import install_node_runtime as node_install
            except Exception as e:
                return False, str(e)
        try:
            return node_install()
        except Exception as e:
            return False, tr("Node.js sa nepodarilo nainštalovať: {error}",
                             error=e)

    if kind == "settings":
        if open_settings is not None:
            try:
                open_settings()
                return True, tr("Otváram Nastavenia.")
            except Exception as e:
                return False, tr("Chyba: {error}", error=e)
        return False, tr("Nastavenia otvor ručne.")

    return False, tr("Neznáma akcia.")
