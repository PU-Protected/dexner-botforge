"""
Dexner BotForge - predštartová kontrola bota.

Zistí najčastejšie dôvody, prečo bot po štarte mlčí alebo hneď spadne:
chýbajúci súbor, závislosti, runtime, token, intents a prefix.
"""

import os

from app_config import node_binary, python_binary, read_env_value, validate_discord_token
from i18n import tr

PLACEHOLDERS = {
    "", "your_token_here", "your-token-here", "token", "xxx", "paste_token",
    "paste-token", "sem_token", "tvoj_token", "tvoj-token", "changeme",
}
MAX_PREFIX_LEN = 3


def _item(key: str, status: str, title: str, detail: str = "") -> dict:
    return {"id": key, "status": status, "title": title, "detail": detail}


def _read(path: str, limit: int = 400_000) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(limit)
    except OSError:
        return ""


def run_checks(project_dir: str, main_script: str = "bot.py",
               check_token: bool = True) -> list[dict]:
    """Vráti zoznam kontrol: id, status (ok/warn/fail), title, detail."""
    checks: list[dict] = []
    project_dir = (project_dir or "").strip()
    main_script = (main_script or "bot.py").strip() or "bot.py"
    is_js = main_script.lower().endswith((".js", ".mjs", ".cjs"))

    if not project_dir or not os.path.isdir(project_dir):
        checks.append(_item("dir", "fail", tr("Priečinok projektu"),
                            tr("Priečinok {path} neexistuje.", path=project_dir or "—")))
        return checks
    checks.append(_item("dir", "ok", tr("Priečinok projektu"), project_dir))

    script_path = os.path.join(project_dir, main_script)
    if os.path.exists(script_path):
        checks.append(_item("script", "ok", tr("Hlavný súbor"), main_script))
    else:
        checks.append(_item("script", "fail", tr("Hlavný súbor"),
                            tr("Súbor {name} neexistuje.", name=main_script)))
        return checks

    # ---------- ZÁVISLOSTI ----------
    deps_name = "package.json" if is_js else "requirements.txt"
    deps_path = os.path.join(project_dir, deps_name)
    if os.path.exists(deps_path):
        checks.append(_item("deps", "ok", tr("Závislosti"), deps_name))
    else:
        checks.append(_item("deps", "warn", tr("Závislosti"),
                            tr("Chýba {name}.", name=deps_name)))

    # ---------- RUNTIME ----------
    try:
        runtime = node_binary() if is_js else python_binary()
        checks.append(_item("runtime", "ok",
                            "Node.js" if is_js else "Python", runtime))
    except Exception as e:
        checks.append(_item("runtime", "fail",
                            "Node.js" if is_js else "Python", str(e)))

    # ---------- .ENV / TOKEN ----------
    token = ""
    if is_js:
        env_path = os.path.join(project_dir, ".env")
        if os.path.exists(env_path):
            token = read_env_value(project_dir, "DISCORD_TOKEN")
            checks.append(_item("env", "ok", tr("Konfigurácia (.env)"), ".env"))
        else:
            checks.append(_item("env", "warn", tr("Konfigurácia (.env)"),
                                tr("Chýba {name}.", name=".env")))
    else:
        env_path = os.path.join(project_dir, ".env")
        token = read_env_value(project_dir, "DISCORD_TOKEN")
        if os.path.exists(env_path):
            checks.append(_item("env", "ok", tr("Konfigurácia (.env)"), ".env"))
        else:
            checks.append(_item("env", "warn", tr("Konfigurácia (.env)"),
                                tr("Chýba {name}.", name=".env")))

    clean_token = (token or "").strip()
    if clean_token.lower() in PLACEHOLDERS:
        checks.append(_item("token", "fail", tr("Discord token"),
                            tr("Token je prázdny.")))
    elif not check_token:
        checks.append(_item("token", "warn", tr("Discord token"),
                            tr("Token ešte nebol overený.")))
    else:
        ok, message = validate_discord_token(clean_token)
        checks.append(_item("token", "ok" if ok else "fail",
                            tr("Discord token"), message))

    # ---------- INTENTS ----------
    source = _read(script_path)
    if is_js:
        missing_intent = "GatewayIntentBits.MessageContent" not in source
        prefix_used = "messageCreate" in source or "prefix" in source.lower()
    else:
        missing_intent = "message_content" not in source
        prefix_used = "command_prefix" in source or "commands.Bot" in source

    if prefix_used and missing_intent:
        checks.append(_item("intents", "fail", tr("Intents"),
                            tr("Zapni Message Content Intent v kóde bota "
                               "(intents.message_content = True).")))
    elif missing_intent:
        checks.append(_item("intents", "warn", tr("Intents"),
                            tr("Bot nemá povolený Message Content Intent.")))
    else:
        checks.append(_item("intents", "ok", tr("Intents"), "message_content"))

    # ---------- PREFIX ----------
    prefix = read_env_value(project_dir, "PREFIX") if not is_js else ""
    if prefix:
        if len(prefix) > MAX_PREFIX_LEN:
            checks.append(_item("prefix", "warn", tr("Prefix"),
                                tr("Prefix v .env je príliš dlhý.")))
        else:
            checks.append(_item("prefix", "ok", tr("Prefix"), prefix))
    return checks


def summary(checks: list[dict]) -> str:
    """Najhorší stav z celého zoznamu."""
    statuses = {item.get("status") for item in checks}
    if "fail" in statuses:
        return "fail"
    if "warn" in statuses:
        return "warn"
    return "ok"
