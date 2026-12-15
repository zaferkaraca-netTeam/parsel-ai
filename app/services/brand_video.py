from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageStat

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
WHITE = (255, 255, 255, 255)
DARK = (5, 13, 26, 235)
ACCENT = (117, 230, 218, 255)
MUTED = (190, 205, 225, 255)

BRAND_TARGET_SECONDS = 33.0
BRAND_MIN_MIDDLE_SECONDS = 8.0


def _font(size: int):
    try:
        return ImageFont.truetype(FONT, size)
    except Exception:
        return ImageFont.load_default()


def _probe(path: Path | None) -> float:
    if not path or not path.is_file():
        return 0.0
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=20,
        )
        return float((result.stdout or "0").strip() or 0)
    except Exception:
        return 0.0


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def clip_window(brand: dict[str, Any], field: str) -> dict[str, Any]:
    directory = Path(str(brand.get("directory") or ""))
    name = str(brand.get(field) or "")
    path = directory / name if name else None
    duration = _probe(path)
    if duration <= 0:
        raise RuntimeError(f"Marka {field} klibi okunamadı.")
    start = _float(brand.get(f"{field}_start"))
    end = _float(brand.get(f"{field}_end"))
    trimmed = start is not None and end is not None
    if trimmed and not (0 <= start < end <= duration + 0.05):
        trimmed = False
    if not trimmed:
        start, end = 0.0, duration
    start = max(0.0, min(float(start), duration))
    end = max(start + 0.5, min(float(end), duration))
    return {
        "path": path,
        "duration": duration,
        "start": start,
        "end": end,
        "length": max(0.5, end - start),
        "trimmed": trimmed,
    }


def timeline(brand: dict[str, Any]) -> dict[str, Any]:
    opening = clip_window(brand, "opening")
    closing = clip_window(brand, "closing")
    middle_budget = max(BRAND_MIN_MIDDLE_SECONDS, BRAND_TARGET_SECONDS - opening["length"] - closing["length"])
    return {
        "opening": opening,
        "closing": closing,
        "opening_duration": opening["length"],
        "closing_duration": closing["length"],
        "middle_budget": middle_budget,
        "target_duration": max(BRAND_TARGET_SECONDS, opening["length"] + middle_budget + closing["length"]),
    }


