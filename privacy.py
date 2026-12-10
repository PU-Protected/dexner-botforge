"""
Dexner BotForge - zmazanie účtu a používateľských dát.

Vzdialené dáta maže klient cez Firestore REST s ID tokenom prihláseného
používateľa, takže platia Firestore pravidlá z ``cloud/firestore.rules``:
autor smie zmazať vlastné tickety, ich správy, svoj profil a svoj admin
dokument (OWNER sa v aplikácii mazať nedá).

Poradie je dôležité: najprv vzdialené dáta (správy -> tickety -> profil),
potom samotný Firebase účet (``FirebaseAuth.delete_account``) a nakoniec
lokálne súbory v AppData.
"""

import shutil
from urllib.parse import quote

import requests

from app_config import APP_DATA_DIR
from auth import FIREBASE_CONFIG, TIMEOUT
from i18n import tr
from net import request as http_request

PROJECT_ID = FIREBASE_CONFIG["projectId"]
_DOCS = f"projects/{PROJECT_ID}/databases/(default)/documents"
BASE = f"https://firestore.googleapis.com/v1/{_DOCS}"
PAGE_SIZE = 200
MAX_DOCS = 2000

# Súbory a priečinky, ktoré appka vytvára a ktoré patria používateľovi.
LOCAL_FILES = (
    "session.json",
    "security.json",
    "settings.json",
    "bots.json",
    "bots.json.bak",
    "crash.log",
    "crash.log.1",
    "update.log",
)
LOCAL_DIRS = ("logs", "backups")

# Nasadenie pravidiel, ktoré mazanie povoľujú.
RULES_FILE = "cloud/firestore.rules"
RULES_DEPLOY_COMMAND = "firebase deploy --only firestore:rules"


# ---------- FIRESTORE ----------
def _headers(token: str) -> dict:
    if not token:
        raise RuntimeError(tr("Nie si prihlásený."))
    return {"Authorization": f"Bearer {token}"}


def _error_text(response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = {}
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or error.get("status") or "")
    return ""


def _friendly(response) -> str:
    message = _error_text(response)
    if response.status_code == 401:
        return tr("Prihlásenie vypršalo. Prihlás sa znova.")
    if response.status_code == 403:
        return tr("Zmazanie vlastných dát nie je povolené. "
                  "Nasadené Firestore pravidlá musia povoľovať mazanie.")
    return tr("Nepodarilo sa zmazať údaje z Firestore: {error}",
              error=(message or str(response.status_code))[:240])


def rules_help() -> str:
    """Presný postup pri chybe 403 - čo nasadiť a čo urobiť potom."""
    return tr("Firestore pravidlá ešte nepovoľujú mazanie tvojich dát, preto "
              "sa nič nezmazalo.\nNasadenie: {command}\nPravidlá sú v {file}. "
              "Potom klikni na „Skúsiť znova“.",
              command=RULES_DEPLOY_COMMAND, file=RULES_FILE)


class RulesNotDeployed(RuntimeError):
    """Firestore vrátil 403 - nasadené pravidlá ešte nepovoľujú mazanie.

    ``details`` nesie presný postup nasadenia, takže dialóg vie vysvetliť
    ďalší krok namiesto toho, aby sa zavrel.
    """

    def __init__(self, message: str):
        super().__init__(message)
        self.details = rules_help()


def _raise_http(response):
    """Chyba pre HTTP >= 400; 403 odlíši ako nenasadené pravidlá."""
    if response.status_code == 403:
        raise RulesNotDeployed(_friendly(response))
    raise RuntimeError(_friendly(response))


