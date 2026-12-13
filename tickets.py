"""
Dexner BotForge - Tickety (podpora)

Tenká vrstva nad Firestore REST API. Používa ID token prihláseného
používateľa, takže rešpektuje Firestore pravidlá a nepotrebuje
firebase_admin_key.json - tickety tak fungujú aj bežným používateľom.

Dáta:
    tickets/{id}                subject, category, user_email, status,
                                created_at, updated_at, last_message,
                                message_count, last_author
    tickets/{id}/messages/{id}  author_email, body, is_staff, created_at
"""

import datetime
import os
import threading
import uuid
from urllib.parse import quote

import requests

from auth import FIREBASE_CONFIG, TIMEOUT, FirebaseAuth
from i18n import tr
from net import request as http_request

PROJECT_ID = FIREBASE_CONFIG["projectId"]
_DOCS = f"projects/{PROJECT_ID}/databases/(default)/documents"
BASE = f"https://firestore.googleapis.com/v1/{_DOCS}"
_OLDEST = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)

STATUSES = ("open", "answered", "closed")
STATUS_KEYS = {
    "open": "Otvorený",
    "answered": "Odpovedané",
    "closed": "Zavretý",
}

# Kategórie ticketov - kľúč sa ukladá do Firestore, popis je prekladový kľúč.
CATEGORIES = ("bug", "account", "payment", "hosting", "feature", "other")
CATEGORY_KEYS = {
    "bug": "Chyba",
    "account": "Účet",
    "payment": "Platba",
    "hosting": "Hosting",
    "feature": "Návrh",
    "other": "Iné",
}
DEFAULT_CATEGORY = "other"
PAGE_SIZE = 200        # koľko ticketov sa načíta jedným dotazom
MAX_TICKETS = 1000     # strop stránkovania pre jeden zoznam

# Prílohy idú do Firebase Storage, nie do Firestore (limit dokumentu 1 MB).
STORAGE_BASE = ("https://firebasestorage.googleapis.com/v0/b/"
               f"{FIREBASE_CONFIG['storageBucket']}/o")
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
ATTACHMENT_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt",
                  ".log", ".json", ".zip", ".pdf", ".py", ".js", ".csv"}

_client = None
_client_lock = threading.Lock()


# ---------- PRIHLÁSENIE ----------
def _auth() -> FirebaseAuth:
    global _client
    with _client_lock:
        if _client is None:
            _client = FirebaseAuth()
            if not _client.id_token:
                try:
                    _client.load_session()
                except Exception:
                    pass
        return _client


def _headers() -> dict:
    token = _auth().id_token
    if not token:
        raise RuntimeError(tr("Nie si prihlásený."))
    return {"Authorization": f"Bearer {token}"}


def _refresh_token() -> bool:
    client = _auth()
    if not client.refresh_token:
        return False
    try:
        return bool(client.load_session())
    except Exception:
        return False


# ---------- PREVOD HODNÔT ----------
def _to_fs(value):
    """Python hodnota -> Firestore hodnota (zapisujeme len str/int/bool/čas)."""
    if isinstance(value, bool):
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if isinstance(value, datetime.datetime):
        stamp = value.astimezone(datetime.timezone.utc)
        return {"timestampValue": stamp.strftime("%Y-%m-%dT%H:%M:%S.%fZ")}
    if isinstance(value, (list, tuple)):
        return {"arrayValue": {"values": [_to_fs(item) for item in value]}}
    if isinstance(value, dict):
        return {"mapValue": {
            "fields": {key: _to_fs(item) for key, item in value.items()}}}
    return {"stringValue": str(value)}


def _from_fs(value):
    if "stringValue" in value:
        return value["stringValue"]
    if "booleanValue" in value:
        return bool(value["booleanValue"])
    if "integerValue" in value:
        return int(value["integerValue"])
    if "timestampValue" in value:
        try:
            return datetime.datetime.fromisoformat(
                str(value["timestampValue"]).replace("Z", "+00:00"))
        except ValueError:
            return None
    if "arrayValue" in value:
        return [_from_fs(item) for item in
                (value["arrayValue"] or {}).get("values") or []]
    if "mapValue" in value:
        return {key: _from_fs(item) for key, item in
                ((value["mapValue"] or {}).get("fields") or {}).items()}
    return None


def _decode(document) -> dict:
    """Firestore dokument -> bežný dict (+ 'id')."""
    document = document or {}
    data = {key: _from_fs(value)
            for key, value in (document.get("fields") or {}).items()}
    name = document.get("name") or ""
    if name:
        data["id"] = name.rsplit("/", 1)[-1]
    return data


