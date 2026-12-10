"""
Dexner BotForge - plánovač štartu/stopu a politika reštartov.

Plán je okno, ktoré môže prechádzať cez polnoc:

    {"bot": "MôjBot", "start": "08:00", "stop": "22:00",
     "days": [0, 1, 2, 3, 4], "enabled": True}

``days`` sú dni, kedy okno **začína** (0 = pondelok). Ak ``start > stop``,
okno pokračuje do nasledujúceho dňa.

``due_actions`` je idempotentné: start len keď bot nebeží, stop len keď beží.
Akcia je "due" len v krátkom okne po hranici (``grace_minutes``), inak by
tick každých 30 sekúnd skúšal štart celý deň.
"""

import json
import threading
import time
from datetime import datetime, timedelta, time as dtime

from app_config import APP_DATA_DIR, atomic_write_text
from i18n import tr

SCHEDULES_FILE = APP_DATA_DIR / "schedules.json"
DEFAULT_DAYS = (0, 1, 2, 3, 4, 5, 6)
DEFAULT_GRACE_MINUTES = 5
MAX_GRACE_MINUTES = 120


def _parse_time(value):
    """'08:30' -> time; None ak je hodnota nepoužiteľná."""
    try:
        text = str(value).strip()
        hour, minute = text.split(":")[:2]
        parsed = dtime(int(hour), int(minute))
    except (TypeError, ValueError, AttributeError):
        return None
    return parsed


def _format_time(value: dtime) -> str:
    return f"{value.hour:02d}:{value.minute:02d}"


def _normalize_days(value) -> list:
    try:
        days = sorted({int(day) for day in value
                       if 0 <= int(day) <= 6})
    except (TypeError, ValueError):
        return list(DEFAULT_DAYS)
    return days or list(DEFAULT_DAYS)


def normalize(schedule) -> dict | None:
    """Overí plán a vráti kanonickú podobu (alebo None, ak je nepoužiteľný)."""
    if not isinstance(schedule, dict):
        return None
    bot = str(schedule.get("bot") or "").strip()
    start = _parse_time(schedule.get("start"))
    stop = _parse_time(schedule.get("stop"))
    if not bot or start is None or stop is None or start == stop:
        return None
    return {
        "bot": bot,
        "start": _format_time(start),
        "stop": _format_time(stop),
        "days": _normalize_days(schedule.get("days", DEFAULT_DAYS)),
        "enabled": bool(schedule.get("enabled", True)),
    }


