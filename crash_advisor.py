"""Dexner BotForge - AI vysvetlenie pádu bota.

Spojí ``diagnose`` (známa príčina z logu), koniec logu a AI model, aby
používateľ dostal zrozumiteľné vysvetlenie a konkrétne kroky. Nič nezapisuje
do projektu - oprava ide cez AI Builder s diffom a schválením.
"""

import os

import ai_client
import diagnose
import diagnostics
from app_config import APP_DATA_DIR
from i18n import tr

LOG_DIR = APP_DATA_DIR / "logs"
TAIL_LINES = 60
MAX_TAIL_CHARS = 6000

SYSTEM_PROMPT = (
    "Si skúsený inžinier Discord botov. Používateľovi vysvetlíš, prečo bot "
    "spadol alebo sa odpojil. Odpovedz po slovensky, maximálne 10 krátkych "
    "viet alebo odrážok. Najprv povedz príčinu, potom 2-4 konkrétne kroky. "
    "Nevymýšľaj si súbory ani príkazy, ktoré v logu nie sú. Ak je príčina "
    "nejasná, povedz to a navrhni, aké informácie doplniť. Nepíš kód celého "
    "bota, iba krátke úpravy ak treba."
)


def tail_from_text(text: str, lines: int = TAIL_LINES) -> str:
    rows = (text or "").replace("\r\n", "\n").splitlines()
    return "\n".join(rows[-max(1, int(lines)):])


def log_tail(bot_name: str, lines: int = TAIL_LINES) -> str:
    """Posledné riadky logu bota (redigované)."""
    path = LOG_DIR / f"{bot_name}.log"
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""
    return diagnostics.redact(tail_from_text(text, lines))[:MAX_TAIL_CHARS]


def build_messages(bot_name: str, main_script: str, tail: str,
                   known: dict | None, crash: dict | None = None) -> list:
    parts = [f"Bot: {bot_name}", f"Hlavný súbor: {main_script}"]
    if crash:
        parts.append("Posledný pád: " + ", ".join(
            f"{key}={crash.get(key)}" for key in ("display", "reason", "code")
            if crash.get(key)))
    if known:
        parts.append(f"Rozpoznaná príčina: {known.get('title')} "
                     f"({known.get('code')})")
        parts.append(f"Rada preflightu: {known.get('hint')}")
    parts.append("Koniec logu:")
    parts.append(tail or tr("(log je prázdny)"))
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(parts)},
    ]


def advise(bot_name: str, project_dir: str, main_script: str = "bot.py",
           log_text: str = "", crash: dict | None = None,
           timeout: int = 90) -> dict:
    """Vráti ``{ok, known, explanation, tail}`` alebo ``{ok: False, error}``."""
    try:
        tail = (diagnostics.redact(tail_from_text(log_text))[:MAX_TAIL_CHARS]
                if log_text else log_tail(bot_name))
    except Exception:
        tail = ""

    known = None
    try:
        known = diagnose.analyze(tail)
    except Exception:
        known = None

    try:
        reply = ai_client.chat(
            build_messages(bot_name, main_script, tail, known, crash),
            timeout=timeout,
        )
    except Exception as e:
        return {"ok": False, "error": str(e), "known": known, "tail": tail}
    return {
        "ok": True,
        "known": known,
        "tail": tail,
        "explanation": (reply or "").strip(),
    }


def fix_prompt(bot_name: str, known: dict | None, tail: str) -> str:
    """Text pre AI Builder: navrhni opravu s diffom."""
    reason = known.get("title") if known else tr("neznáma chyba")
    return tr(
        "Bot {name} padá. Príčina: {reason}. Uprav existujúci projekt tak, "
        "aby sa chyba neopakovala. Nič iné nemeň.\n\nKoniec logu:\n{tail}",
        name=bot_name, reason=reason, tail=(tail or "")[-2000:])
