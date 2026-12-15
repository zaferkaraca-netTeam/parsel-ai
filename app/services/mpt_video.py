import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Callable

import httpx
from PIL import Image, ImageFilter, ImageOps

from . import gemini_script, voice_profiles

MPT_URL = os.getenv("PARSEL_MPT_URL", "http://127.0.0.1:8080/api/v1").rstrip("/")
MPT_AUDIO_DIR = Path(os.getenv("PARSEL_MPT_AUDIO_DIR", "/home/zfrkrc/yeniproje/MoneyPrinterTurbo/storage/parsel_audio"))
MPT_AUDIO_URL = os.getenv("PARSEL_MPT_AUDIO_URL", "/MoneyPrinterTurbo/storage/parsel_audio").rstrip("/")
ASSET_ORDER = [
    "satellite_context.png",
    "satellite_wide.png",
    "satellite_hybrid.png",
    "satellite_overlay.png",
    "satellite_overlay_close.png",
    "satellite_close.png",
    "streetview.png",
    "streetview_right.png",
    "streetview_back.png",
    "streetview_left.png",
    "parcel_plan.png",
    "imar_plan.png",
    "keos_plan.png",
    "video_still.png",
]
ASPECT_SIZE = {"16:9": (1920, 1080), "9:16": (1080, 1920)}


def _num(value: Any) -> str:
    try:
        return f"{float(value):,.0f}".replace(",", ".")
    except Exception:
        return str(value)


def _area_text(value: Any) -> str:
    try:
        text = f"{float(value):,.2f}"
        return text.replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return str(value)


def _edited_summary(data: dict[str, Any]) -> str:
    agent = data.get("agent") or {}
    if not agent.get("summary_edited"):
        return ""
    return str(agent.get("summary") or "").strip()


def narration(data: dict[str, Any]) -> str:
    edited = _edited_summary(data)
    if edited:
        text = edited.rstrip()
        if not text.endswith((".", "!", "?")):
            text += "."
        if "bilgi amaçlıdır" not in text.casefold():
            text += " Bu bilgiler bilgi amaçlıdır; resmî imar belgesi yerine geçmez."
        return text
    parcel = data.get("parcel") or {}
    info = data.get("geometry") or {}
    zoning = data.get("zoning") or data.get("keos") or {}
    plan = (zoning.get("plan") or [{}])[0]
    source = zoning.get("source") or "Belediye imar kaydı"
    area = parcel.get("alan") or info.get("area_m2")
    floor = plan.get("max_floors")
    label = plan.get("label") or "plan fonksiyonu"
    building = data.get("building_name")
    text = (
        f"{building + ' olarak bilinen ' if building else ''}{parcel.get('il')} {parcel.get('ilce')} {parcel.get('mahalle')} mahallesinde, "
        f"{parcel.get('ada')} ada {parcel.get('parsel')} parsel. "
        f"Yaklaşık {_area_text(area)} metrekarelik bu parselin Tapu ve Kadastro Genel Müdürlüğü kadastral sınırlarını, "
        "uydu görüntülerini ve sokak çevresini birlikte görüyoruz. "
        f"{source} kaydında plan fonksiyonu {label} olarak görünüyor"
    )
    if floor:
        text += f"; kayıtta maksimum {floor:g} kat bilgisi yer alıyor"
    taks = zoning.get("taks")
    kaks = zoning.get("kaks")
    ratios = []
    if taks is not None:
        ratios.append(f"TAKS {taks:g}")
    if kaks is not None:
        ratios.append(f"KAKS {kaks:g}")
    if ratios:
        text += "; " + ", ".join(ratios) + " bilgisi yer alıyor"
    else:
        text += ". TAKS ve KAKS değerleri bu kayıtta bulunmuyor"
    text += ". Bu bilgiler yalnızca bilgi amaçlıdır; resmî imar durumu için ilgili belediyeden onaylı imar çekmesi alınmalıdır."
    return text


