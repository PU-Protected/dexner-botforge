"""
Dexner BotForge - bezpečný zápis AI projektu.

AI Builder predtým zapisoval súbory priamo. Teraz prechádza cez:

1. validáciu (Python sa skompiluje, JSON sa parsuje, JS prejde ``node --check``),
2. diff náhľad (čo sa pridá, zmení a koľko riadkov),
3. snapshot pôvodného stavu do AppData/ai_snapshots,
4. zápis,
5. ``undo_last`` vráti poslednú generáciu späť.
"""

import difflib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from app_config import APP_DATA_DIR, atomic_write_text
from i18n import tr

SNAPSHOT_DIR = APP_DATA_DIR / "ai_snapshots"
MAX_SNAPSHOT_FILES = 60
MAX_SNAPSHOTS_PER_PROJECT = 20

_SAFE_NAME = re.compile(r'[<>:"/\\|?*]')


def safe_project_name(name) -> str:
    return _SAFE_NAME.sub("", str(name or "")).strip() or "AIBot"


def project_root(base_dir, project_name) -> str:
    """Cesta projektu; odmietne pokus o únik z ``base_dir``."""
    root = os.path.abspath(os.path.join(base_dir, safe_project_name(project_name)))
    base_abs = os.path.abspath(base_dir)
    if os.path.commonpath([root, base_abs]) != base_abs:
        raise ValueError(tr("Neplatná cieľová cesta projektu."))
    return root


# ---------- VALIDÁCIA ----------
def _check_python(name: str, content: str) -> str:
    try:
        compile(content, name, "exec")
    except SyntaxError as e:
        return tr("syntax error na riadku {line}", line=e.lineno or 0)
    except ValueError as e:
        return str(e)[:200]
    return ""


def _check_json(name: str, content: str) -> str:
    try:
        json.loads(content or "null")
    except ValueError as e:
        return tr("neplatný JSON: {e}", e=str(e)[:160])
    return ""


def _node_binary() -> str:
    try:
        from app_config import find_node
        return find_node()
    except Exception:
        return ""


