"""Vytvorí obrázok k GitHub release (karta s verziou a zoznamom noviniek).

Použitie:
    python tools/release_card.py --version v1.8.0 --date "DEC 9, 2026" \
        --subtitle "Delta updates · Module library · Version history · Cloud backup" \
        --chip "Delta updates" --chip "Signed manifest" --out release-1.8.0.png
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BG = (7, 14, 24)
CARD = (13, 22, 35)
CARD_LINE = (30, 58, 79)
CYAN = (34, 211, 238)
CYAN_DARK = (14, 165, 233)
WHITE = (244, 248, 252)
MUTED = (139, 160, 178)
GREEN = (52, 211, 153)

FONT_DIR = Path(r"C:\Windows\Fonts")
SCALE = 2   # kreslíme 2x a zmenšíme, aby boli hrany hladké


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in (name, "segoeui.ttf"):
        path = FONT_DIR / candidate
        if path.exists():
            return ImageFont.truetype(str(path), size * SCALE)
    return ImageFont.load_default()


def rounded(draw: ImageDraw.ImageDraw, box, radius, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = [v * SCALE for v in box]
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius * SCALE, fill=fill,
                           outline=outline, width=width * SCALE)


def text_width(draw, text, use_font) -> int:
    return int(draw.textlength(text, font=use_font))


def spaced_text(draw, xy, text, use_font, fill, spacing: int):
    """Nakreslí text s medzerami medzi znakmi (ako v logu)."""
    x, y = xy[0] * SCALE, xy[1] * SCALE
    for char in text:
        draw.text((x, y), char, font=use_font, fill=fill)
        x += text_width(draw, char, use_font) + spacing * SCALE


def build(version: str, date: str, subtitle: str, chips: list[str],
          out_path: Path, repo: str = "PU-PROTECTED / DEXNER-BOTFORGE") -> Path:
    width, height = 1280, 640
    image = Image.new("RGB", (width * SCALE, height * SCALE), BG)
    draw = ImageDraw.Draw(image)

    # jemná mriežka
    for x in range(0, width, 40):
        draw.line([(x * SCALE, 0), (x * SCALE, height * SCALE)],
                  fill=(12, 22, 34), width=SCALE)
    for y in range(0, height, 40):
        draw.line([(0, y * SCALE), (width * SCALE, y * SCALE)],
                  fill=(12, 22, 34), width=SCALE)

    # ľavé cyan svetlo
    for i in range(28):
        alpha = 46 - i
        if alpha <= 0:
            continue
        draw.rectangle([i * SCALE, 0, (i + 1) * SCALE, height * SCALE],
                       fill=(9 + alpha // 3, 40 + alpha, 56 + alpha))

    rounded(draw, (24, 24, width - 24, height - 24), 18, fill=CARD,
            outline=CARD_LINE, width=1)

    # logo
    logo_box = (76, 96, 148, 168)
    rounded(draw, logo_box, 17, fill=CYAN)

    logo_font = font("seguisb.ttf", 30)
    logo_text_w = text_width(draw, "DB", logo_font) // SCALE
    draw.text(((112 - logo_text_w // 2) * SCALE, 113 * SCALE),
              "DB", font=logo_font, fill=(8, 20, 30))

    head_font = font("seguisb.ttf", 27)
    spaced_text(draw, (172, 118), "DEXNER BOTFORGE", head_font, WHITE, 6)

    # pill RELEASED
    pill_font = font("segoeui.ttf", 15)
    pill_text = "RELEASED"
    pill_w = text_width(draw, pill_text, pill_font) // SCALE
    rounded(draw, (76, 196, 76 + pill_w + 52, 232), 18, outline=CARD_LINE)
    draw.ellipse([92 * SCALE, 210 * SCALE, 100 * SCALE, 218 * SCALE], fill=GREEN)
    spaced_text(draw, (112, 203), pill_text, pill_font, (160, 174, 188), 3)

    # verzia
    version_font = font("seguisb.ttf", 108)
    major, _, rest = version.lstrip("vV").partition(".")
    major_text = f"v{major}."
    draw.text((76 * SCALE, 250 * SCALE), major_text, font=version_font, fill=WHITE)
    draw.text((76 * SCALE + text_width(draw, major_text, version_font), 250 * SCALE),
              rest, font=version_font, fill=CYAN)

    sub_font = font("segoeuil.ttf", 29)
    draw.text((80 * SCALE, 402 * SCALE), subtitle, font=sub_font, fill=(168, 186, 202))

    # chips
    chip_font = font("segoeui.ttf", 16)
    x = 80
    y = 452
    for chip in chips:
        w = text_width(draw, chip, chip_font) // SCALE + 34
        if x + w > width - 80:
            x = 80
            y += 46
        rounded(draw, (x, y, x + w, y + 36), 12, outline=(38, 68, 92))
        draw.text(((x + 17) * SCALE, (y + 9) * SCALE), chip, font=chip_font,
                  fill=(206, 222, 236))
        x += w + 14

    # pätička
    foot_font = font("segoeui.ttf", 15)
    spaced_text(draw, (80, 578), "WINDOWS X64  ·  PORTABLE .EXE", foot_font, MUTED, 3)
    right = f"{date}   ·   {repo}"
    spaced_text(draw, (width - 80 - text_width(draw, right, foot_font) // SCALE - 6 * len(right),
                       578), right, foot_font, MUTED, 3)

    image = image.resize((width, height), Image.LANCZOS)
    out_path = Path(out_path)
    image.save(out_path)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Karta k GitHub release")
    parser.add_argument("--version", required=True)
    parser.add_argument("--date", default="")
    parser.add_argument("--subtitle", default="")
    parser.add_argument("--chip", action="append", default=[])
    parser.add_argument("--repo", default="PU-PROTECTED / DEXNER-BOTFORGE")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    path = build(args.version, args.date, args.subtitle, args.chip,
                 Path(args.out), args.repo)
    print(f"OK {path} ({path.stat().st_size} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