def brand_narration(data: dict[str, Any], target_seconds: float | None = None, compact: bool = False) -> str:
    edited = _edited_summary(data)
    if edited:
        text = edited.rstrip()
        if not text.endswith((".", "!", "?")):
            text += "."
        price = str(data.get("price") or "").strip()
        if price and price not in text:
            text += f" Bu parsel için talep edilen fiyat {price}."
        if "bilgi amaçlıdır" not in text.casefold():
            text += " Bu bilgiler bilgi amaçlıdır; resmî imar belgesi yerine geçmez."
        return text
    parcel = data.get("parcel") or {}
    info = data.get("geometry") or {}
    zoning = data.get("zoning") or data.get("keos") or {}
    plan = (zoning.get("plan") or [{}])[0]
    area = parcel.get("alan") or info.get("area_m2")
    zoning_area = (zoning.get("parcel") or {}).get("alan_m2")
    building = data.get("building_name")
    core = (
        f"{building + ' olarak bilinen ' if building else ''}{parcel.get('il')} {parcel.get('ilce')} {parcel.get('mahalle')} mahallesinde, "
        f"{parcel.get('ada')} ada {parcel.get('parsel')} parsel. "
        f"TKGM kaydına göre yaklaşık {_area_text(area)} metrekare."
    )
    zoning_text = ""
    if zoning.get("status") == "found" or plan.get("label"):
        source = zoning.get("source") or "Belediye imar kaydı"
        zoning_text = f"{source} kaydında plan fonksiyonu {plan.get('label') or 'okunamadı'} olarak görünüyor"
        floor = plan.get("max_floors")
        if floor and not compact:
            zoning_text += f", maksimum {floor:g} kat"
        ratios = []
        if zoning.get("taks") is not None and not compact:
            ratios.append(f"TAKS {zoning['taks']:g}")
        if zoning.get("kaks") is not None and not compact:
            ratios.append(f"KAKS {zoning['kaks']:g}")
        if ratios:
            zoning_text += ", " + ", ".join(ratios)
        zoning_text += "."
        if zoning_area and not compact:
            zoning_text += f" Belediye imar kaydındaki alan yaklaşık {_area_text(zoning_area)} metrekare."
    else:
        zoning_text = "Belediye imar kaydı bu sorguda okunamadı."
    price = str(data.get("price") or "").strip()
    price_text = f" Bu parsel için talep edilen fiyat {price}." if price else ""
    disclaimer = " Bu bilgiler bilgi amaçlıdır; resmî imar belgesi yerine geçmez."
    visual = (
        " Uydu görüntüsünde parsel sınırlarını ve çevresini birlikte görüyoruz. "
        "Sokak ve çevre görünümü ile parsel planı da videoda yer alıyor."
    )
    if target_seconds is None:
        return core + visual + " " + zoning_text + price_text + disclaimer
    budget_chars = max(140, int(float(target_seconds) * 12.0))
    text = core
    if not compact and target_seconds >= 24:
        text += visual
    if zoning_text and (compact or len(text) + 1 + len(zoning_text) <= budget_chars):
        text += " " + zoning_text
    if price_text:
        text += price_text
    text += disclaimer
    return text


def _verticalize(source: Path, output: Path) -> None:
    image = Image.open(source).convert("RGB")
    width, height = 1080, 1920
    background = ImageOps.fit(image, (width, height), method=Image.Resampling.LANCZOS)
    background = background.filter(ImageFilter.GaussianBlur(28))
    overlay = Image.new("RGBA", (width, height), (3, 8, 18, 150))
    background = Image.alpha_composite(background.convert("RGBA"), overlay).convert("RGB")
    foreground = ImageOps.contain(image, (width, height), method=Image.Resampling.LANCZOS)
    x = (width - foreground.width) // 2
    y = (height - foreground.height) // 2
    background.paste(foreground, (x, y))
    background.save(output, "PNG", optimize=True)


def _upload(path: Path, name: str) -> str:
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        with path.open("rb") as handle:
            response = client.post(
                f"{MPT_URL}/video_materials",
                files={"file": (name, handle, "image/png")},
            )
        response.raise_for_status()
        return response.json()["data"]["file"]


def _media_duration(path: Path) -> float:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=20,
        )
        return float((result.stdout or "0").strip() or 0)
    except Exception:
        return 0.0


def _payload(
    data: dict[str, Any],
    aspect: str,
    materials: list[str],
    script: str,
    custom_audio_file: str | None = None,
    subtitles_enabled: bool = True,
) -> dict[str, Any]:
    payload = {
        "video_subject": f"{(data.get('parcel') or {}).get('ada')}/{(data.get('parcel') or {}).get('parsel')} parsel",
        "video_script": script,
        "video_language": "tr-TR",
        "video_aspect": aspect,
        "video_fit_mode": "cover",
        "video_concat_mode": "sequential",
        "video_transition_mode": None,
        "video_clip_duration": 6,
        "video_clip_speed": 1.0,
        "match_materials_to_script": False,
        "video_count": 1,
        "video_source": "local",
        "video_materials": [{"provider": "local", "url": item, "duration": 0} for item in materials],
        "voice_name": "tr-TR-EmelNeural-Female",
        "voice_volume": 1.0,
        "voice_rate": 0.95,
        "bgm_type": "",
        "bgm_volume": 0.0,
        "subtitle_enabled": subtitles_enabled,
        "subtitle_position": "bottom",
        "font_name": "MicrosoftYaHeiBold.ttc",
        "text_fore_color": "#FFFFFF",
        "text_background_color": False,
        "font_size": 60,
        "stroke_color": "#000000",
        "stroke_width": 1.5,
        "n_threads": 4,
        "paragraph_number": 1,
    }
    if custom_audio_file:
        payload["custom_audio_file"] = custom_audio_file
    return payload


