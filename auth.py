"""
Dexner BotForge - Firebase Authentication
Login, registrácia, reset hesla a obnovenie session.

Bezpečnosť navyše oproti čistému Firebase REST volaniu:

* e-mail sa validuje ešte pred odoslaním,
* nové heslo musí mať aspoň 8 znakov, písmeno aj číslo,
* lokálny anti-brute-force: po 5 zlých pokusoch sa prihlásenie na chvíľu
  zablokuje (30 s, 60 s, 5 min, 15 min) - a to pre účet aj pre celé zariadenie,
* session.json je podpísaný HMAC kľúčom odvodeným zo zariadenia a používateľa,
  takže skopírovaný alebo ručne upravený súbor sa neuzná,
* po obnovení session sa overí, že refresh token patrí tomu istému účtu.
"""

import getpass
import hashlib
import hmac
import json
import os
import platform
import re
import time
import uuid

import requests

from app_config import APP_DATA_DIR, atomic_write_text, get_setting
from i18n import tr
from net import request as http_request
from secure_store import protect, unprotect

# ---------- FIREBASE CONFIG ----------
# Web API kľúč nie je v zdrojovom kóde (repo je verejné). Načíta sa z premennej
# prostredia FIREBASE_WEB_API_KEY, inak z lokálneho firebase_key.py, ktorý build
# vytvorí zo secreta. Bez kľúča appka funguje, ale prihlásenie zlyhá.
def _web_api_key() -> str:
    value = os.getenv("FIREBASE_WEB_API_KEY", "").strip()
    if value:
        return value
    try:
        import firebase_key
    except ImportError:
        return ""
    return str(getattr(firebase_key, "FIREBASE_WEB_API_KEY", "")).strip()


FIREBASE_CONFIG = {
    "apiKey": _web_api_key(),
    "authDomain": "d3xner-host.firebaseapp.com",
    "projectId": "d3xner-host",
    "storageBucket": "d3xner-host.firebasestorage.app",
    "messagingSenderId": "856543806092",
    "appId": "1:856543806092:web:3bbd45dc4f79919692b1a9",
}

API_KEY = FIREBASE_CONFIG["apiKey"]
BASE_URL = "https://identitytoolkit.googleapis.com/v1"
REFRESH_URL = "https://securetoken.googleapis.com/v1/token"
TIMEOUT = 15

# Session pre "Zapamätať si ma"
SESSION_FILE = APP_DATA_DIR / "session.json"
# Stav neúspešných pokusov (podpísaný, aby sa nedal potichu vymazať)
SECURITY_FILE = APP_DATA_DIR / "security.json"

# ---------- BEZPEČNOSŤ ----------
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PASSWORD_MIN = 8
MAX_ATTEMPTS = 5
# 30 s, 60 s, 5 min, 15 min, potom stále 15 min
LOCK_STEPS = (30, 60, 300, 900)
DEVICE_KEY = "*"
FAILURE_CODES = {"EMAIL_NOT_FOUND", "INVALID_PASSWORD",
                 "INVALID_LOGIN_CREDENTIALS", "INVALID_EMAIL"}


# ---------- PODPIS SÚBOROV ----------
def _machine_guid() -> str:
    """Trvalý identifikátor stroja (MachineGuid z registra alebo fallback)."""
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
                0, winreg.KEY_READ
            ) as key:
                value, _ = winreg.QueryValueEx(key, "MachineGuid")
                return str(value).strip().lower()
        except Exception:
            pass
    # Fallback: kombinácia stabilných identifikátorov
    stable = [
        platform.node(),
        platform.machine(),
        os.name,
    ]
    return hashlib.sha256("|".join(stable).encode("utf-8")).hexdigest()[:16]


def _device_key() -> bytes:
    """Kľúč odvodený zo zariadenia a používateľa (nikde sa neukladá).

    Používa MachineGuid z Windows registra, ktorý je trvalý (prežije
    reštart sieťovej karty aj preinštalovanie ovládačov).
    """
    parts = [
        getpass.getuser(),
        _machine_guid(),
        platform.system(),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).digest()


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"))


