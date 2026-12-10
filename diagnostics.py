"""
Dexner BotForge - diagnostický balík pre podporu.

Zbalí verzie, texty logov a konfiguráciu. Všetko, čo vyzerá ako tajomstvo
(token, heslo, API kľúč, Bearer hlavička), sa pred zabalením nahradí "***".
"""

import json
import os
import platform
import re
import sys
import time
import zipfile

from app_config import APP_DATA_DIR, APP_NAME, APP_VERSION, load_settings

TAIL_BYTES = 400_000
SECRET_KEYS = ("ai_token", "ai_token_enc", "session", "password", "token")

# "DISCORD_TOKEN=abc", "BOT_TOKEN: abc", "API_KEY = abc"
_ENV_KV = re.compile(
    r"(?im)^([ \t]*[A-Za-z0-9_.-]*"
    r"(?:TOKEN|SECRET|PASSWORD|PASSWD|API[_-]?KEY|WEBHOOK|AUTH)[A-Za-z0-9_.-]*"
    r"[ \t]*[=:][ \t]*)(.+)$")
# JSON: "token": "abc"
_JSON_KV = re.compile(
    r'(?i)("(?:[a-z0-9_]*?(?:token|secret|password|api_key))"[ \t]*:[ \t]*")'
    r'([^"]*)(")')
# Hodnoty, ktoré sú tajomstvo samy o sebe.
_VALUE_PATTERNS = (
    re.compile(r"[MN][A-Za-z\d]{23,}\.[\w-]{6}\.[\w-]{27,}"),   # Discord bot
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),                       # OpenAI
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),                      # Firebase key
    re.compile(r"(?i)(?<=bearer )[A-Za-z0-9._\-]{16,}"),
)


def redact(text: str) -> str:
    """Nahradí tajomstvá v texte hviezdičkami."""
    if not text:
        return ""
    text = _ENV_KV.sub(lambda m: m.group(1) + "***", text)
    text = _JSON_KV.sub(lambda m: m.group(1) + "***" + m.group(3), text)
    for pattern in _VALUE_PATTERNS:
        text = pattern.sub("***", text)
    return text


def _clean(key: str, value):
    if any(secret in str(key).lower() for secret in SECRET_KEYS):
        return "***"
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {k: _clean(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(key, item) for item in value]
    return value


def _safe_settings() -> dict:
    return {key: _clean(key, value) for key, value in load_settings().items()}


def _tail(path: str, limit: int = TAIL_BYTES) -> str:
    """Posledných `limit` bajtov súboru, s redakciou tajomstiev."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as handle:
            if size > limit:
                handle.seek(size - limit)
                head = "... (skrátené) ...\n"
            else:
                head = ""
            text = head + handle.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    return redact(text)


def build_bundle(path: str) -> str:
    """Vytvorí zip s diagnostikou a vráti jeho cestu."""
    versions = [
        f"{APP_NAME} {APP_VERSION}",
        f"Python {platform.python_version()} ({platform.machine()})",
        f"Windows {platform.version()} / {platform.release()}",
        f"Frozen: {bool(getattr(sys, 'frozen', False))}",
        f"AppData: {APP_DATA_DIR}",
        f"Čas: {time.strftime('%Y-%m-%d %H:%M:%S')}",
    ]
    try:
        from app_config import node_version
        versions.append(f"Node: {node_version()}")
    except Exception:
        versions.append("Node: —")

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("versions.txt", "\n".join(versions) + "\n")
        archive.writestr("settings.json",
                         json.dumps(_safe_settings(), indent=2, ensure_ascii=False))

        bots_file = APP_DATA_DIR / "bots.json"
        if bots_file.exists():
            archive.writestr("bots.json", _tail(str(bots_file)))

        crash = APP_DATA_DIR / "crash.log"
        if crash.exists():
            archive.writestr("crash.log", _tail(str(crash)))

        logs_dir = APP_DATA_DIR / "logs"
        if logs_dir.is_dir():
            for name in sorted(os.listdir(logs_dir)):
                full = logs_dir / name
                if full.is_file() and name.lower().endswith(".log"):
                    archive.writestr(f"logs/{name}", _tail(str(full)))

    return path
