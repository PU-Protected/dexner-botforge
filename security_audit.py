"""Dexner BotForge - kontrola zraniteľností závislostí bota.

Spúšťa ``pip-audit`` (ak je dostupný) nad ``requirements.txt`` v projekte
bota a výsledok prevedie na krátky zoznam. Nič neinštaluje ani neupgraduje.
"""

import json
import os
import re
import subprocess

from app_config import python_binary
from i18n import tr

TIMEOUT = 240
CREATE_NO_WINDOW = 0x08000000
INSTALL_HINT = "pip install pip-audit"


def requirements_path(project_dir: str) -> str:
    path = os.path.join(project_dir or "", "requirements.txt")
    return path if os.path.exists(path) else ""


def parse_output(text: str) -> tuple:
    """JSON z pip-audit -> (rows, error). Zvládne aj prázdny výstup."""
    raw = (text or "").strip()
    if not raw:
        return [], ""
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        return [], tr("pip-audit nevrátil JSON.")
    try:
        data = json.loads(raw[start:end + 1])
    except ValueError:
        return [], tr("pip-audit nevrátil JSON.")

    rows = []
    dependencies = data.get("dependencies")
    if not isinstance(dependencies, list):
        return rows, ""
    for dep in dependencies:
        if not isinstance(dep, dict):
            continue
        vulns = dep.get("vulns") or []
        for vuln in vulns:
            if not isinstance(vuln, dict):
                continue
            fix = ", ".join(str(item) for item in (vuln.get("fix_versions") or []))
            rows.append({
                "name": str(dep.get("name") or ""),
                "version": str(dep.get("version") or ""),
                "id": str(vuln.get("id") or ""),
                "fix": fix,
                "description": str(vuln.get("description") or "")[:200],
            })
    return rows, ""


def available() -> bool:
    try:
        python = python_binary()
        result = subprocess.run(
            [python, "-m", "pip_audit", "--version"],
            capture_output=True, timeout=45,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return result.returncode == 0
    except Exception:
        return False


def run(project_dir: str, timeout: int = TIMEOUT) -> dict:
    """Vráti ``{ok, available, rows, message}``."""
    path = requirements_path(project_dir)
    result = {"ok": False, "available": False, "rows": [], "message": ""}
    if not path:
        result["message"] = tr("V projekte nie je requirements.txt.")
        return result
    try:
        python = python_binary()
    except Exception as e:
        result["message"] = str(e)
        return result

    try:
        process = subprocess.run(
            [python, "-m", "pip_audit", "-r", "requirements.txt",
             "--format", "json", "--progress-spinner", "off"],
            cwd=project_dir, capture_output=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except subprocess.TimeoutExpired:
        result["message"] = tr("Kontrola prekročila {seconds} s.",
                               seconds=timeout)
        return result
    except FileNotFoundError:
        result["message"] = tr("pip-audit nie je nainštalovaný. Spusti: {hint}",
                               hint=INSTALL_HINT)
        return result
    except Exception as e:
        result["message"] = tr("Chyba: {error}", error=e)
        return result

    stdout = (process.stdout or b"").decode("utf-8", "ignore")
    stderr = (process.stderr or b"").decode("utf-8", "ignore")
    if "No module named" in stderr and "pip_audit" in stderr:
        result["message"] = tr("pip-audit nie je nainštalovaný. Spusti: {hint}",
                               hint=INSTALL_HINT)
        return result

    result["available"] = True
    rows, error = parse_output(stdout)
    result["rows"] = rows
    result["ok"] = process.returncode == 0 and not error
    if error:
        result["message"] = error
    elif rows:
        result["message"] = tr("Nájdených zraniteľností: {count}.", count=len(rows))
    elif process.returncode == 0:
        result["message"] = tr("Závislosti sú bez známych zraniteľností.")
    else:
        result["message"] = (stderr.strip().splitlines() or [""])[-1][:300]
    return result


def fix_hint(row: dict) -> str:
    """Text pre UI: čo upgradnúť."""
    name = str(row.get("name") or "")
    fix = str(row.get("fix") or "")
    if name and fix:
        return tr("Uprav {name} na verziu {fix}.", name=name, fix=fix)
    if name:
        return tr("{name} nemá dostupnú opravenú verziu.", name=name)
    return ""


def short_id(row: dict) -> str:
    """Skráti CVE/VULN ID pre úzky stĺpec."""
    value = str(row.get("id") or "")
    return re.sub(r"\s+", "", value)[:32]
