"""Admin operácie cez server (Firebase callable functions) - bez Admin SDK.

Desktop appka posiela svoj Firebase ID token; rolu overuje server.
Ak server nie je nakonfigurovaný, ``admin.py`` padne späť na lokálny
service-account kľúč, takže vývoj funguje aj bez nasadených funkcií.
"""

import time

from app_config import get_setting, save_setting
from i18n import tr
from net import request as http_request

SETTING_KEY = "functions_base"
TIMEOUT = 25
ROLE_CACHE_SECONDS = 60
FUNCTIONS = ("whoAmI", "listUsers", "listAdmins", "addAdmin", "removeAdmin",
             "setUserDisabled", "deleteUser", "sendResetEmail", "getAuditLog")

_role_cache = {"at": 0.0, "data": None}


class CloudAdminError(RuntimeError):
    """Chyba serverovej admin operácie (správa je pripravená pre UI)."""


def base_url() -> str:
    return str(get_setting(SETTING_KEY, "") or "").strip().rstrip("/")


def set_base_url(url: str) -> str:
    """Nastaví základnú adresu Cloud Functions (napr. .../dexner-botforge)."""
    value = str(url or "").strip().rstrip("/")
    save_setting(SETTING_KEY, value)
    clear_cache()
    return value


def configured() -> bool:
    return bool(base_url())


def _session():
    """Prihlásená relácia, aby ID token patril aktuálnemu používateľovi."""
    try:
        import tickets
        return tickets._auth()
    except Exception:
        pass
    try:
        from auth import FirebaseAuth
        return FirebaseAuth()
    except Exception:
        return None


def id_token() -> str:
    session = _session()
    token = getattr(session, "id_token", "") if session else ""
    if not token:
        raise CloudAdminError(tr("Nie si prihlásený."))
    return str(token)


def _error_message(payload) -> str:
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error.get("status") or "error")[:300]
        if error:
            return str(error)[:300]
    return tr("Server vrátil neznámu chybu.")


def call(name: str, data=None, timeout: int = TIMEOUT):
    """Zavolá callable funkciu a vráti ``result``."""
    if name not in FUNCTIONS:
        raise CloudAdminError(tr("Neznáma serverová operácia: {name}", name=name))
    base = base_url()
    if not base:
        raise CloudAdminError(tr("Adresa servera nie je nastavená."))

    try:
        response = http_request(
            "POST", f"{base}/{name}",
            headers={
                "Authorization": f"Bearer {id_token()}",
                "Content-Type": "application/json",
            },
            json={"data": data or {}},
            timeout=timeout,
        )
    except Exception as e:
        raise CloudAdminError(tr("Server neodpovedá: {e}", e=e))

    try:
        payload = response.json()
    except ValueError:
        raise CloudAdminError(tr("Server vrátil neočakávanú odpoveď."))

    if response.status_code >= 400 or (isinstance(payload, dict)
                                       and payload.get("error")):
        raise CloudAdminError(_error_message(payload))
    if isinstance(payload, dict) and "result" in payload:
        return payload["result"]
    return payload


def _ok(callable_name: str, data=None):
    try:
        return True, call(callable_name, data), None
    except CloudAdminError as e:
        return False, None, str(e)
    except Exception as e:
        return False, None, tr("Chyba: {error}", error=e)


# ---------- ROLA PRIHLÁSENÉHO POUŽÍVATEĽA ----------
def clear_cache() -> None:
    """Zahodí zapamätanú rolu (po zmene adminov alebo adresy servera)."""
    _role_cache["at"] = 0.0
    _role_cache["data"] = None


def whoami(force: bool = False) -> dict:
    """Vráti ``{"email", "role"}`` prihláseného; rola je 60 s v cache."""
    cached = _role_cache["data"]
    if (not force and cached is not None
            and time.monotonic() - _role_cache["at"] < ROLE_CACHE_SECONDS):
        return dict(cached)

    result = call("whoAmI", {})
    info = result if isinstance(result, dict) else {}
    data = {
        "email": str(info.get("email") or "").strip().lower(),
        "role": str(info.get("role") or "").strip().lower(),
    }
    _role_cache["at"] = time.monotonic()
    _role_cache["data"] = data
    return dict(data)


def _role_for(email: str) -> str:
    """Rola pre email; server pozná len volajúceho, preto porovnávame email."""
    try:
        info = whoami()
    except Exception:
        return ""
    if info["email"] != str(email or "").strip().lower():
        return ""
    return info["role"]


def is_admin(email: str) -> bool:
    """True, ak má prihlásený používateľ (a práve tento email) admin rolu."""
    return _role_for(email) in ("admin", "owner")


def is_owner(email: str) -> bool:
    """True, ak má prihlásený používateľ rolu OWNER."""
    return _role_for(email) == "owner"


# ---------- OBÁLKY ----------
def send_reset_email(email: str):
    """Pošle reset hesla cez server (server pozná web API kľúč)."""
    email = str(email or "").strip()
    if "@" not in email:
        return False, tr("Neplatný email.")
    ok, _result, error = _ok("sendResetEmail", {"email": email})
    if ok:
        return True, tr("Email na reset hesla bol odoslaný na {email}.",
                        email=email)
    return False, error


def list_users(limit: int = 1000):
    """(ok, [používateľ], error)."""
    ok, result, error = _ok("listUsers", {"limit": limit})
    if not ok:
        return False, [], error
    users = result.get("users") if isinstance(result, dict) else result
    return True, list(users or []), None


def list_admins():
    ok, result, error = _ok("listAdmins", {})
    if not ok:
        return False, [], error
    admins = result.get("admins") if isinstance(result, dict) else result
    return True, list(admins or []), None


def add_admin(email: str, role: str = "admin"):
    ok, _result, error = _ok("addAdmin", {"email": email, "role": role})
    if ok:
        clear_cache()
        return True, tr("{role} {email} pridaný.", role=role.capitalize(),
                        email=email.lower().strip())
    return False, error


def remove_admin(email: str):
    ok, _result, error = _ok("removeAdmin", {"email": email})
    if ok:
        clear_cache()
        return True, tr("Admin {email} odstránený.", email=email.lower().strip())
    return False, error


def set_user_disabled(uid: str, disabled: bool):
    ok, _result, error = _ok("setUserDisabled", {"uid": uid,
                                                 "disabled": bool(disabled)})
    if ok:
        return True, (tr("Používateľ zabanovaný.") if disabled
                      else tr("Používateľ odbanovaný."))
    return False, error


def delete_user(uid: str):
    ok, _result, error = _ok("deleteUser", {"uid": uid})
    if ok:
        return True, tr("Používateľ zmazaný.")
    return False, error


def audit_log(limit: int = 100):
    ok, result, error = _ok("getAuditLog", {})
    if not ok:
        return False, [], error
    items = result.get("items") if isinstance(result, dict) else result
    items = list(items or [])
    return True, items[:limit], None


def ping() -> tuple:
    """Overí, či server odpovedá a či máme admin rolu."""
    try:
        call("getAuditLog", {})
        return True, tr("Server odpovedá.")
    except CloudAdminError as e:
        return False, str(e)
