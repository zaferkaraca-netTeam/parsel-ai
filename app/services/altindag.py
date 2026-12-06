import json
import re
from typing import Any

import httpx

BASE_URL = "https://kentrehberi.altindag.bel.tr/"
SERVICE_URL = "https://kentrehberiservice.altindag.bel.tr"
SOURCE = "Altındağ Belediyesi Kent Rehberi"
DISCLAIMER = "Bu imar durumu bilgi amaçlıdır; resmî işlemlerde kullanılamaz. Hata durumunda resmî kayıtlar geçerlidir."
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def _empty(status: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "altindag",
        "source": SOURCE,
        "url": BASE_URL,
        "disclaimer": DISCLAIMER,
    }
    if reason:
        result["reason"] = reason
    return result


def _number(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-", "0"} and text != "0":
        return None
    match = re.search(r"-?\d+(?:[.,]\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def _ratio(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-", "0"} and text != "0":
        return None
    match = re.search(r"-?\d+(?:[.,]\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-", "0"}:
        return None
    return text


def _tokens(value: Any) -> set[str]:
    text = str(value or "").casefold()
    for source, target in {"ı": "i", "ü": "u", "ş": "s", "ğ": "g", "ö": "o", "ç": "c", "â": "a", "î": "i"}.items():
        text = text.replace(source, target)
    return {item for item in re.split(r"[^a-z0-9]+", text) if item and item not in {"mahalle", "mahallesi"}}


def _pick(features: list[dict[str, Any]], parcel: dict[str, Any]) -> dict[str, Any] | None:
    if not features:
        return None
    target = _tokens(parcel.get("mahalle"))
    if target:
        best = None
        best_score = 0
        for feature in features:
            props = feature.get("properties") or {}
            candidate = _tokens(props.get("mahalle_ad") or props.get("tapu_mahalle_adi"))
            score = len(target & candidate)
            score += sum(1 for left in target for right in candidate if left in right or right in left)
            if score > best_score:
                best, best_score = feature, score
        if best is not None:
            return best
    return features[0]


def _escape(value: str) -> str:
    return value.replace("'", "''")


def _query(client: httpx.Client, ada: str, parsel_no: str, active: bool) -> list[dict[str, Any]]:
    where = f"ada_no = '{_escape(ada)}' and ad = '{_escape(parsel_no)}'"
    if active:
        where += " and active = true"
    body = {
        "name": "teo_kbs_parsel",
        "outputFields": ["*"],
        "whereClause": where,
        "dataSourceName": "altindag",
        "outputSpatialReference": "23210",
        "prefixClause": "",
        "postfixClause": "",
    }
    response = client.post(f"{SERVICE_URL}/TeoQuery/SearchByQueryFilter", json=body)
    response.raise_for_status()
    payload = response.json()
    if payload.get("statusCode") != 0:
        raise RuntimeError(payload.get("errorFormat") or "Altındağ servisi hata döndürdü.")
    data = payload.get("data")
    if isinstance(data, str):
        data = json.loads(data) if data else {}
    if not isinstance(data, dict):
        return []
    features = data.get("features")
    return features if isinstance(features, list) else []


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if ilce.casefold() not in {"altındağ", "altindağ", "altindag"}:
        return _empty("not_applicable", f"Altındağ Kent Rehberi yalnızca Altındağ için sorgulanıyor; parsel ilçesi: {ilce or 'bilinmiyor'}.")
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", "Ada/parsel numarası olmadığı için Altındağ sorgusu yapılamadı.")

    headers = {
        "User-Agent": USER_AGENT,
        "Referer": BASE_URL,
        "Origin": "https://kentrehberi.altindag.bel.tr",
        "Accept": "application/json, text/javascript, */*; q=0.01",
    }
    try:
        with httpx.Client(timeout=40, follow_redirects=True, verify=False, headers=headers) as client:
            auth = client.get(f"{SERVICE_URL}/TeoKbs/AuthenticateGuest")
            auth.raise_for_status()
            features = _query(client, ada, parsel_no, active=True)
            if not features:
                features = _query(client, ada, parsel_no, active=False)
    except Exception as exc:
        return _empty("unavailable", f"Altındağ Kent Rehberi sorgusu başarısız: {exc}")

    feature = _pick(features, parcel)
    if not feature:
        return _empty("not_found", f"Altındağ Kent Rehberi'nde {ada}/{parsel_no} ada/parsel kaydı bulunamadı.")
    props = feature.get("properties") or {}
    object_id = feature.get("id") or props.get("oid")

    taks = _ratio(props.get("taks"))
    kaks = _ratio(props.get("kaks"))
    emsal = _ratio(props.get("nc_emsal"))
    if kaks is None:
        kaks = emsal
    max_floors = _number(props.get("nc_kat_adedi"))
    max_height = _number(props.get("nc_maks_hmaks"))
    plan_label = _text(props.get("nc_fonksiyon_adi"))
    area = _number(props.get("alan"))
    plan = {
        "code": _text(props.get("plan_id")),
        "label": plan_label or "Belirtilmemiş",
        "area_m2": area,
        "max_floors": max_floors if max_floors and max_floors > 0 else None,
        "max_height_m": max_height if max_height and max_height > 0 else None,
        "density": None,
        "construction_order": _text(props.get("nc_insaat_nizami")),
        "front_garden": None,
        "rear_garden": None,
        "side_garden": None,
        "plan_name": None,
        "phase": None,
        "description": _text(props.get("aciklama")),
        "boundary_id": object_id,
        "taks": taks,
        "kaks": kaks,
        "emsal": emsal,
        "taks_raw": props.get("taks"),
        "kaks_raw": props.get("kaks"),
        "emsal_raw": props.get("nc_emsal"),
        "updated_at": None,
    }
    restrictions = []
    if _text(props.get("imar_kisit")):
        restrictions.append({"label": "İmar kısıtı", "description": str(props.get("imar_kisit"))})

    result = _empty("found")
    result["parcel"] = {
        "adaparsel": _text(props.get("ada_parsel")) or f"{ada}/{parsel_no}",
        "ada": _text(props.get("ada_no")) or ada,
        "parsel": _text(props.get("ad")) or parsel_no,
        "alan_m2": area,
        "idari_mahalle": _text(props.get("mahalle_ad")),
        "tapu_mahalle": _text(props.get("tapu_mahalle_adi")),
        "pafta": _text(props.get("pafta_no")),
        "lat": None,
        "lon": None,
        "updated_at": None,
        "object_id": object_id,
    }
    result["plan"] = [plan]
    result["taks"] = taks
    result["kaks"] = kaks
    result["emsal"] = emsal
    result["restrictions"] = restrictions
    result["attributes"] = {
        "ada_parsel": props.get("ada_parsel"),
        "pafta_no": props.get("pafta_no"),
        "plan_id": props.get("plan_id"),
        "imar_durum": props.get("imar_durum"),
        "parsel_durum": props.get("parsel_durum"),
        "parsel_vasif": props.get("parsel_vasif"),
        "fonksiyon": props.get("nc_fonksiyon_adi"),
        "insaat_nizami": props.get("nc_insaat_nizami"),
        "kat_adedi": props.get("nc_kat_adedi"),
        "hmaks": props.get("nc_maks_hmaks"),
        "taks": props.get("taks"),
        "kaks": props.get("kaks"),
        "emsal": props.get("nc_emsal"),
    }
    return result
