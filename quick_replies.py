"""Rýchle odpovede pre tickety.

Uložené v ``settings.json`` pod kľúčom ``quick_replies``:
``[{'title': '...', 'text': '...'}, ...]``. Text sa vkladá do odpovede
jedným kliknutím.
"""

from app_config import get_setting, save_setting
from i18n import tr

SETTING = "quick_replies"
MAX_ITEMS = 20
MAX_TEXT = 1500


def _clean(items) -> list:
    rows = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()[:MAX_TEXT]
        if not text:
            continue
        title = str(item.get("title") or "").strip()[:60]
        rows.append({"title": title or text.splitlines()[0][:60],
                     "text": text})
        if len(rows) >= MAX_ITEMS:
            break
    return rows


def load() -> list:
    try:
        return _clean(get_setting(SETTING, []))
    except Exception:
        return []


def save(items) -> list:
    rows = _clean(items)
    try:
        save_setting(SETTING, rows)
    except Exception:
        pass
    return rows


def add(title: str, text: str) -> list:
    text = str(text or "").strip()
    if not text:
        raise ValueError(tr("Napíš správu."))
    rows = load()
    title = str(title or "").strip() or text.splitlines()[0][:60]
    rows.insert(0, {"title": title[:60], "text": text[:MAX_TEXT]})
    return save(rows[:MAX_ITEMS])


def remove(index: int) -> list:
    rows = load()
    if 0 <= int(index) < len(rows):
        rows.pop(int(index))
    return save(rows)
