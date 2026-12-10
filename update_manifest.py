"""Dexner BotForge - podpísaný manifest updatu (Ed25519).

SHA256 z textu release notes nie je dôkaz: kto vymení `.exe` na GitHube, vymení
aj text. Preto má každý release malý súbor `update-manifest.json`, ktorý
obsahuje verziu, veľkosť a SHA256 nového `.exe` a je podpísaný súkromným
kľúčom. Aplikácia má v sebe len verejný kľúč, takže cudzí `.exe` neprejde.

Manifest:
    {
      "payload": {"app": "...", "version": "v1.8.0", "asset": "...",
                  "sha256": "<64 hex>", "size": 41890431,
                  "key_id": "bf-2026", "created": "..."},
      "signature": "<base64 Ed25519>"
    }

Podpis je nad kanonickým JSON-om payloadu (zoradené kľúče, bez medzier).

Príkazy:
    python update_manifest.py keygen
    python update_manifest.py show-public
    python update_manifest.py sign --exe dist/DexnerBotForge.exe --version v1.8.0
    python update_manifest.py verify --manifest dist/update-manifest.json --exe dist/DexnerBotForge.exe

Súkromný kľúč sa necommituje. V CI sa berie z premennej `UPDATE_SIGNING_KEY`.
"""

import argparse
import base64
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey)

from app_config import APP_NAME
from i18n import tr

MANIFEST_NAME = "update-manifest.json"
PRIVATE_KEY_ENV = "UPDATE_SIGNING_KEY"
PRIVATE_KEY_FILE = "update-signing-key.txt"
KEY_ID = "bf-2026"

# Verejné kľúče (base64, 32 bajtov). Súkromný kľúč k nim nie je v projekte.
PUBLIC_KEYS = {
    KEY_ID: "zlc20dKS9kNqiUFD+d5gJZuYoWjAwLRpWPV0tOhscVI=",
}


class ManifestError(Exception):
    """Manifest chýba, je poškodený alebo podpis nesedí."""


def canonical(payload: dict) -> bytes:
    """Kanonický JSON podpísaných dát (rovnaký pri podpise aj overení)."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def _public_key(key_id: str) -> Ed25519PublicKey:
    raw = str(PUBLIC_KEYS.get(key_id or KEY_ID) or "").strip()
    if not raw:
        raise ManifestError(tr("Manifest nemá známy podpisový kľúč."))
    try:
        return Ed25519PublicKey.from_public_bytes(base64.b64decode(raw))
    except Exception:
        raise ManifestError(tr("Manifest nemá známy podpisový kľúč."))


def verify_signed(raw) -> dict:
    """Overí podpis a vráti payload. Pri chybe vyhodí ManifestError."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ManifestError(tr("Manifest je poškodený alebo neúplný."))
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        raise ManifestError(tr("Manifest je poškodený alebo neúplný."))
    if not isinstance(data, dict):
        raise ManifestError(tr("Manifest je poškodený alebo neúplný."))

    payload = data.get("payload")
    signature = data.get("signature")
    if not isinstance(payload, dict):
        raise ManifestError(tr("Manifest je poškodený alebo neúplný."))
    if not signature:
        raise ManifestError(tr("Manifest nemá podpis."))

    key = _public_key(str(payload.get("key_id") or KEY_ID))
    try:
        raw_signature = base64.b64decode(str(signature), validate=True)
    except Exception:
        raise ManifestError(tr("Podpis manifestu je neplatný. Aktualizácia zablokovaná."))
    try:
        key.verify(raw_signature, canonical(payload))
    except InvalidSignature:
        raise ManifestError(tr("Podpis manifestu je neplatný. Aktualizácia zablokovaná."))

    sha = str(payload.get("sha256") or "").strip().lower()
    if len(sha) != 64 or any(char not in "0123456789abcdef" for char in sha):
        raise ManifestError(tr("Manifest je zlý: chýba SHA256 alebo veľkosť."))
    try:
        size = int(payload.get("size") or 0)
    except (TypeError, ValueError):
        size = 0
    if size <= 0:
        raise ManifestError(tr("Manifest je zlý: chýba SHA256 alebo veľkosť."))

    payload["sha256"] = sha
    payload["size"] = size
    return payload


def build_payload(exe_path, version: str, asset_name: str = "",
                  key_id: str = KEY_ID) -> dict:
    """Zostaví payload z reálneho .exe (SHA256, veľkosť, verzia)."""
    path = Path(exe_path)
    if not path.is_file():
        raise ManifestError(f"súbor neexistuje: {path}")
    return {
        "app": APP_NAME,
        "version": str(version or "").strip(),
        "asset": asset_name or path.name,
        "sha256": sha256_file(path),
        "size": path.stat().st_size,
        "key_id": key_id,
        "created": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }


