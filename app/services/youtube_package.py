from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

PACKAGE_FILES = ("youtube_title.txt", "youtube_description.txt", "cover.jpg")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
WHITE = (255, 255, 255, 255)
MUTED = (190, 205, 225, 255)
ACCENT = (117, 230, 218, 255)
DARK = (5, 13, 26)


def _font(size: int):
    try:
        return ImageFont.truetype(FONT, size)
    except Exception:
        return ImageFont.load_default()


def _area(value: Any) -> str:
    try:
        text = f"{float(value):,.2f}"
        return text.replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return str(value or "").strip()


def _title(data: dict[str, Any]) -> str:
    parcel = data.get("parcel") or {}
    parts = [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")]
    location = " / ".join(str(item).strip() for item in parts if str(item or "").strip())
    ada_parsel = ""
    if parcel.get("ada") or parcel.get("parsel"):
        ada_parsel = f"Ada {parcel.get('ada') or '—'} / Parsel {parcel.get('parsel') or '—'}"
    title = " · ".join(item for item in (location, ada_parsel) if item)
    return f"{title} | Parsel AI" if title else "Parsel AI"


_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _hashtag(value: Any) -> str:
    token = re.sub(r"[^0-9A-Za-z]+", "", str(value or "").translate(_TR))
    return f"#{token}" if token else ""


def hashtags(data: dict[str, Any]) -> list[str]:
    parcel = data.get("parcel") or {}
    tokens = ["#Shorts", "#ParselAI", "#Gayrimenkul"]
    for key in ("il", "ilce", "mahalle"):
        token = _hashtag(parcel.get(key))
        if token:
            tokens.append(token)
    if parcel.get("ada"):
        tokens.append(_hashtag(f"Ada{parcel.get('ada')}") )
    if parcel.get("parsel"):
        tokens.append(_hashtag(f"Parsel{parcel.get('parsel')}"))
    result = []
    for token in tokens:
        if token and token not in result:
            result.append(token)
    return result[:12]


def tags(data: dict[str, Any]) -> list[str]:
    parcel = data.get("parcel") or {}
    values = ["Parsel AI", "gayrimenkul", "arsa", "parsel", "ada parsel"]
    for key in ("il", "ilce", "mahalle"):
        value = str(parcel.get(key) or "").strip()
        if value:
            values.append(value)
    if parcel.get("ada") or parcel.get("parsel"):
        values.append(f"{parcel.get('ada') or ''}/{parcel.get('parsel') or ''}".strip("/"))
    return values[:15]


def _description(data: dict[str, Any], brand: dict[str, Any] | None = None) -> str:
    parcel = data.get("parcel") or {}
    zoning = data.get("zoning") or data.get("keos") or {}
    plan = (zoning.get("plan") or [{}])[0] if zoning.get("plan") else {}
    lines = []
    title = _title(data).removesuffix(" | Parsel AI")
    if title:
        lines.extend([title, ""])
    lines.append("TKGM kaydı:")
    if parcel.get("alan_text") or parcel.get("alan") is not None:
        lines.append(f"- TKGM alanı: {parcel.get('alan_text') or _area(parcel.get('alan'))} m²")
    if parcel.get("nitelik"):
        lines.append(f"- Nitelik: {parcel.get('nitelik')}")
    if parcel.get("pafta"):
        lines.append(f"- Pafta: {parcel.get('pafta')}")
    if parcel.get("mevkii"):
        lines.append(f"- Mevkii: {parcel.get('mevkii')}")
    lines.append("")
    lines.append("Belediye imar kaydı:")
    if zoning.get("status") == "found" or plan.get("label"):
        if zoning.get("source"):
            lines.append(f"- Kaynak: {zoning.get('source')}")
        if plan.get("label"):
            lines.append(f"- Plan fonksiyonu: {plan.get('label')}")
        zoning_area = (zoning.get("parcel") or {}).get("alan_m2")
        if zoning_area is not None:
            lines.append(f"- Belediye imar kaydı alanı: {_area(zoning_area)} m²")
        if plan.get("max_floors"):
            lines.append(f"- Maksimum kat: {plan.get('max_floors')}")
        if zoning.get("taks") is not None:
            lines.append(f"- TAKS: {zoning.get('taks')}")
        if zoning.get("kaks") is not None:
            lines.append(f"- KAKS: {zoning.get('kaks')}")
    else:
        lines.append("- Bu sorgu için doğrulanmış belediye imar kaydı bulunamadı.")
    price = str(data.get("price") or "").strip()
    if price:
        lines.extend(["", f"Talep fiyatı: {price}"])
    lines.extend(["", "Kaynaklar:"])
    sources = []
    for source in data.get("sources") or []:
        name = str(source.get("name") or "").strip()
        url = str(source.get("url") or "").strip()
        if name or url:
            sources.append(f"- {name or 'Kaynak'}{': ' + url if url else ''}")
    if zoning.get("url"):
        source = str(zoning.get("source") or "Belediye imar kaydı")
        sources.append(f"- {source}: {zoning.get('url')}")
    if not sources:
        sources.append("- TKGM Parsel Sorgu: https://parselsorgu.tkgm.gov.tr/")
    seen = set()
    for line in sources:
        if line not in seen:
            seen.add(line)
            lines.append(line)
    lines.extend([
        "",
        "Bu içerik bilgi amaçlıdır; resmî imar belgesi veya yatırım tavsiyesi değildir.",
    ])
    if brand and brand.get("whatsapp"):
        lines.extend(["", f"Bilgi ve iletişim: WhatsApp {brand.get('whatsapp')}"])
    lines.extend(["", " ".join(hashtags(data))])
    return "\n".join(lines).strip() + "\n"


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = str(text or "").split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _source_image(assets_dir: Path) -> Path | None:
    for name in ("video_still.png", "satellite_overlay.png", "satellite_context.png", "parcel_plan.png"):
        path = assets_dir / name
        if path.is_file():
            return path
    return None


def _cover(data: dict[str, Any], brand: dict[str, Any] | None, assets_dir: Path, target: Path) -> None:
    width, height = 1080, 1920
    source = _source_image(assets_dir)
    if source:
        image = Image.open(source).convert("RGB")
        image = ImageOps.fit(image, (width, height), method=Image.Resampling.LANCZOS)
        image = image.filter(ImageFilter.GaussianBlur(1.5))
    else:
        image = Image.new("RGB", (width, height), DARK)
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 0, width, 500), fill=(5, 13, 26, 210))
    draw.rectangle((0, height - 500, width, height), fill=(5, 13, 26, 225))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(image)

    parcel = data.get("parcel") or {}
    location = " / ".join(str(parcel.get(key) or "").strip() for key in ("il", "ilce", "mahalle") if parcel.get(key))
    ada_parsel = f"Ada {parcel.get('ada') or '—'} / Parsel {parcel.get('parsel') or '—'}"
    title = location or "Parsel"
    title_lines = _wrap(draw, title, _font(72), width - 160)
    y = 110
    for line in title_lines[:3]:
        draw.text((80, y), line, font=_font(72), fill=WHITE)
        y += 84
    draw.text((80, y + 8), ada_parsel, font=_font(48), fill=ACCENT)

    info = []
    area = parcel.get("alan_text") or _area(parcel.get("alan"))
    if area:
        info.append(f"TKGM alanı: {area} m²")
    zoning = data.get("zoning") or data.get("keos") or {}
    plan = (zoning.get("plan") or [{}])[0] if zoning.get("plan") else {}
    if plan.get("label"):
        info.append(f"İmar: {plan.get('label')}")
    if zoning.get("source"):
        info.append(str(zoning.get("source")))
    y = 320
    for line in info[:3]:
        for wrapped in _wrap(draw, line, _font(34), width - 160):
            draw.text((80, y), wrapped, font=_font(34), fill=MUTED)
            y += 42

    brand_y = height - 250
    logo = None
    if brand and brand.get("logo"):
        candidate = Path(brand.get("directory") or "") / str(brand.get("logo"))
        if candidate.is_file():
            logo = candidate
    if logo:
        try:
            mark = Image.open(logo).convert("RGBA")
            mark.thumbnail((180, 120), Image.Resampling.LANCZOS)
            image.paste(mark, (80, brand_y), mark)
        except Exception:
            pass
    draw = ImageDraw.Draw(image)
    draw.text((80, height - 120), "PARSEL AI", font=_font(42), fill=WHITE)
    if brand and brand.get("whatsapp"):
        draw.text((80, height - 64), f"WhatsApp: {brand.get('whatsapp')}", font=_font(30), fill=ACCENT)
    image.save(target, "JPEG", quality=90, optimize=True)


def clear(output_dir: Path) -> None:
    for name in PACKAGE_FILES:
        (Path(output_dir) / name).unlink(missing_ok=True)


def generate(
    data: dict[str, Any],
    brand: dict[str, Any] | None,
    assets_dir: Path,
    output_dir: Path,
) -> dict[str, str]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    clear(output_dir)
    title_path = output_dir / "youtube_title.txt"
    description_path = output_dir / "youtube_description.txt"
    cover_path = output_dir / "cover.jpg"
    title_path.write_text(_title(data) + "\n", encoding="utf-8")
    description_path.write_text(_description(data, brand), encoding="utf-8")
    _cover(data, brand, Path(assets_dir), cover_path)
    return {
        "youtube_title.txt": "YouTube başlığı",
        "youtube_description.txt": "YouTube açıklaması",
        "cover.jpg": "YouTube kapak görseli",
    }
