"""
Dexner BotForge - záloha botov vrátane kódu (.bfpack).

Záloha obsahuje .env súbory s tokenmi, preto sa ukladá zašifrovaná heslom
(AES-GCM, kľúč z PBKDF2-HMAC-SHA256). Staré nešifrované zip zálohy sa dajú
načítať ďalej, nové sa už vytvárajú len šifrované.

Formát súboru:
    "BFENC1" + salt(16) + nonce(12) + AES-GCM ciphertext (vnútri zip)
"""

import io
import json
import os
import time
import zipfile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from i18n import tr

MANIFEST_NAME = "botforge-backup.json"
FORMAT = "bfpack"
SCHEMA = 1
MAGIC = b"BFENC1"
SALT_BYTES = 16
NONCE_BYTES = 12
KDF_ITERATIONS = 200_000
MIN_PASSWORD = 6
SKIP_DIRS = {
    ".git", ".idea", ".mypy_cache", ".pytest_cache", ".venv", "__pycache__",
    "env", "node_modules", "venv", ".ruff_cache",
}
MAX_FILE_BYTES = 25 * 1024 * 1024


def _safe_name(name: str) -> str:
    cleaned = "".join(ch for ch in (name or "") if ch not in '<>:"/\\|?*').strip()
    return cleaned or "bot"


# ---------- ŠIFROVANIE ----------
def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=KDF_ITERATIONS)
    return kdf.derive(password.encode("utf-8"))


def _encrypt(payload: bytes, password: str) -> bytes:
    salt = os.urandom(SALT_BYTES)
    nonce = os.urandom(NONCE_BYTES)
    ciphertext = AESGCM(_derive_key(password, salt)).encrypt(nonce, payload, MAGIC)
    return MAGIC + salt + nonce + ciphertext


def is_encrypted(path: str) -> bool:
    """True, ak je súbor šifrovaná záloha (nový formát)."""
    try:
        with open(path, "rb") as handle:
            return handle.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


def _payload(path: str, password: str | None) -> bytes:
    """Vráti zip bajty zálohy; šifrovanú najprv dešifruje."""
    try:
        with open(path, "rb") as handle:
            blob = handle.read()
    except OSError as e:
        raise ValueError(tr("Zálohu sa nepodarilo prečítať: {e}", e=e)) from e

    if not blob.startswith(MAGIC):
        if not zipfile.is_zipfile(io.BytesIO(blob)):
            raise ValueError(tr("Toto nie je záloha BotForge."))
        return blob  # stará nešifrovaná záloha

    if not password:
        raise ValueError(tr("Záloha je zašifrovaná. Zadaj heslo."))

    body = blob[len(MAGIC):]
    salt = body[:SALT_BYTES]
    nonce = body[SALT_BYTES:SALT_BYTES + NONCE_BYTES]
    ciphertext = body[SALT_BYTES + NONCE_BYTES:]
    try:
        return AESGCM(_derive_key(password, salt)).decrypt(nonce, ciphertext, MAGIC)
    except (InvalidTag, ValueError) as e:
        raise ValueError(tr("Nesprávne heslo alebo poškodená záloha.")) from e


def _open(path: str, password: str | None) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(_payload(path, password)))


# ---------- EXPORT ----------
def _build_zip(bots: list[dict]) -> tuple[bytes, dict]:
    manifest = {
        "app": "Dexner BotForge",
        "format": FORMAT,
        "schema": SCHEMA,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "encrypted": True,
        "bots": [],
    }

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        used = set()
        for index, bot in enumerate(bots):
            name = _safe_name(bot.get("name") or f"bot{index + 1}")
            while name.lower() in used:
                name = f"{name}-{index + 1}"
            used.add(name.lower())

            folder = f"bots/{name}"
            entry = {
                "name": bot.get("name") or name,
                "folder": folder,
                "main_script": bot.get("main_script", "bot.py"),
                "auto_restart": bool(bot.get("auto_restart", True)),
                "limits": bot.get("limits"),
                "limit_enabled": bool(bot.get("limit_enabled", False)),
                "limit_action": bot.get("limit_action", "stop"),
                "files": 0,
            }

            project_dir = bot.get("project_dir") or ""
            if project_dir and os.path.isdir(project_dir):
                for root, dirs, files in os.walk(project_dir):
                    dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
                    for filename in files:
                        full = os.path.join(root, filename)
                        try:
                            if os.path.getsize(full) > MAX_FILE_BYTES:
                                continue
                        except OSError:
                            continue
                        relative = os.path.relpath(full, project_dir)
                        archive.write(full, f"{folder}/{relative.replace(os.sep, '/')}")
                        entry["files"] += 1

            manifest["bots"].append(entry)

        archive.writestr(MANIFEST_NAME,
                         json.dumps(manifest, indent=2, ensure_ascii=False))

    return buffer.getvalue(), manifest


def export_package(path: str, bots: list[dict],
                   password: str) -> tuple[int, dict]:
    """Zbalí a zašifruje .bfpack. Vráti (počet botov, manifest)."""
    password = password or ""
    if len(password) < MIN_PASSWORD:
        raise ValueError(tr("Heslo zálohy musí mať aspoň {count} znakov.",
                            count=MIN_PASSWORD))

    payload, manifest = _build_zip(bots)
    with open(path, "wb") as handle:
        handle.write(_encrypt(payload, password))
    return len(manifest["bots"]), manifest


# ---------- IMPORT ----------
def read_package(path: str, password: str | None = None) -> dict:
    """Načíta manifest z .bfpack bez rozbalenia projektov."""
    with _open(path, password) as archive:
        try:
            raw = archive.read(MANIFEST_NAME).decode("utf-8")
        except KeyError as e:
            raise ValueError(tr("Záloha neobsahuje {name}.",
                                name=MANIFEST_NAME)) from e
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError(tr("Toto nie je záloha BotForge."))
    return data


def restore_package(path: str, target_root: str,
                    password: str | None = None) -> list[dict]:
    """Rozbalí botov do target_root. Vráti zoznam obnovených botov."""
    manifest = read_package(path, password)
    os.makedirs(target_root, exist_ok=True)
    root_abs = os.path.abspath(target_root)
    restored: list[dict] = []

    with _open(path, password) as archive:
        for entry in manifest.get("bots", []):
            if not isinstance(entry, dict):
                continue
            name = _safe_name(entry.get("name") or "bot")
            folder = str(entry.get("folder") or f"bots/{name}")
            destination = os.path.abspath(os.path.join(target_root, name))
            if os.path.commonpath([destination, root_abs]) != root_abs:
                continue
            os.makedirs(destination, exist_ok=True)

            prefix = folder.rstrip("/") + "/"
            for member in archive.namelist():
                if not member.startswith(prefix) or member.endswith("/"):
                    continue
                relative = member[len(prefix):]
                if not relative or ".." in relative.split("/"):
                    continue
                target = os.path.abspath(os.path.join(destination,
                                                      *relative.split("/")))
                if os.path.commonpath([target, destination]) != destination:
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with archive.open(member) as src, open(target, "wb") as dst:
                    dst.write(src.read())

            bot = dict(entry)
            bot["project_dir"] = destination
            bot["restored_dir"] = destination
            restored.append(bot)

    return restored