def _sign(payload: dict) -> str:
    return hmac.new(_device_key(), _canonical(payload).encode("utf-8"),
                    hashlib.sha256).hexdigest()


def _read_json(path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _load_security() -> dict:
    """Načíta stav pokusov; nepodpísaný alebo upravený súbor ignoruje."""
    data = _read_json(SECURITY_FILE)
    payload = data.get("data")
    if not isinstance(payload, dict):
        return {"fails": {}}
    if not hmac.compare_digest(str(data.get("sig") or ""), _sign(payload)):
        return {"fails": {}}
    if not isinstance(payload.get("fails"), dict):
        payload["fails"] = {}
    return payload


def _save_security(payload: dict) -> None:
    body = {"data": payload, "sig": _sign(payload)}
    try:
        atomic_write_text(SECURITY_FILE,
                          json.dumps(body, ensure_ascii=False))
        try:
            os.chmod(SECURITY_FILE, 0o600)
        except OSError:
            pass
    except OSError:
        pass


def _bump(state: dict, key: str) -> int:
    """Započíta zlý pokus a vráti dĺžku blokovania v sekundách (0 = žiadne)."""
    fails = state.setdefault("fails", {})
    entry = fails.get(key) or {}
    try:
        count = int(entry.get("count") or 0) + 1
    except (TypeError, ValueError):
        count = 1

    lock = 0
    if count >= MAX_ATTEMPTS:
        lock = LOCK_STEPS[min(len(LOCK_STEPS) - 1, count - MAX_ATTEMPTS)]
    fails[key] = {
        "count": count,
        "lock_until": (time.time() + lock) if lock else 0,
        "locked": lock,
    }
    return lock


def pwned_password_count(password: str) -> int:
    """Koľkokrát sa heslo objavilo v známych únikoch (HIBP, k-anonymity).

    Pri výpadku siete vráti 0 - kontrola nikdy nesmie zablokovať registráciu.
    """
    password = password or ""
    if not password:
        return 0
    # SHA1 je vyžadovaný protokolom HIBP k-anonymity, nie na bezpečnosť.
    digest = hashlib.sha1(password.encode("utf-8"),
                          usedforsecurity=False).hexdigest().upper()
    prefix, suffix = digest[:5], digest[5:]
    try:
        response = http_request(
            "GET",
            f"https://api.pwnedpasswords.com/range/{prefix}",
            headers={"Add-Padding": "true"},
            timeout=8,
        )
        if response.status_code != 200:
            return 0
        for line in response.text.splitlines():
            parts = line.split(":")
            if len(parts) == 2 and parts[0].strip() == suffix:
                try:
                    return int(parts[1].strip() or 0)
                except ValueError:
                    return 0
    except Exception:
        return 0
    return 0


class FirebaseAuth:
    """Zjednodušená knižnica pre Firebase Auth (REST API)."""
    def __init__(self):
        self.id_token = None
        self.refresh_token = None
        self.email = None
        self.local_id = None
        self.email_verified = False
        # Prečo sa session nepodarilo obnoviť: "missing", "invalid",
        # "expired", "network" alebo "error" (prázdne = bez chyby).
        self.session_error = ""

    # ---------- POMOCNÉ ----------
    @staticmethod
    def _json(response) -> dict:
        try:
            data = response.json()
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    @staticmethod
    def _error_code(data: dict) -> str:
        error = data.get("error") if isinstance(data, dict) else None
        if isinstance(error, dict):
            return error.get("message") or "Neznáma chyba"
        return tr("Neznáma chyba")

    @staticmethod
    def _normalize_email(email: str) -> str:
        return (email or "").strip().lower()

    @staticmethod
    def password_problem(password: str):
        """Vráti preloženú chybu hesla alebo None, ak je heslo v poriadku."""
        password = password or ""
        if len(password) < PASSWORD_MIN:
            return tr("Heslo musí mať aspoň 8 znakov, písmeno a číslo.")
        if not re.search(r"[^\W\d_]", password, re.UNICODE) or not re.search(r"\d", password):
            return tr("Heslo musí mať aspoň 8 znakov, písmeno a číslo.")
        return None

    def _apply_tokens(self, data: dict):
        self.id_token = data.get("idToken")
        self.refresh_token = data.get("refreshToken")
        self.email = data.get("email")
        self.local_id = data.get("localId")

    # ---------- ANTI-BRUTE-FORCE ----------
    def lockout_remaining(self, email: str) -> int:
        """Koľko sekúnd ešte treba čakať pred ďalším pokusom (0 = môže skúsiť)."""
        state = _load_security()
        fails = state.get("fails") or {}
        keys = {self._normalize_email(email), DEVICE_KEY}
        remaining = 0.0
        now = time.time()
        for key in keys:
            entry = fails.get(key) or {}
            try:
                until = float(entry.get("lock_until") or 0)
            except (TypeError, ValueError):
                until = 0.0
            if until > now:
                remaining = max(remaining, until - now)
        return int(remaining + 0.999) if remaining > 0 else 0

    def _record_failure(self, email: str) -> int:
        state = _load_security()
        lock = _bump(state, self._normalize_email(email))
        device_lock = _bump(state, DEVICE_KEY)

        fails = state.get("fails") or {}
        if len(fails) > 50:
            keep = sorted(fails.items(),
                          key=lambda item: item[1].get("lock_until", 0)
                          if isinstance(item[1], dict) else 0)[-50:]
            state["fails"] = dict(keep)

        _save_security(state)
        return max(lock, device_lock)

    def _clear_failures(self, email: str) -> None:
        state = _load_security()
        fails = state.get("fails") or {}
        changed = False
        for key in (self._normalize_email(email), DEVICE_KEY):
            if key in fails:
                fails.pop(key, None)
                changed = True
        if changed:
            state["fails"] = fails
            _save_security(state)

    def _locked_message(self, seconds: int) -> str:
        return tr("Príliš veľa pokusov. Skús to znova o {seconds} s.",
                  seconds=max(1, seconds))

    # ---------- REGISTER ----------
    def register(self, email: str, password: str) -> tuple[bool, str]:
        email = (email or "").strip()
        password = password or ""

        if not EMAIL_RE.match(email):
            return False, tr("Neplatný formát emailu.")
        problem = self.password_problem(password)
        if problem:
            return False, problem
        if (get_setting("check_password_breach", True)
                and pwned_password_count(password)):
            return False, tr(
                "Toto heslo sa objavilo v známom úniku dát. Zvoľ si iné.")

        url = f"{BASE_URL}/accounts:signUp?key={API_KEY}"
        payload = {"email": email, "password": password, "returnSecureToken": True}

        try:
            r = http_request("POST", url, json=payload, timeout=TIMEOUT)
            data = self._json(r)
            if r.status_code == 200:
                self._apply_tokens(data)
                self._clear_failures(email)
                return True, tr("Účet úspešne vytvorený!")
            return False, self._translate_error(self._error_code(data))
        except requests.exceptions.ConnectionError:
            return False, tr("Žiadne internetové pripojenie!")
        except requests.exceptions.Timeout:
            return False, tr("Server neodpovedá. Skús to znova.")
        except Exception as e:
            return False, tr("Chyba: {e}", e=e)

    # ---------- LOGIN ----------
    def login(self, email: str, password: str) -> tuple[bool, str]:
        email = (email or "").strip()

        if not email or not password:
            return False, tr("Vyplň email aj heslo!")
        if not EMAIL_RE.match(email):
            return False, tr("Neplatný formát emailu.")

        waiting = self.lockout_remaining(email)
        if waiting:
            return False, self._locked_message(waiting)

        url = f"{BASE_URL}/accounts:signInWithPassword?key={API_KEY}"
        payload = {"email": email, "password": password, "returnSecureToken": True}

        try:
            r = http_request("POST", url, json=payload, timeout=TIMEOUT)
            data = self._json(r)
            if r.status_code == 200:
                self._apply_tokens(data)
                self._clear_failures(email)
                # Overenie e-mailu je bonus - pri výpadku siete neblokuje login.
                try:
                    info = self.account_info()
                    self.email_verified = bool(info.get("email_verified"))
                except Exception:
                    self.email_verified = False
                return True, tr("Prihlásenie úspešné!")

            code = self._error_code(data)
            base = code.split(" : ", 1)[0].strip()
            if base in FAILURE_CODES:
                locked = self._record_failure(email)
                if locked:
                    return False, self._locked_message(locked)
            return False, self._translate_error(code)
        except requests.exceptions.ConnectionError:
            return False, tr("Žiadne internetové pripojenie!")
        except requests.exceptions.Timeout:
            return False, tr("Server neodpovedá. Skús to znova.")
        except Exception as e:
            return False, tr("Chyba: {e}", e=e)

    # ---------- OVERENIE E-MAILU ----------
    def account_info(self) -> dict:
        """Info o prihlásenom účte (email, email_verified, created)."""
        if not self.id_token:
            return {}
        r = http_request(
            "POST",
            f"{BASE_URL}/accounts:lookup?key={API_KEY}",
            json={"idToken": self.id_token},
            timeout=TIMEOUT,
        )
        if r.status_code != 200:
            return {}
        data = self._json(r)
        users = data.get("users")
        if not isinstance(users, list) or not users:
            return {}
        user = users[0] or {}
        return {
            "email": user.get("email"),
            "email_verified": bool(user.get("emailVerified")),
            "created": user.get("createdAt"),
        }

    def is_email_verified(self) -> bool:
        """Aktuálny stav overenia e-mailu (obnoví ho zo servera)."""
        try:
            info = self.account_info()
        except Exception:
            return self.email_verified
        if info:
            self.email_verified = bool(info.get("email_verified"))
        return self.email_verified

    def resend_verification(self) -> tuple[bool, str]:
        """Pošle overovací e-mail na adresu prihláseného účtu."""
        if not self.id_token:
            return False, tr("Nie si prihlásený.")
        try:
            r = http_request(
                "POST",
                f"{BASE_URL}/accounts:sendOobCode?key={API_KEY}",
                json={"requestType": "VERIFY_EMAIL", "idToken": self.id_token},
                timeout=TIMEOUT,
            )
            if r.status_code == 200:
                return True, tr("Overovací e-mail odoslaný na {email}.",
                                email=self.email or "")
            return False, self._translate_error(self._error_code(self._json(r)))
        except requests.exceptions.ConnectionError:
            return False, tr("Žiadne internetové pripojenie!")
        except requests.exceptions.Timeout:
            return False, tr("Server neodpovedá. Skús to znova.")
        except Exception as e:
            return False, tr("Chyba: {e}", e=e)

    # ---------- ZMAZANIE ÚČTU ----------
    def reauthenticate(self, password: str) -> tuple[bool, str]:
        """Overí heslo a získa čerstvý token (Firebase ho žiada pri mazaní)."""
        email = (self.email or "").strip()
        if not email:
            return False, tr("Nie si prihlásený.")
        if not password:
            return False, tr("Zadaj heslo.")

        waiting = self.lockout_remaining(email)
        if waiting:
            return False, self._locked_message(waiting)

        try:
            r = http_request(
                "POST",
                f"{BASE_URL}/accounts:signInWithPassword?key={API_KEY}",
                json={"email": email, "password": password,
                      "returnSecureToken": True},
                timeout=TIMEOUT,
            )
            data = self._json(r)
            if r.status_code == 200:
                self._apply_tokens(data)
                self.email = data.get("email") or email
                self._clear_failures(email)
                return True, tr("Heslo overené.")

            code = self._error_code(data)
            base = code.split(" : ", 1)[0].strip()
            if base in FAILURE_CODES:
                locked = self._record_failure(email)
                if locked:
                    return False, self._locked_message(locked)
            return False, self._translate_error(code)
        except requests.exceptions.ConnectionError:
            return False, tr("Žiadne internetové pripojenie!")
        except requests.exceptions.Timeout:
            return False, tr("Server neodpovedá. Skús to znova.")
        except Exception as e:
            return False, tr("Chyba: {e}", e=e)

    def delete_account(self) -> tuple[bool, str]:
        """Zmaže prihlásený Firebase účet. Vyžaduje čerstvý token.

        Volaj najprv :meth:`reauthenticate`, inak Firebase vráti
        CREDENTIAL_TOO_OLD_LOGIN_AGAIN.
        """
        if not self.id_token:
            return False, tr("Nie si prihlásený.")
        try:
            r = http_request(
                "POST",
                f"{BASE_URL}/accounts:delete?key={API_KEY}",
                json={"idToken": self.id_token},
                timeout=TIMEOUT,
            )
            if r.status_code == 200:
                self.logout()
                return True, tr("Účet bol zmazaný.")
            return False, self._translate_error(self._error_code(self._json(r)))
        except requests.exceptions.ConnectionError:
            return False, tr("Žiadne internetové pripojenie!")
        except requests.exceptions.Timeout:
            return False, tr("Server neodpovedá. Skús to znova.")
        except Exception as e:
            return False, tr("Chyba: {e}", e=e)

    # ---------- LOGOUT ----------
    def logout(self):
        self.id_token = None
        self.refresh_token = None
        self.email = None
        self.local_id = None
        try:
            SESSION_FILE.unlink(missing_ok=True)
        except OSError:
            pass

    # ---------- ZAPAMÄTAŤ SI MA ----------
    def save_session(self):
        if not self.refresh_token:
            return
        payload = {
            "refresh_token": self.refresh_token,
            "email": self.email,
            "local_id": self.local_id,
            "email_verified": bool(self.email_verified),
        }
        stored = dict(payload)
        # Refresh token je tajomstvo - v súbore ho držíme cez DPAPI.
        stored["refresh_token"] = protect(payload["refresh_token"])
        stored["sig"] = _sign(stored)
        try:
            atomic_write_text(SESSION_FILE,
                              json.dumps(stored, ensure_ascii=False))
            try:
                os.chmod(SESSION_FILE, 0o600)
            except OSError:
                pass
        except OSError:
            pass

    def load_session(self) -> bool:
        """Skúsi obnoviť prihlásenie z uloženého refresh tokenu.

        Pri zlyhaní nastaví ``session_error``, aby sa offline režim ponúkol
        len vtedy, keď je session v poriadku a zlyhala iba sieť.
        """
        self.session_error = ""
        if not SESSION_FILE.exists():
            self.session_error = "missing"
            return False
        try:
            raw = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                SESSION_FILE.unlink(missing_ok=True)
                return False

            stored = {
                "refresh_token": raw.get("refresh_token"),
                "email": raw.get("email"),
                "local_id": raw.get("local_id"),
                "email_verified": bool(raw.get("email_verified")),
            }
            signature = str(raw.get("sig") or "")
            if not signature or not hmac.compare_digest(signature, _sign(stored)):
                # Súbor je upravený alebo z iného zariadenia - neuznať.
                self.session_error = "invalid"
                SESSION_FILE.unlink(missing_ok=True)
                return False

            # Staršie session.json mali token v plaintext-e - unprotect ho nechá.
            refresh = unprotect(stored.get("refresh_token") or "")
            if not refresh:
                self.session_error = "invalid"
                SESSION_FILE.unlink(missing_ok=True)
                return False

            try:
                r = http_request(
                    "POST",
                    REFRESH_URL,
                    params={"key": API_KEY},
                    data={"grant_type": "refresh_token",
                          "refresh_token": refresh},
                    timeout=TIMEOUT,
                )
            except Exception:
                # Sieť je nedostupná - session samotná je v poriadku.
                self.session_error = "network"
                return False
            if r.status_code == 200:
                res = r.json()
                user_id = res.get("user_id")
                if stored.get("local_id") and user_id and user_id != stored["local_id"]:
                    SESSION_FILE.unlink(missing_ok=True)
                    return False
                self.id_token = res.get("id_token")
                self.refresh_token = res.get("refresh_token", refresh)
                self.email = stored.get("email")
                self.local_id = stored.get("local_id") or user_id
                self.email_verified = bool(stored.get("email_verified"))
                # Uložíme znova, čím sa starý plaintextový token zašifruje.
                self.save_session()
                return bool(self.id_token and self.email)

            # Neplatný/odvolaný token - session už nemá zmysel držať.
            if r.status_code in (400, 401, 403):
                self.session_error = "expired"
                SESSION_FILE.unlink(missing_ok=True)
            else:
                self.session_error = "network"
            return False
        except Exception:
            self.session_error = "error"
            return False

    # ---------- RESET HESLA ----------
    def send_password_reset(self, email: str) -> tuple[bool, str]:
        email = (email or "").strip()
        if not EMAIL_RE.match(email):
            return False, tr("Neplatný formát emailu.")

        waiting = self.lockout_remaining(email)
        if waiting:
            return False, self._locked_message(waiting)

        url = f"{BASE_URL}/accounts:sendOobCode?key={API_KEY}"
        payload = {"requestType": "PASSWORD_RESET", "email": email}

        try:
            r = http_request("POST", url, json=payload, timeout=TIMEOUT)
            if r.status_code == 200:
                return True, tr("Email na obnovu hesla bol odoslaný!")
            data = self._json(r)
            return False, self._translate_error(self._error_code(data))
        except requests.exceptions.ConnectionError:
            return False, tr("Žiadne internetové pripojenie!")
        except requests.exceptions.Timeout:
            return False, tr("Server neodpovedá. Skús to znova.")
        except Exception as e:
            return False, tr("Chyba: {e}", e=e)

    # ---------- PREKLAD CHÝB ----------
    @staticmethod
    def _translate_error(code: str) -> str:
        errors = {
            "EMAIL_EXISTS": "Tento email je už zaregistrovaný.",
            "EMAIL_NOT_FOUND": "Email neexistuje.",
            "INVALID_PASSWORD": "Nesprávne heslo.",
            "INVALID_EMAIL": "Neplatný formát emailu.",
            "WEAK_PASSWORD": "Heslo musí mať aspoň 6 znakov.",
            "USER_DISABLED": "Tento účet bol zakázaný.",
            "TOO_MANY_ATTEMPTS_TRY_LATER": "Príliš veľa pokusov. Skús neskôr.",
            "INVALID_LOGIN_CREDENTIALS": "Nesprávny email alebo heslo.",
            "MISSING_EMAIL": "Zadaj email.",
            "MISSING_PASSWORD": "Zadaj heslo.",
            "CREDENTIAL_TOO_OLD_LOGIN_AGAIN": "Prihlásenie je príliš staré. Zadaj heslo znova.",
            "TOKEN_EXPIRED": "Prihlásenie vypršalo. Prihlás sa znova.",
            "INVALID_ID_TOKEN": "Prihlásenie vypršalo. Prihlás sa znova.",
            "USER_NOT_FOUND": "Účet neexistuje.",
        }
        if code in errors:
            return tr(errors[code])

        # Firebase niekedy vracia "WEAK_PASSWORD : Password should be at least 6 characters"
        base = code.split(" : ", 1)[0].strip()
        if base in errors:
            return tr(errors[base])
        return tr("Chyba: {code}", code=code)


def saved_session_email() -> str:
    """E-mail z podpísanej session - bez siete a bez tokenu.

    Slúži na offline režim: keď server neodpovedá, appka vie, ktorý účet
    session patrí, ale nič z nej neposiela. Neplatný podpis = prázdny reťazec.
    """
    try:
        raw = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    except Exception:
        return ""
    if not isinstance(raw, dict):
        return ""

    stored = {
        "refresh_token": raw.get("refresh_token"),
        "email": raw.get("email"),
        "local_id": raw.get("local_id"),
        "email_verified": bool(raw.get("email_verified")),
    }
    signature = str(raw.get("sig") or "")
    if not signature or not hmac.compare_digest(signature, _sign(stored)):
        return ""
    email = str(stored.get("email") or "").strip().lower()
    return email if EMAIL_RE.match(email) else ""
