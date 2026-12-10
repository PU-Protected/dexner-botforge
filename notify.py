"""Dexner BotForge - upozornenia mimo aplikácie.

Windows toast (PowerShell + WinRT, bez novej závislosti) a voliteľný
Discord-compatible webhook. Správy sa posielajú na pozadí, takže UI nikdy
nečaká, a rovnaké upozornenie sa nezopakuje skôr ako za ``THROTTLE_SECONDS``.
"""

import html
import json
import os
import subprocess
import threading
import time

from app_config import get_setting
from i18n import tr
from net import request as http_request

EVENTS = ("crash", "disconnect", "restart", "ticket")
DEFAULT_EVENTS = "crash,disconnect"
THROTTLE_SECONDS = 120
CREATE_NO_WINDOW = 0x08000000

_throttle = {}
_lock = threading.Lock()


# ---------- NASTAVENIA ----------
def desktop_enabled() -> bool:
    return bool(get_setting("notify_desktop", True))


def webhook_url() -> str:
    return str(get_setting("notify_webhook", "") or "").strip()


def enabled_events() -> set:
    raw = get_setting("notify_events", DEFAULT_EVENTS)
    if isinstance(raw, (list, tuple)):
        values = [str(item).strip() for item in raw]
    else:
        values = [item.strip() for item in str(raw or "").split(",")]
    return {item for item in values if item in EVENTS}


def event_enabled(event: str) -> bool:
    return str(event or "") in enabled_events()


def save_settings(desktop=None, webhook=None, events=None) -> None:
    from app_config import save_setting

    if desktop is not None:
        save_setting("notify_desktop", bool(desktop))
    if webhook is not None:
        save_setting("notify_webhook", str(webhook or "").strip())
    if events is not None:
        items = [item for item in events if item in EVENTS]
        save_setting("notify_events", ",".join(items))


def available() -> bool:
    """Windows toast cez PowerShell (WinRT) alebo webhook."""
    return os.name == "nt" or bool(webhook_url())


# ---------- WINDOWS TOAST ----------
def _ps_quote(value: str) -> str:
    return str(value or "").replace("'", "''")


def toast_script(title: str, message: str, app_id: str = "Dexner BotForge") -> str:
    """PowerShell skript, ktorý zobrazí toast. Testuje sa bez spustenia."""
    title = html.escape(str(title or "")[:120])
    message = html.escape(str(message or "")[:400])
    return (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
        "ContentType=WindowsRuntime] | Out-Null\n"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, "
        "ContentType=WindowsRuntime] | Out-Null\n"
        "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument\n"
        f"$xml.LoadXml('<toast><visual><binding template=\"ToastGeneric\">"
        f"<text>{title}</text><text>{message}</text></binding></visual></toast>')\n"
        "$toast = New-Object Windows.UI.Notifications.ToastNotification $xml\n"
        f"[Windows.UI.Notifications.ToastNotificationManager]::"
        f"CreateToastNotifier('{_ps_quote(app_id)}').Show($toast)\n"
    )


def _run_powershell(script: str, timeout: int = 20) -> tuple:
    try:
        encoded = script.encode("utf-16-le")
        import base64
        command = base64.b64encode(encoded).decode("ascii")
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive",
             "-EncodedCommand", command],
            capture_output=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode != 0:
            detail = (result.stderr or b"").decode("utf-8", "ignore").strip()
            return False, detail[:300] or f"exit {result.returncode}"
        return True, ""
    except Exception as e:
        return False, str(e)[:300]


def desktop(title: str, message: str) -> tuple:
    """Zobrazí Windows toast. Vráti (ok, error)."""
    if os.name != "nt":
        return False, tr("Windows upozornenia fungujú len na Windows.")
    return _run_powershell(toast_script(title, message))


# ---------- WEBHOOK ----------
def webhook(text: str) -> tuple:
    """Pošle text na webhook (Discord formát ``content``)."""
    url = webhook_url()
    if not url:
        return False, tr("Webhook nie je nastavený.")
    if not url.startswith("https://"):
        return False, tr("Webhook musí začínať https://.")
    try:
        response = http_request("POST", url,
                                json={"content": str(text or "")[:1900]},
                                timeout=10)
    except Exception as e:
        return False, tr("Webhook neodpovedá: {error}", error=e)
    if 200 <= response.status_code < 300:
        return True, ""
    return False, tr("Webhook vrátil HTTP {code}.", code=response.status_code)


# ---------- DISPATCH ----------
def _throttled(key: str) -> bool:
    now = time.monotonic()
    with _lock:
        last = _throttle.get(key, 0.0)
        if now - last < THROTTLE_SECONDS:
            return True
        _throttle[key] = now
    return False


def reset_throttle() -> None:
    with _lock:
        _throttle.clear()


def _dispatch(event: str, title: str, message: str, url: str, result: dict) -> None:
    if desktop_enabled():
        ok, error = desktop(title, message)
        result["desktop"] = ok
        if not ok:
            result["error"] = error
    if webhook_url():
        text = f"**{title}**\n{message}"
        if url:
            text += f"\n{url}"
        ok, error = webhook(text)
        result["webhook"] = ok
        if not ok and "error" not in result:
            result["error"] = error


def notify(event: str, title: str, message: str, key: str = "",
           url: str = "", block: bool = False) -> dict:
    """Pošle upozornenie, ak je udalosť zapnutá a nebola pred chvíľou.

    ``key`` rozlišuje bota (throttle), ``block=True`` pošle synchrónne.
    """
    result = {"sent": False, "event": event}
    if not event_enabled(event):
        result["reason"] = "disabled"
        return result
    if _throttled(f"{event}:{key or '-'}"):
        result["reason"] = "throttled"
        return result

    result["sent"] = True
    if block:
        _dispatch(event, title, message, url, result)
        return result

    def work():
        _dispatch(event, title, message, url, result)

    threading.Thread(target=work, daemon=True).start()
    return result


def send_test() -> dict:
    """Pošle testovacie upozornenie; používa sa v Nastaveniach."""
    result = {"desktop": None, "webhook": None, "error": ""}
    title = tr("Dexner BotForge")
    message = tr("Testovacie upozornenie. Ak to vidíš, notifikácie fungujú.")
    if desktop_enabled():
        ok, error = desktop(title, message)
        result["desktop"] = ok
        if not ok:
            result["error"] = error
    if webhook_url():
        ok, error = webhook(f"**{title}**\n{message}")
        result["webhook"] = ok
        if not ok and not result["error"]:
            result["error"] = error
    return result
