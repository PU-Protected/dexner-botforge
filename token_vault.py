"""Dexner BotForge - šifrovaný trezor tokenov botov.

Hodnoty sú v ``token_vault.json`` v AppData zašifrované cez DPAPI
(``secure_store``), takže ich prečíta len ten istý používateľ na tom istom
počítači. Pri štarte ich ``process_manager`` vloží do prostredia procesu bota,
takže ``.env`` môže obsahovať len ``***``.

Migrácia je dobrovoľná a vratná: ``move_from_env`` presunie hodnoty z ``.env``
do trezora a ``restore_to_env`` ich vráti späť.
"""

import json
import os
import threading

import secure_store
from app_config import APP_DATA_DIR, atomic_write_text
from i18n import tr

VAULT_FILE = APP_DATA_DIR / "token_vault.json"
SECRET_KEYS = ("DISCORD_TOKEN", "TOKEN", "BOT_TOKEN", "CLIENT_SECRET",
               "DISCORD_CLIENT_SECRET")
PLACEHOLDER = "***"
_lock = threading.RLock()


def _load() -> dict:
    try:
        data = json.loads(VAULT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(bot): dict(values) for bot, values in data.items()
            if isinstance(values, dict)}


def _save(data: dict) -> None:
    try:
        atomic_write_text(VAULT_FILE, json.dumps(data, ensure_ascii=False))
    except OSError:
        pass


def bots() -> list:
    with _lock:
        return sorted(_load().keys())


def keys(bot: str) -> list:
    with _lock:
        return sorted(_load().get(str(bot), {}).keys())


def get(bot: str, key: str) -> str:
    with _lock:
        stored = _load().get(str(bot), {}).get(str(key), "")
    if not stored:
        return ""
    try:
        return secure_store.unprotect(stored)
    except Exception:
        return ""


def set_secret(bot: str, key: str, value: str) -> bool:
    bot = str(bot or "").strip()
    key = str(key or "").strip().upper()
    if not bot or not key:
        return False
    with _lock:
        data = _load()
        values = data.setdefault(bot, {})
        if value:
            values[key] = secure_store.protect(str(value))
        else:
            values.pop(key, None)
        if not values:
            data.pop(bot, None)
        _save(data)
    return True


def remove(bot: str, key: str) -> bool:
    return set_secret(bot, key, "")


def remove_bot(bot: str) -> bool:
    with _lock:
        data = _load()
        removed = data.pop(str(bot), None)
        _save(data)
    return removed is not None


def env_for(bot: str) -> dict:
    """Premenné prostredia pre proces bota (prázdne, ak trezor nič nemá)."""
    values = {}
    for key in keys(bot):
        value = get(bot, key)
        if value:
            values[key] = value
    return values


# ---------- .env ----------
def read_env(path: str) -> dict:
    """Načíta ``KEY=VALUE`` riadky; komentáre a prázdne riadky preskočí."""
    result = {}
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            lines = fh.readlines()
    except OSError:
        return result
    for line in lines:
        clean = line.strip()
        if not clean or clean.startswith("#") or "=" not in clean:
            continue
        key, value = clean.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        result[key] = value
    return result


def _rewrite_env(path: str, updates: dict) -> bool:
    """Prepíše hodnoty v ``.env`` a ostatné riadky nechá tak, ako boli."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            lines = fh.readlines()
    except OSError:
        return False

    seen = set()
    out = []
    for line in lines:
        clean = line.strip()
        if not clean or clean.startswith("#") or "=" not in clean:
            out.append(line)
            continue
        key = clean.split("=", 1)[0].strip()
        if key in updates:
            seen.add(key)
            ending = "\n" if line.endswith("\n") else ""
            out.append(f"{key}={updates[key]}{ending}")
        else:
            out.append(line)
    for key, value in updates.items():
        if key not in seen:
            out.append(f"{key}={value}\n")
    try:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.writelines(out)
        return True
    except OSError:
        return False


def move_from_env(bot: str, project_dir: str, keys_to_move=None) -> tuple:
    """Presunie reálne hodnoty z ``.env`` do trezora a nechá v ňom ``***``."""
    env_path = os.path.join(project_dir or "", ".env")
    values = read_env(env_path)
    if not values:
        return [], tr("Súbor .env sa nenašiel alebo je prázdny.")

    wanted = [str(k).upper() for k in (keys_to_move or SECRET_KEYS)]
    updates = {}
    moved = []
    for key, value in values.items():
        if key.upper() not in wanted:
            continue
        if not value or value.strip() == PLACEHOLDER:
            continue
        if set_secret(bot, key, value):
            updates[key] = PLACEHOLDER
            moved.append(key.upper())

    if not moved:
        return [], tr("V .env nie je žiadny token na presun.")
    if not _rewrite_env(env_path, updates):
        return [], tr("Nepodarilo sa zapísať .env.")
    return moved, ""


def restore_to_env(bot: str, project_dir: str, key: str | None = None) -> tuple:
    """Vráti hodnoty z trezora späť do ``.env`` (a z trezora ich odoberie)."""
    env_path = os.path.join(project_dir or "", ".env")
    names = [key] if key else keys(bot)
    if not names:
        return [], tr("Trezor pre tohto bota nič neobsahuje.")

    updates = {}
    restored = []
    for name in names:
        value = get(bot, name)
        if not value:
            continue
        updates[name] = value
        restored.append(name)
    if not restored:
        return [], tr("Trezor pre tohto bota nič neobsahuje.")
    if not _rewrite_env(env_path, updates):
        return [], tr("Nepodarilo sa zapísať .env.")
    for name in restored:
        remove(bot, name)
    return restored, ""
