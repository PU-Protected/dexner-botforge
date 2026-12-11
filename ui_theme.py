"""
Dexner BotForge - shared visual language.

One palette, one set of helpers. Import this from every window so the
login, main app and updater look like the same product.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

import customtkinter as ctk

from app_config import resource_path

try:
    from theme_fallback import BLUE_THEME
except Exception:      # pragma: no cover - fallback must never break import
    BLUE_THEME = {}

# ---------- PALETTE ----------
BG_DARK = "#070b13"
BG_PANEL = "#0a111e"
BG_CARD = "#101a2b"
BG_CARD_HOVER = "#152138"
BG_INPUT = "#0b1322"

BORDER = "#22314d"
BORDER_SOFT = "#19253b"

ACCENT = "#00d4ff"
ACCENT_HOVER = "#35bef0"
ACCENT_SOFT = "#0c2f42"

TEXT_MAIN = "#e9f2ff"
TEXT_DIM = "#8b9dbb"
TEXT_FAINT = "#5d6f8d"

SUCCESS_GREEN = "#2ed573"
SUCCESS_HOVER = "#26b562"
SUCCESS_SOFT = "#0f3325"

ERROR_RED = "#ff5f6d"
ERROR_HOVER = "#e04b59"

WARNING = "#feca57"
OWNER = "#feca57"

# Nebezpečné akcie (mazanie) a výstražné boxy majú vlastné plochy, aby
# fungovali aj v svetlej téme.
DANGER_BG = "#3a1420"
DANGER_HOVER = "#4a1a28"
DANGER_BORDER = "#5a2333"

WARNING_BG = "#2a2008"
WARNING_BORDER = "#4a3a12"
WARNING_HOVER = "#e0b040"

ON_ACCENT = "#04121a"
ON_SUCCESS = "#062014"
ON_ERROR = "#ffffff"

# ---------- PALLETES ----------
# Každá téma je kompletný súbor farieb; prepnutie mení celé okno.
# Kľúče sú rovnaké ako názvy konštánt vyššie.
PALETTES = {
    "cyan": {
        "label": "Dexner Cyan",
        "appearance": "dark",
        "BG_DARK": "#070b13", "BG_PANEL": "#0a111e",
        "BG_CARD": "#101a2b", "BG_CARD_HOVER": "#152138",
        "BG_INPUT": "#0b1322", "BORDER": "#22314d",
        "BORDER_SOFT": "#19253b", "ACCENT": "#00d4ff",
        "ACCENT_HOVER": "#35bef0", "ACCENT_SOFT": "#0c2f42",
        "TEXT_MAIN": "#e9f2ff", "TEXT_DIM": "#8b9dbb",
        "TEXT_FAINT": "#5d6f8d", "SUCCESS_GREEN": "#2ed573",
        "SUCCESS_HOVER": "#26b562", "SUCCESS_SOFT": "#0f3325",
        "ERROR_RED": "#ff5f6d", "ERROR_HOVER": "#e04b59",
        "WARNING": "#feca57", "OWNER": "#feca57",
        "DANGER_BG": "#3a1420", "DANGER_HOVER": "#4a1a28",
        "DANGER_BORDER": "#5a2333", "WARNING_BG": "#2a2008",
        "WARNING_BORDER": "#4a3a12", "WARNING_HOVER": "#e0b040",
        "ON_ACCENT": "#04121a", "ON_SUCCESS": "#062014",
        "ON_ERROR": "#ffffff",
    },
    "midnight": {
        "label": "Polnočná",
        "appearance": "dark",
        "BG_DARK": "#000000", "BG_PANEL": "#060607",
        "BG_CARD": "#0e0e11", "BG_CARD_HOVER": "#17171c",
        "BG_INPUT": "#08080a", "BORDER": "#26262e",
        "BORDER_SOFT": "#191920", "ACCENT": "#9db4ff",
        "ACCENT_HOVER": "#b9c9ff", "ACCENT_SOFT": "#171a2b",
        "TEXT_MAIN": "#f1f2f6", "TEXT_DIM": "#9a9cae",
        "TEXT_FAINT": "#64667a", "SUCCESS_GREEN": "#3ddc84",
        "SUCCESS_HOVER": "#2bc271", "SUCCESS_SOFT": "#0f2a1d",
        "ERROR_RED": "#ff6b78", "ERROR_HOVER": "#e4535f",
        "WARNING": "#ffd166", "OWNER": "#ffd166",
        "DANGER_BG": "#2a0f18", "DANGER_HOVER": "#38141f",
        "DANGER_BORDER": "#4a1c29", "WARNING_BG": "#241c08",
        "WARNING_BORDER": "#453612", "WARNING_HOVER": "#e6bc52",
        "ON_ACCENT": "#08080a", "ON_SUCCESS": "#04200f",
        "ON_ERROR": "#ffffff",
    },
    "light": {
        "label": "Svetlá",
        "appearance": "light",
        "BG_DARK": "#f2f5fb", "BG_PANEL": "#ffffff",
        "BG_CARD": "#ffffff", "BG_CARD_HOVER": "#eaf0fa",
        "BG_INPUT": "#eef2f9", "BORDER": "#ccd6e6",
        "BORDER_SOFT": "#e1e8f3", "ACCENT": "#0b63ff",
        "ACCENT_HOVER": "#2f7bff", "ACCENT_SOFT": "#e2ecff",
        "TEXT_MAIN": "#101828", "TEXT_DIM": "#4d5d75",
        "TEXT_FAINT": "#7d8ba1", "SUCCESS_GREEN": "#0f8a4d",
        "SUCCESS_HOVER": "#0b723e", "SUCCESS_SOFT": "#e0f6e9",
        "ERROR_RED": "#d92d43", "ERROR_HOVER": "#b82538",
        "WARNING": "#b26a00", "OWNER": "#b26a00",
        "DANGER_BG": "#fde7ea", "DANGER_HOVER": "#fbd5da",
        "DANGER_BORDER": "#f3b7c0", "WARNING_BG": "#fff5e0",
        "WARNING_BORDER": "#f2dfb4", "WARNING_HOVER": "#965a00",
        "ON_ACCENT": "#ffffff", "ON_SUCCESS": "#ffffff",
        "ON_ERROR": "#ffffff",
    },
    "crimson": {
        "label": "Karmínová",
        "appearance": "dark",
        "BG_DARK": "#0c0608", "BG_PANEL": "#140a0e",
        "BG_CARD": "#1d1015", "BG_CARD_HOVER": "#2a161d",
        "BG_INPUT": "#170c11", "BORDER": "#3d1f28",
        "BORDER_SOFT": "#2b161d", "ACCENT": "#ff4d6d",
        "ACCENT_HOVER": "#ff7088", "ACCENT_SOFT": "#3a1220",
        "TEXT_MAIN": "#ffeef2", "TEXT_DIM": "#d3a2ad",
        "TEXT_FAINT": "#956b76", "SUCCESS_GREEN": "#2ed573",
        "SUCCESS_HOVER": "#26b562", "SUCCESS_SOFT": "#0f3325",
        "ERROR_RED": "#ff8a75", "ERROR_HOVER": "#ee6f59",
        "WARNING": "#ffc857", "OWNER": "#ffc857",
        "DANGER_BG": "#3a1119", "DANGER_HOVER": "#4c1722",
        "DANGER_BORDER": "#5f1f2c", "WARNING_BG": "#2a2008",
        "WARNING_BORDER": "#4a3a12", "WARNING_HOVER": "#e6b04a",
        "ON_ACCENT": "#24030a", "ON_SUCCESS": "#062014",
        "ON_ERROR": "#ffffff",
    },
    "emerald": {
        "label": "Smaragdová",
        "appearance": "dark",
        "BG_DARK": "#04100c", "BG_PANEL": "#071a14",
        "BG_CARD": "#0b241b", "BG_CARD_HOVER": "#103328",
        "BG_INPUT": "#081b14", "BORDER": "#1b4435",
        "BORDER_SOFT": "#133327", "ACCENT": "#2ee6a8",
        "ACCENT_HOVER": "#5cf0c0", "ACCENT_SOFT": "#0b3a2c",
        "TEXT_MAIN": "#e6fff5", "TEXT_DIM": "#93bdb0",
        "TEXT_FAINT": "#64887d", "SUCCESS_GREEN": "#3ddc84",
        "SUCCESS_HOVER": "#2bc271", "SUCCESS_SOFT": "#0f3325",
        "ERROR_RED": "#ff6b6b", "ERROR_HOVER": "#e05555",
        "WARNING": "#ffd166", "OWNER": "#ffd166",
        "DANGER_BG": "#2e1215", "DANGER_HOVER": "#3d181c",
        "DANGER_BORDER": "#4f1f25", "WARNING_BG": "#23200c",
        "WARNING_BORDER": "#43401a", "WARNING_HOVER": "#e6bc52",
        "ON_ACCENT": "#032018", "ON_SUCCESS": "#04200f",
        "ON_ERROR": "#ffffff",
    },
    "violet": {
        "label": "Fialová",
        "appearance": "dark",
        "BG_DARK": "#0a0713", "BG_PANEL": "#110c1d",
        "BG_CARD": "#191128", "BG_CARD_HOVER": "#221733",
        "BG_INPUT": "#120d1f", "BORDER": "#2f2248",
        "BORDER_SOFT": "#241a38", "ACCENT": "#b388ff",
        "ACCENT_HOVER": "#c9a8ff", "ACCENT_SOFT": "#2a1f42",
        "TEXT_MAIN": "#f1ebff", "TEXT_DIM": "#ab9dc9",
        "TEXT_FAINT": "#7a6d96", "SUCCESS_GREEN": "#3ddc84",
        "SUCCESS_HOVER": "#2bc271", "SUCCESS_SOFT": "#0f2f22",
        "ERROR_RED": "#ff6b8a", "ERROR_HOVER": "#e4577a",
        "WARNING": "#ffd166", "OWNER": "#ffd166",
        "DANGER_BG": "#2c1025", "DANGER_HOVER": "#3b1631",
        "DANGER_BORDER": "#4d1d40", "WARNING_BG": "#241f0a",
        "WARNING_BORDER": "#443a15", "WARNING_HOVER": "#e6bc52",
        "ON_ACCENT": "#150a24", "ON_SUCCESS": "#04200f",
        "ON_ERROR": "#ffffff",
    },
}

THEME_NAMES = tuple(PALETTES)
DEFAULT_THEME = "cyan"
_COLOR_NAMES = tuple(name for name in PALETTES[DEFAULT_THEME]
                     if name.isupper())

_current_theme = DEFAULT_THEME


def current_theme():
    return _current_theme


def theme_label(theme):
    return PALETTES.get(theme, PALETTES[DEFAULT_THEME])["label"]


def palette(theme=None):
    return PALETTES.get(theme or _current_theme,
                        PALETTES[DEFAULT_THEME])


def _saved_theme():
    """Téma z settings.json; poškodený súbor nesmie zhodiť štart."""
    try:
        from app_config import get_setting
        saved = get_setting("ui_theme", DEFAULT_THEME)
    except Exception:
        return DEFAULT_THEME
    return saved if saved in PALETTES else DEFAULT_THEME


def apply_palette(theme, save=False):
    """Prepne paletu (a vzhľad widgetov) na danú tému."""
    global _current_theme
    key = theme if theme in PALETTES else DEFAULT_THEME
    _current_theme = key
    colors = PALETTES[key]
    for name in _COLOR_NAMES:
        globals()[name] = colors[name]
    try:
        ctk.set_appearance_mode(colors["appearance"])
    except Exception:
        pass
    if save:
        try:
            from app_config import save_setting
            save_setting("ui_theme", key)
        except Exception:
            pass
    return key

# Pri importe sa hneď použije uložená téma, aby každý modul dostal farby.
apply_palette(_saved_theme())


# ---------- TYPE ----------
FONT = "Segoe UI"
MONO = "Consolas"

RADIUS = 14
RADIUS_SM = 10

ANIMATIONS_ENABLED = True


# ---------- DPI ----------
def saved_scaling() -> int:
    # Uložené škálovanie rozhrania v percentách (100/125/150).
    try:
        from app_config import get_setting
        value = int(get_setting("ui_scale", 100) or 100)
    except Exception:
        return 100
    return max(80, min(200, value))


def apply_scaling(percent, save=False) -> int:
    # Nastaví veľkosť widgetov (DPI); musí sa volať pred stavbou okna.
    try:
        value = int(str(percent).replace("%", "").strip())
    except (TypeError, ValueError):
        value = 100
    value = max(80, min(200, value))
    try:
        ctk.set_widget_scaling(value / 100.0)
    except Exception:
        pass
    if save:
        try:
            from app_config import save_setting
            save_setting("ui_scale", value)
        except Exception:
            pass
    return value


# ---------- PRETHEME OTVORENÝCH DIALÓGOV ----------
COLOR_OPTIONS = (
    "fg_color", "bg_color", "border_color", "text_color", "hover_color",
    "button_color", "button_hover_color", "progress_color",
    "placeholder_text_color", "dropdown_fg_color", "dropdown_hover_color",
    "dropdown_text_color", "selected_color", "selected_hover_color",
    "unselected_color", "unselected_hover_color", "checkmark_color",
    "scrollbar_button_color", "scrollbar_button_hover_color",
    "bg", "fg",
)


def palette_snapshot() -> dict:
    # Aktuálne farby palety ako slovník (porovnanie pred/po zmene témy).
    return {name: globals().get(name) for name in _COLOR_NAMES}


def _recolor_widget(widget, mapping) -> int:
    changed = 0
    for option in COLOR_OPTIONS:
        try:
            value = widget.cget(option)
        except Exception:
            continue
        if not isinstance(value, str):
            continue
        replacement = mapping.get(value.lower())
        if not replacement:
            continue
        try:
            widget.configure(**{option: replacement})
            changed += 1
        except Exception:
            pass
    return changed


def retheme_dialogs(root, before, after) -> int:
    # Prefarbí otvorené Toplevel dialógy zo starej palety na novú.
    mapping = {}
    for name, new in (after or {}).items():
        old = (before or {}).get(name)
        if old and new and str(old).lower() != str(new).lower():
            mapping[str(old).lower()] = new
    if not mapping:
        return 0

    changed = 0
    try:
        dialogs = [w for w in root.winfo_children()
                   if isinstance(w, ctk.CTkToplevel)]
    except Exception:
        return 0
    for dialog in dialogs:
        stack = [dialog]
        while stack:
            widget = stack.pop()
            try:
                stack.extend(widget.winfo_children())
            except Exception:
                continue
            changed += _recolor_widget(widget, mapping)
    return changed


def set_animations(enabled):
    """Zapne/vypne fade, slide a progress animácie."""
    global ANIMATIONS_ENABLED
    ANIMATIONS_ENABLED = bool(enabled)


def animations_enabled():
    return ANIMATIONS_ENABLED


def font(size=12, weight="normal"):
    return (FONT, size, weight)


def mono(size=11, weight="normal"):
    return (MONO, size, weight)


def _theme_manager():
    """Vráti CustomTkinter ThemeManager naprieč verziami (alebo None)."""
    try:
        from customtkinter.windows.widgets.theme.theme_manager import ThemeManager
        return ThemeManager
    except Exception:
        pass
    try:
        from customtkinter.windows.widgets.theme import ThemeManager
        return ThemeManager
    except Exception:
        return None


def _write_embedded_theme() -> str:
    """Zapíše vstavanú tému do tempu, aby ju CustomTkinter vedel načítať."""
    if not BLUE_THEME:
        return ""
    try:
        path = Path(tempfile.gettempdir()) / "botforge_fallback_theme.json"
        if not path.exists() or path.stat().st_size == 0:
            path.write_text(json.dumps(BLUE_THEME), encoding="utf-8")
        return str(path)
    except Exception:
        return ""


def _install_embedded_theme() -> bool:
    """Posledná záchrana: nastaví ThemeManager.theme priamo z vstavanej témy."""
    if not BLUE_THEME:
        return False
    manager = _theme_manager()
    if manager is None:
        return False
    try:
        data = json.loads(json.dumps(BLUE_THEME))
        for key, value in list(data.items()):
            if isinstance(value, dict) and "macOS" in value:
                if sys.platform == "darwin":
                    data[key] = value["macOS"]
                elif sys.platform.startswith("win"):
                    data[key] = value["Windows"]
                else:
                    data[key] = value["Linux"]
        if "CTkCheckbox" in data:
            data["CTkCheckBox"] = data.pop("CTkCheckbox")
        if "CTkRadiobutton" in data:
            data["CTkRadioButton"] = data.pop("CTkRadiobutton")
        if "CTkLabel" in data:
            data["CTkLabel"].setdefault("border_width", 0)
            data["CTkLabel"].setdefault("border_color", ["black", "white"])
        manager.theme = data
        manager._currently_loaded_theme = None
        return True
    except Exception:
        return False


def _theme_candidates():
    """Postupne: vstavané témy, pribalené kópie, vstavaná záložná téma."""
    yield "dark-blue"
    yield "blue"
    try:
        yield resource_path("assets/themes/dark-blue.json")
        yield resource_path("assets/themes/blue.json")
    except Exception:
        pass
    embedded = _write_embedded_theme()
    if embedded:
        yield embedded


def apply_theme():
    """Nastaví tému; chýbajúci JSON nikdy nesmie zhodiť štart aplikácie."""
    try:
        ctk.set_appearance_mode(palette()["appearance"])
    except Exception:
        pass
    for candidate in _theme_candidates():
        try:
            ctk.set_default_color_theme(candidate)
            return
        except Exception:
            continue
    _install_embedded_theme()


def center_window(window, width, height, parent=None):
    """Center a window on screen, or over its parent."""
    window.update_idletasks()
    if parent is not None:
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        except Exception:
            x = (window.winfo_screenwidth() - width) // 2
            y = (window.winfo_screenheight() - height) // 2
    else:
        x = (window.winfo_screenwidth() - width) // 2
        y = (window.winfo_screenheight() - height) // 2
    x = max(0, x)
    y = max(0, y)
    window.geometry(f"{width}x{height}+{x}+{y}")


def card(parent, **kwargs):
    """A surface card with the standard border and radius."""
    options = dict(fg_color=BG_CARD, corner_radius=RADIUS,
                   border_width=1, border_color=BORDER_SOFT)
    options.update(kwargs)
    return ctk.CTkFrame(parent, **options)


def show_splash(parent, title="Dexner BotForge", text="Načítavam…"):
    """Small window that is shown while a big window draws its widgets.

    Uses plain tkinter widgets so that it is drawn at once and is visible
    before the heavy CustomTkinter window is ready.
    """
    if os.getenv("BOTFORGE_NO_SPLASH"):
        return None
    try:
        import tkinter as tk
        win = tk.Toplevel(parent)
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg=BG_PANEL)

        width, height = 360, 118
        x = (win.winfo_screenwidth() - width) // 2
        y = (win.winfo_screenheight() - height) // 2
        win.geometry(f"{width}x{height}+{x}+{y}")

        tk.Frame(win, bg=ACCENT, height=3).pack(fill="x")
        box = tk.Frame(win, bg=BG_PANEL)
        box.pack(fill="both", expand=True, padx=22, pady=16)
        tk.Label(box, text=f"⚡  {title}", bg=BG_PANEL, fg=TEXT_MAIN,
                 font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(box, text=text, bg=BG_PANEL, fg=TEXT_DIM,
                 font=("Segoe UI", 10), anchor="w").pack(fill="x",
                                                           pady=(6, 0))

        win.deiconify()
        win.update_idletasks()
        return win
    except Exception:
        try:
            win.destroy()
        except Exception:
            pass
        return None


def fade_in(window, duration=200):
    """Show a window only after all widgets are drawn.

    Priehľadný prechod prekresľuje pri každom kroku všetky CustomTkinter
    widgety. Na Windows to spôsobí, že sa okno ukazuje po častiach.
    Preto sa okno najprv celé vykreslí a potom sa ukáže naraz.
    Počas kreslenia je vidieť malé okno s nápisom Načítavam…
    """
    try:
        window.attributes("-alpha", 1.0)
    except Exception:
        pass

    # Vykresli widgety ešte pred zobrazením okna.
    for _ in range(2):
        try:
            window.update_idletasks()
        except Exception:
            break

    try:
        window.deiconify()
    except Exception:
        return

    try:
        window.update_idletasks()
    except Exception:
        pass

    # Malé okno už nie je potrebné.
    splash = getattr(window, "_splash", None)
    if splash is not None:
        try:
            splash.destroy()
        except Exception:
            pass
        try:
            window._splash = None
        except Exception:
            pass


def animate_progress(bar, target, duration=280):
    """Ease a progress bar towards target; a newer call cancels the old one."""
    target = max(0.0, min(1.0, float(target)))
    if not ANIMATIONS_ENABLED:
        try:
            bar.set(target)
        except Exception:
            pass
        return

    try:
        start = float(bar.get())
    except Exception:
        start = target

    steps = max(1, duration // 16)
    seq = getattr(bar, "_anim_seq", 0) + 1
    bar._anim_seq = seq

    def step(i=0):
        if getattr(bar, "_anim_seq", 0) != seq:
            return
        try:
            bar.set(start + (target - start) * (i / steps))
            if i < steps:
                bar.after(16, lambda: step(i + 1))
            else:
                bar.set(target)
        except Exception:
            pass

    step(0)


# ---------- TOUCHPAD / SMOOTH SCROLL ----------

def _scroll_ancestor(widget, cls):
    while widget is not None:
        if isinstance(widget, cls):
            return widget
        widget = getattr(widget, "master", None)
    return None


def _add_wheel(widget, amount):
    total = getattr(widget, "_d3_wheel", 0.0) + amount
    steps = int(total)
    setattr(widget, "_d3_wheel", total - steps)
    return steps


def _handle_wheel(event):
    """Scroll the area under the pointer. Works for mouse wheels and touchpads."""
    widget = getattr(event, "widget", None)
    if widget is None:
        return

    delta = getattr(event, "delta", 0) or 0
    if getattr(event, "num", None) == 4:
        delta = 120
    elif getattr(event, "num", None) == 5:
        delta = -120
    if not delta:
        return

    horizontal = bool(getattr(event, "state", 0) & 0x0001)

    # Text areas: console, bot logs, AI chat, release notes.
    box = _scroll_ancestor(widget, ctk.CTkTextbox)
    if box is not None:
        inner = getattr(box, "_textbox", None)
        if inner is None:
            return "break"
        steps = _add_wheel(box, delta / 120 * 3)
        if steps:
            try:
                inner.yview_scroll(-steps, "units")
            except Exception:
                pass
        return "break"

    # The scrollbar handles itself.
    if _scroll_ancestor(widget, ctk.CTkScrollbar) is not None:
        return

    frame = _scroll_ancestor(widget, ctk.CTkScrollableFrame)
    if frame is None:
        return
    canvas = getattr(frame, "_parent_canvas", None)
    if canvas is None:
        return

    if sys.platform.startswith("win"):
        pixels = delta / 120 * 60         # 60 px per wheel notch, smooth on touchpads
        unit = "units"                     # yscrollincrement=1 on Windows
    elif sys.platform == "darwin":
        pixels = delta * 2
        unit = "units"
    else:
        pixels = delta / 120 * 90
        unit = "units"

    steps = _add_wheel(canvas, pixels)
    if not steps:
        return
    try:
        if horizontal and canvas.xview() != (0.0, 1.0):
            canvas.xview_scroll(-steps, unit)
        elif canvas.yview() != (0.0, 1.0):
            canvas.yview_scroll(-steps, unit)
    except Exception:
        pass


def enable_touchpad_scroll(root):
    """Enable wheel + two-finger touchpad scrolling across the whole app."""
    tk = getattr(root, "tk", None)
    if tk is None or getattr(tk, "_d3_touchpad_scroll", False):
        return
    try:
        tk._d3_touchpad_scroll = True
    except Exception:
        pass

    # CustomTkinter divides the wheel delta by 6, which kills the small
    # deltas precision touchpads send. Our handler replaces it.
    try:
        ctk.CTkScrollableFrame._check_if_valid_scroll = (
            lambda self, widget: False)
    except Exception:
        pass

    for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        try:
            root.bind_all(sequence, _handle_wheel, add="+")
        except Exception:
            pass


def page_header(parent, title, subtitle, icon=None, action=None):
    """
    Standard page header: icon + title, subtitle underneath and an
    optional right-side action built by `action(parent)`.
    """
    wrap = ctk.CTkFrame(parent, fg_color="transparent")
    wrap.pack(fill="x", padx=32, pady=(28, 18))

    left = ctk.CTkFrame(wrap, fg_color="transparent")
    left.pack(side="left", fill="x", expand=True)

    row = ctk.CTkFrame(left, fg_color="transparent")
    row.pack(anchor="w", fill="x")

    if icon:
        ctk.CTkLabel(row, text=icon, font=font(19),
                     text_color=ACCENT).pack(side="left", padx=(0, 10))

    ctk.CTkLabel(row, text=title, font=font(24, "bold"),
                 text_color=TEXT_MAIN).pack(side="left")

    ctk.CTkLabel(left, text=subtitle, font=font(12), text_color=TEXT_DIM,
                 anchor="w", justify="left").pack(anchor="w", pady=(4, 0))

    if action:
        action(wrap)
    return wrap
