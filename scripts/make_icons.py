"""Parsel AI favicon/PWA ikonlarını üretir. Tek seferlik script."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"
ORANGE = "#ff5b48"
DARK = "#0a1322"


def font_for(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/noto/NotoSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_icon(size: int, rounded: bool = True) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    radius = int(size * 0.25) if rounded else 0
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=ORANGE)
    font = font_for(int(size * 0.61))
    # Dikey optik denge: P harfini kutuya elle ortala.
    box = draw.textbbox((0, 0), "P", font=font)
    x = (size - (box[2] - box[0])) / 2 - box[0]
    y = (size - (box[3] - box[1])) / 2 - box[1] - size * 0.015
    draw.text((x, y), "P", font=font, fill=DARK)
    return image


def main() -> None:
    STATIC.mkdir(parents=True, exist_ok=True)
    for size, name in ((32, "favicon-32.png"), (192, "icon-192.png"), (512, "icon-512.png")):
        draw_icon(size).save(STATIC / name, "PNG", optimize=True)
    # Apple touch icon: köşe yuvarlatma yok, tam turuncu zemin.
    draw_icon(180, rounded=False).save(STATIC / "apple-touch-icon.png", "PNG", optimize=True)
    # Çoklu ICO: 16, 32, 48.
    ico = draw_icon(48)
    ico.save(STATIC / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    print("İkonlar üretildi:", STATIC)


if __name__ == "__main__":
    main()