def sign_payload(payload: dict, private_key_b64: str) -> str:
    """Podpíše payload a vráti text manifestu."""
    key_text = str(private_key_b64 or "").strip()
    if not key_text:
        raise ManifestError(f"chýba súkromný kľúč ({PRIVATE_KEY_ENV})")
    try:
        key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(key_text))
    except Exception:
        raise ManifestError("súkromný kľúč nie je platny base64 Ed25519 kľúč")
    signature = key.sign(canonical(payload))
    body = {
        "payload": payload,
        "signature": base64.b64encode(signature).decode("ascii"),
    }
    return json.dumps(body, ensure_ascii=False, indent=2) + "\n"


# ---------- KĽÚČE ----------
def generate_keypair():
    """Vráti (private_b64, public_b64)."""
    key = Ed25519PrivateKey.generate()
    raw = key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption())
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw)
    return (base64.b64encode(raw).decode("ascii"),
            base64.b64encode(public).decode("ascii"))


def _read_private_key() -> str:
    value = os.getenv(PRIVATE_KEY_ENV, "").strip()
    if value:
        return value
    path = Path(PRIVATE_KEY_FILE)
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    raise SystemExit(
        f"Chýba súkromný kľúč. Nastav {PRIVATE_KEY_ENV} alebo spusti keygen.")


def _cmd_keygen(args) -> int:
    private_b64, public_b64 = generate_keypair()
    path = Path(args.out or PRIVATE_KEY_FILE)
    if path.exists() and not args.force:
        print(f"{path} už existuje. Použi --force, ak ho chceš prepísať.")
        return 1
    path.write_text(private_b64 + "\n", encoding="utf-8")
    print(f"Súkromný kľúč: {path} (nedávaj ho do gitu)")
    print("Vlož ho do GitHub secrets ako", PRIVATE_KEY_ENV)
    print("Verejný kľúč (dopíš do PUBLIC_KEYS v update_manifest.py):")
    print(public_b64)
    return 0


def _cmd_show_public(args) -> int:
    key = Ed25519PrivateKey.from_private_bytes(
        base64.b64decode(_read_private_key()))
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw)
    print(base64.b64encode(public).decode("ascii"))
    return 0


def _cmd_sign(args) -> int:
    payload = build_payload(args.exe, args.version, args.asset or "",
                            args.key_id)
    text = sign_payload(payload, _read_private_key())
    out = Path(args.out)
    out.write_text(text, encoding="utf-8")
    print(f"Manifest: {out}")
    print(f"verzia: {payload['version']}")
    print(f"sha256: {payload['sha256']}")
    print(f"size:   {payload['size']}")
    return 0


def _cmd_verify(args) -> int:
    text = Path(args.manifest).read_text(encoding="utf-8")
    payload = verify_signed(text)
    print(f"verzia: {payload.get('version')}  (podpis OK)")
    if args.exe:
        actual = sha256_file(args.exe)
        if actual != payload["sha256"]:
            print(f"FAILED: SHA256 .exe je {actual}")
            return 1
        if Path(args.exe).stat().st_size != payload["size"]:
            print("FAILED: veľkosť .exe nesedí")
            return 1
        print("SHA256 a veľkosť .exe sedia.")
    return 0


def _utf8_console() -> None:
    """Use UTF-8 output so Slovak text never crashes on a cp1252 console."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv=None) -> int:
    _utf8_console()
    parser = argparse.ArgumentParser(description="Podpísaný manifest updatu")
    sub = parser.add_subparsers(dest="action", required=True)

    keygen = sub.add_parser("keygen", help="Vytvorí nový pár kľúčov")
    keygen.add_argument("--out", default=PRIVATE_KEY_FILE)
    keygen.add_argument("--force", action="store_true")
    keygen.set_defaults(func=_cmd_keygen)

    show = sub.add_parser("show-public", help="Vypíše verejný kľúč")
    show.set_defaults(func=_cmd_show_public)

    sign = sub.add_parser("sign", help="Podpíše .exe")
    sign.add_argument("--exe", required=True)
    sign.add_argument("--version", required=True)
    sign.add_argument("--asset", default="")
    sign.add_argument("--key-id", default=KEY_ID)
    sign.add_argument("--out", default=f"dist/{MANIFEST_NAME}")
    sign.set_defaults(func=_cmd_sign)

    verify = sub.add_parser("verify", help="Overí manifest a .exe")
    verify.add_argument("--manifest", required=True)
    verify.add_argument("--exe", default="")
    verify.set_defaults(func=_cmd_verify)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ManifestError as exc:
        print(f"FAILED: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
