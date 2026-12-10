"""Dexner BotForge - dobrovoľná anonymná telemetria.

Posiela sa len to, čo pomôže opraviť najčastejšie problémy: verzia aplikácie,
jazyk, runtime, počty botov a pádov. Nikdy nie e-mail, názvy botov, tokeny
ani obsah logov. Predvolene je telemetria **vypnutá**.

Odosielanie ide cez Cloud Functions (``submitTelemetry``), takže klient
nepotrebuje žiadny kľúč a server vidí len overené ID tokeny.
"""

import json
import platform
import random
import sys
from datetime import datetime, timedelta

import admin_cloud
import bot_history
from app_config import (APP_DATA_DIR, APP_NAME, APP_VERSION, get_setting,
                        save_setting)
from i18n import get_language, tr

SETTING_KEY = "telemetry_enabled"
SHARE_CRASH_KINDS = ("crash", "gaveup")

DISCLOSURE = (
    "Telemetria je dobrovoľná a predvolene vypnutá. Posiela sa len: verzia "
    "aplikácie, jazyk, verzia Windows a Pythonu, či je Node.js dostupný, "
    "počet botov, počet štartov a pádov za 30 dní a či sú zapnuté "
    "notifikácie. Neposiela sa e-mail, názvy botov, tokeny, logy ani obsah "
    "ticketov."
)


def enabled() -> bool:
    return bool(get_setting(SETTING_KEY, False))


def set_enabled(value: bool) -> None:
    save_setting(SETTING_KEY, bool(value))


def install_id() -> str:
    """Náhodné ID inštalácie (nie je spojené s účtom)."""
    value = str(get_setting("install_id", "") or "")
    if value:
        return value
    value = "%08x" % random.getrandbits(32)
    save_setting("install_id", value)
    return value


def _bots_count() -> tuple:
    try:
        data = json.loads((APP_DATA_DIR / "bots.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0, 0
    if not isinstance(data, dict):
        return 0, 0
    rows = data.get("bots") if isinstance(data.get("bots"), list) else []
    total = len(rows)
    running = sum(1 for row in rows
                  if isinstance(row, dict) and row.get("detached"))
    return total, running


def _node_ok() -> bool:
    try:
        from app_config import find_node
        return bool(find_node())
    except Exception:
        return False


def collect(now: datetime | None = None) -> dict:
    """Zostaví anonymný payload. Nikdy neobsahuje názvy ani e-maily."""
    now = now or datetime.now()
    cutoff = now - timedelta(days=30)
    starts = crashes = 0
    recent = []
    for event in bot_history.events(limit=100000):
        try:
            stamp = datetime.fromisoformat(str(event.get("at")))
        except (TypeError, ValueError):
            continue
        if stamp < cutoff:
            continue
        kind = event.get("kind")
        if kind == "start":
            starts += 1
        if kind in SHARE_CRASH_KINDS:
            crashes += 1
            recent.append(kind)

    total_bots, running_bots = _bots_count()
    return {
        "install": install_id(),
        "app": APP_NAME,
        "version": APP_VERSION,
        "language": get_language(),
        "os": platform.release(),
        "python": platform.python_version(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "node": _node_ok(),
        "bots": total_bots,
        "bots_running": running_bots,
        "starts_30d": starts,
        "crashes_30d": crashes,
        "theme": str(get_setting("ui_theme", "cyan") or "cyan"),
        "scale": str(get_setting("ui_scale", 100) or 100),
        "desktop_notifications": bool(get_setting("notify_desktop", True)),
        "webhook_alerts": bool(get_setting("notify_webhook", "")),
        "sent_at": now.isoformat(timespec="seconds"),
    }


def send(payload: dict | None = None) -> tuple:
    """Odošle telemetriu na server. Vráti ``(ok, správa)``."""
    if not enabled():
        return False, tr("Telemetria je vypnutá.")
    if not admin_cloud.configured():
        return False, tr("Adresa servera nie je nastavená.")
    data = payload if isinstance(payload, dict) else collect()
    try:
        admin_cloud.call("submitTelemetry", data)
    except admin_cloud.CloudAdminError as e:
        return False, str(e)
    except Exception as e:
        return False, tr("Chyba: {error}", error=e)
    return True, tr("Telemetria odoslaná.")


def summary() -> tuple:
    """Súhrn pre OWNERa: ``(ok, data, error)``."""
    try:
        result = admin_cloud.call("getTelemetrySummary", {})
    except admin_cloud.CloudAdminError as e:
        return False, {}, str(e)
    except Exception as e:
        return False, {}, tr("Chyba: {error}", error=e)
    return True, result if isinstance(result, dict) else {}, None
