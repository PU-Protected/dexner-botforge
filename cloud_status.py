"""
Dexner BotForge - kontrola nastavenia cloudu.

Overí, či je účet pripojený a či nasadené Firestore pravidlá povoľujú to,
čo appka potrebuje (čítanie vlastných ticketov a mazanie vlastných dát).
Výsledok je zoznam položiek pre kartu "Stav cloudu" v Nastaveniach, aby
používateľ videl presnú príčinu skôr, než na ňu narazí pri mazaní účtu.

Modul je čistý (bez tkinteru), takže sa dá testovať.
"""

from urllib.parse import quote

import requests

from auth import FIREBASE_CONFIG, TIMEOUT
from i18n import tr
from net import request as http_request

PROJECT_ID = FIREBASE_CONFIG["projectId"]
_DOCS = f"projects/{PROJECT_ID}/databases/(default)/documents"
BASE = f"https://firestore.googleapis.com/v1/{_DOCS}"
LOOKUP_URL = "https://identitytoolkit.googleapis.com/v1/accounts:lookup"

RULES_DEPLOY_COMMAND = "firebase deploy --only firestore:rules"
RULES_FILE = "cloud/firestore.rules"

OK = "ok"
WARN = "warn"
FAIL = "fail"


def _item(key: str, status: str, title: str, detail: str = "") -> dict:
    return {"id": key, "status": status, "title": title, "detail": detail}


def rules_help() -> str:
    """Presný príkaz, ktorý chybu 403 odstráni."""
    return tr("Firestore pravidlá ešte nie sú nasadené. Spusti v priečinku "
              "s projektom: {command} (pravidlá: {file}).",
              command=RULES_DEPLOY_COMMAND, file=RULES_FILE)


def _error_text(response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = {}
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or error.get("status") or "")
    return ""


