"""Dexner BotForge - import hotového bota z priečinka alebo ZIPu.

Import skopíruje projekt do zvoleného priečinka, nájde hlavný súbor a vráti
údaje, ktoré appka potrebuje na pridanie bota do zoznamu. Nič nespúšťa,
nič neposiela po sieti a nikdy neprepíše existujúci projekt.

Bezpečnosť ZIPu: cesty s ``..``, absolútne cesty a diskové jednotky sa
zahodia, rovnako ako ``__pycache__``, ``.git`` a virtuálne prostredia.
"""

import os
import re
import shutil
import zipfile

from app_config import get_setting, save_setting
from i18n import tr
from project_write import safe_project_name

MAX_TOTAL_BYTES = 200 * 1024 * 1024
MAX_FILES = 4000
MAIN_SCRIPTS = ("bot.py", "main.py", "index.js", "bot.js", "app.py")
SKIP_DIRS = {"__pycache__", ".git", ".hg", ".svn", ".idea", ".vscode",
             "node_modules", "venv", ".venv", "env", ".env",
             ".mypy_cache", ".pytest_cache", ".ruff_cache"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".pyd")
SKIP_FILES = {".ds_store", "thumbs.db", "desktop.ini"}

TARGET_SETTING = "import_target"
_DRIVE = re.compile(r"^[A-Za-z]:")


def _is_zip(path: str) -> bool:
    return path.lower().endswith(".zip") and os.path.isfile(path)


def default_target() -> str:
    """Priečinok, kam sa importuje; pamätá si posledný výber."""
    saved = str(get_setting(TARGET_SETTING, "") or "").strip()
    if saved and os.path.isdir(saved):
        return saved
    return os.path.join(os.path.expanduser("~"), "Desktop")


def remember_target(path: str) -> None:
    try:
        save_setting(TARGET_SETTING, os.path.abspath(str(path or "")))
    except Exception:
        pass


def clean_name(name: str) -> str:
    return safe_project_name(name)


