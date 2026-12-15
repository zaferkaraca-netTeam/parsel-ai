import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from app.services import brand_video, mpt_video, youtube_package


def _clip(path: Path, duration: float, *, width: int = 320, height: int = 240) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=0x18314f:s={width}x{height}:r=25:d={duration}",
            "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={duration}",
            "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path),
        ],
        check=True,
    )


def _audio(path: Path, duration: float) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"sine=frequency=660:sample_rate=48000:duration={duration}",
            "-c:a", "aac", str(path),
        ],
        check=True,
    )


@pytest.fixture()
def brand(tmp_path):
    clips = tmp_path / "brands"
    clips.mkdir()
    _clip(clips / "opening.mp4", 8)
    _clip(clips / "closing.mp4", 8)
    return {
        "directory": str(clips),
        "opening": "opening.mp4",
        "closing": "closing.mp4",
        "opening_start": 2.0,
        "opening_end": 7.0,
        "closing_start": 1.0,
        "closing_end": 6.0,
        "whatsapp": "+90 555 000 00 00",
        "logo": "",
    }


def test_timeline_uses_selected_ranges_and_legacy_full_clips(brand):
    plan = brand_video.timeline(brand)
    assert plan["opening_duration"] == pytest.approx(5.0)
    assert plan["closing_duration"] == pytest.approx(5.0)
    assert plan["middle_budget"] == pytest.approx(23.0)

    legacy = dict(brand)
    legacy.pop("opening_start")
    legacy.pop("opening_end")
    legacy_plan = brand_video.timeline(legacy)
    assert legacy_plan["opening_duration"] == pytest.approx(8.0)


def test_compose_target_and_long_narration_extension(tmp_path, brand):
    middle = tmp_path / "middle.mp4"
    middle_audio = tmp_path / "narration.m4a"
    _clip(middle, 20)
    _audio(middle_audio, 23)
    normal = brand_video.compose(middle, brand, {}, "9:16", tmp_path, middle_audio=middle_audio)
    assert normal["file"] == "parsel_video_brand_vertical.mp4"
    assert normal["duration"] == pytest.approx(33.0, abs=0.5)

    long_audio = tmp_path / "long.m4a"
    _audio(long_audio, 40)
    extended = brand_video.compose(middle, brand, {}, "9:16", tmp_path, middle_audio=long_audio)
    assert extended["duration"] == pytest.approx(50.0, abs=0.8)
    assert extended["middle_duration"] == pytest.approx(40.0, abs=0.2)


def _data(price: str | None = None):
    data = {
        "parcel": {
            "il": "İstanbul", "ilce": "Ümraniye", "mahalle": "İstiklal",
            "ada": "366", "parsel": "15", "alan_text": "415,55", "alan": 415.55,
            "nitelik": "6 Katlı Betonarme Apartman Ve Arsası", "pafta": "16",
        },
        "zoning": {
            "status": "found", "source": "Ümraniye Belediyesi E-İmar",
            "url": "https://example.invalid/imar",
            "parcel": {"alan_m2": 415.47},
            "plan": [{"label": "Konut Alanı", "max_floors": None}],
            "taks": None, "kaks": None,
        },
        "sources": [
            {"name": "TKGM Parsel Sorgu", "url": "https://parselsorgu.tkgm.gov.tr/"},
        ],
    }
    if price:
        data["price"] = price
    return data


def test_brand_narration_respects_budget_and_keeps_disclaimer():
    data = _data("1.000.000 TL")
    text = mpt_video.brand_narration(data, target_seconds=15)
    assert text.rstrip().endswith("resmî imar belgesi yerine geçmez.")
    assert "366 ada 15 parsel" in text


