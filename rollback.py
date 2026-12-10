"""Návrat k predošlému .exe po zlej aktualizácii.

Updater si pred výmenou nechá kópiu ``DexnerBotForge.exe.bak`` a zapíše
``rollback.json`` s verziou, ktorá sa nahrádza. Tento modul vie stav overiť
a vrátiť .bak späť (cez PowerShell, až po zavretí appky).
"""

import base64
import json
import os
import subprocess
import sys
from datetime import datetime

from app_config import APP_DATA_DIR
from i18n import tr

META_FILE = APP_DATA_DIR / "rollback.json"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def backup_path() -> str:
    """Cesta ku kópii predošlého .exe ('' keď appka nie je .exe)."""
    if not is_frozen():
        return ""
    return sys.executable + ".bak"


def remember_previous(version: str) -> None:
    """Zapamätá verziu, ktorá sa práve nahrádza."""
    try:
        APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
        data = {"version": str(version or ""), "backup": backup_path(),
                "at": datetime.now().isoformat(timespec="seconds")}
        META_FILE.write_text(json.dumps(data, ensure_ascii=False),
                             encoding="utf-8")
    except OSError:
        pass


def info() -> dict:
    """Údaje o zálohe, ak existuje a .bak sedí s uloženou cestou."""
    try:
        data = json.loads(META_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    backup = str(data.get("backup") or "")
    if not backup or not os.path.isfile(backup):
        return {}
    return data


def available() -> bool:
    return bool(info())


def version() -> str:
    return str(info().get("version") or "")


def forget() -> None:
    try:
        META_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def apply_rollback() -> None:
    """Po zavretí appky vráti .bak a spustí ho. Ukončí tento proces."""
    data = info()
    if not data:
        raise RuntimeError(tr("Predošlá verzia nie je k dispozícii."))
    if os.name != "nt":
        raise RuntimeError(tr("Aktualizácia je podporovaná len na Windows."))
    backup = data["backup"]
    current = sys.executable
    log_path = APP_DATA_DIR / "update.log"

    def quote(value: str) -> str:
        return str(value).replace("'", "''")

    script = f"""
$ErrorActionPreference = 'Stop'
$log = '{quote(str(log_path))}'
try {{
    Wait-Process -Id {os.getpid()} -Timeout 120 -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 700
    Copy-Item -LiteralPath '{quote(backup)}' -Destination '{quote(current)}' -Force
    Start-Process -FilePath '{quote(current)}'
    Add-Content -LiteralPath $log -Value ('[' + (Get-Date -Format s) + '] ROLLBACK: rucny navrat k predoslej verzii')
}} catch {{
    Add-Content -LiteralPath $log -Value ('[' + (Get-Date -Format s) + '] CHYBA ROLLBACK: ' + $_.Exception.Message)
}}
"""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-NonInteractive",
         "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
        creationflags=creationflags)
    sys.exit(0)
