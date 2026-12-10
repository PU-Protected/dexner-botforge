"""Dexner BotForge - editor kódu priamo v aplikácii.

Backend pre stránku "Kód":

* vypíše súbory vygenerovaného bota (cogs/, bot.py, index.js, .env, ...),
* prečíta a uloží ich,
* nájde chyby - Python cez ``compile()``, JSON cez ``json``, JavaScript cez
  ``node --check`` (ak je Node dostupný),
* vykoná bezpečné automatické opravy formátu (markdown bloky, smart
  úvodzovky, taby, medzery na konci riadkov, chýbajúce zátvorky).

Logiku nikdy neprepisuje - auto-oprava rieši len to, čo sa dá opraviť
jednoznačne a opakovane (idempotentne).
"""

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from i18n import tr

MAX_BYTES = 1_500_000
MAX_FILES = 400

SUPPORTED_EXT = {".py", ".js", ".mjs", ".cjs", ".json", ".md", ".txt", ".csv",
                 ".html", ".css", ".yml", ".yaml", ".bat", ".cmd", ".ini",
                 ".toml", ".sql", ".ts"}
SUPPORTED_NAMES = {".env", ".gitignore", ".env.example", ".env.sample"}
SKIP_DIRS = {"node_modules", "__pycache__", ".git", ".venv", "venv", "env",
             "dist", "build", ".idea", ".vscode", "runtime", ".mypy_cache"}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".json"}

SMART_QUOTES = {"\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'",
                "\u2013": "-", "\u2014": "-", "\u00a0": " "}

FIX_LABELS = {
    "fences": "markdown bloky",
    "bom": "BOM",
    "quotes": "smart úvodzovky",
    "tabs": "taby → medzery",
    "trailing": "medzery na konci riadkov",
    "blanks": "prázdne riadky navyše",
    "newline": "odriadkovanie na konci súboru",
    "brackets": "chýbajúce zátvorky",
}


@dataclass
class Issue:
    """Jedna nájdená chyba alebo upozornenie."""

    line: int
    column: int
    message: str
    kind: str = "error"  # "error" | "warning"

    def as_text(self) -> str:
        if self.line:
            return tr("Riadok {line}, stĺpec {column}: {message}",
                      line=self.line, column=max(self.column, 1),
                      message=self.message)
        return self.message


# ---------------------------------------------------------
#  SÚBORY
# ---------------------------------------------------------
def is_supported(name: str) -> bool:
    base = os.path.basename(name)
    if base in SUPPORTED_NAMES:
        return True
    return Path(base).suffix.lower() in SUPPORTED_EXT


def project_files(project_dir: str, limit: int = MAX_FILES) -> list:
    """Zoznam upraviteľných súborov v projekte (relatívne cesty)."""
    root = Path(project_dir)
    if not root.is_dir():
        return []

    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d.lower() not in SKIP_DIRS)
        for name in sorted(filenames):
            if not is_supported(name):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace("\\", "/")
            found.append(rel)
            if len(found) >= limit:
                break
        if len(found) >= limit:
            break

    found.sort(key=lambda p: (0 if "/" not in p else 1, p))
    return found