def _check_javascript(name: str, content: str) -> str:
    """``node --check`` len ak je Node k dispozícii (inak nevieme overiť)."""
    node = _node_binary()
    if not node:
        return ""
    suffix = ".mjs" if name.endswith((".mjs", ".js")) else ".cjs"
    handle = None
    try:
        handle = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False,
                                             encoding="utf-8")
        handle.write(content)
        handle.close()
        result = subprocess.run(
            [node, "--check", handle.name], capture_output=True, text=True,
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode != 0:
            text = (result.stderr or result.stdout or "").strip().splitlines()
            return tr("Node: {e}", e=(text[0] if text else "chyba")[:200])
    except Exception:
        return ""
    finally:
        if handle is not None:
            try:
                os.unlink(handle.name)
            except OSError:
                pass
    return ""


def validate_files(files: dict) -> list:
    """Vráti zoznam problémov [{'path', 'problem'}]; prázdny = všetko OK."""
    problems = []
    for name, content in (files or {}).items():
        if not isinstance(name, str) or not isinstance(content, str):
            continue
        lower = name.lower()
        problem = ""
        if lower.endswith(".py"):
            problem = _check_python(name, content)
        elif lower.endswith(".json"):
            problem = _check_json(name, content)
        elif lower.endswith((".js", ".mjs", ".cjs")):
            problem = _check_javascript(name, content)
        if problem:
            problems.append({"path": name, "problem": problem})
    return problems


# ---------- DIFF ----------
def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def diff_project(root: str, files: dict) -> list:
    """Porovná vygenerované súbory s obsahom na disku."""
    rows = []
    for name in sorted(files or {}):
        target = Path(root) / name
        old = _read(target) if target.is_file() else None
        new = files[name]
        if old is None:
            rows.append({"path": name, "status": "added",
                         "added": len(new.splitlines()), "removed": 0})
            continue
        if old == new:
            rows.append({"path": name, "status": "unchanged",
                         "added": 0, "removed": 0})
            continue
        diff = list(difflib.unified_diff(old.splitlines(), new.splitlines(),
                                        lineterm="", n=0))
        added = sum(1 for line in diff
                    if line.startswith("+") and not line.startswith("+++"))
        removed = sum(1 for line in diff
                      if line.startswith("-") and not line.startswith("---"))
        rows.append({"path": name, "status": "changed",
                     "added": added, "removed": removed})
    return rows


def summarize_diff(rows: list) -> dict:
    """Počty pre náhľad v dialógu."""
    counts = {"added": 0, "changed": 0, "unchanged": 0}
    for row in rows or []:
        status = row.get("status")
        if status in counts:
            counts[status] += 1
    return counts


def unified_preview(root: str, files: dict, limit: int = 60) -> str:
    """Prvých ``limit`` riadkov skutočného diffu (pre náhľad pred zápisom)."""
    lines = []
    for name in sorted(files or {}):
        target = Path(root) / name
        old = _read(target) if target.is_file() else ""
        new = files[name]
        if not isinstance(new, str) or old == new:
            continue
        chunk = list(difflib.unified_diff(
            (old or "").splitlines(), new.splitlines(),
            fromfile=f"a/{name}", tofile=f"b/{name}", lineterm="", n=2))
        lines.extend(chunk[:max(0, limit - len(lines))])
        if len(lines) >= limit:
            break
    return "\n".join(lines[:limit])


def format_diff(rows: list, limit: int = 40) -> str:
    """Textový náhľad diff-u pre dialóg."""
    marks = {"added": "+", "changed": "~", "unchanged": "="}
    lines = []
    for row in (rows or [])[:limit]:
        mark = marks.get(row.get("status"), "?")
        if row.get("status") == "changed":
            lines.append(f"{mark} {row['path']}  (+{row.get('added', 0)}"
                         f" -{row.get('removed', 0)})")
        else:
            lines.append(f"{mark} {row['path']}")
    if len(rows or []) > limit:
        lines.append(tr("… a ďalších {count}", count=len(rows) - limit))
    return "\n".join(lines)


# ---------- SNAPSHOT / UNDO ----------
def _snapshot_files(root: str, files: dict) -> dict:
    saved = {}
    for name in list(files or {})[:MAX_SNAPSHOT_FILES]:
        target = Path(root) / name
        saved[name] = _read(target) if target.is_file() else None
    return saved


def _snapshot_id(project: str) -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return f"{safe_project_name(project)}-{stamp}"


def snapshot(root: str, project_name: str, files: dict) -> str:
    """Uloží pôvodný obsah súborov pred zápisom; vráti cestu k snapshotu."""
    try:
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        return ""
    data = {
        "project": safe_project_name(project_name),
        "root": root,
        "at": datetime.now().isoformat(timespec="seconds"),
        "files": _snapshot_files(root, files),
    }
    path = SNAPSHOT_DIR / f"{_snapshot_id(project_name)}.json"
    try:
        atomic_write_text(path, json.dumps(data, ensure_ascii=False))
    except OSError:
        return ""
    _prune_snapshots(data["project"])
    return str(path)


def _all_snapshots(project: str | None = None) -> list:
    try:
        names = sorted(SNAPSHOT_DIR.glob("*.json"), reverse=True)
    except OSError:
        return []
    rows = []
    for path in names:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
            continue
        if project and data.get("project") != safe_project_name(project):
            continue
        rows.append((path, data))
    return rows


def _prune_snapshots(project: str) -> None:
    """Nechá len posledných MAX_SNAPSHOTS_PER_PROJECT snapshotov."""
    rows = _all_snapshots(project)
    for path, _data in rows[MAX_SNAPSHOTS_PER_PROJECT:]:
        try:
            path.unlink()
        except OSError:
            pass


def latest_snapshot(project_name: str) -> dict | None:
    rows = _all_snapshots(project_name)
    if not rows:
        return None
    path, data = rows[0]
    return {"path": str(path), "at": data.get("at"), "root": data.get("root"),
            "files": len(data.get("files") or {})}


def list_snapshots(project_name: str) -> list:
    return [{"path": str(path), "at": data.get("at"),
             "files": len(data.get("files") or {})}
            for path, data in _all_snapshots(project_name)]


def _write_files(root: str, files: dict) -> list:
    written = []
    for relative, content in (files or {}).items():
        target = os.path.abspath(os.path.join(root, relative))
        if os.path.commonpath([target, root]) != root:
            continue
        try:
            os.makedirs(os.path.dirname(target) or root, exist_ok=True)
            atomic_write_text(target, content)
            written.append(relative)
        except OSError:
            continue
    return written


def apply_to_root(root, project_name, files: dict) -> dict:
    """Snapshot + zápis do existujúceho priečinka (napr. hotový modul)."""
    root = os.path.abspath(str(root))
    problems = validate_files(files)
    rows = diff_project(root, files)
    os.makedirs(root, exist_ok=True)
    name = project_name or os.path.basename(root)
    saved = snapshot(root, name, files) if rows else ""
    written = _write_files(root, files)
    return {"root": root, "snapshot": saved, "problems": problems,
            "written": written, "diff": rows}


def apply_project(base_dir, project_name, files: dict) -> dict:
    """Snapshot + zápis. Problémy sa vracajú, ale zápis neblokujú."""
    return apply_to_root(project_root(base_dir, project_name), project_name, files)


def restore_snapshot(snapshot_path) -> dict:
    """Obnoví ľubovoľný snapshot: staré súbory vráti, nové zmaže."""
    try:
        data = json.loads(Path(snapshot_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise RuntimeError(tr("Pre tento projekt nie je žiadna záloha."))
    if not isinstance(data, dict):
        raise RuntimeError(tr("Pre tento projekt nie je žiadna záloha."))
    root = os.path.abspath(str(data.get("root") or ""))
    if not root or not os.path.isdir(root):
        raise RuntimeError(tr("Priečinok projektu už neexistuje."))

    restored = 0
    removed = 0
    for relative, content in (data.get("files") or {}).items():
        target = os.path.abspath(os.path.join(root, relative))
        if os.path.commonpath([target, root]) != root:
            continue
        if content is None:
            try:
                if os.path.isfile(target):
                    os.unlink(target)
                    removed += 1
            except OSError:
                pass
            continue
        try:
            atomic_write_text(target, content)
            restored += 1
        except OSError:
            pass

    try:
        Path(snapshot_path).unlink()
    except OSError:
        pass
    return {"root": root, "restored": restored, "removed": removed}


def snapshot_diff(snapshot_path, limit: int = 80) -> str:
    """Diff medzi obsahom snapshotu a aktuálnym stavom projektu."""
    try:
        data = json.loads(Path(snapshot_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    root = str(data.get("root") or "")
    if not os.path.isdir(root):
        return tr("Priečinok projektu už neexistuje.")
    lines = []
    for relative in sorted(data.get("files") or {}):
        old = data["files"][relative]
        target = Path(root) / relative
        new = _read(target) if target.is_file() else None
        if old is None and new is None:
            continue
        chunk = list(difflib.unified_diff(
            (old or "").splitlines(), (new or "").splitlines(),
            fromfile=f"a/{relative}", tofile=f"b/{relative}",
            lineterm="", n=2))
        lines.extend(chunk[:max(0, limit - len(lines))])
        if len(lines) >= limit:
            break
    return "\n".join(lines[:limit])


def undo_last(project_name) -> dict:
    """Vráti poslednú generáciu: obnoví staré súbory, nové zmaže."""
    rows = _all_snapshots(safe_project_name(project_name))
    if not rows:
        raise RuntimeError(tr("Pre tento projekt nie je žiadna záloha."))
    return restore_snapshot(str(rows[0][0]))
