import json
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any, Callable

from PIL import Image

from . import agent, geometry, google_maps, render, tkgm, zoning


def _save(path: Path, content: bytes) -> None:
    path.write_bytes(content)


def run(job_id: str, payload: dict[str, Any], data_dir: Path, step: Callable[[str], None]) -> dict[str, Any]:
    job_dir = data_dir / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = job_dir / "assets"
    assets_dir.mkdir(exist_ok=True)

    step("TKGM parsel kaydı alınıyor")
    parcel = tkgm.resolve(payload)
    info = geometry.summary(parcel)
    metric_geometry = info.pop("metric_geometry")
    info["center"] = {"lat": round(info["center"]["lat"], 7), "lon": round(info["center"]["lon"], 7)}
    info["ring"] = [[round(lon, 7), round(lat, 7)] for lon, lat in info["ring"]]
    center = info["center"]
    path = geometry.path_points(parcel)

    assets: dict[str, str] = {}

    step("Google uydu görüntüleri alınıyor")
    context = google_maps.static_map(center, 15)
    _save(assets_dir / "satellite_context.png", context)
    assets["satellite_context.png"] = "Geniş çevre uydu görünümü"

    wide = google_maps.static_map(center, 16)
    _save(assets_dir / "satellite_wide.png", wide)
    assets["satellite_wide.png"] = "Geniş uydu görünümü"

    hybrid = google_maps.static_map(center, 16, maptype="hybrid")
    _save(assets_dir / "satellite_hybrid.png", hybrid)
    assets["satellite_hybrid.png"] = "Google hibrit görünüm"

    overlay = google_maps.static_map(center, 18, path)
    _save(assets_dir / "satellite_overlay.png", overlay)
    assets["satellite_overlay.png"] = "Uydu + parsel sınırı"

    overlay_close = google_maps.static_map(center, 19, path)
    _save(assets_dir / "satellite_overlay_close.png", overlay_close)
    assets["satellite_overlay_close.png"] = "Yakın uydu + parsel sınırı"

    close = google_maps.static_map(center, 19)
    _save(assets_dir / "satellite_close.png", close)
    assets["satellite_close.png"] = "Yakın uydu görünümü"

    step("Sokak görünümleri ve konum bilgisi kontrol ediliyor")
    streets = google_maps.streetviews(center)
    street_labels = {
        0: ("streetview.png", "Sokak görünümü (ön)"),
        90: ("streetview_right.png", "Sokak görünümü (sağ)"),
        180: ("streetview_back.png", "Sokak görünümü (arka)"),
        270: ("streetview_left.png", "Sokak görünümü (sol)"),
    }
    for heading, content in streets.items():
        filename, label = street_labels[heading]
        Image.open(BytesIO(content)).convert("RGB").save(assets_dir / filename, "PNG", optimize=True)
        assets[filename] = label

    try:
        address = google_maps.reverse_geocode(center)
    except Exception:
        address = {"formatted_address": None, "components": [], "place_id": None}
    try:
        elevation = google_maps.elevation(center)
    except Exception:
        elevation = None
    places = google_maps.nearby_places(center)

    step("Belediye imar/plan bilgisi sorgulanıyor")
    zoning_data = zoning.lookup(parcel)

    step("Kadastral çizim ve video kareleri üretiliyor")
    render.render_plan(parcel, info, assets_dir / "parcel_plan.png")
    render.render_svg(parcel, info, assets_dir / "parcel_plan.svg")
    render.render_video_still(assets_dir / "satellite_overlay.png", parcel, info, assets_dir / "video_still.png")
    assets["parcel_plan.png"] = "Kadastral geometrik çizim"
    assets["parcel_plan.svg"] = "Vektörel parsel çizimi"
    assets["video_still.png"] = "16:9 video kapak karesi"
    if zoning_data.get("status") == "found":
        render.render_keos_card(zoning_data, parcel, assets_dir / "imar_plan.png")
        assets["imar_plan.png"] = "İmar/plan özeti"

    sources = [
        {
            "name": "TKGM Parsel Sorgu",
            "url": "https://parselsorgu.tkgm.gov.tr/",
        },
        {
            "name": "Google Maps Platform",
            "url": "https://developers.google.com/maps",
        },
        {
            "name": "e-Devlet Tapu Bilgileri",
            "url": "https://www.turkiye.gov.tr/tapu-bilgileri-sorgulama",
        },
        {
            "name": "AFAD",
            "url": "https://www.afad.gov.tr/",
        },
    ]
    if zoning_data.get("status") != "not_applicable" and zoning_data.get("url"):
        sources.append(
            {
                "name": zoning_data.get("source") or "Belediye imar durumu",
                "url": zoning_data.get("url"),
            }
        )
    seen_sources = set()
    unique_sources = []
    for source in sources:
        key = (source.get("name"), source.get("url"))
        if key in seen_sources:
            continue
        seen_sources.add(key)
        unique_sources.append(source)
    sources = unique_sources

    data: dict[str, Any] = {
        "job_id": job_id,
        "input": payload,
        "parcel": parcel,
        "building_name": str(payload.get("building_name") or "").strip() or None,
        "geometry": info,
        "location": {
            "formatted_address": address.get("formatted_address"),
            "place_id": address.get("place_id"),
            "elevation": elevation,
        },
        "nearby_places": places,
        "imagery": {
            "google_static": 6,
            "streetview": len(streets),
            "total": 6 + len(streets),
        },
        "zoning": zoning_data,
        "assets": assets,
        "sources": sources,
    }

    step("Ajan raporu ve video planı hazırlanıyor")
    result = agent.generate(data)
    data["agent"] = result
    data["storyboard"] = {
        "title": f"Ada {parcel.get('ada')} / Parsel {parcel.get('parsel')}",
        "place": " / ".join(
            str(part) for part in [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")] if part
        ),
        "scenes": result.get("video_scenes") or [],
    }

    step("Rapor ve indirilebilir paket yazılıyor")
    (job_dir / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (job_dir / "storyboard.json").write_text(
        json.dumps(data["storyboard"], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    render.write_report(job_dir / "report.md", data)
    with zipfile.ZipFile(job_dir / "bundle.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path_item in sorted(job_dir.rglob("*")):
            if path_item.is_file() and path_item.name != "bundle.zip":
                archive.write(path_item, path_item.relative_to(job_dir))

    return data