def _call(method: str, url: str, token: str, payload=None):
    try:
        response = http_request(method, url, headers=_headers(token),
                                json=payload, timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code >= 400:
        _raise_http(response)
    if not response.text:
        return {}
    try:
        return response.json()
    except ValueError:
        return {}


def _delete(token: str, path: str) -> bool:
    """Zmaže dokument; 404 berieme ako úspech (už neexistuje)."""
    try:
        response = http_request("DELETE", f"{BASE}/{path}",
                                headers=_headers(token), timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code == 404:
        return True
    if response.status_code >= 400:
        _raise_http(response)
    return True


def _ids(rows) -> list[str]:
    """runQuery odpoveď -> ID dokumentov."""
    ids = []
    for row in rows or []:
        document = row.get("document") if isinstance(row, dict) else None
        name = (document or {}).get("name") or ""
        if name:
            ids.append(name.rsplit("/", 1)[-1])
    return ids


def _query(token: str, query: dict, parent: str = "") -> list[str]:
    payload = {"structuredQuery": query}
    if parent:
        payload["parent"] = parent
    return _ids(_call("POST", f"{BASE}:runQuery", token, payload))


def _ticket_ids(token: str, email: str) -> list[str]:
    ids = []
    while len(ids) < MAX_DOCS:
        query = {
            "from": [{"collectionId": "tickets"}],
            "where": {"fieldFilter": {
                "field": {"fieldPath": "user_email"},
                "op": "EQUAL",
                "value": {"stringValue": email},
            }},
            "limit": PAGE_SIZE,
        }
        if ids:
            query["offset"] = len(ids)
        page = _query(token, query)
        ids.extend(page)
        if len(page) < PAGE_SIZE:
            break
    return ids


def _message_ids(token: str, ticket_id: str) -> list[str]:
    ids = []
    while len(ids) < MAX_DOCS:
        query = {"from": [{"collectionId": "messages"}], "limit": PAGE_SIZE}
        if ids:
            query["offset"] = len(ids)
        page = _query(token, query, parent=f"{_DOCS}/tickets/{ticket_id}")
        ids.extend(page)
        if len(page) < PAGE_SIZE:
            break
    return ids


def account_role(token: str, email: str) -> str:
    """Vráti rolu z ``admins/{email}`` ('owner', 'admin' alebo '').

    Chýbajúci dokument (404) znamená bežného používateľa. Iná chyba sa
    vyhodí - pri mazaní účtu nesmieme rolu ticho preskočiť.
    """
    email = (email or "").strip().lower()
    if not email:
        return ""
    try:
        response = http_request("GET", f"{BASE}/admins/{quote(email, safe='')}",
                                headers=_headers(token), timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code == 404:
        return ""
    if response.status_code >= 400:
        _raise_http(response)
    try:
        data = response.json()
    except ValueError:
        return ""
    fields = (data.get("fields") or {}) if isinstance(data, dict) else {}
    role = fields.get("role") or {}
    return str(role.get("stringValue") or "") if isinstance(role, dict) else ""


def delete_cloud_data(id_token: str, email: str, uid: str = "",
                      role: str = "") -> dict:
    """Zmaže tickety, ich správy, profil a (ak je) vlastný admin dokument."""
    email = (email or "").strip().lower()
    if not email:
        raise RuntimeError(tr("Nie si prihlásený."))

    stats = {"tickets": 0, "messages": 0, "profile": False, "admin": False}

    for ticket_id in _ticket_ids(id_token, email):
        for message_id in _message_ids(id_token, ticket_id):
            _delete(id_token, f"tickets/{ticket_id}/messages/{message_id}")
            stats["messages"] += 1
        _delete(id_token, f"tickets/{ticket_id}")
        stats["tickets"] += 1

    if uid:
        _delete(id_token, f"users/{quote(uid, safe='')}")
        stats["profile"] = True

    if role:
        _delete(id_token, f"admins/{quote(email, safe='')}")
        stats["admin"] = True

    return stats


# ---------- LOKÁLNE DÁTA ----------
def local_data_targets() -> list:
    targets = [APP_DATA_DIR / name for name in LOCAL_FILES]
    targets += [APP_DATA_DIR / name for name in LOCAL_DIRS]
    return targets


def delete_local_data() -> dict:
    """Vymaže session, nastavenia, botov, logy a zálohy z AppData."""
    result = {"deleted": [], "failed": []}
    for path in local_data_targets():
        try:
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()
            else:
                continue
            result["deleted"].append(str(path))
        except OSError as exc:
            result["failed"].append((str(path), str(exc)))
    return result
