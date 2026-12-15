from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from typing import Any

import httpx

BASE_URL = os.getenv("PARSEL_HEPSIEMLAK_API_URL", "https://hepsiemlak-turkey-properties-and-projects.p.rapidapi.com").rstrip("/")
API_HOST = os.getenv("PARSEL_HEPSIEMLAK_API_HOST", "hepsiemlak-turkey-properties-and-projects.p.rapidapi.com").strip()
API_KEY = os.getenv("PARSEL_HEPSIEMLAK_RAPIDAPI_KEY", "").strip()
SOURCE_LABEL = "Hepsiemlak · üçüncü taraf API"


def configured() -> bool:
    return bool(API_KEY and API_HOST and BASE_URL)


def _fold(value: Any) -> str:
    text = str(value or "").translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")).lower()
    return " ".join(text.split())


def _slug(value: Any) -> str:
    text = _fold(value).replace("ı", "i")
    return "".join(ch if ch.isalnum() else "-" for ch in text).strip("-")


def _headers() -> dict[str, str]:
    return {
        "X-RapidAPI-Key": API_KEY,
        "X-RapidAPI-Host": API_HOST,
        "Content-Type": "application/json",
    }


def _post(payload: dict[str, Any]) -> dict[str, Any]:
    if not configured():
        raise RuntimeError("Hepsiemlak API anahtarı tanımlı değil.")
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        response = client.post(f"{BASE_URL}/v1/search", headers=_headers(), json=payload)
        try:
            body = response.json()
        except Exception:
            body = {}
        if response.status_code == 429:
            raise RuntimeError("Hepsiemlak API istek sınırına takıldı; biraz sonra tekrar deneyin.")
        if response.status_code >= 400:
            raise RuntimeError(body.get("message") or body.get("error", {}).get("message") or f"Hepsiemlak API hatası ({response.status_code}).")
        if not isinstance(body, dict):
            raise RuntimeError("Hepsiemlak API beklenmeyen bir yanıt döndürdü.")
        error = body.get("error")
        if isinstance(error, dict) or body.get("status") == "failed":
            raise RuntimeError((error or {}).get("message") if isinstance(error, dict) else "Hepsiemlak araması başarısız.")
        return body


def _price(value: Any) -> float | None:
    try:
        number = float(value)
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


def _area(row: dict[str, Any]) -> float | None:
    try:
        number = float(row.get("floorSize") or 0)
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def _enrich(rows: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    urls = [str(item.get("listingUrl") or item.get("url") or "").strip() for item in rows[:limit]]
    urls = [url for url in urls if url]
    if not urls:
        return rows
    try:
        data = _post({"detailUrls": urls, "maxResults": len(urls), "enrichDetails": True})
    except Exception:
        return rows
    enriched = {str(item.get("id") or item.get("listingId") or ""): item for item in data.get("rows") or []}
    for row in rows:
        key = str(row.get("id") or row.get("listingId") or "")
        detail = enriched.get(key)
        if not detail:
            continue
        for field in ("geo", "phones", "latitude", "longitude", "address"):
            if detail.get(field) is not None:
                row[field] = detail[field]
    return rows


def search(data: dict[str, Any], max_results: int = 500) -> dict[str, Any]:
    parcel = data.get("parcel") or {}
    city = str(parcel.get("il") or "").strip()
    county = str(parcel.get("ilce") or "").strip()
    if not city:
        raise RuntimeError("Piyasa araştırması için il bilgisi gerekli.")
    body = _post({
        "location": _slug(city),
        "channel": "sale",
        "maxResults": max(1, min(int(max_results), 500)),
        "locale": "tr",
    })
    raw_rows = [row for row in body.get("rows") or [] if isinstance(row, dict)]
    target_county = _fold(county)
    filtered = [row for row in raw_rows if not target_county or _fold(row.get("county")) == target_county]
    prices = [price for row in filtered if (price := _price(row.get("price"))) is not None]
    per_m2 = []
    for row in filtered:
        value = _price(row.get("price"))
        area = _area(row)
        if value and area:
            per_m2.append(value / area)
    filtered = _enrich(filtered, 8)
    center = ((data.get("geometry") or {}).get("center") or {})
    lat = center.get("lat")
    lon = center.get("lon")
    for row in filtered:
        geo = row.get("geo") or {}
        if lat is not None and lon is not None and geo.get("lat") is not None and geo.get("lng") is not None:
            try:
                row["distance_km"] = round(_distance_km(float(lat), float(lon), float(geo["lat"]), float(geo["lng"])), 2)
            except (TypeError, ValueError):
                pass
    filtered.sort(key=lambda row: (row.get("distance_km") is None, row.get("distance_km") or 9999, _price(row.get("price")) or float("inf")))
    for row in filtered:
        value = _price(row.get("price"))
        area = _area(row)
        row["price_per_m2"] = round(value / area, 2) if value and area else None
    return {
        "source": SOURCE_LABEL,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "city": city,
        "county": county,
        "matched": len(filtered),
        "scanned": len(raw_rows),
        "stats": {
            "count": len(prices),
            "min": round(min(prices), 2) if prices else None,
            "max": round(max(prices), 2) if prices else None,
            "median": round(sorted(prices)[len(prices) // 2], 2) if prices else None,
            "median_m2": round(sorted(per_m2)[len(per_m2) // 2], 2) if per_m2 else None,
        },
        "note": (
            "Bu sonuçlar Hepsiemlak üçüncü taraf API'sinden gelen konut ilanlarıdır; arsa/parsel fiyatı değildir. "
            "İlçe filtresi API tarafında çalışmadığı için il genelinden gelen ilanlar ilçeye göre süzülür."
        ),
        "rows": filtered[:12],
    }
