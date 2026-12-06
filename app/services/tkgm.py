import time
from typing import Any

import httpx

from ..tr_text import tr_title

BASE = "https://cbsapi.tkgm.gov.tr/megsiswebapi.v3.1/api"
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://parselsorgu.tkgm.gov.tr",
    "Referer": "https://parselsorgu.tkgm.gov.tr/",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
}

_cache: dict[str, tuple[float, Any]] = {}
CACHE_TTL = 86400


class TkgmError(RuntimeError):
    pass


class TkgmNotFound(TkgmError):
    pass


def _get_json(path: str) -> Any:
    key = f"json:{path}"
    cached = _cache.get(key)
    if cached and time.time() - cached[0] < CACHE_TTL:
        return cached[1]
    try:
        with httpx.Client(timeout=25, follow_redirects=True, headers=HEADERS) as client:
            response = client.get(f"{BASE}{path}")
            if response.status_code == 404:
                try:
                    message = response.json().get("Message")
                except Exception:
                    message = None
                raise TkgmNotFound(message or "TKGM parsel bulunamadı.")
            response.raise_for_status()
            data = response.json()
    except TkgmError:
        raise
    except Exception as exc:
        raise TkgmError(f"TKGM isteği başarısız: {exc}") from exc
    if isinstance(data, dict) and data.get("error"):
        raise TkgmError(str(data.get("error")))
    _cache[key] = (time.time(), data)
    return data


def _features(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict) and isinstance(data.get("features"), list):
        return data["features"]
    if isinstance(data, list):
        return data
    return []


def _area_items(path: str) -> list[dict[str, Any]]:
    result = []
    for feature in _features(_get_json(path)):
        props = feature.get("properties") or feature
        item_id = props.get("id")
        item_name = props.get("text")
        if item_id is not None and item_name:
            result.append({"id": str(item_id), "name": tr_title(item_name)})
    return result


def provinces() -> list[dict[str, Any]]:
    return _area_items("/idariYapi/ilListe")


def districts(il_id: str) -> list[dict[str, Any]]:
    return _area_items(f"/idariYapi/ilceListe/{il_id}")


def neighborhoods(ilce_id: str) -> list[dict[str, Any]]:
    return _area_items(f"/idariYapi/mahalleListe/{ilce_id}")


def _number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _parcel_from_feature(feature: dict[str, Any], source: str) -> dict[str, Any]:
    if not isinstance(feature, dict) or feature.get("type") != "Feature":
        raise TkgmError("TKGM parsel geometrisi bulunamadı.")
    geometry = feature.get("geometry")
    if not geometry or geometry.get("type") not in {"Polygon", "MultiPolygon"}:
        raise TkgmError("TKGM geçerli bir parsel poligonu döndürmedi.")
    props = feature.get("properties") or {}
    return {
        "source": source,
        "il": tr_title(props.get("ilAd")),
        "ilce": tr_title(props.get("ilceAd")),
        "mahalle": tr_title(props.get("mahalleAd")),
        "mahalle_id": props.get("mahalleId"),
        "ada": str(props.get("adaNo") or ""),
        "parsel": str(props.get("parselNo") or ""),
        "alan": _number(props.get("alan")),
        "alan_text": props.get("alan"),
        "nitelik": props.get("nitelik"),
        "pafta": props.get("pafta"),
        "mevkii": props.get("mevkii"),
        "durum": props.get("durum"),
        "properties": props,
        "geometry": geometry,
    }


def parcel_by_coordinates(lat: float, lon: float) -> dict[str, Any]:
    data = _get_json(f"/parsel/{lat}/{lon}/")
    return _parcel_from_feature(data, "coordinate")


def parcel_by_ids(mahalle_id: str, ada: str, parsel: str) -> dict[str, Any]:
    data = _get_json(f"/parsel/{mahalle_id}/{ada}/{parsel}")
    return _parcel_from_feature(data, "ada_parsel")


def resolve(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("lat") is not None and payload.get("lon") is not None:
        return parcel_by_coordinates(float(payload["lat"]), float(payload["lon"]))
    mahalle_id = str(payload.get("mahalle_id") or "").strip()
    ada = str(payload.get("ada") or "").strip()
    parsel = str(payload.get("parsel") or "").strip()
    ilce_id = str(payload.get("ilce_id") or "").strip()
    if not mahalle_id or not ada or not parsel:
        raise TkgmError("Mahalle, ada ve parsel bilgisi zorunludur.")
    try:
        return parcel_by_ids(mahalle_id, ada, parsel)
    except TkgmNotFound as first_error:
        if not ilce_id:
            raise
        for neighborhood in neighborhoods(ilce_id):
            if neighborhood["id"] == mahalle_id:
                continue
            try:
                return parcel_by_ids(neighborhood["id"], ada, parsel)
            except TkgmNotFound:
                continue
        raise TkgmError(
            f"{ada}/{parsel} ada-parsel {ilce_id} ilçesindeki mahallelerde bulunamadı. "
            "Ada/parsel numaralarını kontrol et veya koordinatla dene."
        ) from first_error
