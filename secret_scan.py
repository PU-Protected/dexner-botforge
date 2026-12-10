"""Nájde tajomstvá v kóde bota (tokeny, kľúče, heslá).

Používa ho import (upozornenie pred pridaním cudzieho bota) a export
(hodnoty sa v exportovanom ZIPe nahradia ``***``). Nič neposiela po sieti
a nikdy nevypíše celú hodnotu tajomstva.
"""

import os
import re

PATTERNS = (
    ("discord", re.compile(r"[MN][A-Za-z\d]{23,}\.[\w-]{6}\.[\w-]{27,}")),
    ("openai", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("aws", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("google", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)

ASSIGN = re.compile(
    r"(?i)\b(token|secret|password|passwd|api[_-]?key)\b\s*[:=]\s*"
    r"['\"]([^'\"\r\n]{8,})['\"]")

TEXT_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".json", ".md", ".txt",
            ".yml", ".yaml", ".toml", ".ini", ".cfg", ".bat", ".ps1", ".sh",
            ".env", ".env.example", ".gitignore")
MAX_SCAN_BYTES = 1024 * 1024


def _text(name: str) -> bool:
    lower = name.lower()
    return lower.endswith(TEXT_EXT) or lower.rsplit("/", 1)[-1] in (
        ".env", ".gitignore", "dockerfile")


def scan_text(text: str, name: str = "") -> list:
    """Zoznam nálezov: ``{'path', 'line', 'kind'}``. Hodnota sa neukladá."""
    findings = []
    for number, line in enumerate((text or "").splitlines(), 1):
        for kind, pattern in PATTERNS:
            if pattern.search(line):
                findings.append({"path": name, "line": number, "kind": kind})
                break
        else:
            match = ASSIGN.search(line)
            if match:
                findings.append({"path": name, "line": number,
                                 "kind": match.group(1).lower()})
    return findings


def scan_files(files: dict) -> list:
    findings = []
    for name, content in (files or {}).items():
        if not isinstance(content, str) or not _text(name):
            continue
        findings.extend(scan_text(content, name))
    return findings


def scan_folder(root: str, limit: int = 300) -> list:
    """Skenuje textové súbory v projekte (bez junk priečinkov)."""
    findings = []
    root = str(root or "")
    if not os.path.isdir(root):
        return findings
    skip = {"__pycache__", ".git", "node_modules", "venv", ".venv", ".idea"}
    seen = 0
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d.lower() not in skip]
        for name in files:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            if not _text(rel):
                continue
            try:
                if os.path.getsize(path) > MAX_SCAN_BYTES:
                    continue
                with open(path, encoding="utf-8", errors="ignore") as handle:
                    text = handle.read()
            except OSError:
                continue
            findings.extend(scan_text(text, rel))
            seen += 1
            if seen >= limit:
                return findings
    return findings


def redact_text(text: str) -> str:
    """Nahradí hodnoty tajomstiev znakmi ``***``."""
    value = text or ""
    for _kind, pattern in PATTERNS:
        value = pattern.sub("***", value)
    return ASSIGN.sub(lambda m: f"{m.group(1)} = '***'", value)
