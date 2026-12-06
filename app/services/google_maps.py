import os
from typing import Any

import httpx


class GoogleMapsError(RuntimeError):
    pass


def _key() -> str:
    key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    if not key:
        raise GoogleMapsError("GOOGLE_MAPS_API_KEY tanımlı değil.")
    return key


def _get(url: str, params: dict[str, Any], timeout: float = 45) -> httpx.Response:
    params = {**params, "key": _key()}
    try:
        response = httpx.get(url, params=params, timeout=timeout, follow_redirects=True)
        response.raise_for_status()
        return response
    except Exception as exc:
        raise GoogleMapsError(f"Google Maps isteği başarısız: {exc}") from exc


def static_map(
    center: dict[str, float],
    zoom: int,
    path: list[tuple[float, float]] | None = None,
    maptype: str = "satellite",
    size: str = "640x640",
    scale: int = 2,
) -> bytes:
    params: dict[str, Any] = {
        "center": f"{center['lat']},{center['lon']}",
        "zoom": str(zoom),
        "size": size,
        "scale": str(scale),
        "maptype": maptype,
        "format": "png",
        "language": "tr",
        "region": "tr",
    }
    if path:
        points = "|".join(f"{lat},{lon}" for lat, lon in path)
        params["path"] = f"color:0xff5b48ff|weight:3|fillcolor:0xff5b4833|{points}"
    response = _get("https://maps.googleapis.com/maps/api/staticmap", params)
    if not response.headers.get("content-type", "").startswith("image/"):
        raise GoogleMapsError("Google Static Maps görsel döndürmedi.")
    return response.content


def reverse_geocode(center: dict[str, float]) -> dict[str, Any]:
    response = _get(
        "https://maps.googleapis.com/maps/api/geocode/json",
        {"latlng": f"{center['lat']},{center['lon']}", "language": "tr", "region": "tr"},
    )
    data = response.json()
    results = data.get("results") or []
    if not results:
        return {"formatted_address": None, "components": [], "place_id": None}
    first = results[0]
    return {
        "formatted_address": first.get("formatted_address"),
        "place_id": first.get("place_id"),
        "components": first.get("address_components") or [],
    }


def elevation(center: dict[str, float]) -> float | None:
    response = _get(
        "https://maps.googleapis.com/maps/api/elevation/json",
        {"locations": f"{center['lat']},{center['lon']}"},
    )
    data = response.json()
    results = data.get("results") or []
    if not results:
        return None
    return round(float(results[0].get("elevation", 0.0)), 1)


def _distance_m(a: dict[str, float], b: dict[str, float]) -> float:
    from math import asin, cos, radians, sin, sqrt

    dlat = radians(b["lat"] - a["lat"])
    dlon = radians(b["lon"] - a["lon"])
    h = sin(dlat / 2) ** 2 + cos(radians(a["lat"])) * cos(radians(b["lat"])) * sin(dlon / 2) ** 2
    return 2 * 6371000 * asin(sqrt(h))


def _streetview_meta(center: dict[str, float]) -> dict[str, Any] | None:
    try:
        meta = _get(
            "https://maps.googleapis.com/maps/api/streetview/metadata",
            {"location": f"{center['lat']},{center['lon']}", "source": "outdoor", "radius": "50"},
        ).json()
        if meta.get("status") != "OK":
            return None
        pano = meta.get("location") or {}
        if pano.get("lat") is None or pano.get("lng") is None:
            return None
        if _distance_m(center, {"lat": float(pano["lat"]), "lon": float(pano["lng"])}) > 120:
            return None
        return pano
    except Exception:
        return None


def _streetview_image(center: dict[str, float], heading: int) -> bytes | None:
    try:
        response = _get(
            "https://maps.googleapis.com/maps/api/streetview",
            {
                "location": f"{center['lat']},{center['lon']}",
                "size": "640x640",
                "fov": "90",
                "pitch": "0",
                "heading": str(heading),
                "source": "outdoor",
                "radius": "50",
                "language": "tr",
                "region": "tr",
            },
        )
        if response.headers.get("content-type", "").startswith("image/"):
            return response.content
    except Exception:
        return None
    return None


def streetviews(center: dict[str, float]) -> dict[int, bytes]:
    if not _streetview_meta(center):
        return {}
    images = {}
    for heading in (0, 90, 180, 270):
        image = _streetview_image(center, heading)
        if image:
            images[heading] = image
    return images


def streetview(center: dict[str, float]) -> bytes | None:
    return streetviews(center).get(0)


def nearby_places(center: dict[str, float], radius: int = 1200) -> list[dict[str, Any]]:
    try:
        response = _get(
            "https://maps.googleapis.com/maps/api/place/nearbysearch/json",
            {
                "location": f"{center['lat']},{center['lon']}",
                "radius": str(radius),
                "language": "tr",
            },
        )
        data = response.json()
    except Exception:
        return []
    places = []
    for item in (data.get("results") or [])[:12]:
        places.append(
            {
                "name": item.get("name"),
                "vicinity": item.get("vicinity"),
                "rating": item.get("rating"),
                "user_ratings_total": item.get("user_ratings_total"),
                "types": item.get("types") or [],
                "lat": (item.get("geometry") or {}).get("location", {}).get("lat"),
                "lon": (item.get("geometry") or {}).get("location", {}).get("lng"),
            }
        )
    return places
