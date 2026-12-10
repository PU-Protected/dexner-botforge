"""
Dexner BotForge - export používateľských dát.

Zbiera profil, tickety s odpoveďami, vlastný admin dokument a lokálne
nastavenia do jedného ZIPu (JSON + vysvetľujúci text). Export nikdy
neobsahuje tokeny, heslá ani session - lokálne súbory prechádzajú
redakciou z ``diagnostics``.

Modul je čistý (bez tkinteru), takže sa dá testovať.
"""

import datetime
import json
import re
import zipfile
from pathlib import Path
from urllib.parse import quote

import requests

from app_config import APP_DATA_DIR, APP_VERSION
from auth import FIREBASE_CONFIG, TIMEOUT
from i18n import tr
from net import request as http_request
from tickets import list_messages, list_tickets

PROJECT_ID = FIREBASE_CONFIG["projectId"]
_DOCS = f"projects/{PROJECT_ID}/databases/(default)/documents"
BASE = f"https://firestore.googleapis.com/v1/{_DOCS}"

# Súbory, ktoré do exportu nepatria (tajomstvá alebo cudzie dáta).
SKIP_FILES = {"session.json", "security.json", "firebase_admin_key.json"}


# ---------- REDAKCIA ----------
def redact(text: str) -> str:
    """Skryje tokeny a heslá; bez ``diagnostics`` aspoň konzervatívne."""
    try:
        from diagnostics import redact as _redact
        return _redact(text)
    except Exception:
        return re.sub(r"(?i)(token|password|secret|api[_-]?key)(\"?\s*[:=]\s*)"
                      r"\"?[^\",}\s]+", r"\1\2***", text or "")


# ---------- FIRESTORE ----------
def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _call(method: str, url: str, token: str, payload=None):
    try:
        response = http_request(method, url, headers=_headers(token),
                                json=payload, timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code == 404:
        return None
    if response.status_code >= 400:
        raise RuntimeError(tr("Firestore odmietol export: {error}",
                              error=str(response.status_code)))
    if not response.text:
        return {}
    try:
        return response.json()
    except ValueError:
        return {}


def _plain(value):
    """Firestore hodnota -> bežná Python hodnota (pre čitateľný JSON)."""
    if not isinstance(value, dict):
        return value
    if "stringValue" in value:
        return value["stringValue"]
    if "booleanValue" in value:
        return bool(value["booleanValue"])
    if "integerValue" in value:
        try:
            return int(value["integerValue"])
        except (TypeError, ValueError):
            return 0
    if "doubleValue" in value:
        return float(value["doubleValue"])
    if "timestampValue" in value:
        return str(value["timestampValue"])
    if "nullValue" in value:
        return None
    if "arrayValue" in value:
        return [_plain(item) for item in
                (value["arrayValue"] or {}).get("values") or []]
    if "mapValue" in value:
        return {key: _plain(item) for key, item in
                ((value["mapValue"] or {}).get("fields") or {}).items()}
    return None


def _decode(document) -> dict:
    document = document or {}
    data = {key: _plain(value)
            for key, value in (document.get("fields") or {}).items()}
    name = document.get("name") or ""
    if name:
        data["id"] = name.rsplit("/", 1)[-1]
    return data


def collect_cloud(id_token: str, email: str, uid: str = "",
                  role: str = "") -> dict:
    """Profil, tickety s odpoveďami a vlastný admin dokument.

    Tickety a správy sa čítajú cez ``tickets.list_tickets`` /
    ``tickets.list_messages``, takže export používa rovnaké stránkovanie
    (a rovnaké dekódovanie) ako samotná aplikácia.
    """
    email = (email or "").strip().lower()
    payload = {"profile": None, "tickets": [], "admin": None}

    if uid:
        document = _call("GET", f"{BASE}/users/{quote(uid, safe='')}",
                         id_token)
        payload["profile"] = _decode(document) if document else None

    if email:
        items = list_tickets(email=email)
        items.sort(key=lambda item: str(item.get("created_at") or ""))
        for ticket in items:
            ticket_id = ticket.get("id") or ""
            messages = list_messages(ticket_id) if ticket_id else []
            messages.sort(key=lambda item: str(item.get("created_at") or ""))
            payload["tickets"].append({"ticket": ticket,
                                       "messages": messages})

        document = _call(
            "GET", f"{BASE}/admins/{quote(email, safe='')}", id_token)
        payload["admin"] = _decode(document) if document else None

    return payload


# ---------- LOKÁLNE DÁTA ----------
def collect_local(settings_path=None) -> dict:
    """Nastavenia bez tajomstiev (redigované) a verzia aplikácie."""
    path = Path(settings_path) if settings_path else (APP_DATA_DIR
                                                      / "settings.json")
    raw = ""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        raw = ""

    settings = {}
    if raw:
        try:
            data = json.loads(redact(raw))
            settings = data if isinstance(data, dict) else {"raw": data}
        except ValueError:
            settings = {"raw": redact(raw)}

    return {
        "app_version": APP_VERSION,
        "settings": settings,
    }


# ---------- ZIP ----------
def build_payload(id_token: str = "", email: str = "", uid: str = "",
                  role: str = "") -> dict:
    """Zostaví celý export; bez tokenu vráti len lokálnu časť."""
    payload = {
        "exported_at": datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec="seconds"),
        "account": {"email": (email or "").strip().lower(), "uid": uid or ""},
        "cloud_included": bool(id_token),
        "local": collect_local(),
        "cloud": None,
    }
    if id_token:
        payload["cloud"] = collect_cloud(id_token, email, uid, role)
    return payload


def _readme(payload: dict) -> str:
    lines = [
        tr("Export dát z Dexner BotForge"),
        "",
        tr("Vytvorené: {time}", time=payload.get("exported_at", "")),
        tr("Účet: {email}", email=(payload.get("account") or {}).get("email", "")),
        "",
    ]
    if payload.get("cloud_included"):
        cloud = payload.get("cloud") or {}
        lines.append(tr("Cloudové dáta: {tickets} ticketov, profil {profile}.",
                        tickets=len(cloud.get("tickets") or []),
                        profile=tr("áno") if cloud.get("profile")
                        else tr("nie")))
    else:
        lines.append(tr("Cloudové dáta sa neexportovali (export bez "
                        "prihlásenia obsahuje len lokálne nastavenia)."))
    lines += [
        "",
        tr("Tokeny, heslá a session sú nahradené ***. Export ich nikdy "
           "neobsahuje."),
    ]
    return "\n".join(lines) + "\n"


def write_zip(path: str, payload: dict) -> str:
    """Zapíše ZIP s data.json a README.txt; vráti cestu."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("data.json",
                         json.dumps(payload, ensure_ascii=False, indent=2))
        archive.writestr("README.txt", _readme(payload))
    return path


def export(path: str, id_token: str = "", email: str = "", uid: str = "",
           role: str = "") -> dict:
    """Zostaví export a uloží ho; vráti súhrn (počty, či bol cloud)."""
    payload = build_payload(id_token, email, uid, role)
    write_zip(path, payload)
    cloud = payload.get("cloud") or {}
    return {
        "path": path,
        "cloud": bool(payload.get("cloud_included")),
        "tickets": len(cloud.get("tickets") or []),
        "messages": sum(len(item.get("messages") or [])
                        for item in cloud.get("tickets") or []),
    }