def _replace_audio(video_path: Path, audio_path: Path) -> None:
    temp = video_path.with_suffix(".mix.mp4")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg bulunamadı.")
    result = subprocess.run(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(video_path), "-i", str(audio_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", str(temp),
        ],
        capture_output=True, text=True, timeout=300,
    )
    if result.returncode != 0 or not temp.is_file():
        raise RuntimeError((result.stderr or "Ses profili videosu birleştirilemedi.").strip()[:300])
    temp.replace(video_path)


def generate(
    job_id: str,
    data: dict[str, Any],
    data_dir: Path,
    aspect: str,
    on_update: Callable[[dict[str, Any]], None],
    voice_profile: str | None = None,
    voice_profile_name: str | None = None,
    engine: str = "mpt",
    brand: dict[str, Any] | None = None,
    middle_budget: float | None = None,
) -> dict[str, Any]:
    engine = (engine or "mpt").strip().lower()
    if engine not in {"mpt", "elevenlabs", "gemini", "brand"}:
        raise ValueError("Desteklenmeyen video motoru.")
    if aspect not in ASPECT_SIZE:
        raise ValueError("Desteklenmeyen video oranı.")
    modern_brand = engine == "brand"
    job_dir = data_dir / "jobs" / job_id
    assets_dir = job_dir / "assets"
    source_files = [assets_dir / name for name in ASSET_ORDER if (assets_dir / name).is_file()]
    if not source_files:
        raise RuntimeError("Video için görsel bulunamadı.")

    temp_dir = assets_dir / f".mpt-{aspect.replace(':', '-')}"
    shutil.rmtree(temp_dir, ignore_errors=True)
    temp_dir.mkdir(parents=True, exist_ok=True)
    upload_paths = source_files
    if aspect == "9:16":
        upload_paths = []
        for index, source in enumerate(source_files, start=1):
            target = temp_dir / f"{index:02d}_{source.name}"
            _verticalize(source, target)
            upload_paths.append(target)

    try:
        uploaded = []
        for index, path in enumerate(upload_paths, start=1):
            on_update({"status": "processing", "progress": 4, "message": "Görseller yükleniyor"})
            uploaded.append(_upload(path, f"{job_id}_{aspect.replace(':', '-')}_{index}_{path.name}"))
        script = brand_narration(data, target_seconds=middle_budget) if modern_brand else (brand_narration(data) if engine == "brand" else narration(data))
        usage_events: list[dict[str, Any]] = []
        if engine == "gemini":
            on_update({"status": "processing", "progress": 5, "message": "Gemini anlatımı hazırlanıyor"})
            generated, text_usage = gemini_script.generate_with_usage(data, script)
            if not generated:
                raise RuntimeError("Gemini anlatımı üretilemedi; GOOGLE_API_KEY ve model erişimini kontrol edin.")
            script = generated
            if text_usage:
                usage_events.append(text_usage)
        profile_audio_path = None
        audio_duration = 0.0
        if engine in {"elevenlabs", "gemini", "brand"}:
            if not voice_profiles.elevenlabs_ready():
                raise RuntimeError("ElevenLabs API anahtarı veya varsayılan sesi tanımlı değil.")
            on_update({"status": "processing", "progress": 6, "message": "ElevenLabs sesi üretiliyor"})
            audio, voice_usage = voice_profiles.synthesize_elevenlabs_with_usage(script)
            if not audio:
                raise RuntimeError("ElevenLabs sesi üretilemedi.")
            if voice_usage:
                usage_events.append(voice_usage)
            MPT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            profile_audio_path = MPT_AUDIO_DIR / f"{job_id}_{aspect.replace(':', '-')}_{uuid.uuid4().hex}.mp3"
            profile_audio_path.write_bytes(audio)
            audio_duration = _media_duration(profile_audio_path)
            if modern_brand and middle_budget and audio_duration > float(middle_budget) + 1.0 and not _edited_summary(data):
                on_update({"status": "processing", "progress": 6, "message": "Marka anlatımı bütçeye göre kısaltılıyor"})
                script = brand_narration(data, target_seconds=middle_budget, compact=True)
                audio, voice_usage = voice_profiles.synthesize_elevenlabs_with_usage(script)
                if audio:
                    profile_audio_path.write_bytes(audio)
                    audio_duration = _media_duration(profile_audio_path)
                    if voice_usage:
                        usage_events.append(voice_usage)
        elif voice_profile:
            on_update({"status": "processing", "progress": 6, "message": "Yerel ses profiliyle anlatım üretiliyor"})
            audio, voice_usage = voice_profiles.synthesize_local_with_usage(script, voice_profile, "tr", 0.95)
            if not audio:
                raise RuntimeError("Seçili ses profiliyle anlatım üretilemedi.")
            if voice_usage:
                usage_events.append(voice_usage)
            MPT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            profile_audio_path = MPT_AUDIO_DIR / f"{job_id}_{aspect.replace(':', '-')}_{uuid.uuid4().hex}.wav"
            profile_audio_path.write_bytes(audio)
        on_update({"status": "processing", "progress": 8, "message": "Video kuyruğa alınıyor"})
        with httpx.Client(timeout=60, follow_redirects=True) as client:
            response = client.post(
                f"{MPT_URL}/videos",
                json=_payload(data, aspect, uploaded, script, subtitles_enabled=not modern_brand),
            )
            response.raise_for_status()
            task_id = response.json()["data"]["task_id"]
        on_update({"status": "processing", "progress": 10, "task_id": task_id, "message": "Ses ve video hazırlanıyor"})

        started = time.time()
        while time.time() - started < 900:
            time.sleep(5)
            try:
                with httpx.Client(timeout=30, follow_redirects=True) as client:
                    response = client.get(f"{MPT_URL}/tasks/{task_id}")
                    response.raise_for_status()
                    task = response.json().get("data") or {}
            except httpx.TransportError:
                on_update({"status": "processing", "progress": 40, "task_id": task_id, "message": "MoneyPrinterTurbo yanıtı gecikti; tekrar deneniyor"})
                continue
            state = task.get("state")
            if state == -1 or task.get("error"):
                raise RuntimeError(task.get("error") or "MoneyPrinterTurbo görevi başarısız oldu.")
            progress = int(task.get("progress") or 0)
            on_update({"status": "processing", "progress": max(10, progress), "task_id": task_id, "message": task.get("message") or "Video işleniyor"})
            if state == 1:
                videos = task.get("videos") or []
                if not videos:
                    raise RuntimeError("MoneyPrinterTurbo video dosyası döndürmedi.")
                relative = videos[0].removeprefix("/tasks/").removeprefix("tasks/")
                with httpx.Client(timeout=300, follow_redirects=True) as client:
                    video_response = client.get(f"{MPT_URL}/download/{relative}")
                    video_response.raise_for_status()
                suffix = "_brand_middle" if engine == "brand" else ("" if engine == "mpt" else f"_{engine}")
                filename = (f"parsel_video{suffix}.mp4" if aspect == "16:9" else f"parsel_video_vertical{suffix}.mp4")
                target = assets_dir / filename
                target.write_bytes(video_response.content)
                if profile_audio_path and not modern_brand:
                    on_update({"status": "processing", "progress": 92, "message": "Ses ve altyazı birleştiriliyor"})
                    _replace_audio(target, profile_audio_path)
                width, height = ASPECT_SIZE[aspect]
                result = {
                    "status": "done",
                    "file": filename,
                    "task_id": task_id,
                    "aspect": aspect,
                    "width": width,
                    "height": height,
                    "duration": audio_duration if modern_brand else (task.get("audio_duration") or 0),
                    "narration": script,
                    "provider": "Marka şablonu · ElevenLabs + MoneyPrinterTurbo" if engine == "brand" else (
                        "Gemini + ElevenLabs + MoneyPrinterTurbo" if engine == "gemini" else (
                            "MoneyPrinterTurbo + ElevenLabs" if engine == "elevenlabs" else "MoneyPrinterTurbo — yerel"
                        )
                    ),
                    "engine": engine,
                    "usage": usage_events,
                    "cost_usd": round(sum(float(item.get("cost_usd") or 0) for item in usage_events), 6),
                    "voice_profile": voice_profile if engine == "mpt" else None,
                    "voice_profile_name": (voice_profile_name if engine == "mpt" else "ElevenLabs"),
                }
                if modern_brand:
                    result.update({
                        "audio_file": str(profile_audio_path) if profile_audio_path else None,
                        "audio_duration": audio_duration,
                        "middle_budget": middle_budget,
                    })
                return result
        raise RuntimeError("MoneyPrinterTurbo video zaman aşımına uğradı.")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
