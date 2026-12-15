from __future__ import annotations

import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from shapely.geometry import mapping, shape

from . import geometry as geometry_service

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
SUPPORTED_EXTENSIONS = {".geojson", ".json", ".kml", ".kmz", ".gpx", ".csv", ".txt", ".dxf"}


class StudioError(ValueError):
    pass


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _round_coord(value: Any) -> float:
    return round(float(value), 7)


def _clean_ring(points: list[tuple[float, float]]) -> list[list[float]]:
    cleaned: list[list[float]] = []
    for lon, lat in points:
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise StudioError("Koordinatlar geçerli enlem/boylam aralığında değil.")
        point = [_round_coord(lon), _round_coord(lat)]
        if not cleaned or point != cleaned[-1]:
            cleaned.append(point)
    if len(cleaned) >= 3 and cleaned[0] != cleaned[-1]:
        cleaned.append(cleaned[0])
    if len(cleaned) < 4:
        raise StudioError("Geçerli bir poligon için en az 3 farklı nokta gerekir.")
    return cleaned


def _polygon_geometries(geometry: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(geometry, dict):
        raise StudioError("Geçerli bir GeoJSON geometrisi bulunamadı.")
    kind = geometry.get("type")
    if kind == "Feature":
        return _polygon_geometries(geometry.get("geometry") or {})
    if kind == "FeatureCollection":
        polygons: list[dict[str, Any]] = []
        for feature in geometry.get("features") or []:
            polygons.extend(_polygon_geometries(feature))
        return polygons
    if kind == "GeometryCollection":
        polygons = []
        for item in geometry.get("geometries") or []:
            polygons.extend(_polygon_geometries(item))
        return polygons
    if kind == "Polygon":
        coordinates = geometry.get("coordinates") or []
        if not coordinates:
            raise StudioError("Poligon koordinatları boş.")
        outer = _clean_ring([(float(point[0]), float(point[1])) for point in coordinates[0]])
        rings = [outer]
        for ring in coordinates[1:]:
            cleaned = _clean_ring([(float(point[0]), float(point[1])) for point in ring])
            rings.append(cleaned)
        return [{"type": "Polygon", "coordinates": rings}]
    if kind == "MultiPolygon":
        polygons = []
        for polygon in geometry.get("coordinates") or []:
            if not polygon:
                continue
            outer = _clean_ring([(float(point[0]), float(point[1])) for point in polygon[0]])
            rings = [outer]
            for ring in polygon[1:]:
                rings.append(_clean_ring([(float(point[0]), float(point[1])) for point in ring]))
            polygons.append({"type": "Polygon", "coordinates": rings})
        return polygons
    raise StudioError("Yalnızca Polygon veya MultiPolygon geometrileri destekleniyor.")


def _combine_polygons(polygons: list[dict[str, Any]]) -> dict[str, Any]:
    if not polygons:
        raise StudioError("Dosyada görüntülenebilir Polygon veya MultiPolygon bulunamadı.")
    if len(polygons) == 1:
        return polygons[0]
    return {"type": "MultiPolygon", "coordinates": [polygon["coordinates"] for polygon in polygons]}


def summarize_geometry(geometry: dict[str, Any], title: str | None = None, source: str = "manual") -> dict[str, Any]:
    polygon = _combine_polygons(_polygon_geometries(geometry))
    try:
        geom = shape(polygon)
        if not geom.is_valid:
            geom = geom.buffer(0)
    except Exception as exc:
        raise StudioError(f"Geometri okunamadı: {exc}") from exc
    if geom.is_empty or geom.geom_type not in {"Polygon", "MultiPolygon"}:
        raise StudioError("Geçerli bir poligon alanı üretilemedi.")
    normalized = mapping(geom)
    info = geometry_service.summary({"geometry": normalized})
    info.pop("metric_geometry", None)
    ring = [[_round_coord(lon), _round_coord(lat)] for lon, lat in info.get("ring") or []]
    if not ring:
        raise StudioError("Parsel sınırı okunamadı.")
    clean_title = (title or "Parsel").strip()[:160] or "Parsel"
    return {
        "title": clean_title,
        "source": source,
        "geometry": normalized,
        "geojson": {
            "type": "Feature",
            "properties": {"title": clean_title},
            "geometry": normalized,
        },
        "ring": ring,
        "center": info["center"],
        "bounds": info["bounds"],
        "area_m2": info["area_m2"],
        "area_dekar": info["area_dekar"],
        "perimeter_m": info["perimeter_m"],
        "vertex_count": info["vertex_count"],
    }


def _parse_geojson(content: bytes) -> tuple[dict[str, Any], str | None]:
    try:
        data = json.loads(content.decode("utf-8-sig"))
    except Exception as exc:
        raise StudioError(f"Geçerli bir JSON değil: {exc}") from exc
    title = None
    if isinstance(data, dict):
        if data.get("type") == "Feature":
            props = data.get("properties") or {}
            title = props.get("title") or props.get("name") or props.get("ad") or props.get("parsel_adi")
        elif data.get("type") == "FeatureCollection":
            features = data.get("features") or []
            for feature in features:
                props = (feature or {}).get("properties") or {}
                title = props.get("title") or props.get("name") or props.get("ad") or props.get("parsel_adi")
                if title:
                    break
        geometry = data.get("geometry") if data.get("type") == "Feature" else data
    else:
        raise StudioError("GeoJSON kökü nesne olmalı.")
    if not isinstance(geometry, dict) and isinstance(data, dict):
        geometry = data
    if not isinstance(geometry, dict):
        raise StudioError("GeoJSON geometrisi bulunamadı.")
    return _combine_polygons(_polygon_geometries(geometry)), str(title).strip() if title else None


def _parse_kml(content: bytes) -> tuple[dict[str, Any], str | None]:
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        raise StudioError(f"KML/XML okunamadı: {exc}") from exc
    title = None
    polygons: list[dict[str, Any]] = []
    for element in root.iter():
        if _local_name(element.tag) == "name" and title is None and (element.text or "").strip():
            title = (element.text or "").strip()
        if _local_name(element.tag) != "polygon":
            continue
        for child in element.iter():
            if _local_name(child.tag) != "coordinates" or not (child.text or "").strip():
                continue
            parent = None
            points: list[tuple[float, float]] = []
            for token in child.text.split():
                parts = token.split(",")
                if len(parts) < 2:
                    continue
                try:
                    points.append((float(parts[0]), float(parts[1])))
                except ValueError:
                    continue
            if len(points) >= 3:
                polygons.append({"type": "Polygon", "coordinates": [_clean_ring(points)]})
    if not polygons:
        raise StudioError("KML dosyasında geçerli Polygon bulunamadı.")
    return _combine_polygons(polygons), title


def _parse_kmz(content: bytes) -> tuple[dict[str, Any], str | None]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".kml")]
            if not names:
                raise StudioError("KMZ içinde .kml belgesi bulunamadı.")
            return _parse_kml(archive.read(names[0]))
    except StudioError:
        raise
    except Exception as exc:
        raise StudioError(f"KMZ okunamadı: {exc}") from exc


