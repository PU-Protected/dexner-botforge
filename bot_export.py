"""Export bota do ZIPu bez tokenov.

ZIP obsahuje kód, ``bot.json`` (názov a hlavný súbor) a krátke README.
``.env`` sa nikdy neexportuje a nájdené tajomstvá v kóde sa nahradia ``***``.
Takýto ZIP sa dá hneď importovať cez ``bot_import``.
"""

import json
import os
import zipfile
from datetime import datetime

from app_config import APP_VERSION
from i18n import tr
import secret_scan

FORMAT = 1
SKIP_DIRS = {"__pycache__", ".git", ".hg", ".svn", ".idea", ".vscode",
             "node_modules", "venv", ".venv", "env", ".mypy_cache",
             ".pytest_cache", ".ruff_cache", "logs", "backups"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".pyd", ".bfpack", ".bfd")

README = """{name}
{line}

This folder is a bot exported from Dexner BotForge.

- Entry file: {entry}
- Tokens were removed on purpose: create a .env with DISCORD_TOKEN
  before you start the bot.
- Import the ZIP back with Runner -> Importovať bota.

The .env file is never part of the export.
"""


def _wanted(rel: str) -> bool:
    parts = [part.lower() for part in rel.split("/")]
    if any(part in SKIP_DIRS for part in parts[:-1]):
        return False
    name = parts[-1]
    if name == ".env" or name.startswith(".env.") and name != ".env.example":
        return False
    return not name.endswith(SKIP_SUFFIXES)


def _main_script(root: str) -> str:
    for name in ("bot.py", "main.py", "index.js", "bot.js", "app.py"):
        if os.path.isfile(os.path.join(root, name)):
            return name
    return ""


def collect(root: str) -> dict:
    """Vráti ``{relatívna cesta: text alebo None}``; None = binárny súbor."""
    files = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP_DIRS)
        for name in sorted(names):
            full = os.path.join(folder, name)
            rel = os.path.relpath(full, root).replace("\\", "/")
            if not _wanted(rel):
                continue
            if secret_scan._text(rel):
                try:
                    with open(full, encoding="utf-8", errors="ignore") as handle:
                        files[rel] = handle.read()
                except OSError:
                    continue
            else:
                files[rel] = None
    return files


def export_zip(root: str, target: str, name: str = "") -> dict:
    """Zbalí bota do ZIPu. Vráti počty a počet nájdených tajomstiev."""
    root = str(root or "")
    if not os.path.isdir(root):
        raise ValueError(tr("Priečinok {path} neexistuje.", path=root))
    bot_name = str(name or "").strip() or os.path.basename(os.path.abspath(root))
    entry = _main_script(root)
    files = collect(root)
    if not files:
        raise ValueError(tr("Zdroj je prázdny."))

    findings = secret_scan.scan_files(files)
    known = {item["path"] for item in findings}
    env_skipped = os.path.isfile(os.path.join(root, ".env"))

    payload = {}
    for rel, content in files.items():
        if content is None:
            try:
                with open(os.path.join(root, *rel.split("/")), "rb") as handle:
                    payload[rel] = handle.read()
            except OSError:
                continue
        elif rel in known:
            payload[rel] = secret_scan.redact_text(content).encode("utf-8")
        else:
            payload[rel] = content.encode("utf-8")

    meta = {"name": bot_name, "main_script": entry or "bot.py",
            "format": FORMAT, "app_version": APP_VERSION,
            "exported_at": datetime.now().isoformat(timespec="seconds")}
    payload["bot.json"] = json.dumps(meta, ensure_ascii=False,
                                     indent=2).encode("utf-8")
    payload["README.txt"] = README.format(
        name=bot_name, line="=" * len(bot_name),
        entry=meta["main_script"]).encode("utf-8")

    os.makedirs(os.path.dirname(os.path.abspath(target)) or ".", exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for rel in sorted(payload):
            archive.writestr(rel, payload[rel])

    return {"path": os.path.abspath(target), "files": len(files),
            "secrets": len(findings), "main_script": meta["main_script"],
            "name": bot_name, "env_skipped": env_skipped}
