"""
Dexner BotForge - ikonka v systémovej lište (pystray).

Modul sa importuje aj bez pystray (v takej verzii .exe sa tray jednoducho
nezapne). Callbacky bežia v inom vlákne, preto ich volajúci musí posielať
do Tk cez ``after``.
"""

import threading

from app_config import APP_NAME, resource_path
from i18n import tr

ICON_FILES = ("icon.ico", "icon.png", "app.ico")


def available() -> bool:
    """True, ak je pystray nainštalované."""
    try:
        import pystray  # noqa: F401
        return True
    except Exception:
        return False


def _icon_path() -> str:
    for name in ICON_FILES:
        try:
            path = resource_path(name)
        except Exception:
            continue
        import os
        if os.path.isfile(path):
            return path
    return ""


def load_image():
    """Obrázok ikony: z pribaleného .ico, inak nakreslený (bez výnimky)."""
    from PIL import Image, ImageDraw

    path = _icon_path()
    if path:
        try:
            with Image.open(path) as source:
                return source.convert("RGBA").resize((64, 64))
        except Exception:
            pass

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(10, 17, 30, 255),
                           outline=(0, 212, 255, 255), width=3)
    draw.ellipse((22, 22, 42, 42), fill=(0, 212, 255, 255))
    return image


class TrayIcon:
    """Tenká obálka nad pystray; všetko zlyhá potichu, appka musí bežať ďalej."""

    def __init__(self, on_show=None, on_start_all=None, on_stop_all=None,
                 on_quit=None, title: str | None = None):
        self.on_show = on_show
        self.on_start_all = on_start_all
        self.on_stop_all = on_stop_all
        self.on_quit = on_quit
        self.title = title or APP_NAME
        self._icon = None
        self._thread = None
        self._running = False

    def _guard(self, callback):
        def run(icon=None, item=None):
            if not callback:
                return
            try:
                callback()
            except Exception:
                pass
        return run

    def _build(self):
        import pystray

        items = [
            pystray.MenuItem(tr("Otvoriť Dexner BotForge"),
                             self._guard(self.on_show), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tr("Spustiť všetkých"),
                             self._guard(self.on_start_all)),
            pystray.MenuItem(tr("Zastaviť všetkých"),
                             self._guard(self.on_stop_all)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tr("Ukončiť"), self._guard(self.on_quit)),
        ]
        return pystray.Icon("dexner-botforge", load_image(), self.title,
                            pystray.Menu(*items))

    def start(self) -> bool:
        """Zapne ikonu; vráti False, ak pystray chýba alebo zlyhá."""
        if self._running:
            return True
        if not available():
            return False
        try:
            self._icon = self._build()
            self._thread = threading.Thread(target=self._icon.run,
                                            name="botforge-tray", daemon=True)
            self._thread.start()
            self._running = True
            return True
        except Exception:
            self._icon = None
            self._running = False
            return False

    def stop(self) -> None:
        self._running = False
        icon, self._icon = self._icon, None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass

    def notify(self, message: str, title: str | None = None) -> None:
        """Bublinová notifikácia (Windows 10+)."""
        if not self._running or self._icon is None:
            return
        try:
            self._icon.notify(str(message), title or self.title)
        except Exception:
            pass

    @property
    def running(self) -> bool:
        return self._running