def _parse_gpx(content: bytes) -> tuple[dict[str, Any], str | None]:
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        raise StudioError(f"GPX/XML okunamadı: {exc}") from exc
    points: list[tuple[float, float]] = []
    title = None
    for element in root.iter():
        name = _local_name(element.tag)
        if name == "name" and title is None and (element.text or "").strip():
            title = (element.text or "").strip()
        if name in {"trkpt", "rtept", "wpt"} and element.get("lat") and element.get("lon"):
            try:
                points.append((float(element.get("lon")), float(element.get("lat"))))
            except ValueError:
                continue
    if len(points) < 3:
        raise StudioError("GPX dosyasında en az 3 geçerli nokta bulunamadı.")
    return {"type": "Polygon", "coordinates": [_clean_ring(points)]}, title


def _looks_like_lat_lon(first: float, second: float) -> bool:
    return 35 <= abs(first) <= 43 and 25 <= abs(second) <= 46


def _as_lon_lat(first: float, second: float) -> tuple[float, float]:
    if _looks_like_lat_lon(first, second):
        return second, first
    return first, second


def _parse_csv_like(content: bytes) -> tuple[dict[str, Any], str | None]:
    text = content.decode("utf-8-sig", errors="replace")
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        raise StudioError("Dosya boş.")
    points: list[tuple[float, float]] = []
    header = lines[0].lower()
    lat_index = lon_index = None
    if "lat" in header and ("lon" in header or "lng" in header):
        columns = re.split(r"[,;\t ]+", header)
        for index, column in enumerate(columns):
            if column in {"lat", "latitude", "enlem"}:
                lat_index = index
            if column in {"lon", "lng", "longitude", "boylam"}:
                lon_index = index
        lines = lines[1:]
    for line in lines:
        if lat_index is not None and lon_index is not None:
            columns = re.split(r"[,;\t ]+", line)
            if max(lat_index, lon_index) >= len(columns):
                continue
            try:
                points.append(_as_lon_lat(float(columns[lat_index]), float(columns[lon_index])))
            except ValueError:
                continue
        else:
            numbers = [float(item) for item in re.findall(r"-?\d+(?:\.\d+)?", line)]
            if len(numbers) >= 2:
                points.append(_as_lon_lat(numbers[0], numbers[1]))
    if len(points) < 3:
        raise StudioError("CSV/TXT dosyasında en az 3 geçerli koordinat noktası bulunamadı.")
    return {"type": "Polygon", "coordinates": [_clean_ring(points)]}, None


