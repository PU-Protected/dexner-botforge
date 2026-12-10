"""
Dexner BotForge - Firebase Admin
Správa používateľov, adminov a štatistík.
"""

import threading

import firebase_admin
from firebase_admin import auth, credentials, firestore

from app_config import APP_DATA_DIR, app_dir
from i18n import tr

try:
    import admin_cloud
except Exception:
    admin_cloud = None

_db = None
_app = None
_lock = threading.Lock()
KEY_NAME = "firebase_admin_key.json"


def _key_path() -> str:
    """Kľúč sa hľadá v AppData a až potom vedľa aplikácie."""
    for folder in (APP_DATA_DIR, app_dir()):
        candidate = folder / KEY_NAME
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError(tr(
        "Chýba '{key}'. Ulož ho do {folder} alebo vedľa .exe.",
        key=KEY_NAME, folder=APP_DATA_DIR,
    ))


def _init():
    """Inicializuje Firebase Admin SDK (len raz, thread-safe)."""
    global _app, _db
    with _lock:
        if _db is None:
            cred = credentials.Certificate(_key_path())
            try:
                _app = firebase_admin.initialize_app(cred)
            except ValueError:
                _app = firebase_admin.get_app()
            _db = firestore.client()
        return _db


def _cloud():
    """Cloud-first: ak je adresa servera nastavená, ide sa cez ňu."""
    if admin_cloud is None:
        return None
    try:
        if not admin_cloud.configured():
            return None
    except Exception:
        return None
    return admin_cloud


def backend() -> str:
    """'cloud' alebo 'local' - pre popis v UI."""
    return "cloud" if _cloud() else "local"


def get_db():
    """Vráti Firestore klienta."""
    return _init()


def friendly_error(exc: Exception) -> str:
    """Prevedie technickú chybu Firestore na zrozumiteľnú správu."""
    text = str(exc).strip() or exc.__class__.__name__
    lower = text.lower()
    if "deadline" in lower or "timed out" in lower or "timeout" in lower:
        return tr("Firestore neodpovedá (timeout). Skontroluj internet a skús znova.")
    if ("unavailable" in lower or "connection" in lower
            or "network" in lower or "503" in lower):
        return tr("Nepodarilo sa pripojiť k Firestore. Skontroluj internet.")
    if "permission" in lower or "403" in lower or "credential" in lower:
        return tr("Firestore odmietol prístup. Skontroluj firebase_admin_key.json.")
    return tr("Chyba Firestore: {error}", error=text[:240])


# ---------- ADMIN FUNKCIE ----------
def is_admin(email: str) -> bool:
    """Skontroluje, či je používateľ admin (cez server, ak je nastavený)."""
    cloud = _cloud()
    if cloud is not None:
        try:
            return bool(cloud.is_admin(email))
        except Exception:
            return False
    try:
        db = get_db()
        doc = db.collection("admins").document(email.lower().strip()).get(timeout=5)
        return doc.exists
    except Exception:
        return False


def is_owner(email: str) -> bool:
    """Skontroluje, či je používateľ OWNER (cez server, ak je nastavený)."""
    cloud = _cloud()
    if cloud is not None:
        try:
            return bool(cloud.is_owner(email))
        except Exception:
            return False
    try:
        db = get_db()
        doc = db.collection("admins").document(email.lower().strip()).get(timeout=5)
        if not doc.exists:
            return False
        data = doc.to_dict() or {}
        return data.get("role") == "owner"
    except Exception:
        return False


def add_admin(email: str, role: str = "admin"):
    """Pridá admina podľa emailu. Role: 'admin' alebo 'owner'."""
    cloud = _cloud()
    if cloud is not None:
        return cloud.add_admin(email, role)
    email = email.lower().strip()
    if "@" not in email:
        return False, tr("Neplatný email.")
    if role not in ("admin", "owner"):
        return False, tr("Neplatná rola.")
    try:
        db = get_db()
        db.collection("admins").document(email).set({
            "email": email,
            "role": role,
            "added_at": firestore.SERVER_TIMESTAMP,
        })
        return True, tr("{role} {email} pridaný.", role=role.capitalize(), email=email)
    except Exception as e:
        return False, tr("Chyba: {error}", error=e)


def remove_admin(email: str, by_email: str = None):
    """Odoberie admina. Nedá sa odobrať OWNER ani sám seba."""
    cloud = _cloud()
    if cloud is not None:
        if by_email and email.lower().strip() == by_email.lower().strip():
            return False, tr("Nemôžeš odobrať sám seba.")
        return cloud.remove_admin(email)
    try:
        db = get_db()
        email = email.lower().strip()

        doc = db.collection("admins").document(email).get(timeout=5)
        if not doc.exists:
            return False, tr("Admin {email} neexistuje.", email=email)

        data = doc.to_dict() or {}
        if data.get("role") == "owner":
            return False, tr("Nemožno odobrať OWNERA ({email}).", email=email)

        if by_email and email == by_email.lower().strip():
            return False, tr("Nemôžeš odobrať sám seba.")

        db.collection("admins").document(email).delete()
        return True, tr("Admin {email} odstránený.", email=email)
    except Exception as e:
        return False, tr("Chyba: {error}", error=e)


def list_admins() -> list:
    """Vráti zoznam všetkých adminov s rolami."""
    cloud = _cloud()
    if cloud is not None:
        ok, admins, _error = cloud.list_admins()
        return admins if ok else []
    try:
        db = get_db()
        docs = db.collection("admins").stream()
        result = []
        for d in docs:
            data = d.to_dict() or {}
            result.append({
                "email": d.id,
                "role": data.get("role", "admin"),
            })
        return result
    except Exception:
        return []


