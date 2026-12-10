"""Vytvorí SBOM (CycloneDX JSON) z requirements.txt bez nových závislostí.

Použitie:
    python tools/sbom.py --output dist/sbom.json

CI ho nahrá ako artefakt, takže pri každej verzii existuje presný zoznam
knižníc a ich verzií (supply-chain dohľadateľnosť).
"""

import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REQUIREMENTS = ROOT / "requirements.txt"
DEFAULT_OUTPUT = ROOT / "dist" / "sbom.json"
OMIT = {"pip", "setuptools", "wheel", "packaging"}

_REQ = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9_.\-]*)\s*(?:\[[^\]]*\])?\s*"
                  r"(==|>=|<=|~=|!=|>|<)?\s*([^;,\s]*)?")


def parse_requirements(path) -> list:
    """Vráti [{'name', 'version', 'specifier'}]; komentáre a -r sa preskočia."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []

    rows = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        match = _REQ.match(line)
        if not match:
            continue
        name, operator, version = match.group(1), match.group(2), match.group(3)
        if not name or name.lower() in OMIT:
            continue
        rows.append({
            "name": name,
            "version": version if operator == "==" else "",
            "specifier": f"{operator or ''}{version or ''}",
        })
    return rows


def _version() -> str:
    try:
        text = (ROOT / "app_config.py").read_text(encoding="utf-8")
        match = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', text)
        return match.group(1) if match else "0.0.0"
    except OSError:
        return "0.0.0"


def build(rows: list, name: str = "Dexner BotForge", version: str | None = None) -> dict:
    """Zostaví CycloneDX 1.5 dokument."""
    version = version or _version()
    clean_version = version.lstrip("v")
    components = []
    for row in rows:
        component_version = row.get("version") or row.get("specifier") or "unknown"
        purl = f"pkg:pypi/{row['name'].lower().replace('_', '-')}@{component_version}"
        component = {
            "type": "library",
            "bom-ref": purl,
            "name": row["name"],
            "purl": purl,
        }
        if row.get("version"):
            component["version"] = row["version"]
        components.append(component)

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": [{"vendor": "Dexner", "name": "tools/sbom.py"}],
            "component": {
                "type": "application",
                "bom-ref": f"pkg:pypi/dexner-botforge@{clean_version}",
                "name": name,
                "version": clean_version,
            },
        },
        "components": sorted(components, key=lambda item: item["name"].lower()),
    }


def write(document: dict, path) -> str:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8")
    return str(target)


def _arg(argv, flag, default):
    if flag in argv:
        index = argv.index(flag)
        if index + 1 < len(argv):
            return argv[index + 1]
    return default


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    requirements = _arg(argv, "--requirements", str(DEFAULT_REQUIREMENTS))
    output = _arg(argv, "--output", str(DEFAULT_OUTPUT))

    if not os.path.isfile(requirements):
        print(f"requirements.txt sa nenašiel: {requirements}", file=sys.stderr)
        return 1

    rows = parse_requirements(requirements)
    if not rows:
        print("V requirements.txt sa nenašli žiadne balíky.", file=sys.stderr)
        return 1

    path = write(build(rows), output)
    print(f"SBOM: {path} ({len(rows)} balíkov)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