def test_youtube_package_content_and_rerender_cleanup(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    Image.new("RGB", (640, 480), (30, 60, 90)).save(assets / "video_still.png")
    brand = {"directory": str(tmp_path), "whatsapp": "+90 555 000 00 00", "logo": ""}

    first = youtube_package.generate(_data("1.000.000 TL"), brand, assets, assets)
    assert set(first) == set(youtube_package.PACKAGE_FILES)
    title = (assets / "youtube_title.txt").read_text(encoding="utf-8")
    description = (assets / "youtube_description.txt").read_text(encoding="utf-8")
    assert "Ümraniye" in title and "366" in title and "15" in title
    assert "TKGM" in description and "Belediye imar kaydı alanı" in description
    assert "Talep fiyatı" in description
    assert "mesafe" not in description.lower()
    with Image.open(assets / "cover.jpg") as cover:
        assert cover.size == (1080, 1920)

    youtube_package.generate(_data(), brand, assets, assets)
    updated = (assets / "youtube_description.txt").read_text(encoding="utf-8")
    assert "Talep fiyatı" not in updated
    assert "1.000.000" not in updated
    assert len(list(assets.glob("youtube_*.txt"))) == 2


def test_youtube_package_does_not_invent_missing_zoning(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    data = _data()
    data["zoning"] = {"status": "not_applicable", "source": "Belediye imar durumu", "url": ""}
    youtube_package.generate(data, {"directory": str(tmp_path), "whatsapp": "", "logo": ""}, assets, assets)
    description = (assets / "youtube_description.txt").read_text(encoding="utf-8")
    assert "doğrulanmış belediye imar kaydı bulunamadı" in description
    assert "Konut Alanı" not in description


def _clip_with_lead_silence(path: Path, duration: float = 8.0, lead: float = 2.0) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=0x18314f:s=320x240:r=25:d={duration}",
            "-f", "lavfi", "-i", f"sine=frequency=880:sample_rate=48000:duration={duration - lead}",
            "-filter_complex", f"[1:a]adelay={int(lead * 1000)}|{int(lead * 1000)}[a]",
            "-map", "0:v", "-map", "[a]", "-t", str(duration),
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path),
        ],
        check=True,
    )


def test_selected_opening_range_is_applied_to_audio(tmp_path, brand):
    clips = Path(brand["directory"])
    _clip_with_lead_silence(clips / "opening.mp4")
    middle = tmp_path / "middle.mp4"
    audio = tmp_path / "narration.m4a"
    _clip(middle, 20)
    _audio(audio, 23)
    out = brand_video.compose(middle, brand, {}, "9:16", tmp_path, middle_audio=audio)
    probe = subprocess.run(
        ["ffmpeg", "-ss", "0", "-t", "1", "-i", str(tmp_path / out["file"]), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    mean_line = next(line for line in probe.stderr.splitlines() if "mean_volume:" in line)
    mean_volume = float(mean_line.split("mean_volume:")[1].split("dB")[0].strip())
    assert mean_volume > -35


def test_price_card_only_when_customer_price_exists(tmp_path, brand):
    middle = tmp_path / "middle.mp4"
    audio = tmp_path / "narration.m4a"
    _clip(middle, 20)
    _audio(audio, 23)
    brand_video.compose(middle, brand, {"price": "1.000.000 TL"}, "9:16", tmp_path, middle_audio=audio)
    assert (tmp_path / "brand_price.png").is_file()
    brand_video.compose(middle, brand, {}, "9:16", tmp_path, middle_audio=audio)
    assert not (tmp_path / "brand_price.png").exists()


def test_legacy_16x9_brand_compose_remains_available(tmp_path, brand):
    middle = tmp_path / "middle.mp4"
    _clip(middle, 20)
    out = brand_video.compose_legacy(middle, brand, {}, "16:9", tmp_path)
    assert out["file"] == "parsel_video_brand.mp4"
    assert out["duration"] == pytest.approx(33.0, abs=0.5)


def test_edited_agent_summary_drives_brand_narration():
    data = _data("1.000.000 TL")
    data["agent"] = {"summary": "Bu parsel için özel olarak düzenlenmiş kısa kurgu özeti.", "summary_edited": True}
    text = mpt_video.brand_narration(data, target_seconds=15)
    assert text.startswith("Bu parsel için özel")
    assert "1.000.000 TL" in text
    assert text.endswith("resmî imar belgesi yerine geçmez.")
