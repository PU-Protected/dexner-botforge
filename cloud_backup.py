"""Cloud záloha .bfpack vo Firebase Storage.

Záloha ide do priečinka ``backups/<uid>/``. Prístup k cudziemu priečinku
zakazujú pravidlá v ``cloud/storage.rules``. Bez prihlásenia sa nič nenahrá.
"""

import os
from urllib.parse import quote

import requests

from auth import FirebaseAuth, FIREBASE_CONFIG
from i18n import tr
from net import request as http_request

STORAGE_BASE = ("https://firebasestorage.googleapis.com/v0/b/"
                f"{FIREBASE_CONFIG['storageBucket']}/o")
MAX_CLOUD_BYTES = 50 * 1024 * 1024
TIMEOUT = 15

_client = None


def _auth() -> FirebaseAuth:
    global _client
    if _client is None:
        _client = FirebaseAuth()
        if not _client.id_token:
            try:
                _client.load_session()
            except Exception:
                pass
    return _client


def _ready() -> tuple:
    client = _auth()
    if not client.id_token:
        raise RuntimeError(tr("Nie si prihlásený."))
    uid = str(client.local_id or "").strip()
    if not uid:
        raise RuntimeError(tr("Chýba ID účtu. Prihlás sa znova."))
    return client, uid


def _headers() -> dict:
    client, _uid = _ready()
    return {"Authorization": f"Bearer {client.id_token}"}


def _folder(uid: str) -> str:
    return f"backups/{uid}/"


def _error(response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = {}
    error = body.get("error") if isinstance(body, dict) else None
    message = ""
    if isinstance(error, dict):
        message = str(error.get("message") or "")
    elif error:
        message = str(error)
    return message or f"HTTP {response.status_code}"


def upload(path: str) -> dict:
    """Nahrá .bfpack do cloudu. Vráti názov a veľkosť."""
    _client_now, uid = _ready()
    path = str(path or "")
    if not os.path.isfile(path):
        raise RuntimeError(tr("Súbor neexistuje."))
    size = os.path.getsize(path)
    if size > MAX_CLOUD_BYTES:
        raise RuntimeError(tr("Súbor je príliš veľký (max. {size} MB).",
                              size=MAX_CLOUD_BYTES // (1024 * 1024)))
    name = f"{_folder(uid)}{os.path.basename(path)}"
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        raise RuntimeError(tr("Súbor sa nedá prečítať."))
    headers = _headers()
    headers["Content-Type"] = "application/octet-stream"
    try:
        response = http_request("POST", STORAGE_BASE, headers=headers,
                                params={"uploadType": "media", "name": name},
                                data=data, timeout=max(TIMEOUT, 60))
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code >= 400:
        raise RuntimeError(tr("Nahrávanie zlyhalo: {e}", e=_error(response)))
    return {"name": name, "size": size}


def list_backups() -> list:
    """Zoznam záloh používateľa, najnovšie prvé."""
    _client_now, uid = _ready()
    try:
        response = http_request("GET", STORAGE_BASE, headers=_headers(),
                                params={"prefix": _folder(uid)},
                                timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code == 404:
        return []
    if response.status_code >= 400:
        raise RuntimeError(tr("Zoznam sa nedá načítať: {e}",
                              e=_error(response)))
    try:
        items = response.json().get("items") or []
    except ValueError:
        items = []
    rows = []
    for item in items:
        name = str(item.get("name") or "")
        if not name.endswith(".bfpack"):
            continue
        rows.append({"name": name,
                     "file": name.rsplit("/", 1)[-1],
                     "size": int(item.get("size") or 0),
                     "updated": str(item.get("updated") or "")})
    rows.sort(key=lambda row: row["updated"], reverse=True)
    return rows


def download(name: str, target: str) -> str:
    """Stiahne zálohu z cloudu do zvoleného súboru."""
    _client_now, uid = _ready()
    name = str(name or "").strip()
    if not name.startswith(_folder(uid)):
        raise RuntimeError(tr("Neplatná cesta zálohy."))
    try:
        response = http_request("GET",
                                f"{STORAGE_BASE}/{quote(name, safe='')}",
                                headers=_headers(), params={"alt": "media"},
                                timeout=max(TIMEOUT, 60))
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code >= 400:
        raise RuntimeError(tr("Sťahovanie zlyhalo: {e}", e=_error(response)))
    with open(target, "wb") as handle:
        handle.write(response.content or b"")
    return target


def delete(name: str) -> None:
    """Zmaže zálohu z cloudu."""
    _client_now, uid = _ready()
    name = str(name or "").strip()
    if not name.startswith(_folder(uid)):
        raise RuntimeError(tr("Neplatná cesta zálohy."))
    try:
        response = http_request("DELETE",
                                f"{STORAGE_BASE}/{quote(name, safe='')}",
                                headers=_headers(), timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code >= 400:
        raise RuntimeError(tr("Mazanie zlyhalo: {e}", e=_error(response)))