def format_size(size: int) -> str:
    value = float(size or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return "0 B"


# ---------- SKENOVANIE ZDROJA ----------
def _safe_rel(rel: str) -> str:
    """Relatívna cesta bez ``..``, absolútnych ciest a prázdnych častí."""
    rel = str(rel or "").replace("\\", "/").strip()
    if not rel or rel.startswith("/") or _DRIVE.match(rel):
        return ""
    parts = [part for part in rel.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return ""
    return "/".join(parts)


def _wanted(rel: str) -> bool:
    parts = [part.lower() for part in rel.split("/")]
    if any(part in SKIP_DIRS for part in parts[:-1]):
        return False
    name = parts[-1]
    if name in SKIP_FILES:
        return False
    return not name.endswith(SKIP_SUFFIXES)


def _folder_pairs(source: str) -> list:
    pairs = []
    for root, dirs, files in os.walk(source):
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP_DIRS)
        for name in sorted(files):
            full = os.path.join(root, name)
            rel = _safe_rel(os.path.relpath(full, source))
            if not rel or not _wanted(rel):
                continue
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            pairs.append((rel, size, full))
    return pairs


def _zip_pairs(archive: zipfile.ZipFile) -> list:
    pairs = []
    for info in archive.infolist():
        if info.is_dir():
            continue
        rel = _safe_rel(info.filename)
        if not rel or not _wanted(rel):
            continue
        pairs.append((rel, int(info.file_size or 0), info.filename))
    return pairs


def _pick_root(rels: list) -> str:
    """Prefix, ktorý treba odrezať, aby hlavný súbor sedel v koreni."""
    names = set(rels)
    if any(name in MAIN_SCRIPTS for name in names):
        return ""
    for name in sorted(names):
        parts = name.split("/")
        if len(parts) == 2 and parts[1] in MAIN_SCRIPTS:
            top = parts[0]
            if all(item.split("/")[0] == top for item in names):
                return top + "/"
    return ""


def _main_script(rels: list) -> str:
    names = set(rels)
    for name in MAIN_SCRIPTS:
        if name in names:
            return name
    python_files = [name for name in rels if name.endswith(".py")]
    if len(python_files) == 1:
        return python_files[0]
    return ""


def scan(source: str) -> dict:
    """Prehliadne zdroj bez kopírovania. Pri chybe vyhodí ``ValueError``."""
    source = str(source or "").strip()
    if not source or not os.path.exists(source):
        raise ValueError(tr("Zdroj neexistuje:\n{path}", path=source))

    if os.path.isdir(source):
        kind = "folder"
        name = os.path.basename(os.path.abspath(source))
        pairs = _folder_pairs(source)
    elif _is_zip(source):
        kind = "zip"
        name = os.path.splitext(os.path.basename(source))[0]
        try:
            with zipfile.ZipFile(source) as archive:
                pairs = _zip_pairs(archive)
        except zipfile.BadZipFile as e:
            raise ValueError(tr("ZIP je poškodený: {e}", e=e))
    else:
        raise ValueError(tr("Zdroj musí byť priečinok alebo súbor .zip."))

    if not pairs:
        raise ValueError(tr("Zdroj je prázdny."))
    if len(pairs) > MAX_FILES:
        raise ValueError(tr("Zdroj obsahuje príliš veľa súborov (max {count}).",
                            count=MAX_FILES))
    total = sum(size for _rel, size, _key in pairs)
    if total > MAX_TOTAL_BYTES:
        raise ValueError(tr("Zdroj je príliš veľký (max {mb} MB).",
                            mb=MAX_TOTAL_BYTES // (1024 * 1024)))

    root = _pick_root([rel for rel, _size, _key in pairs])
    if root:
        # Jeden podpriečinok = názov bota; súbory pôjdu do koreňa projektu.
        name = root.rstrip("/")
    rels = [rel[len(root):] for rel, _size, _key in pairs]
    main_script = _main_script(rels)
    if not main_script:
        raise ValueError(tr("V zdroji sa nenašiel hlavný súbor "
                            "(bot.py, main.py alebo index.js)."))

    notes = []
    if ".env" in rels:
        notes.append(tr("Obsahuje .env s tokenom."))
    try:
        import secret_scan
        findings = secret_scan.scan_folder(source)
        if findings:
            notes.append(tr("Kód obsahuje tajomstvá: {count}",
                            count=len(findings)))
    except Exception:
        pass
    return {"kind": kind, "name": name, "main_script": main_script,
            "files": len(rels), "size": total, "root": root, "notes": notes,
            "source": source}


# ---------- KOPÍROVANIE ----------
def _target(dest: str, rel: str) -> str:
    target = os.path.abspath(os.path.join(dest, *rel.split("/")))
    if os.path.commonpath([target, dest]) != dest:
        return ""
    return target


def _copy_pairs(source: str, kind: str, dest: str, root: str) -> int:
    copied = 0
    if kind == "zip":
        with zipfile.ZipFile(source) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                rel = _safe_rel(info.filename)
                if not rel or not _wanted(rel) or not rel.startswith(root):
                    continue
                rel = rel[len(root):]
                target = _target(dest, rel)
                if not target:
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with archive.open(info) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out)
                copied += 1
        return copied

    for rel, _size, full in _folder_pairs(source):
        if not rel.startswith(root):
            continue
        rel = rel[len(root):]
        target = _target(dest, rel)
        if not target:
            continue
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(full, target)
        copied += 1
    return copied


def prepare(project_dir: str, main_script: str = "bot.py") -> list:
    """Doplní .env, závislosti a overí štart. Vráti zoznam krokov."""
    steps = []
    import fixes

    ok, message = fixes.create_env(project_dir)
    steps.append({"step": tr(".env"), "ok": bool(ok), "message": str(message)})

    if (os.path.isfile(os.path.join(project_dir, "requirements.txt"))
            or os.path.isfile(os.path.join(project_dir, "package.json"))):
        ok, message = fixes.run({"kind": "install_deps"}, project_dir,
                                timeout=600)
        steps.append({"step": tr("Závislosti"), "ok": bool(ok),
                      "message": str(message)})

    try:
        import smoke_test
        result = smoke_test.run(project_dir, main_script)
        steps.append({"step": tr("Rýchly test"),
                      "ok": bool(result.get("ok")),
                      "message": smoke_test.describe(result)})
    except Exception as e:
        steps.append({"step": tr("Rýchly test"), "ok": False,
                      "message": str(e)})

    return steps


def import_bot(source: str, dest_root: str, name: str = "",
               overwrite: bool = False) -> dict:
    """Skopíruje bota do ``dest_root/<name>`` a vráti údaje pre zoznam botov."""
    info = scan(source)
    dest_root = os.path.abspath(str(dest_root or "").strip())
    if not dest_root:
        raise ValueError(tr("Zdroj musí byť priečinok alebo súbor .zip."))
    os.makedirs(dest_root, exist_ok=True)

    project_name = clean_name(name or info["name"])
    dest = os.path.abspath(os.path.join(dest_root, project_name))
    if os.path.commonpath([dest, dest_root]) != dest_root:
        raise ValueError(tr("Neplatná cieľová cesta projektu."))
    if os.path.isdir(dest) and os.listdir(dest) and not overwrite:
        raise ValueError(tr("Priečinok '{path}' už existuje. Zmeň názov bota.",
                            path=dest))

    os.makedirs(dest, exist_ok=True)
    copied = _copy_pairs(info["source"], info["kind"], dest, info["root"])
    result = dict(info)
    result.update({"name": project_name, "project_dir": dest, "copied": copied})
    result.pop("root", None)
    result.pop("source", None)
    return result