def _price_image(price: str, width: int, height: int, path: Path) -> None:
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    card_w = int(width * 0.78)
    card_h = int(height * 0.12)
    x = (width - card_w) // 2
    y = int(height * 0.68)
    draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=max(18, width // 45), fill=DARK, outline=ACCENT, width=3)
    draw.text((x + card_w // 2, y + card_h * 0.28), "TALEP FİYATI", font=_font(max(18, width // 42)), fill=MUTED, anchor="mm")
    draw.text((x + card_w // 2, y + card_h * 0.68), price, font=_font(max(28, width // 24)), fill=WHITE, anchor="mm")
    image.save(path, "PNG")


BADGE_POSITIONS = {
    "top-left": "Üst sol",
    "top-center": "Üst orta",
    "top-right": "Üst sağ",
    "middle-left": "Orta sol",
    "center": "Orta",
    "middle-right": "Orta sağ",
    "bottom-left": "Alt sol",
    "bottom-center": "Alt orta",
    "bottom-right": "Alt sağ",
}
DEFAULT_LOGO_POSITION = "bottom-left"
DEFAULT_WHATSAPP_POSITION = "bottom-right"


def normalize_position(value: Any, default: str) -> str:
    return str(value) if str(value) in BADGE_POSITIONS else default


def _anchor_xy(anchor: str, width: int, height: int, box_w: int, box_h: int, margin: int) -> tuple[int, int]:
    horizontal, _, vertical = anchor.partition("-")
    if horizontal == "top":
        y = margin
    elif horizontal == "bottom":
        y = height - margin - box_h
    else:
        y = (height - box_h) // 2
    if vertical == "left":
        x = margin
    elif vertical == "right":
        x = width - margin - box_w
    else:
        x = (width - box_w) // 2
    return x, y


def _badge_image(
    logo: Path | None,
    whatsapp: str,
    width: int,
    height: int,
    path: Path,
    logo_position: str = DEFAULT_LOGO_POSITION,
    whatsapp_position: str = DEFAULT_WHATSAPP_POSITION,
) -> None:
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    margin = max(18, width // 45)
    label = f"WhatsApp: {whatsapp}" if whatsapp else "WhatsApp ile ulaşın"
    text_font = _font(max(18, width // 45))
    probe = ImageDraw.Draw(image)
    pad_x = max(14, width // 80)
    pad_y = max(9, height // 150)
    box_w = int(probe.textlength(label, font=text_font)) + pad_x * 2
    box_h = max(44, (text_font.size if hasattr(text_font, "size") else 24) + pad_y * 2)
    tx, ty = _anchor_xy(
        normalize_position(whatsapp_position, DEFAULT_WHATSAPP_POSITION),
        width, height, box_w, box_h, margin,
    )
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (tx, ty, tx + box_w, ty + box_h), radius=18,
        fill=(5, 13, 26, 210), outline=(117, 230, 218, 170), width=2,
    )
    draw.text((tx + pad_x, ty + box_h // 2), label, font=text_font, fill=WHITE, anchor="lm")
    if logo and logo.is_file():
        try:
            mark = Image.open(logo).convert("RGBA")
            max_logo = min(int(width * 0.28), int(height * 0.14), 300)
            mark.thumbnail((max_logo, max_logo), Image.Resampling.LANCZOS)
            if mark.width < max_logo * 0.65:
                scale = max_logo / mark.width
                mark = mark.resize(
                    (max(1, int(mark.width * scale)), max(1, int(mark.height * scale))),
                    Image.Resampling.LANCZOS,
                )
            pad = max(9, width // 100)
            plate_w, plate_h = mark.width + pad * 2, mark.height + pad * 2
            lx, ly = _anchor_xy(
                normalize_position(logo_position, DEFAULT_LOGO_POSITION),
                width, height, plate_w, plate_h, margin,
            )
            alpha = mark.getchannel("A")
            stat = ImageStat.Stat(mark.convert("RGB"), alpha)
            luminance = sum(stat.mean) / 3 if sum(alpha.getextrema()) > 0 else 255
            plate_fill = (255, 255, 255, 220) if luminance < 140 else (5, 13, 26, 205)
            plate_outline = (255, 255, 255, 90) if luminance < 140 else (117, 230, 218, 120)
            draw.rounded_rectangle(
                (lx, ly, lx + plate_w, ly + plate_h),
                radius=max(8, pad + 2), fill=plate_fill, outline=plate_outline, width=2,
            )
            image.alpha_composite(mark, (lx + pad, ly + pad))
        except Exception:
            pass
    image.save(path, "PNG")


def compose(
    middle: Path,
    brand: dict[str, Any],
    data: dict[str, Any],
    aspect: str,
    output_dir: Path,
    middle_audio: Path | None = None,
) -> dict[str, Any]:
    width, height = ((1920, 1080) if aspect == "16:9" else (1080, 1920))
    plan = timeline(brand)
    opening = plan["opening"]["path"]
    closing = plan["closing"]["path"]
    logo = Path(brand["directory"]) / brand["logo"] if brand.get("logo") else None
    middle = Path(middle)
    middle_audio = Path(middle_audio) if middle_audio else None
    if not opening.is_file() or not closing.is_file() or not middle.is_file():
        raise RuntimeError("Marka açılış/kapanış/orta videosu bulunamadı.")
    if middle_audio and not middle_audio.is_file():
        raise RuntimeError("Marka anlatım sesi bulunamadı.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg bulunamadı.")

    open_s = plan["opening"]["length"]
    close_s = plan["closing"]["length"]
    middle_visual_s = _probe(middle)
    audio_s = _probe(middle_audio) if middle_audio else middle_visual_s
    if middle_visual_s <= 0 or audio_s <= 0:
        raise RuntimeError("Marka orta videosu veya sesi okunamadı.")
    middle_s = max(plan["middle_budget"], audio_s)
    visual_s = min(middle_visual_s, middle_s)
    visual_pad = max(0.0, middle_s - visual_s)
    audio_pad = max(0.0, middle_s - audio_s)
    total = open_s + middle_s + close_s

    price = str(data.get("price") or "").strip()
    price_png = output_dir / "brand_price.png"
    badge_png = output_dir / "brand_badge.png"
    if price:
        _price_image(price, width, height, price_png)
    else:
        price_png.unlink(missing_ok=True)
    _badge_image(
        logo,
        str(brand.get("whatsapp") or ""),
        width,
        height,
        badge_png,
        str(brand.get("logo_position") or DEFAULT_LOGO_POSITION),
        str(brand.get("whatsapp_position") or DEFAULT_WHATSAPP_POSITION),
    )

    target = output_dir / f"parsel_video_brand{'' if aspect == '16:9' else '_vertical'}.mp4"
    inputs = [opening, middle, closing]
    audio_index = None
    if middle_audio:
        audio_index = len(inputs)
        inputs.append(middle_audio)
    if price:
        price_index = len(inputs)
        inputs.append(price_png)
    badge_index = len(inputs)
    inputs.append(badge_png)

    graph = (
        f"[0:v]trim={plan['opening']['start']:.3f}:{plan['opening']['end']:.3f},setpts=PTS-STARTPTS,"
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,fps=30[v0];"
        f"[0:a]atrim={plan['opening']['start']:.3f}:{plan['opening']['end']:.3f},asetpts=PTS-STARTPTS[a0];"
        f"[1:v]trim=0:{visual_s:.3f},setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,fps=30,tpad=stop_mode=clone:stop_duration={visual_pad:.3f}[v1];"
    )
    if audio_index is not None:
        graph += (
            f"[{audio_index}:a]atrim=0:{audio_s:.3f},asetpts=PTS-STARTPTS,"
            f"apad=pad_dur={audio_pad:.3f}[a1];"
        )
    else:
        graph += f"[1:a]atrim=0:{audio_s:.3f},asetpts=PTS-STARTPTS,apad=pad_dur={audio_pad:.3f}[a1];"
    graph += (
        f"[2:v]trim={plan['closing']['start']:.3f}:{plan['closing']['end']:.3f},setpts=PTS-STARTPTS,"
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,fps=30[v2];"
        f"[2:a]atrim={plan['closing']['start']:.3f}:{plan['closing']['end']:.3f},asetpts=PTS-STARTPTS[a2];"
        "[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[vc][ac];"
    )
    last = "vc"
    if price:
        start = open_s + max(0.0, middle_s - 5.0)
        end = open_s + middle_s
        graph += f"[{last}][{price_index}:v]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})'[vp];"
        last = "vp"
    graph += f"[{last}][{badge_index}:v]overlay=0:0[vout]"

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    for path in inputs:
        if path.suffix.lower() in {".png", ".jpg", ".jpeg"}:
            cmd += ["-loop", "1", "-framerate", "30", "-i", str(path)]
        else:
            cmd += ["-i", str(path)]
    cmd += [
        "-filter_complex", graph,
        "-map", "[vout]", "-map", "[ac]",
        "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(target),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode != 0 or not target.is_file():
        raise RuntimeError((result.stderr or "Marka videosu birleştirilemedi.").strip()[:400])
    actual = _probe(target) or total
    return {
        "file": target.name,
        "width": width,
        "height": height,
        "duration": actual,
        "provider": "Marka şablonu · Yerel + ElevenLabs",
        "opening_start": plan["opening"]["start"],
        "opening_end": plan["opening"]["end"],
        "closing_start": plan["closing"]["start"],
        "closing_end": plan["closing"]["end"],
        "middle_duration": middle_s,
    }


def compose_legacy(middle: Path, brand: dict[str, Any], data: dict[str, Any], aspect: str, output_dir: Path) -> dict[str, Any]:
    width, height = ((1920, 1080) if aspect == "16:9" else (1080, 1920))
    directory = Path(brand["directory"])
    opening = directory / brand["opening"]
    closing = directory / brand["closing"]
    logo = directory / brand["logo"] if brand.get("logo") else None
    if not opening.is_file() or not closing.is_file():
        raise RuntimeError("Marka açılış/kapanış klibi bulunamadı.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg bulunamadı.")

    open_s = min(3.0, max(0.5, _probe(opening)))
    close_s = min(5.0, max(0.5, _probe(closing)))
    middle_s = min(26.0, max(1.0, _probe(middle)))
    raw_total = open_s + middle_s + close_s
    pad_s = min(8.0, max(0.0, 33.0 - raw_total))
    total = raw_total + pad_s

    price = str(data.get("price") or "").strip()
    price_png = output_dir / "brand_price.png"
    badge_png = output_dir / "brand_badge.png"
    if price:
        _price_image(price, width, height, price_png)
    else:
        price_png.unlink(missing_ok=True)
    _badge_image(
        logo,
        str(brand.get("whatsapp") or ""),
        width,
        height,
        badge_png,
        str(brand.get("logo_position") or DEFAULT_LOGO_POSITION),
        str(brand.get("whatsapp_position") or DEFAULT_WHATSAPP_POSITION),
    )

    target = output_dir / f"parsel_video_brand{'' if aspect == '16:9' else '_vertical'}.mp4"
    inputs = [opening, middle, closing]
    if price:
        inputs.append(price_png)
    inputs.append(badge_png)
    price_index = 3 if price else None
    badge_index = 4 if price else 3

    graph = (
        f"[0:v]trim=0:{open_s:.3f},setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,fps=30[v0];"
        f"[0:a]atrim=0:{open_s:.3f},asetpts=PTS-STARTPTS[a0];"
        f"[1:v]trim=0:{middle_s:.3f},setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,fps=30,tpad=stop_mode=clone:stop_duration={pad_s:.3f}[v1];"
        f"[1:a]atrim=0:{middle_s:.3f},asetpts=PTS-STARTPTS,apad=pad_dur={pad_s:.3f}[a1];"
        f"[2:v]trim=0:{close_s:.3f},setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,fps=30[v2];"
        f"[2:a]atrim=0:{close_s:.3f},asetpts=PTS-STARTPTS[a2];"
        "[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[vc][ac];"
    )
    last = "vc"
    if price and price_index is not None:
        start = open_s + max(0.0, middle_s - 5.0)
        end = open_s + middle_s
        graph += f"[{last}][{price_index}:v]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})'[vp];"
        last = "vp"
    graph += f"[{last}][{badge_index}:v]overlay=0:0[vout]"

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    for path in inputs:
        if path.suffix.lower() in {".png", ".jpg", ".jpeg"}:
            cmd += ["-loop", "1", "-framerate", "30", "-i", str(path)]
        else:
            cmd += ["-i", str(path)]
    cmd += [
        "-filter_complex", graph,
        "-map", "[vout]", "-map", "[ac]",
        "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(target),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode != 0 or not target.is_file():
        raise RuntimeError((result.stderr or "Marka videosu birleştirilemedi.").strip()[:400])
    return {
        "file": target.name,
        "width": width,
        "height": height,
        "duration": total,
        "provider": "Marka şablonu · Yerel + ElevenLabs",
    }
