"""
Dexner BotForge - história behu botov a uptime.

Každý štart, zastavenie, pád a vzdanie sa reštartu sa zapíše do
``bot_history.json`` v AppData. Uptime sa počíta z intervalov
start -> stop/crash/gaveup, takže prežije reštart aplikácie.

Súbor je malý (max 1000 udalostí na bota, 90 dní), preto sa číta celý.
"""

import csv
import json
import threading
from datetime import datetime, timedelta

from app_config import APP_DATA_DIR, atomic_write_text
from i18n import tr

HISTORY_FILE = APP_DATA_DIR / "bot_history.json"
MAX_EVENTS = 1000
RETENTION_DAYS = 90

START_KIND = "start"
CLOSING_KINDS = ("stop", "crash", "gaveup")
KINDS = ("start", "stop", "crash", "gaveup", "restart")

_lock = threading.RLock()


def _now() -> datetime:
    return datetime.now()


def _parse(value):
    """ISO reťazec -> datetime alebo None (poškodený záznam sa preskočí)."""
    try:
        return datetime.fromisoformat(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def load_all() -> dict:
    """Vráti {bot: [udalosť, ...]}; poškodený súbor vráti prázdny slovník."""
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}

    result = {}
    for bot, events in data.items():
        if not isinstance(events, list):
            continue
        clean = [event for event in events
                 if isinstance(event, dict) and _parse(event.get("at"))]
        if clean:
            result[str(bot)] = clean
    return result


def _save_all(data: dict) -> None:
    try:
        atomic_write_text(HISTORY_FILE,
                          json.dumps(data, ensure_ascii=False, indent=2))
    except OSError:
        pass


def prune(events: list, now: datetime | None = None) -> list:
    """Odstráni záznamy staršie ako RETENTION_DAYS a oreže na MAX_EVENTS."""
    cutoff = (now or _now()) - timedelta(days=RETENTION_DAYS)
    kept = []
    for event in events:
        stamp = _parse(event.get("at"))
        if stamp is not None and stamp >= cutoff:
            kept.append(event)
    kept.sort(key=lambda item: item.get("at") or "")
    return kept[-MAX_EVENTS:]


def record(bot: str, kind: str, message: str = "", at=None, **extra) -> dict:
    """Zapíše udalosť do histórie a vráti ju."""
    bot = str(bot or "").strip()
    if not bot:
        raise ValueError("empty bot name")
    stamp = at or _now()
    if isinstance(stamp, datetime):
        stamp = stamp.isoformat(timespec="seconds")

    event = {
        "at": str(stamp),
        "kind": str(kind or ""),
        "message": str(message or "")[:500],
    }
    for key, value in extra.items():
        if isinstance(value, (str, int, float, bool)) or value is None:
            event[str(key)] = value[:200] if isinstance(value, str) else value

    with _lock:
        data = load_all()
        events = data.get(bot, [])
        events.append(event)
        data[bot] = prune(events)
        _save_all(data)
    return event


def events(bot: str | None = None, limit: int = 200) -> list:
    """Udalosti jedného bota alebo všetkých (najnovšie prvé)."""
    with _lock:
        data = load_all()
    rows = []
    for name, items in data.items():
        if bot and name != bot:
            continue
        for event in items:
            row = dict(event)
            row["bot"] = name
            rows.append(row)
    rows.sort(key=lambda item: item.get("at") or "", reverse=True)
    try:
        limit = max(1, int(limit))
    except (TypeError, ValueError):
        limit = 200
    return rows[:limit]


def clear(bot: str | None = None) -> None:
    """Vymaže históriu jedného bota alebo všetkých."""
    with _lock:
        if not bot:
            _save_all({})
            return
        data = load_all()
        data.pop(bot, None)
        _save_all(data)


def uptime_from(events: list, now: datetime | None = None) -> float:
    """Súčet sekúnd, ktoré bot naozaj bežal (start -> stop/crash/gaveup)."""
    total = 0.0
    started = None
    for event in sorted(events, key=lambda item: item.get("at") or ""):
        stamp = _parse(event.get("at"))
        if stamp is None:
            continue
        kind = event.get("kind")
        if kind == START_KIND:
            if started is None:
                started = stamp
        elif kind == "restart":
            if started is not None:
                total += max(0.0, (stamp - started).total_seconds())
            started = stamp
        elif kind in CLOSING_KINDS and started is not None:
            total += max(0.0, (stamp - started).total_seconds())
            started = None
    if started is not None:
        total += max(0.0, ((now or _now()) - started).total_seconds())
    return total