def _call(method: str, url: str, token: str = "", payload=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return http_request(method, url, headers=headers, json=payload,
                        timeout=TIMEOUT)


def _network_item(key: str) -> dict:
    return _item(key, FAIL, tr("Internet"), tr("Žiadne internetové pripojenie!"))


def _check_auth(token: str) -> dict:
    try:
        response = _call("POST", LOOKUP_URL, token, {"idToken": token})
    except requests.exceptions.ConnectionError:
        return _network_item("auth")
    except requests.exceptions.Timeout:
        return _item("auth", FAIL, tr("Prihlásenie"),
                     tr("Server neodpovedá. Skús to znova."))

    if response.status_code == 200:
        return _item("auth", OK, tr("Prihlásenie"), tr("Token je platný."))
    return _item("auth", FAIL, tr("Prihlásenie"),
                 tr("Prihlásenie vypršalo. Prihlás sa znova."))


def _check_tickets(token: str, email: str) -> dict:
    try:
        response = _call("POST", f"{BASE}:runQuery", token, {
            "structuredQuery": {
                "from": [{"collectionId": "tickets"}],
                "where": {"fieldFilter": {
                    "field": {"fieldPath": "user_email"},
                    "op": "EQUAL",
                    "value": {"stringValue": email},
                }},
                "limit": 1,
            },
        })
    except requests.exceptions.ConnectionError:
        return _network_item("tickets")
    except requests.exceptions.Timeout:
        return _item("tickets", FAIL, tr("Tickety"),
                     tr("Server neodpovedá. Skús to znova."))

    if response.status_code == 200:
        return _item("tickets", OK, tr("Tickety"),
                     tr("Firestore pravidlá povoľujú čítanie ticketov."))
    if response.status_code == 403:
        return _item("tickets", FAIL, tr("Tickety"), rules_help())
    return _item("tickets", FAIL, tr("Tickety"),
                 tr("Chyba Firestore: {error}",
                    error=(_error_text(response)
                           or str(response.status_code))[:240]))


def _check_delete(token: str, uid: str) -> dict:
    """Otestuje právo mazať vlastné dáta bez toho, aby niečo zmazal.

    Firestore vyhodnotí pravidlá aj pri DELETE neexistujúceho dokumentu,
    preto 404 = mazanie povolené a 403 = pravidlá ho zakazujú. Ak profil
    existuje, skúšobné mazanie sa preskočí - nič sa nezmaže.
    """
    if not uid:
        return _item("delete", WARN, tr("Mazanie dát"),
                     tr("Chýba UID účtu, test mazania sa preskočil."))

    path = f"{BASE}/users/{quote(uid, safe='')}"
    try:
        current = _call("GET", path, token)
    except requests.exceptions.ConnectionError:
        return _network_item("delete")
    except requests.exceptions.Timeout:
        return _item("delete", FAIL, tr("Mazanie dát"),
                     tr("Server neodpovedá. Skús to znova."))

    if current.status_code == 403:
        return _item("delete", FAIL, tr("Mazanie dát"), rules_help())
    if current.status_code == 200:
        return _item("delete", WARN, tr("Mazanie dát"),
                     tr("Profil existuje, skúšobné mazanie sa preskočilo. "
                        "Overí sa až pri reálnom mazaní účtu."))
    if current.status_code not in (404,):
        return _item("delete", FAIL, tr("Mazanie dát"),
                     tr("Chyba Firestore: {error}",
                        error=(_error_text(current)
                               or str(current.status_code))[:240]))

    try:
        probe = _call("DELETE", path, token)
    except requests.exceptions.ConnectionError:
        return _network_item("delete")
    except requests.exceptions.Timeout:
        return _item("delete", FAIL, tr("Mazanie dát"),
                     tr("Server neodpovedá. Skús to znova."))

    if probe.status_code == 403:
        return _item("delete", FAIL, tr("Mazanie dát"), rules_help())
    if probe.status_code in (200, 404):
        return _item("delete", OK, tr("Mazanie dát"),
                     tr("Firestore pravidlá povoľujú mazanie tvojich dát."))
    return _item("delete", FAIL, tr("Mazanie dát"),
                 tr("Chyba Firestore: {error}",
                    error=(_error_text(probe)
                           or str(probe.status_code))[:240]))


def _check_admin_doc(token: str, email: str) -> dict:
    try:
        response = _call("GET", f"{BASE}/admins/{quote(email, safe='')}", token)
    except requests.exceptions.ConnectionError:
        return _network_item("admin")
    except requests.exceptions.Timeout:
        return _item("admin", FAIL, tr("Admin dokument"),
                     tr("Server neodpovedá. Skús to znova."))

    if response.status_code in (200, 404):
        return _item("admin", OK, tr("Admin dokument"),
                     tr("Firestore pravidlá povoľujú čítanie roly."))
    if response.status_code == 403:
        return _item("admin", FAIL, tr("Admin dokument"), rules_help())
    return _item("admin", FAIL, tr("Admin dokument"),
                 tr("Chyba Firestore: {error}",
                    error=(_error_text(response)
                           or str(response.status_code))[:240]))


def check(id_token: str, email: str, uid: str = "") -> list:
    """Vráti zoznam kontrol: id, status (ok/warn/fail), title, detail."""
    if not id_token:
        return [_item("auth", FAIL, tr("Prihlásenie"),
                      tr("Nie si prihlásený."))]

    items = [_check_auth(id_token)]
    if items[0]["status"] != OK:
        # Bez platného tokenu nemá zmysel skúšať Firestore.
        return items

    email = (email or "").strip().lower()
    if not email:
        items.append(_item("tickets", WARN, tr("Tickety"),
                           tr("Chýba e-mail účtu.")))
        return items

    items.append(_check_tickets(id_token, email))
    items.append(_check_delete(id_token, uid))
    items.append(_check_admin_doc(id_token, email))
    return items


def has_failures(items) -> bool:
    return any(item.get("status") == FAIL for item in items or [])


def first_failure(items) -> dict:
    for item in items or []:
        if item.get("status") == FAIL:
            return item
    return {}
