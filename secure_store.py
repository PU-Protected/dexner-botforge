"""
Dexner BotForge - ochrana tajomstiev uložených v nastaveniach.

Na Windows používa DPAPI (CryptProtectData), takže hodnotu dokáže rozšifrovať
len ten istý používateľ na tom istom počítači. Inde padá na base64, aby appka
fungovala aj mimo Windows.
"""

import base64
import ctypes
import os
from ctypes import wintypes
from typing import Any

PREFIX_DPAPI = "dpapi:"
PREFIX_PLAIN = "plain:"


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def available() -> bool:
    """True, ak je dostupné Windows DPAPI."""
    return os.name == "nt" and hasattr(ctypes, "windll")


def _to_blob(data: bytes) -> tuple[_DataBlob, Any]:
    buffer = ctypes.create_string_buffer(data, len(data))
    blob = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    return blob, buffer


def _dpapi(data: bytes, protect_flag: bool) -> bytes:
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    blob_in, _buffer = _to_blob(data)
    blob_out = _DataBlob()
    fn = crypt32.CryptProtectData if protect_flag else crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(blob_in), None, None, None, None, 0,
            ctypes.byref(blob_out))
    if not ok:
        raise OSError("DPAPI zlyhalo (kód %s)" % ctypes.get_last_error())
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def protect(text: str) -> str:
    """Zašifruje text a vráti hodnotu pripravenú do settings.json."""
    raw = (text or "").encode("utf-8")
    if not raw:
        return ""
    if not available():
        return PREFIX_PLAIN + base64.b64encode(raw).decode("ascii")
    try:
        return PREFIX_DPAPI + base64.b64encode(_dpapi(raw, True)).decode("ascii")
    except Exception:
        return PREFIX_PLAIN + base64.b64encode(raw).decode("ascii")


def unprotect(blob: str) -> str:
    """Dešifruje hodnotu. Poškodené alebo cudzie dáta vrátia prázdny reťazec."""
    blob = (blob or "").strip()
    if not blob:
        return ""
    if blob.startswith(PREFIX_PLAIN):
        try:
            return base64.b64decode(blob[len(PREFIX_PLAIN):]).decode("utf-8")
        except Exception:
            return ""
    if blob.startswith(PREFIX_DPAPI):
        if not available():
            return ""
        try:
            raw = base64.b64decode(blob[len(PREFIX_DPAPI):])
            return _dpapi(raw, False).decode("utf-8")
        except Exception:
            return ""
    # Staršie (nešifrované) hodnoty necháme tak, migrácia ich prevedie.
    return blob


def is_encrypted(value: str) -> bool:
    return (value or "").startswith((PREFIX_DPAPI, PREFIX_PLAIN))


def mask(value: str) -> str:
    """Skrátená podoba tajomstva na zobrazenie."""
    value = (value or "").strip()
    if not value:
        return ""
    if len(value) <= 8:
        return "•" * len(value)
    return f"{value[:4]}…{value[-4:]}"