def _parse_dxf(content: bytes) -> tuple[dict[str, Any], str | None]:
    text = content.decode("utf-8-sig", errors="replace")
    lines = [line.strip() for line in text.splitlines()]
    pairs: list[tuple[int, str]] = []
    for index in range(0, len(lines) - 1, 2):
        try:
            pairs.append((int(lines[index]), lines[index + 1]))
        except ValueError:
            continue
    polylines: list[list[tuple[float, float]]] = []
    current: list[tuple[float, float]] = []
    x_value: float | None = None
    in_polyline = False
    for code, value in pairs:
        if code == 0:
            entity = value.upper()
            if entity in {"LWPOLYLINE", "POLYLINE"}:
                if len(current) >= 3:
                    polylines.append(current)
                current = []
                x_value = None
                in_polyline = True
            elif entity == "VERTEX":
                in_polyline = True
                x_value = None
            else:
                if len(current) >= 3:
                    polylines.append(current)
                current = []
                x_value = None
                in_polyline = False
        elif in_polyline:
            try:
                if code == 10:
                    x_value = float(value)
                elif code == 20 and x_value is not None:
                    current.append(_as_lon_lat(x_value, float(value)))
                    x_value = None
            except ValueError:
                continue
    if len(current) >= 3:
        polylines.append(current)
    if not polylines:
        raise StudioError("DXF dosyasında kapalı POLYLINE veya LWPOLYLINE parsel çizgisi bulunamadı.")
    chosen = max(polylines, key=len)
    return {"type": "Polygon", "coordinates": [_clean_ring(chosen)]}, None


def parse_upload(filename: str, content: bytes) -> dict[str, Any]:
    if not content:
        raise StudioError("Dosya boş.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise StudioError("Dosya çok büyük. En fazla 5 MB yükleyebilirsiniz.")
    extension = Path(filename or "").suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise StudioError("Desteklenmeyen dosya formatı. Desteklenen türler: GeoJSON, KML, KMZ, GPX, CSV, TXT, DXF.")
    title = Path(filename or "Parsel").stem
    if extension in {".geojson", ".json"}:
        geometry, parsed_title = _parse_geojson(content)
    elif extension == ".kml":
        geometry, parsed_title = _parse_kml(content)
    elif extension == ".kmz":
        geometry, parsed_title = _parse_kmz(content)
    elif extension == ".gpx":
        geometry, parsed_title = _parse_gpx(content)
    elif extension in {".csv", ".txt"}:
        geometry, parsed_title = _parse_csv_like(content)
    else:
        geometry, parsed_title = _parse_dxf(content)
    return summarize_geometry(geometry, parsed_title or title, extension.lstrip("."))


def normalize_share(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise StudioError("Geçersiz paylaşım verisi.")
    geometry = payload.get("geometry")
    if geometry is None:
        geojson = payload.get("geojson")
        if isinstance(geojson, dict):
            geometry = geojson.get("geometry") if geojson.get("type") == "Feature" else geojson
    if geometry is None:
        raise StudioError("Paylaşılacak parsel geometrisi bulunamadı.")
    data = summarize_geometry(geometry, str(payload.get("title") or "Parsel"), "share")
    subtitle = str(payload.get("subtitle") or "").strip()[:240]
    if subtitle:
        data["subtitle"] = subtitle
    return data