def list_admins_result():
    """Ako list_admins, ale vráti (ok, data, error) pre UI."""
    cloud = _cloud()
    if cloud is not None:
        return cloud.list_admins()
    try:
        db = get_db()
        docs = db.collection("admins").stream(timeout=10)
        result = []
        for d in docs:
            data = d.to_dict() or {}
            result.append({
                "email": d.id,
                "role": data.get("role", "admin"),
            })
        return True, result, None
    except Exception as e:
        return False, [], friendly_error(e)


# ---------- POUŽÍVATELIA ----------
def list_users() -> list:
    """Vráti zoznam všetkých používateľov z Firebase Auth."""
    cloud = _cloud()
    if cloud is not None:
        ok, users, _error = cloud.list_users()
        return users if ok else []
    users = []
    try:
        page = auth.list_users()
        while page:
            for user in page.users:
                users.append({
                    "uid": user.uid,
                    "email": user.email or tr("(bez emailu)"),
                    "disabled": user.disabled,
                    "created": user.user_metadata.creation_timestamp,
                    "last_login": user.user_metadata.last_sign_in_timestamp,
                    "email_verified": user.email_verified,
                })
            page = page.get_next_page()
    except Exception as e:
        print(f"Chyba pri list_users: {e}")
    return users


def list_users_result():
    """Ako list_users, ale vráti (ok, data, error) pre UI."""
    cloud = _cloud()
    if cloud is not None:
        return cloud.list_users()
    users = []
    try:
        page = auth.list_users()
        while page:
            for user in page.users:
                users.append({
                    "uid": user.uid,
                    "email": user.email or tr("(bez emailu)"),
                    "disabled": user.disabled,
                    "created": user.user_metadata.creation_timestamp,
                    "last_login": user.user_metadata.last_sign_in_timestamp,
                    "email_verified": user.email_verified,
                })
            page = page.get_next_page()
        return True, users, None
    except Exception as e:
        return False, [], friendly_error(e)


def _target_account(uid: str) -> tuple[str, str]:
    """Vráti (email, rola) cieľového účtu; rola je '', 'admin' alebo 'owner'."""
    email = ""
    try:
        user = auth.get_user(uid)
        email = (user.email or "").lower().strip()
    except Exception:
        return "", ""

    if not email:
        return "", ""
    try:
        doc = get_db().collection("admins").document(email).get(timeout=5)
        if doc.exists:
            return email, (doc.to_dict() or {}).get("role") or "admin"
    except Exception:
        pass
    return email, ""


def delete_user(uid: str, by_email: str | None = None):
    """Zmaže používateľa. Vlastný účet a ktorýkoľvek admin sa odmietnu."""
    cloud = _cloud()
    if cloud is not None:
        return cloud.delete_user(uid)
    email, role = _target_account(uid)
    if by_email and email and email == (by_email or "").strip().lower():
        return False, tr("Nemôžeš zmazať sám seba.")
    if role == "owner":
        return False, tr("OWNER sa nedá zmazať.")
    if role:
        return False, tr("Admin sa nedá zmazať.")
    try:
        auth.delete_user(uid)
        return True, tr("Používateľ zmazaný.")
    except Exception as e:
        return False, tr("Chyba: {error}", error=e)


def disable_user(uid: str, by_email: str | None = None):
    """Zabanuje (zakáže) používateľa. Vlastný účet a ktorýkoľvek admin sa odmietnu."""
    cloud = _cloud()
    if cloud is not None:
        return cloud.set_user_disabled(uid, True)
    email, role = _target_account(uid)
    if by_email and email and email == (by_email or "").strip().lower():
        return False, tr("Nemôžeš zabanovať sám seba.")
    if role == "owner":
        return False, tr("OWNER sa nedá zabanovať.")
    if role:
        return False, tr("Admin sa nedá zabanovať.")
    try:
        auth.update_user(uid, disabled=True)
        return True, tr("Používateľ zabanovaný.")
    except Exception as e:
        return False, tr("Chyba: {error}", error=e)


def enable_user(uid: str):
    """Odbanuje používateľa."""
    cloud = _cloud()
    if cloud is not None:
        return cloud.set_user_disabled(uid, False)
    try:
        auth.update_user(uid, disabled=False)
        return True, tr("Používateľ odbanovaný.")
    except Exception as e:
        return False, tr("Chyba: {error}", error=e)


def send_reset_email(email: str):
    """Pošle email na reset hesla; cez server, ak je nastavený."""
    cloud = _cloud()
    if cloud is not None:
        return cloud.send_reset_email(email)
    email = (email or "").strip()
    if "@" not in email:
        return False, tr("Neplatný email.")
    try:
        from auth import FirebaseAuth
    except Exception as e:
        return False, tr("Chyba pri načítaní auth modulu: {error}", error=e)

    ok, msg = FirebaseAuth().send_password_reset(email)
    if ok:
        return True, tr("Email na reset hesla bol odoslaný na {email}.", email=email)
    return False, msg


# ---------- ŠTATISTIKY ----------
def get_stats() -> dict:
    """Vráti štatistiky."""
    try:
        users = list_users()
        admins = list_admins()
        total = len(users)
        disabled = sum(1 for u in users if u["disabled"])
        return {
            "total_users": total,
            "active_users": total - disabled,
            "disabled_users": disabled,
            "total_admins": len(admins),
        }
    except Exception as e:
        return {
            "total_users": 0,
            "active_users": 0,
            "disabled_users": 0,
            "total_admins": 0,
            "error": str(e),
        }
