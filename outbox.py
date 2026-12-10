"""Dexner BotForge - fronta zápisov, keď server neodpovedá.

Keď sa odpoveď v tickete alebo hlásenie problému nepodarí odoslať (výpadok
siete), položka sa uloží do ``outbox.json`` a odošle sa neskôr. Každá položka
má vlastné ``id``, takže opakované odoslanie nie je duplikát.
"""

import json
import threading
import time
import uuid
from datetime import datetime, timedelta

from app_config import APP_DATA_DIR, atomic_write_text
from i18n import tr

OUTBOX_FILE = APP_DATA_DIR / "outbox.json"
MAX_ITEMS = 200
RETENTION_DAYS = 14
_lock = threading.RLock()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _load() -> list:
    try:
        data = json.loads(OUTBOX_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    items = []
    for item in data:
        if isinstance(item, dict) and item.get("id") and item.get("kind"):
            items.append(item)
    return items


def _save(items: list) -> None:
    try:
        atomic_write_text(OUTBOX_FILE, json.dumps(items, ensure_ascii=False,
                                                  indent=2))
    except OSError:
        pass


def _prune(items: list) -> list:
    cutoff = datetime.now() - timedelta(days=RETENTION_DAYS)
    kept = []
    for item in items:
        try:
            created = datetime.fromisoformat(str(item.get("created_at")))
        except (TypeError, ValueError):
            created = None
        if created is not None and created < cutoff:
            continue
        kept.append(item)
    return kept[-MAX_ITEMS:]


def items() -> list:
    with _lock:
        return _load()


def count() -> int:
    return len(items())


def enqueue(kind: str, payload: dict, label: str = "") -> dict:
    """Pridá položku do fronty a vráti ju."""
    item = {
        "id": uuid.uuid4().hex,
        "kind": str(kind or "").strip(),
        "label": str(label or "")[:200],
        "payload": payload if isinstance(payload, dict) else {},
        "created_at": _now(),
        "attempts": 0,
        "last_error": "",
    }
    if not item["kind"]:
        raise ValueError("empty kind")
    with _lock:
        data = _prune(_load())
        data.append(item)
        _save(data)
    return item


def remove(item_id: str) -> bool:
    with _lock:
        data = _load()
        kept = [item for item in data if item.get("id") != item_id]
        if len(kept) == len(data):
            return False
        _save(kept)
    return True


def clear() -> int:
    with _lock:
        data = _load()
        _save([])
    return len(data)


def _mark_error(item_id: str, error: str) -> None:
    with _lock:
        data = _load()
        for item in data:
            if item.get("id") == item_id:
                item["attempts"] = int(item.get("attempts") or 0) + 1
                item["last_error"] = str(error or "")[:300]
                item["last_try"] = _now()
                break
        _save(data)


def flush(senders: dict, limit: int = 20) -> dict:
    """Odošle čakajúce položky; ``senders`` mapuje kind -> callable(payload).

    Funkcia sendera môže vrátiť cokoľvek; chyba znamená, že položka zostáva
    vo fronte. Vráti ``{"sent": n, "failed": n, "remaining": n}``.
    """
    sent = 0
    failed = 0
    for item in items()[:max(0, int(limit))]:
        sender = senders.get(item.get("kind"))
        if sender is None:
            continue
        try:
            sender(item.get("payload") or {})
        except Exception as e:
            failed += 1
            _mark_error(item.get("id"), str(e))
            continue
        remove(item.get("id"))
        sent += 1
    return {"sent": sent, "failed": failed, "remaining": count()}


def describe(item: dict) -> str:
    """Krátky popis položky pre UI."""
    kinds = {
        "ticket_message": tr("Odpoveď v tickete"),
        "ticket": tr("Nový ticket"),
        "report": tr("Nahlásenie problému"),
    }
    label = kinds.get(item.get("kind"), str(item.get("kind") or ""))
    detail = str(item.get("label") or "").strip()
    return f"{label}: {detail}" if detail else label


def age_seconds(item: dict) -> float:
    try:
        created = datetime.fromisoformat(str(item.get("created_at")))
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, time.time() - created.timestamp())