def _encode(data: dict) -> dict:
    return {"fields": {key: _to_fs(value) for key, value in data.items()}}


def _documents(rows) -> list:
    """Odpoveď runQuery -> zoznam dekódovaných dokumentov."""
    return [_decode(row["document"]) for row in rows or []
            if isinstance(row, dict) and row.get("document")]


# ---------- HTTP ----------
def _friendly_error(response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = {}
    error = body.get("error") if isinstance(body, dict) else None
    message = ""
    status = ""
    if isinstance(error, dict):
        message = str(error.get("message") or "")
        status = str(error.get("status") or "")
    lower = message.lower()

    if response.status_code == 403 or status == "PERMISSION_DENIED":
        return tr("Firestore odmietol prístup k ticketom.")
    if response.status_code == 404 or status == "NOT_FOUND":
        return tr("Ticket neexistuje.")
    if response.status_code == 401 or status == "UNAUTHENTICATED":
        return tr("Prihlásenie vypršalo. Prihlás sa znova.")
    if status == "UNAVAILABLE" or "unavailable" in lower:
        return tr("Nepodarilo sa pripojiť k Firestore. Skontroluj internet.")
    return tr("Chyba Firestore: {error}",
              error=(message or str(response.status_code))[:240])


def _call(method: str, url: str, payload=None):
    try:
        response = http_request(method, url, headers=_headers(),
                                json=payload, timeout=TIMEOUT)
        if response.status_code == 401 and _refresh_token():
            response = http_request(method, url, headers=_headers(),
                                    json=payload, timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))

    if response.status_code >= 400:
        raise RuntimeError(_friendly_error(response))
    if not response.text:
        return {}
    try:
        return response.json()
    except ValueError:
        return {}


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def _clean_email(email: str) -> str:
    return (email or "").strip().lower()


# ---------- TICKETY ----------
def _patch_ticket(ticket_id: str, data: dict):
    mask = "&".join(f"updateMask.fieldPaths={key}" for key in data)
    return _call("PATCH", f"{BASE}/tickets/{ticket_id}?{mask}", _encode(data))


def _post_message(ticket_id: str, email: str, body: str, staff: bool,
                  attachments=None) -> None:
    data = {
        "author_email": email,
        "body": body,
        "is_staff": bool(staff),
        "created_at": _now(),
    }
    if attachments:
        data["attachments"] = list(attachments)
    _call("POST", f"{BASE}/tickets/{ticket_id}/messages", _encode(data))


def create_ticket(email: str, subject: str, body: str,
                  category: str = DEFAULT_CATEGORY,
                  attachments=None) -> str:
    """Vytvorí ticket a hneď k nemu prvú správu. Vráti ID ticketu."""
    email = _clean_email(email)
    subject = (subject or "").strip()
    body = (body or "").strip()
    category = normalize_category(category)
    if not email:
        raise RuntimeError(tr("Nie si prihlásený."))
    if not subject:
        raise RuntimeError(tr("Zadaj predmet ticketu."))
    if not body:
        raise RuntimeError(tr("Napíš správu."))

    now = _now()
    document = _call("POST", f"{BASE}/tickets", _encode({
        "subject": subject,
        "category": category,
        "user_email": email,
        "status": "open",
        "created_at": now,
        "updated_at": now,
        "last_message": body[:200],
        "last_author": email,
        "message_count": 1,
    }))
    ticket_id = _decode(document).get("id")
    if not ticket_id:
        raise RuntimeError(tr("Ticket sa nepodarilo vytvoriť."))
    _post_message(ticket_id, email, body, staff=False,
                  attachments=attachments)
    return ticket_id


