"""
Dexner BotForge - spustenie po prihlásení do Windows.

Zapisuje do HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Run,
takže nepotrebuje administrátorské práva. ``registry`` sa dá podstrčiť
v testoch (fake winreg), aby sa nič nezapisovalo do reálneho systému.
"""

import sys

from app_config import app_dir, is_frozen
from i18n import tr

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "DexnerBotForge"
EXE_NAME = "DexnerBotForge.exe"


def supported() -> bool:
    """Autostart cez registry má zmysel len na Windows."""
    return sys.platform == "win32"


def _registry(registry=None):
    if registry is not None:
        return registry
    import winreg
    return winreg


def command() -> str:
    """Príkaz, ktorý sa zapíše do registra."""
    if is_frozen():
        return f'"{sys.executable}"'
    script = app_dir() / "botforge.py"
    return f'"{sys.executable}" "{script}"'


def current_value(registry=None) -> str:
    """Aktuálna hodnota v registri ('' ak tam nie je)."""
    reg = _registry(registry)
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, RUN_KEY, 0, reg.KEY_READ) as key:
            value, _kind = reg.QueryValueEx(key, VALUE_NAME)
            return str(value or "").strip()
    except (OSError, FileNotFoundError, AttributeError):
        return ""
    except Exception:
        return ""


def is_enabled(registry=None) -> bool:
    return bool(current_value(registry))


def enable(registry=None) -> tuple:
    """Zapne autostart. Vráti (ok, správa)."""
    if not supported() and registry is None:
        return False, tr("Autostart je zatiaľ len pre Windows.")
    reg = _registry(registry)
    try:
        with reg.CreateKey(reg.HKEY_CURRENT_USER, RUN_KEY) as key:
            reg.SetValueEx(key, VALUE_NAME, 0, reg.REG_SZ, command())
        return True, tr("Autostart zapnutý.")
    except Exception as e:
        return False, tr("Autostart sa nepodaril: {e}", e=e)


def disable(registry=None) -> tuple:
    """Vypne autostart. Vráti (ok, správa)."""
    reg = _registry(registry)
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, RUN_KEY, 0, reg.KEY_SET_VALUE) as key:
            reg.DeleteValue(key, VALUE_NAME)
        return True, tr("Autostart vypnutý.")
    except FileNotFoundError:
        return True, tr("Autostart bol už vypnutý.")
    except OSError:
        return True, tr("Autostart bol už vypnutý.")
    except Exception as e:
        return False, tr("Autostart sa nepodaril: {e}", e=e)


def set_enabled(enabled: bool, registry=None) -> tuple:
    return enable(registry) if enabled else disable(registry)


def points_elsewhere(registry=None) -> bool:
    """True, ak autostart ukazuje na inú (starú) cestu - treba ho obnoviť."""
    value = current_value(registry)
    if not value:
        return False
    return value.strip().strip('"') != command().strip('"')
