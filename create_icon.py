"""Pomocný skript: PNG logo -> icon.ico."""

import sys
from pathlib import Path

from PIL import Image


def main(argv: list[str]) -> int:
    base = Path(__file__).resolve().parent
    src = Path(argv[1]) if len(argv) > 1 else base / "logo.png"
    out = Path(argv[2]) if len(argv) > 2 else base / "icon.ico"

    if not src.exists():
        print(f"[CHYBA] Vstupný obrázok neexistuje: {src}")
        return 1

    img = Image.open(src).convert("RGBA")
    print(f"Pôvodný obrázok: {img.size}")

    img = img.resize((256, 256), Image.LANCZOS)
    img.save(
        out,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )

    print(f"✅ Ikonka vytvorená: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