def list_tickets(email: str | None = None, status: str | None = None,
                 category: str | None = None, limit: int = MAX_TICKETS) -> list:
    """Zoznam ticketov; email=None vráti všetky (len pre adminov).

    Firestore vráti najviac jednu stránku, preto sa stránkuje po
    ``PAGE_SIZE`` dokumentoch, kým sa nedosiahne ``limit``.
    """
    try:
        limit = max(1, min(int(limit), MAX_TICKETS))
    except (TypeError, ValueError):
        limit = MAX_TICKETS
    filters = []
    if email:
        filters.append({"fieldFilter": {
            "field": {"fieldPath": "user_email"},
            "op": "EQUAL",
            "value": {"stringValue": _clean_email(email)},
        }})
    if status in STATUSES:
        filters.append({"fieldFilter": {
            "field": {"fieldPath": "status"},
            "op": "EQUAL",
            "value": {"stringValue": status},
        }})
    if category in CATEGORIES:
        filters.append({"fieldFilter": {
            "field": {"fieldPath": "category"},
            "op": "EQUAL",
            "value": {"stringValue": category},
        }})

    tickets = []
    while len(tickets) < limit:
        page_size = min(PAGE_SIZE, limit - len(tickets))
        query = {"from": [{"collectionId": "tickets"}], "limit": page_size}
        if tickets:
            query["offset"] = len(tickets)
        if filters:
            query["where"] = (filters[0] if len(filters) == 1 else
                              {"compositeFilter": {"op": "AND", "filters": filters}})

        page = _documents(_call("POST", f"{BASE}:runQuery",
                                {"structuredQuery": query}))
        tickets.extend(page)
        if len(page) < page_size:
            break

    tickets.sort(key=lambda t: t.get("updated_at") or _OLDEST, reverse=True)
    return tickets


def get_ticket(ticket_id: str) -> dict:
    return _decode(_call("GET", f"{BASE}/tickets/{ticket_id}"))


def list_messages(ticket_id: str) -> list:
    """Načíta všetky správy ticketu (stránkovane, rovnako ako tickety)."""
    messages = []
    while len(messages) < MAX_TICKETS:
        page_size = min(PAGE_SIZE, MAX_TICKETS - len(messages))
        query = {"from": [{"collectionId": "messages"}], "limit": page_size}
        if messages:
            query["offset"] = len(messages)
        rows = _call("POST", f"{BASE}:runQuery", {
            "parent": f"{_DOCS}/tickets/{ticket_id}",
            "structuredQuery": query,
        })
        page = _documents(rows)
        messages.extend(page)
        if len(page) < page_size:
            break
    messages.sort(key=lambda m: m.get("created_at") or _OLDEST)
    return messages


def add_message(ticket_id: str, email: str, body: str,
                staff: bool = False, attachments=None) -> None:
    """Pridá správu do ticketu a posunie stav + čas poslednej aktivity."""
    email = _clean_email(email)
    body = (body or "").strip()
    if not body:
        raise RuntimeError(tr("Napíš správu."))

    _post_message(ticket_id, email, body, staff, attachments=attachments)

    # Pri zlyhanom čítaní sa odvodené polia neposielajú - inak by sa počet
    # správ vynuloval a zatvorený ticket by sa znovu otvoril.
    current = None
    try:
        current = get_ticket(ticket_id)
    except Exception:
        pass

    data = {
        "updated_at": _now(),
        "last_message": body[:200],
        "last_author": email,
    }
    if isinstance(current, dict):
        data["message_count"] = int(current.get("message_count") or 0) + 1
    if staff:
        data["status"] = "answered"
    elif isinstance(current, dict) and current.get("status") in (None, "", "closed"):
        data["status"] = "open"
    _patch_ticket(ticket_id, data)


def set_status(ticket_id: str, status: str) -> None:
    if status not in STATUSES:
        raise RuntimeError(tr("Neznámy stav ticketu."))
    _patch_ticket(ticket_id, {"status": status, "updated_at": _now()})


def status_label(status: str) -> str:
    return tr(STATUS_KEYS.get(status, "Otvorený"))


def normalize_category(category: str | None) -> str:
    """Neznáma alebo chýbajúca kategória -> DEFAULT_CATEGORY."""
    return category if category in CATEGORIES else DEFAULT_CATEGORY


def category_label(category: str | None) -> str:
    if category in CATEGORY_KEYS:
        return tr(CATEGORY_KEYS[category])
    return tr(CATEGORY_KEYS[DEFAULT_CATEGORY])


def category_from_label(label: str) -> str | None:
    """Preložený názov z UI -> kľúč kategórie (None = všetky)."""
    for code in CATEGORIES:
        if category_label(code) == label:
            return code
    return None


def format_time(value) -> str:
    """Timestamp -> lokálny čas pre UI."""
    if isinstance(value, datetime.datetime):
        return value.astimezone().strftime("%d.%m.%Y %H:%M")
    return ""


def now_iso() -> str:
    """Aktuálny čas pre uloženie 'naposledy videné' v nastaveniach."""
    return _now().isoformat(timespec="seconds")


def parse_iso(value):
    """ISO reťazec z nastavení -> aware datetime (alebo None)."""
    if not value:
        return None
    try:
        parsed = datetime.datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed


