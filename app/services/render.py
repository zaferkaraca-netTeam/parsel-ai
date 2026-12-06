import html
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BG = (11, 18, 32)
PANEL = (17, 27, 46)
TEXT = (236, 242, 255)
MUTED = (143, 160, 186)
ACCENT = (255, 91, 72)
GRID = (31, 47, 72)


def _font(size: int, bold: bool = False):
    path = FONT_BOLD if bold else FONT_REGULAR
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _fit(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def _ring_pixels(ring: list[list[float]], bounds: dict[str, float], width: int, height: int, margin: int):
    minx, miny, maxx, maxy = bounds["west"], bounds["south"], bounds["east"], bounds["north"]
    span_x = max(maxx - minx, 1e-9)
    span_y = max(maxy - miny, 1e-9)
    draw_w = width - margin * 2
    draw_h = height - margin * 2
    scale = min(draw_w / span_x, draw_h / span_y)
    offset_x = (width - span_x * scale) / 2
    offset_y = (height - span_y * scale) / 2
    points = []
    for lon, lat in ring:
        px = offset_x + (lon - minx) * scale
        py = height - (offset_y + (lat - miny) * scale)
        points.append((px, py))
    return points, scale


def render_plan(parcel: dict[str, Any], info: dict[str, Any], output: Path) -> None:
    width, height = 1600, 1200
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image, "RGBA")
    margin = 150
    for x in range(0, width, 40):
        draw.line((x, 0, x, height), fill=(*GRID, 70), width=1)
    for y in range(0, height, 40):
        draw.line((0, y, width, y), fill=(*GRID, 70), width=1)
    points, scale = _ring_pixels(info["ring"], info["bounds"], width, height - 140, margin)
    lat = info["center"]["lat"]
    meters_per_pixel = (111320 * math.cos(math.radians(lat)) + 110540) / (2 * max(scale, 1e-9))
    shifted = [(x, y + 70) for x, y in points]
    if len(shifted) >= 3:
        draw.polygon(shifted, fill=(*ACCENT, 45))
        draw.line(shifted, fill=ACCENT, width=5, joint="curve")
        for x, y in shifted[:-1]:
            draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 255, 255), outline=ACCENT, width=2)
    title_font = _font(58, True)
    sub_font = _font(30)
    small_font = _font(24)
    title = f"ADA {parcel.get('ada') or '-'}  /  PARSEL {parcel.get('parsel') or '-'}"
    draw.text((80, 55), title, font=title_font, fill=TEXT)
    place = " / ".join(str(part) for part in [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")] if part)
    draw.text((84, 125), place or "TKGM kadastral parsel", font=sub_font, fill=MUTED)
    card = (width - 430, 55, width - 70, 205)
    draw.rounded_rectangle(card, radius=18, fill=(*PANEL, 235), outline=(*GRID, 255), width=2)
    draw.text((card[0] + 24, card[1] + 18), "PARSEL ALANI", font=small_font, fill=MUTED)
    draw.text((card[0] + 24, card[1] + 55), f"{_fit(info['area_m2'])} m²", font=_font(42, True), fill=TEXT)
    draw.text((card[0] + 24, card[1] + 112), f"{info['area_dekar']:.3f} dekar", font=small_font, fill=MUTED)
    bar_m = 50 if info["area_m2"] > 1000 else 20
    bar_px = max(30, min(260, bar_m / max(0.001, meters_per_pixel)))
    bx, by = 90, height - 80
    draw.line((bx, by, bx + bar_px, by), fill=TEXT, width=6)
    draw.line((bx, by - 8, bx, by + 8), fill=TEXT, width=3)
    draw.line((bx + bar_px, by - 8, bx + bar_px, by + 8), fill=TEXT, width=3)
    draw.text((bx, by + 16), f"{bar_m} m", font=small_font, fill=TEXT)
    nx, ny = width - 120, height - 130
    draw.polygon([(nx, ny - 55), (nx - 18, ny + 18), (nx, ny + 4), (nx + 18, ny + 18)], fill=TEXT)
    draw.text((nx - 11, ny + 24), "K", font=small_font, fill=TEXT)
    footer = "Kaynak: TKGM Parsel Sorgu · geometri bilgilendirme amaçlıdır"
    draw.text((80, height - 30), footer, font=_font(18), fill=MUTED)
    image.save(output, "PNG", optimize=True)


def render_svg(parcel: dict[str, Any], info: dict[str, Any], output: Path) -> None:
    width, height = 1200, 900
    margin = 90
    points, _ = _ring_pixels(info["ring"], info["bounds"], width, height - 100, margin)
    shifted = [(x, y + 50) for x, y in points]
    point_text = " ".join(f"{x:.1f},{y:.1f}" for x, y in shifted)
    title = f"ADA {parcel.get('ada') or '-'} / PARSEL {parcel.get('parsel') or '-'}"
    place = " / ".join(str(part) for part in [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")] if part)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" fill="#0b1220"/>
<g stroke="#1f2f48" stroke-width="1" opacity="0.7">
{''.join(f'<line x1="{x}" y1="0" x2="{x}" y2="{height}"/>' for x in range(0, width, 40))}
{''.join(f'<line x1="0" y1="{y}" x2="{width}" y2="{y}"/>' for y in range(0, height, 40))}
</g>
<text x="80" y="85" fill="#ecf2ff" font-family="DejaVu Sans, sans-serif" font-size="42" font-weight="700">{html.escape(title)}</text>
<text x="82" y="128" fill="#8fa0ba" font-family="DejaVu Sans, sans-serif" font-size="22">{html.escape(place)}</text>
<polygon points="{point_text}" fill="#ff5b482d" stroke="#ff5b48" stroke-width="4" stroke-linejoin="round"/>
<text x="{width - 390}" y="90" fill="#8fa0ba" font-family="DejaVu Sans, sans-serif" font-size="20">PARSEL ALANI</text>
<text x="{width - 390}" y="140" fill="#ecf2ff" font-family="DejaVu Sans, sans-serif" font-size="34" font-weight="700">{_fit(info['area_m2'])} m²</text>
<text x="{width - 390}" y="178" fill="#8fa0ba" font-family="DejaVu Sans, sans-serif" font-size="20">{info['area_dekar']:.3f} dekar</text>
<text x="80" y="{height - 30}" fill="#8fa0ba" font-family="DejaVu Sans, sans-serif" font-size="16">Kaynak: TKGM Parsel Sorgu · bilgilendirme amaçlıdır</text>
</svg>'''
    output.write_text(svg, encoding="utf-8")


def render_video_still(overlay_path: Path, parcel: dict[str, Any], info: dict[str, Any], output: Path) -> None:
    width, height = 1920, 1080
    source = Image.open(overlay_path).convert("RGB")
    image = ImageOps.fit(source, (width, height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for y in range(height // 2, height):
        alpha = int(210 * ((y - height // 2) / (height // 2)) ** 1.2)
        draw.line((0, y, width, y), fill=(4, 9, 20, alpha))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((70, 62, 360, 120), radius=14, fill=(255, 91, 72))
    draw.text((95, 76), "PARSEL AI", font=_font(28, True), fill=(255, 255, 255))
    draw.text((72, height - 300), f"ADA {parcel.get('ada') or '-'} / PARSEL {parcel.get('parsel') or '-'}", font=_font(74, True), fill=TEXT)
    place = " / ".join(str(part) for part in [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")] if part)
    draw.text((76, height - 205), place, font=_font(34), fill=(220, 228, 242))
    draw.text((76, height - 145), f"{_fit(info['area_m2'])} m²  ·  {info['area_dekar']:.3f} dekar  ·  {info['perimeter_m']:.0f} m çevre", font=_font(28), fill=(190, 203, 224))
    draw.text((76, height - 72), "TKGM kadastral geometri · Google uydu görüntüsü", font=_font(22), fill=(160, 177, 200))
    image.save(output, "PNG", optimize=True)



def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = str(text or "").split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def render_keos_card(keos: dict[str, Any], parcel: dict[str, Any], output: Path) -> None:
    width, height = 1920, 1080
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image, "RGBA")
    for x in range(0, width, 48):
        draw.line((x, 0, x, height), fill=(*GRID, 65), width=1)
    for y in range(0, height, 48):
        draw.line((0, y, width, y), fill=(*GRID, 65), width=1)
    draw.rectangle((0, 0, width, 14), fill=ACCENT)
    draw.text((90, 70), "PARSEL AI  ·  İMAR / PLAN ÖZETİ", font=_font(28, True), fill=(255, 128, 108))
    title = f"ADA {parcel.get('ada') or '-'}  /  PARSEL {parcel.get('parsel') or '-'}"
    draw.text((90, 126), title, font=_font(70, True), fill=TEXT)
    place = " / ".join(str(part) for part in [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")] if part)
    draw.text((94, 212), place or "Etimesgut", font=_font(32), fill=MUTED)
    kp = keos.get("parcel") or {}
    source = keos.get("source") or "Belediye imar kaydı"
    draw.text((94, 264), f"{source} · {kp.get('adaparsel') or '-'}  ·  {kp.get('idari_mahalle') or '-'} / {kp.get('tapu_mahalle') or '-'}", font=_font(24), fill=(150, 169, 194))
    taks = keos.get("taks")
    kaks = keos.get("kaks")
    if taks is None and kaks is None:
        draw.text((94, 300), "TAKS / KAKS: imar kaydında yok", font=_font(23), fill=(150, 169, 194))
    else:
        bits = []
        if taks is not None:
            bits.append(f"TAKS {taks:g}")
        if kaks is not None:
            bits.append(f"KAKS {kaks:g}")
        draw.text((94, 300), "TAKS / KAKS: " + "  ·  ".join(bits), font=_font(23), fill=(190, 203, 224))

    plan = keos.get("plan") or []
    card = (80, 340, width - 80, 760)
    draw.rounded_rectangle(card, radius=24, fill=(*PANEL, 240), outline=(*GRID, 255), width=2)
    draw.text((124, 380), "PLAN FONKSİYONU", font=_font(24, True), fill=(255, 128, 108))
    if plan:
        first = plan[0]
        draw.text((124, 430), str(first.get("label") or "Plan fonksiyonu"), font=_font(54, True), fill=TEXT)
        if first.get("code"):
            draw.text((128, 502), str(first.get("code")), font=_font(26), fill=MUTED)
        floor = first.get("max_floors")
        area = first.get("area_m2")
        draw.text((128, 570), "KAYITTAKİ DEĞERLER", font=_font(22), fill=MUTED)
        value_x = 128
        if floor:
            draw.text((value_x, 610), f"{floor:g} kat", font=_font(48, True), fill=TEXT)
            draw.text((value_x, 670), "maks. kat", font=_font(24), fill=MUTED)
            value_x += 300
        if area:
            draw.text((value_x, 610), f"{_fit(float(area))} m²", font=_font(48, True), fill=TEXT)
            draw.text((value_x, 670), "plan alanı", font=_font(24), fill=MUTED)
        if len(plan) > 1:
            extra = ", ".join(str(item.get("label") or item.get("code") or "-") for item in plan[1:4])
            draw.text((128, 715), f"Diğer plan kayıtları: {extra}", font=_font(22), fill=MUTED)
    else:
        draw.text((124, 430), "Plan fonksiyonu okunamadı", font=_font(46, True), fill=TEXT)
        draw.text((128, 510), "Resmî imar çekmesi için belediyeye başvurulmalıdır.", font=_font(26), fill=MUTED)
    disclaimer = keos.get("disclaimer") or "İmar kaydı bilgi amaçlıdır; resmî işlemlerde kullanılamaz."
    footer_font = _font(24, True)
    lines = _wrap(draw, disclaimer, footer_font, width - 180)
    y = 840
    for line in lines[:3]:
        draw.text((90, y), line, font=footer_font, fill=(255, 160, 145))
        y += 34
    draw.text((90, y + 12), f"Kaynak: {source}  ·  resmî imar durumu değildir.", font=_font(21), fill=MUTED)
    draw.text((width - 300, height - 50), "parsel.zk.net.tr", font=_font(20), fill=(110, 128, 154))
    image.save(output, "PNG", optimize=True)


def write_report(path: Path, data: dict[str, Any]) -> None:
    parcel = data["parcel"]
    info = data["geometry"]
    agent = data.get("agent") or {}
    building = data.get("building_name")
    lines = [
        f"# {building + ' — ' if building else ''}Ada {parcel.get('ada')} / Parsel {parcel.get('parsel')}",
        "",
        f"**Bina adı:** {building or 'Belirtilmemiş'}",
        "",
        f"**Konum:** {parcel.get('il')} / {parcel.get('ilce')} / {parcel.get('mahalle')}",
        f"**Alan:** {_fit(info['area_m2'])} m² ({info['area_dekar']:.3f} dekar)",
        f"**Çevre:** {info['perimeter_m']:.0f} m",
        f"**TKGM nitelik:** {parcel.get('nitelik') or 'Belirtilmemiş'}",
        f"**Pafta / mevkii:** {parcel.get('pafta') or '-'} / {parcel.get('mevkii') or '-'}",
        "",
    ]
    imagery = data.get("imagery") or {}
    if imagery:
        lines.append(f"**Google görselleri:** {imagery.get('google_static', 0)} uydu/hibrit + {imagery.get('streetview', 0)} sokak görünümü")
        lines.append("")
    lines.extend(
        [
            "## Ajan özeti",
            "",
            agent.get("summary") or "Özet üretilemedi.",
            "",
            "## Video üretim planı",
            "",
        ]
    )
    for scene in agent.get("video_scenes") or []:
        lines.append(f"### {scene.get('title', 'Sahne')}")
        lines.append("")
        lines.append(scene.get("description", ""))
        lines.append("")
        if scene.get("asset"):
            lines.append(f"Görsel: `{scene['asset']}`")
            lines.append("")
    lines.extend(
        [
            "## İmar / plan bilgisi",
            "",
        ]
    )
    zoning = data.get("zoning") or data.get("keos") or {}
    zoning_status = zoning.get("status")
    source = zoning.get("source") or "Belediye imar kaydı"
    if zoning_status == "found":
        kp = zoning.get("parcel") or {}
        lines.append(f"**{source} parsel kaydı:** {kp.get('adaparsel') or '-'} · {kp.get('idari_mahalle') or '-'} / {kp.get('tapu_mahalle') or '-'}")
        if kp.get("alan_m2"):
            lines.append(f"**İmar kaydı alanı:** {_fit(float(kp['alan_m2']))} m²")
        taks = zoning.get("taks")
        kaks = zoning.get("kaks")
        if taks is None and kaks is None:
            lines.append("**TAKS / KAKS:** imar kaydında yok; resmî imar çekmesi/plan notu gerekir.")
        else:
            parts = []
            if taks is not None:
                parts.append(f"TAKS {taks:g}")
            if kaks is not None:
                parts.append(f"KAKS {kaks:g}")
            lines.append("**TAKS / KAKS:** " + " · ".join(parts))
        lines.append(f"**Kaynak:** [{source}]({zoning.get('url')})")
        lines.append("")
        plans = zoning.get("plan") or []
        if plans:
            lines.append("### Plan fonksiyonları")
            lines.append("")
            for plan in plans:
                bits = []
                if plan.get("area_m2"):
                    bits.append(f"alan {_fit(float(plan['area_m2']))} m²")
                if plan.get("max_floors"):
                    bits.append(f"maks. {plan['max_floors']:g} kat")
                if plan.get("max_height_m"):
                    bits.append(f"maks. yükseklik {plan['max_height_m']:g} m")
                suffix = f" — {'; '.join(bits)}" if bits else ""
                code = plan.get("code")
                code_text = f" (`{code}`)" if code else ""
                lines.append(f"- **{plan.get('label') or 'Plan fonksiyonu'}**{code_text}{suffix}")
                if plan.get("construction_order"):
                    lines.append(f"  İnşaat nizamı: {plan['construction_order']}")
                if plan.get("plan_name"):
                    lines.append(f"  Plan: {plan['plan_name']}")
            lines.append("")
        else:
            lines.extend(["Plan fonksiyonu kaydı okunamadı.", ""])
        restrictions = zoning.get("restrictions") or []
        if restrictions:
            lines.append("### Plan kısıtları")
            lines.append("")
            for item in restrictions:
                lines.append(f"- **{item.get('label') or 'Kısıtlama'}:** {item.get('description') or '—'}")
            lines.append("")
    elif zoning_status == "not_applicable":
        lines.extend([zoning.get("reason") or "Bu ilçe için imar entegrasyonu tanımlı değil.", ""])
    elif zoning_status == "unavailable":
        lines.extend([zoning.get("reason") or f"{source} sorgusu alınamadı.", ""])
    else:
        lines.extend([zoning.get("reason") or "İmar kaydı bulunamadı.", ""])
    lines.extend(
        [
            f"> {zoning.get('disclaimer') or 'İmar kaydı bilgi amaçlıdır; resmî işlemlerde kullanılamaz.'}",
            "",
            "## İmar ve plan notu",
            "",
            agent.get("zoning_notes") or "İmar durumu için ilgili belediyenin resmi sorgusu gerekir.",
            "",
            "## Risk notları",
            "",
            agent.get("risk_notes") or "Risk katmanları için AFAD ve ilgili kurum sorguları gerekir.",
            "",
            "## Değerleme notu",
            "",
            agent.get("valuation_notes") or "Emsal/değerleme için lisanslı veri veya uzman görüşü gerekir.",
            "",
            "## Kaynaklar",
            "",
        ]
    )
    for source in data.get("sources") or []:
        lines.append(f"- [{source.get('name')}]({source.get('url')})")
    lines.extend(
        [
            "",
            "## Yasal uyarı",
            "",
            "Bu çıktı bilgilendirme amaçlıdır; resmi tapu, imar veya değerleme belgesi değildir. TKGM ve Google verileri kendi kullanım koşullarına tabidir.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
