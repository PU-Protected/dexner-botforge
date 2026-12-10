"""
Dexner BotForge - "Nahlásiť problém" priamo z aplikácie.

Zostaví telo reportu (verzie, kontext) a vytvorí ticket s priloženým
diagnostickým balíkom. Balík sa nikdy neposiela bez súhlasu používateľa.
"""

import os
import platform
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import diagnostics
import tickets
from app_config import APP_DATA_DIR, APP_NAME, APP_VERSION
from i18n import tr

MAX_DESCRIPTION = 4000
CATEGORY = "bug"


def system_summary() -> list:
    """Riadky s verziami, ktoré idú do tela reportu."""
    rows = [
        f"{APP_NAME} {APP_VERSION}",
        f"Python {platform.python_version()} ({platform.machine()})",
        f"Windows {platform.release()} / {platform.version()}",
        f"Frozen: {bool(getattr(sys, 'frozen', False))}",
        f"AppData: {APP_DATA_DIR}",
    ]
    try:
        from app_config import node_version
        rows.append(f"Node: {node_version()}")
    except Exception:
        rows.append("Node: —")
    return rows


def build_report(description: str, steps: str = "",
                 include_diagnostics: bool = True) -> tuple:
    """Vráti (predmet, telo) reportu. Prázdny popis je chyba."""
    description = (description or "").strip()
    if not description:
        raise ValueError(tr("Napíš, čo sa pokazilo."))
    description = description[:MAX_DESCRIPTION]

    first_line = description.splitlines()[0].strip()
    subject = tr("Problém: {title}", title=first_line[:70])[:120]

    parts = [
        tr("**Čo sa stalo**"),
        description,
    ]
    steps = (steps or "").strip()
    if steps:
        parts += ["", tr("**Ako to zopakovať**"), steps[:MAX_DESCRIPTION]]

    parts += ["", tr("**Prostredie**")]
    parts += [f"- {row}" for row in system_summary()]
    parts += [
        "",
        tr("**Diagnostika**"),
        tr("Priložená") if include_diagnostics else tr("Nepriložená"),
        "",
        tr("Odoslané z aplikácie {time}", time=datetime.now().strftime("%d.%m.%Y %H:%M")),
    ]
    return subject, "\n".join(parts)


def submit(description: str, email: str, steps: str = "",
           include_diagnostics: bool = True, progress=None) -> dict:
    """Vytvorí ticket a priloží diagnostiku. Vráti {'ticket', 'attachment'}."""
    def report(message):
        if progress:
            try:
                progress(message)
            except Exception:
                pass

    subject, body = build_report(description, steps, include_diagnostics)
    report(tr("Vytváram ticket…"))
    ticket_id = tickets.create_ticket(email, subject, body, category=CATEGORY)

    attached = False
    if include_diagnostics:
        report(tr("Balím diagnostiku…"))
        target = Path(tempfile.gettempdir()) / (
            "botforge-diagnostika-"
            + datetime.now().strftime("%Y%m%d-%H%M%S") + ".zip")
        try:
            diagnostics.build_bundle(str(target))
            report(tr("Nahrávam diagnostiku…"))
            reference = tickets.upload_attachment(ticket_id, target)
            tickets.add_message(ticket_id, email,
                                tr("Diagnostický balík z aplikácie."),
                                attachments=[reference])
            attached = True
        except Exception:
            # Ticket už existuje - prílohu len vynecháme.
            attached = False
        finally:
            try:
                os.unlink(target)
            except OSError:
                pass

    report(tr("Hotovo."))
    return {"ticket": ticket_id, "attachment": attached}