def unseen_replies(items, email: str, seen_at=None) -> list:
    """Tickety, kde posledný píše niekto iný ako ja a sú novšie ako seen_at."""
    email = _clean_email(email)
    cutoff = seen_at if isinstance(seen_at, datetime.datetime) else None
    unseen = []
    for item in items or []:
        if _clean_email(item.get("last_author")) == email:
            continue
        updated = item.get("updated_at")
        if cutoff is not None:
            if not isinstance(updated, datetime.datetime) or updated <= cutoff:
                continue
        unseen.append(item)
    return unseen


# ---------- KONTROLA NOVÝCH ODPOVEDÍ ----------
POLL_OPTIONS = (0, 1, 5, 15, 30)
DEFAULT_POLL_MINUTES = 5


def poll_interval_seconds(value, default=DEFAULT_POLL_MINUTES) -> int:
    """Minúty z nastavení -> sekundy; 0 znamená kontrolu vypnúť."""
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        minutes = default
    if minutes <= 0:
        return 0
    return max(1, min(120, minutes)) * 60


# ---------- PRÍLOHY ----------
def attachment_problem(path) -> str:
    """Preložená chyba alebo '' keď sa súbor dá priložiť."""
    name = os.path.basename(str(path or ""))
    if not name:
        return tr("Vyber súbor.")
    if os.path.splitext(name)[1].lower() not in ATTACHMENT_EXT:
        return tr("Tento typ súboru sa nedá priložiť.")
    try:
        size = os.path.getsize(path)
    except OSError:
        return tr("Súbor sa nedá prečítať.")
    if size <= 0:
        return tr("Súbor je prázdny.")
    if size > MAX_ATTACHMENT_BYTES:
        return tr("Súbor je príliš veľký (max. {size} MB).",
                  size=MAX_ATTACHMENT_BYTES // (1024 * 1024))
    return ""


def upload_attachment(ticket_id: str, path) -> dict:
    """Nahrá prílohu do Firebase Storage a vráti referenciu pre správu."""
    problem = attachment_problem(path)
    if problem:
        raise RuntimeError(problem)
    name = os.path.basename(str(path))
    remote = f"tickets/{ticket_id}/{uuid.uuid4().hex}-{name}"
    try:
        with open(path, "rb") as handle:
            data = handle.read(MAX_ATTACHMENT_BYTES + 1)
    except OSError:
        raise RuntimeError(tr("Súbor sa nedá prečítať."))

    headers = dict(_headers())
    headers["Content-Type"] = "application/octet-stream"
    try:
        response = http_request(
            "POST", STORAGE_BASE, headers=headers,
            params={"uploadType": "media", "name": remote},
            data=data, timeout=max(TIMEOUT, 60))
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code >= 400:
        raise RuntimeError(tr("Prílohu sa nepodarilo nahrať: {error}",
                              error=_friendly_error(response)))
    return {
        "name": remote,
        "size": len(data),
        "type": name.rsplit(".", 1)[-1].lower(),
    }


def download_attachment(reference: str, target: str) -> str:
    """Stiahne prílohu z Firebase Storage do zvoleného súboru."""
    name = (reference or "").strip()
    if not name:
        raise RuntimeError(tr("Príloha chýba."))
    try:
        response = http_request(
            "GET", f"{STORAGE_BASE}/{quote(name, safe='')}",
            headers=_headers(), params={"alt": "media"},
            timeout=max(TIMEOUT, 60))
    except requests.exceptions.ConnectionError:
        raise RuntimeError(tr("Žiadne internetové pripojenie!"))
    except requests.exceptions.Timeout:
        raise RuntimeError(tr("Server neodpovedá. Skús to znova."))
    if response.status_code >= 400:
        raise RuntimeError(tr("Prílohu sa nepodarilo stiahnuť: {error}",
                              error=_friendly_error(response)))
    with open(target, "wb") as handle:
        handle.write(response.content or b"")
    return target


def attachment_display_name(reference: str) -> str:
    """tickets/<id>/<uuid>-<názov> -> <názov>."""
    name = str(reference or "").rsplit("/", 1)[-1]
    prefix, _, rest = name.partition("-")
    if len(prefix) == 32 and rest:
        return rest
    return name or tr("Príloha")


def attachment_size_label(size) -> str:
    try:
        size = int(size or 0)
    except (TypeError, ValueError):
        size = 0
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{max(1, size // 1024)} kB"
