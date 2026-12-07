import re
from typing import Any

import httpx

BASE = "http://ims.manavgat.bel.tr/"
SERVICE = f"{BASE}Handlers/VemProxy.ashx"
SOURCE = "Manavgat Belediyesi E-ÇAP"
DISCLAIMER = "Manavgat E-ÇAP ekranındaki bilgiler bilgi amaçlıdır; resmî işlemlerde kullanılamaz."
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def _empty(status: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "manavgat",
        "source": SOURCE,
        "url": BASE,
        "disclaimer": DISCLAIMER,
    }
    if reason:
        result["reason"] = reason
    return result


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text or None


def _number(value: Any) -> float | None:
    if value is None:
        return None
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(value))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def _tokens(value: Any) -> set[str]:
    text = str(value or "").casefold()
    for source, target in {"ı": "i", "ü": "u", "ş": "s", "ğ": "g", "ö": "o", "ç": "c", "â": "a", "î": "i"}.items():
        text = text.replace(source, target)
    return {item for item in re.split(r"[^a-z0-9]+", text) if item and item not in {"mahalle", "mahallesi"}}


def _get(properties: dict[str, Any], *names: str) -> Any:
    normalized = {str(key).casefold().replace("i̇", "i"): value for key, value in properties.items()}
    for name in names:
        value = normalized.get(name.casefold())
        if value is not None:
            return value
    return None


def _pick(features: list[dict[str, Any]], parcel: dict[str, Any]) -> dict[str, Any] | None:
    if not features:
        return None
    target = _tokens(parcel.get("mahalle"))
    if target:
        best = None
        best_score = 0
        for feature in features:
            props = feature.get("properties") or {}
            candidate = _tokens(_get(props, "mahalle", "tapu_mahalle", "idari_mahalle"))
            score = len(target & candidate)
            score += sum(1 for left in target for right in candidate if left in right or right in left)
            if score > best_score:
                best, best_score = feature, score
        if best is not None:
            return best
    return features[0]


def _coordinates(geometry: dict[str, Any]) -> tuple[float | None, float | None]:
    if geometry.get("type") == "Polygon":
        points = geometry.get("coordinates", [[]])[0]
    elif geometry.get("type") == "MultiPolygon":
        points = geometry.get("coordinates", [[[]]])[0][0]
    else:
        return None, None
    if not points:
        return None, None
    lon = sum(float(point[0]) for point in points) / len(points)
    lat = sum(float(point[1]) for point in points) / len(points)
    return lat, lon


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if ilce.casefold() != "manavgat":
        return _empty("not_applicable", f"Manavgat E-ÇAP yalnızca Manavgat için sorgulanıyor; parsel ilçesi: {ilce or 'bilinmiyor'}.")
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", "Ada/parsel numarası olmadığı için Manavgat E-ÇAP sorgusu yapılamadı.")

    adaparsel = f"{ada}/{parsel_no}"
    try:
        with httpx.Client(timeout=45, follow_redirects=True, verify=False) as client:
            response = client.get(
                SERVICE,
                params={
                    "service": "WFS",
                    "version": "2.0.0",
                    "request": "GetFeature",
                    "typeName": "manavgat_spatial:PARSEL_ALN2",
                    "outputFormat": "application/json",
                    "srsname": "EPSG:4326",
                    "cql_filter": f"bel_nesneadi='{adaparsel}'",
                },
                headers={"User-Agent": USER_AGENT, "Referer": BASE},
            )
            response.raise_for_status()
            data = response.json()
    except Exception as exc:
        return _empty("unavailable", f"Manavgat E-ÇAP sorgusu başarısız: {exc}")

    features = data.get("features") if isinstance(data, dict) else []
    selected = _pick(features if isinstance(features, list) else [], parcel)
    if not selected:
        return _empty("not_found", f"Manavgat E-ÇAP'ta {adaparsel} ada/parsel kaydı bulunamadı.")
    props = selected.get("properties") or {}

    taks_raw = _text(_get(props, "taks"))
    kaks_raw = _text(_get(props, "kaks")) or _text(_get(props, "emsal"))
    taks = _number(taks_raw)
    kaks = _number(kaks_raw)
    floor_value = _number(_get(props, "katsayisi", "kat_adedi"))
    height_value = _number(_get(props, "hmax", "bina_yuksekligi"))
    geometry = selected.get("geometry") or {}
    lat, lon = _coordinates(geometry)
    plan_label = _text(_get(props, "kullanim")) or "Belirtilmemiş"
    plan_name = _text(_get(props, "plan_adi"))
    description = _text(_get(props, "aciklama")) or _text(_get(props, "pln_durum"))
    restrictions = []
    plan_note = _text(_get(props, "pln_not"))
    if plan_note:
        restrictions.append({"label": "Plan Notu", "description": plan_note})

    plan = {
        "code": None,
        "label": plan_label,
        "area_m2": None,
        "max_floors": floor_value if floor_value and floor_value > 0 else None,
        "max_height_m": height_value if height_value and height_value > 0 else None,
        "density": None,
        "construction_order": _text(_get(props, "nİzam", "nizam")),
        "front_garden": _text(_get(props, "oncekme")),
        "rear_garden": _text(_get(props, "arkacephe")),
        "side_garden": _text(_get(props, "yancekme")),
        "plan_name": plan_name,
        "phase": None,
        "description": description,
        "boundary_id": selected.get("id"),
        "taks": taks,
        "kaks": kaks,
        "taks_raw": taks_raw,
        "kaks_raw": kaks_raw,
        "updated_at": _text(_get(props, "plan_tarih", "tasdik_tarihi")),
    }

    mahalle = _text(_get(props, "mahalle"))
    result = _empty("found")
    result["url"] = f"{BASE}Projects/MANAVGAT/Pages/ECAP-VEM.aspx"
    result["parcel"] = {
        "adaparsel": _text(_get(props, "adaparsel")) or adaparsel,
        "ada": ada,
        "parsel": parsel_no,
        "alan_m2": _number(_get(props, "yuzolcumu", "alan")),
        "idari_mahalle": mahalle,
        "tapu_mahalle": mahalle,
        "pafta": None,
        "lat": lat,
        "lon": lon,
        "updated_at": _text(_get(props, "plan_tarih", "tasdik_tarihi")),
        "object_id": selected.get("id"),
    }
    result["plan"] = [plan]
    result["taks"] = taks
    result["kaks"] = kaks
    result["restrictions"] = restrictions
    return result