def uptime_seconds(bot: str, now: datetime | None = None) -> float:
    """Uptime bota v sekundách."""
    return uptime_from(load_all().get(bot, []), now)


def format_duration(seconds) -> str:
    """Sekundy -> '2 d 3 h 5 min' / '14 min' / '42 s'."""
    try:
        total = int(max(0, float(seconds)))
    except (TypeError, ValueError):
        return "—"
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if days:
        return tr("{d} d {h} h {m} min", d=days, h=hours, m=minutes)
    if hours:
        return tr("{h} h {m} min", h=hours, m=minutes)
    if minutes:
        return tr("{m} min", m=minutes)
    return tr("{s} s", s=secs)


def _intervals(rows: list, now: datetime) -> list:
    """Zoznam (start, koniec) intervalov, kedy bot naozaj bežal."""
    intervals = []
    started = None
    for event in sorted(rows, key=lambda item: item.get("at") or ""):
        stamp = _parse(event.get("at"))
        if stamp is None:
            continue
        kind = event.get("kind")
        if kind == START_KIND:
            if started is None:
                started = stamp
        elif kind == "restart":
            if started is not None:
                intervals.append((started, stamp))
            started = stamp
        elif kind in CLOSING_KINDS and started is not None:
            intervals.append((started, stamp))
            started = None
    if started is not None:
        intervals.append((started, now))
    return intervals


def daily(bot: str, days: int = 30, now: datetime | None = None) -> list:
    """Uptime, štarty a pády po dňoch (najstarší prvý) pre graf."""
    now = now or _now()
    try:
        days = max(1, min(int(days or 30), RETENTION_DAYS))
    except (TypeError, ValueError):
        days = 30
    rows = load_all().get(bot, [])
    intervals = _intervals(rows, now)
    today = now.date()
    result = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)
        uptime = 0.0
        for left, right in intervals:
            overlap_start = max(left, start)
            overlap_end = min(right, end)
            if overlap_end > overlap_start:
                uptime += (overlap_end - overlap_start).total_seconds()
        crashes = 0
        starts = 0
        for event in rows:
            stamp = _parse(event.get("at"))
            if stamp is None or not (start <= stamp < end):
                continue
            if event.get("kind") in ("crash", "gaveup"):
                crashes += 1
            elif event.get("kind") == START_KIND:
                starts += 1
        result.append({
            "date": day.isoformat(),
            "uptime": uptime,
            "crashes": crashes,
            "starts": starts,
        })
    return result


def export_csv(path: str, bot: str | None = None) -> int:
    """Uloží históriu do CSV (UTF-8 s BOM, takže Excel ju otvorí správne)."""
    rows = list(reversed(events(bot, limit=100000)))
    base = ["bot", "at", "kind", "message"]
    extra = sorted({key for row in rows for key in row if key not in base})
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=base + extra,
                                extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            clean = {}
            for key in base + extra:
                value = row.get(key, "")
                if isinstance(value, (list, tuple)):
                    value = " ".join(str(item) for item in value)
                clean[key] = value
            writer.writerow(clean)
    return len(rows)


def summary(bot: str, now: datetime | None = None) -> dict:
    """Zhrnutie pre kartu História: uptime, pády, štarty, posledná udalosť."""
    rows = load_all().get(bot, [])
    counts = {kind: 0 for kind in KINDS}
    for event in rows:
        kind = event.get("kind")
        if kind in counts:
            counts[kind] += 1
    last = None
    if rows:
        newest = max(rows, key=lambda item: item.get("at") or "")
        last = dict(newest)
    return {
        "uptime": uptime_from(rows, now),
        "starts": counts["start"],
        "stops": counts["stop"],
        "crashes": counts["crash"] + counts["gaveup"],
        "restarts": counts["restart"],
        "events": len(rows),
        "last": last,
    }
