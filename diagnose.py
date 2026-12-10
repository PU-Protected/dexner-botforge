"""
Dexner BotForge - rozpoznanie príčiny pádu bota z logu.

Modul je čistý (bez tkinteru), aby sa dal testovať aj použiť z Runnera,
Konzoly a diagnostiky.
"""

import re

from i18n import tr

# Python modul -> pip balíček (najčastejšie prípady, ktoré používatelia riešia)
PIP_NAMES = {
    "discord": "discord.py",
    "dotenv": "python-dotenv",
    "nacl": "PyNaCl",
    "yt_dlp": "yt-dlp",
    "aiohttp": "aiohttp",
    "requests": "requests",
    "PIL": "Pillow",
    "psutil": "psutil",
    "flask": "Flask",
    "sqlalchemy": "SQLAlchemy",
}

_MODULE_RE = re.compile(r"No module named ['\"]([\w\.\-]+)['\"]")
_IMPORT_RE = re.compile(r"ImportError: cannot import name ['\"]([\w\.\-]+)['\"]")
_SYNTAX_RE = re.compile(r"^\s*File \"([^\"]+)\", line (\d+)", re.MULTILINE)
_NODE_MODULE_RE = re.compile(r"Cannot find module ['\"]([^'\"]+)['\"]")


def _code(name: str, **kwargs) -> dict:
    """Postaví výsledok s preloženým nadpisom a radou."""
    titles = {
        "module": ("Chýba Python modul: {module}", {"module": kwargs.get("module", "")}),
        "import": ("Chýba Python modul: {module}", {"module": kwargs.get("module", "")}),
        "token": ("Neplatný Discord token.", {}),
        "intents": ("Bot nemá povolený Message Content Intent.", {}),
        "port": ("Port je obsadený.", {}),
        "syntax": ("Chyba v kóde: {line}", {"line": kwargs.get("line", "")}),
        "env": ("Chýba .env alebo DISCORD_TOKEN.", {}),
        "npm": ("Chýbajú Node.js závislosti.", {}),
        "unknown": ("Neznáma chyba", {}),
    }
    hints = {
        "module": "Spusti inštaláciu závislostí a bota znova.",
        "import": "Spusti inštaláciu závislostí a bota znova.",
        "token": "Skontroluj DISCORD_TOKEN v .env.",
        "intents": "Zapni ho v Discord Developer Portal → Bot → Message Content Intent.",
        "port": "Zmeň PORT v .env alebo zastav inú aplikáciu.",
        "syntax": "Otvor súbor v stránke Kód a oprav riadok {line}.",
        "env": "Vytvor .env s DISCORD_TOKEN=tvoj_token.",
        "npm": "Spusti npm install v priečinku projektu.",
        "unknown": "Pozri log nižšie a ulož diagnostiku.",
    }
    title_key, title_kwargs = titles[name]
    hint_kwargs = dict(title_kwargs)
    return {
        "code": name,
        "title": tr(title_key, **title_kwargs),
        "hint": tr(hints[name], **hint_kwargs),
    }


def missing_module(text: str) -> str:
    """Vráti pip názov chýbajúceho modulu alebo prázdny reťazec."""
    match = _MODULE_RE.search(text or "")
    if not match:
        return ""
    module = match.group(1).split(".")[0]
    return PIP_NAMES.get(module, module)


def analyze(log_text: str) -> dict | None:
    """Vráti {'code', 'title', 'hint'} pre najpravdepodobnejšiu príčinu."""
    text = log_text or ""
    if not text.strip():
        return None

    module = missing_module(text)
    if module:
        return _code("module", module=module)

    import_match = _IMPORT_RE.search(text)
    if import_match:
        name = import_match.group(1).split(".")[0]
        return _code("import", module=PIP_NAMES.get(name, name))

    lowered = text.lower()
    if "improper token" in lowered or "loginfailure" in lowered or "401 unauthorized" in lowered:
        return _code("token")
    if "privilegedintentsrequired" in lowered or "disallowed intents" in lowered:
        return _code("intents")
    if "10048" in text or "address already in use" in lowered or "eaddrinuse" in lowered:
        return _code("port")
    if "cannot find module" in lowered:
        match = _NODE_MODULE_RE.search(text)
        name = match.group(1) if match else "npm"
        return _code("npm", module=name)
    if "npm err!" in lowered:
        return _code("npm")
    if "syntaxerror" in lowered or "indentationerror" in lowered or "taberror" in lowered:
        match = _SYNTAX_RE.search(text)
        line = match.group(2) if match else "?"
        return _code("syntax", line=line)
    if ("discord_token" in lowered or ".env" in lowered) and (
            "none" in lowered or "not found" in lowered or "filenotfounderror" in lowered):
        return _code("env")
    if "traceback" in lowered:
        return _code("unknown")
    return None
