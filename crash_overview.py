"""Prehľad pádov botov za posledné dni.

Zbiera už existujúce dáta z ``bot_history`` (pády, štarty, reštarty)
a z ``bots.json`` (posledná príčina pádu). Nič nové neukladá.
"""

from collections import Counter
from datetime import datetime, timedelta

import bot_history

CRASH_KINDS = ("crash", "gaveup")


def _at(event: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(str(event.get("at") or ""))
    except ValueError:
        return None


def summary(days: int = 7, now: datetime | None = None) -> list:
    """Zoznam botov s pádmi, zoradený podľa počtu."""
    now = now or datetime.now()
    since = now - timedelta(days=max(1, int(days or 7)))
    rows = []
    for bot, events in (bot_history.load_all() or {}).items():
        crashes = [event for event in events
                   if event.get("kind") in CRASH_KINDS
                   and (_at(event) or since) >= since]
        if not crashes:
            continue
        reasons = Counter(str(event.get("message") or "").strip()
                          for event in crashes)
        reason = reasons.most_common(1)[0][0]
        last = max(crashes, key=lambda event: str(event.get("at") or ""))
        starts = [event for event in events
                  if event.get("kind") == "start"
                  and (_at(event) or since) >= since]
        rows.append({
            "bot": bot,
            "crashes": len(crashes),
            "starts": len(starts),
            "reason": reason or "",
            "last_at": str(last.get("at") or ""),
            "last_message": str(last.get("message") or ""),
            "uptime": bot_history.uptime_from(events, now),
        })
    rows.sort(key=lambda item: (-item["crashes"], item["bot"].lower()))
    return rows


def total_crashes(rows: list) -> int:
    return sum(int(row.get("crashes") or 0) for row in rows or ())