def read_source(path: str) -> str:
    """Načíta súbor ako text (UTF-8, tolerantne voči zlým bajtom)."""
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        raise ValueError(tr("Súbor je príliš veľký na úpravu v appke ({size} KB).",
                            size=size // 1024))
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def file_signature(path: str):
    """(mtime_ns, veľkosť) alebo None - na detekciu zmeny mimo appky."""
    try:
        stat = os.stat(path)
        return (stat.st_mtime_ns, stat.st_size)
    except OSError:
        return None


def write_source(path: str, text: str, backup: bool = True) -> str:
    """Uloží text a pred prepisom si nechá .bak. Vráti cestu k zálohe."""
    data = text.replace("\r\n", "\n").replace("\r", "\n")
    ext = Path(path).suffix.lower()
    if ext in {".bat", ".cmd"}:
        data = data.replace("\n", "\r\n")

    backup_path = ""
    if backup and os.path.exists(path):
        try:
            original = Path(path).read_bytes()
            if original != data.encode("utf-8"):
                candidate = str(path) + ".bak"
                with open(candidate, "wb") as fh:
                    fh.write(original)
                backup_path = candidate
        except OSError:
            pass

    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(data)
    return backup_path


# ---------------------------------------------------------
#  KONTROLA CHÝB
# ---------------------------------------------------------
def check_source(path: str, text: str) -> list:
    """Vráti zoznam ``Issue`` pre daný súbor a jeho obsah."""
    ext = Path(path).suffix.lower()
    issues = []

    if ext == ".py":
        issues.extend(_check_python(path, text))
    elif ext == ".json":
        issues.extend(_check_json(text))
    elif ext in {".js", ".mjs", ".cjs"}:
        issues.extend(_check_js(path, text))

    issues.extend(_check_common(path, text))
    issues.sort(key=lambda issue: (issue.line, issue.column))
    return issues


def _check_python(path: str, text: str) -> list:
    try:
        compile(text, path or "<bot>", "exec")
        return []
    except SyntaxError as exc:
        return [Issue(exc.lineno or 0, exc.offset or 0, exc.msg or str(exc))]
    except (ValueError, OverflowError) as exc:
        return [Issue(0, 0, str(exc))]


def _check_json(text: str) -> list:
    try:
        json.loads(text)
        return []
    except json.JSONDecodeError as exc:
        return [Issue(exc.lineno, exc.colno, exc.msg)]


def _node_path():
    try:
        from app_config import find_node
        return find_node()
    except Exception:
        return None


def _check_js(path: str, text: str) -> list:
    node = _node_path()
    if not node:
        return ([Issue(0, 0, tr("Node.js sa nenašiel — JavaScript skontrolujem "
                                "len orientačne."), kind="warning")]
                + _bracket_issues(text))

    suffix = Path(path).suffix or ".js"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False,
                                         encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            tmp = fh.name
        result = subprocess.run(
            [node, "--check", tmp], capture_output=True, text=True, timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode == 0:
            return []
        return _parse_node_error(result.stderr or result.stdout, tmp)
    except Exception as exc:
        return [Issue(0, 0, tr("JavaScript sa nepodarilo skontrolovať: {e}",
                               e=exc), kind="warning")]
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _parse_node_error(output: str, tmp_name: str) -> list:
    lines = (output or "").splitlines()
    names = {os.path.basename(tmp_name), tmp_name}
    for index, line in enumerate(lines):
        for name in names:
            match = re.search(re.escape(name) + r":(\d+)", line)
            if not match:
                continue
            lineno = int(match.group(1))
            message = ""
            for nxt in lines[index + 1:index + 4]:
                stripped = nxt.strip()
                if stripped.startswith(("SyntaxError", "Error", "TypeError",
                                        "ReferenceError", "RangeError")):
                    message = stripped
                    break
            if not message:
                tail = next((l.strip() for l in reversed(lines) if l.strip()), "")
                message = tail or tr("Chyba v JavaScripte.")
            return [Issue(lineno, 1, message)]

    tail = next((l.strip() for l in reversed(lines) if l.strip()), "")
    return [Issue(0, 0, tail or tr("Chyba v JavaScripte."))]


def _bracket_issues(text: str) -> list:
    stack = _bracket_stack(text)
    if stack and stack != ["bad"]:
        return [Issue(0, 0, tr("Nezatvorené zátvorky alebo úvodzovky."),
                      kind="warning")]
    return []


def _check_common(path: str, text: str) -> list:
    ext = Path(path).suffix.lower()
    issues = []

    for line_no, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            issues.append(Issue(
                line_no, 1,
                tr("Markdown blok ``` v kóde — použi Auto-opraviť."),
                kind="warning",
            ))

    if ext not in CODE_EXT:
        return issues

    if text.startswith("\ufeff"):
        issues.append(Issue(1, 1, tr("Súbor začína BOM znakom — použi "
                                     "Auto-opraviť."), kind="warning"))

    if any(ch in text for ch in SMART_QUOTES):
        issues.append(Issue(0, 0, tr("Kód obsahuje smart úvodzovky — použi "
                                     "Auto-opraviť."), kind="warning"))

    if ext == ".py" and re.search(r"^\t+", text, re.M) and re.search(r"^ +", text, re.M):
        issues.append(Issue(0, 0, tr("Zmiešané taby a medzery v odsadení — "
                                     "použi Auto-opraviť."), kind="warning"))

    return issues


# ---------------------------------------------------------
#  AUTO-OPRAVA
# ---------------------------------------------------------
def auto_fix(path: str, text: str) -> tuple:
    """Vráti (nový_text, zoznam_opráv) - len bezpečné formátovacie opravy."""
    ext = Path(path).suffix.lower()
    fixes = []
    had_crlf = "\r\n" in text
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 1) markdown bloky okolo kódu
    fence_lines = [line for line in text.split("\n") if line.lstrip().startswith("```")]
    if fence_lines:
        text = "\n".join(line for line in text.split("\n")
                         if not line.lstrip().startswith("```"))
        fixes.append(("fences", len(fence_lines)))

    # 2) BOM na začiatku
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
        fixes.append(("bom", 1))

    # 3) smart úvodzovky a neviditeľné medzery v kóde
    if ext in CODE_EXT:
        count = sum(text.count(ch) for ch in SMART_QUOTES)
        if count:
            for ch, replacement in SMART_QUOTES.items():
                text = text.replace(ch, replacement)
            fixes.append(("quotes", count))

    # 4) taby -> 4 medzery
    if ext in CODE_EXT and "\t" in text:
        lines = []
        tabs = 0
        for line in text.split("\n"):
            leading = len(line) - len(line.lstrip("\t"))
            if leading:
                tabs += leading
                line = "    " * leading + line[leading:]
            if "\t" in line:
                tabs += line.count("\t")
                line = line.replace("\t", "    ")
            lines.append(line)
        text = "\n".join(lines)
        fixes.append(("tabs", tabs))

    # 5) medzery na konci riadkov
    raw_lines = text.split("\n")
    trimmed = [line.rstrip() for line in raw_lines]
    trailing = sum(1 for before, after in zip(raw_lines, trimmed) if before != after)
    if trailing:
        text = "\n".join(trimmed)
        fixes.append(("trailing", trailing))

    # 6) viac ako dve prázdne riadky za sebou
    squeezed = re.sub(r"\n{3,}", "\n\n", text)
    if squeezed != text:
        blanks = text.count("\n") - squeezed.count("\n")
        text = squeezed
        fixes.append(("blanks", blanks))

    # 7) odriadkovanie na konci súboru
    if ext in CODE_EXT and text and not text.endswith("\n"):
        text += "\n"
        fixes.append(("newline", 1))

    # 8) nezatvorené zátvorky (len keď to Python naozaj nevie spustiť)
    if ext == ".py":
        text, added = _fix_unclosed_brackets(text)
        if added:
            fixes.append(("brackets", added))

    if had_crlf:
        text = text.replace("\n", "\r\n")

    return text, fixes


def _closers() -> dict:
    return {"(": ")", "[": "]", "{": "}"}


def _bracket_stack(text: str) -> list:
    """Vráti zoznam neuzatvorených otváracích zátvoriek ('bad' pri zhode)."""
    stack = []
    quote = None
    triple = False
    index = 0
    closers = _closers()

    while index < len(text):
        char = text[index]

        if quote:
            if char == "\\":
                index += 2
                continue
            if triple:
                if text.startswith(quote * 3, index):
                    index += 3
                    quote = None
                    triple = False
                    continue
            elif char == quote:
                quote = None
            index += 1
            continue

        if char == "#":
            newline = text.find("\n", index)
            index = len(text) if newline < 0 else newline + 1
            continue

        if char in "\"'":
            if text.startswith(char * 3, index):
                quote, triple = char, True
                index += 3
                continue
            quote, triple = char, False
            index += 1
            continue

        if char in "([{":
            stack.append(char)
        elif char in ")]}":
            if not stack or closers.get(stack[-1]) != char:
                return ["bad"]
            stack.pop()
        index += 1

    return stack


def _fix_unclosed_brackets(text: str) -> tuple:
    try:
        compile(text, "<bot>", "exec")
        return text, 0
    except SyntaxError as exc:
        message = (exc.msg or "").lower()
        if not any(key in message for key in ("eof", "never closed", "unmatched")):
            return text, 0
    except (ValueError, OverflowError):
        return text, 0

    stack = _bracket_stack(text)
    if not stack or stack == ["bad"]:
        return text, 0

    closers = _closers()
    addition = "".join(closers[ch] for ch in reversed(stack))
    candidate = text + ("" if text.endswith("\n") else "\n") + addition + "\n"
    try:
        compile(candidate, "<bot>", "exec")
    except (SyntaxError, ValueError, OverflowError):
        return text, 0
    return candidate, len(stack)


def describe_fixes(fixes: list) -> str:
    """Preložený zoznam vykonaných opráv."""
    parts = []
    for key, count in fixes:
        label = tr(FIX_LABELS.get(key, key))
        parts.append(f"{label} × {count}")
    return ", ".join(parts)