def load() -> list:
    """Načíta plány; poškodené záznamy sa zahodia."""
    try:
        data = json.loads(SCHEDULES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    result = []
    for item in data:
        clean = normalize(item)
        if clean:
            result.append(clean)
    return result


def save(items) -> list:
    """Uloží plány a vráti ich očistenú podobu."""
    clean = [item for item in (normalize(row) for row in (items or [])) if item]
    try:
        atomic_write_text(SCHEDULES_FILE,
                          json.dumps(clean, ensure_ascii=False, indent=2))
    except OSError:
        pass
    return clean


def get_for(bot: str) -> dict | None:
    for item in load():
        if item["bot"] == bot:
            return item
    return None


def set_for(bot: str, start: str, stop: str, days=None, enabled: bool = True) -> dict | None:
    """Pridá alebo nahradí plán bota."""
    items = [item for item in load() if item["bot"] != bot]
    clean = normalize({"bot": bot, "start": start, "stop": stop,
                       "days": days if days is not None else DEFAULT_DAYS,
                       "enabled": enabled})
    if clean is None:
        return None
    items.append(clean)
    save(items)
    return clean


def remove_for(bot: str) -> None:
    save([item for item in load() if item["bot"] != bot])


def in_window(schedule: dict, now: datetime) -> bool:
    """True, ak je `now` vo vnútri okna plánu (vrátane prechodu cez polnoc)."""
    start = _parse_time(schedule.get("start"))
    stop = _parse_time(schedule.get("stop"))
    if start is None or stop is None:
        return False
    days = set(_normalize_days(schedule.get("days", DEFAULT_DAYS)))
    weekday = now.weekday()
    moment = now.time()

    if start < stop:
        return weekday in days and start <= moment < stop
    if weekday in days and moment >= start:
        return True
    yesterday = (weekday - 1) % 7
    return yesterday in days and moment < stop


def boundaries(schedule: dict, now: datetime, lookback_days: int = 8) -> list:
    """Zoznam (kind, datetime) hraníc okna za posledných pár dní."""
    start = _parse_time(schedule.get("start"))
    stop = _parse_time(schedule.get("stop"))
    if start is None or stop is None:
        return []
    days = set(_normalize_days(schedule.get("days", DEFAULT_DAYS)))
    result = []
    for offset in range(-lookback_days, 1):
        day = now.date() + timedelta(days=offset)
        if day.weekday() not in days:
            continue
        result.append(("start", datetime.combine(day, start)))
        stop_day = day if start < stop else day + timedelta(days=1)
        result.append(("stop", datetime.combine(stop_day, stop)))
    return result


def pending_action(schedule: dict, now: datetime,
                   grace_minutes: int = DEFAULT_GRACE_MINUTES):
    """'start'/'stop' ak práve nastala hranica, inak None."""
    try:
        grace_minutes = int(grace_minutes)
    except (TypeError, ValueError):
        grace_minutes = DEFAULT_GRACE_MINUTES
    grace_minutes = max(0, min(grace_minutes, MAX_GRACE_MINUTES))
    past = [item for item in boundaries(schedule, now) if item[1] <= now]
    if not past:
        return None
    kind, at = max(past, key=lambda item: item[1])
    if now - at > timedelta(minutes=grace_minutes):
        return None
    return kind


def due_actions(schedules, running_names, now: datetime | None = None,
                grace_minutes: int = DEFAULT_GRACE_MINUTES) -> list:
    """Akcie, ktoré treba spustiť teraz: [{'bot': ..., 'action': ...}]."""
    now = now or datetime.now()
    running = set(running_names or ())
    actions = []
    for schedule in schedules or []:
        if not schedule.get("enabled", True):
            continue
        bot = schedule.get("bot")
        if not bot:
            continue
        action = pending_action(schedule, now, grace_minutes)
        if action == "start" and bot in running:
            continue
        if action == "stop" and bot not in running:
            continue
        if action:
            actions.append({"bot": bot, "action": action})
    return actions


def next_change(schedule: dict, now: datetime | None = None):
    """Najbližšia hranica okna (kind, datetime) alebo None."""
    now = now or datetime.now()
    future = [item for item in boundaries(schedule, now + timedelta(days=8))
              if item[1] > now]
    if not future:
        return None
    return min(future, key=lambda item: item[1])


def describe(schedule: dict) -> str:
    """Ľudský popis plánu pre UI."""
    names = ("Po", "Ut", "St", "Št", "Pi", "So", "Ne")
    days = _normalize_days(schedule.get("days", DEFAULT_DAYS))
    label = tr("každý deň") if len(days) == 7 else ", ".join(names[d] for d in days)
    return tr("{start} – {stop} ({days})", start=schedule.get("start", "?"),
              stop=schedule.get("stop", "?"), days=label)


class RestartGate:
    """Obmedzí počet reštartov za hodinu a pridá exponenciálne oneskorenie."""

    def __init__(self, max_per_hour: int = 5, base_delay: float = 15.0,
                 max_delay: float = 300.0, window: float = 3600.0):
        self.max_per_hour = max(1, int(max_per_hour))
        self.base_delay = max(0.0, float(base_delay))
        self.max_delay = max(self.base_delay, float(max_delay))
        self.window = max(60.0, float(window))
        self._lock = threading.Lock()
        self._stamps: dict[str, list] = {}
        self._last: dict[str, float] = {}
        self._attempts: dict[str, int] = {}

    def reset(self, name: str | None = None) -> None:
        with self._lock:
            if name is None:
                self._stamps.clear()
                self._last.clear()
                self._attempts.clear()
                return
            self._stamps.pop(name, None)
            self._last.pop(name, None)
            self._attempts.pop(name, None)

    def used(self, name: str, now: float | None = None) -> int:
        """Koľko reštartov bolo za poslednú hodinu."""
        now = time.monotonic() if now is None else now
        with self._lock:
            stamps = [t for t in self._stamps.get(name, [])
                      if now - t < self.window]
            self._stamps[name] = stamps
            return len(stamps)

    def allow(self, name: str, now: float | None = None) -> tuple[bool, float]:
        """Vráti (povolené, oneskorenie v sekundách)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            stamps = [t for t in self._stamps.get(name, [])
                      if now - t < self.window]
            if len(stamps) >= self.max_per_hour:
                self._stamps[name] = stamps
                wait = max(0.0, self.window - (now - stamps[0]))
                return False, wait

            last = self._last.get(name)
            attempts = self._attempts.get(name, 0)
            # Po dlhšom zdravom behu sa oneskorenie vráti na základ.
            if last is None or now - last > self.max_delay:
                attempts = 0
            delay = min(self.max_delay, self.base_delay * (2 ** attempts))

            stamps.append(now)
            self._stamps[name] = stamps
            self._last[name] = now
            self._attempts[name] = attempts + 1
            return True, delay


# Spoločná inštancia - nastaví ju ProcessManager, aby ju videli všetci boti.
gate = RestartGate()
