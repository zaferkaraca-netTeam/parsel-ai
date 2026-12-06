import html
import json
import re
from typing import Any

import httpx

BASE = "https://e-imar.esenyurt.bel.tr/"
SOURCE = "Esenyurt Belediyesi E-İmar"
DISCLAIMER = "Esenyurt E-İmar ekranındaki bilgiler bilgi amaçlıdır; resmî işlemlerde kullanılamaz."
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def _empty(status: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "esenyurt",
        "source": SOURCE,
        "url": BASE,
        "disclaimer": DISCLAIMER,
    }
    if reason:
        result["reason"] = reason
    return result


def _number(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-"}:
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
    return text or None


def _field(page: str, label: str) -> str | None:
    match = re.search(
        rf"{re.escape(label)}\s*:\s*</span>\s*([^<]+)",
        page,
        re.I,
    )
    return _text(html.unescape(match.group(1))) if match else None


def _details(page: str) -> list[dict[str, Any]]:
    match = re.search(r"var\s+details\s*=\s*(\[.*?\])\s*;", page, re.S)
    if not match:
        return []
    try:
        data = json.loads(match.group(1))
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


def _plan(item: dict[str, Any]) -> dict[str, Any]:
    label = _text(item.get("FonksiyonAdi")) or "Belirtilmemiş"
    return {
        "code": _text(item.get("TamAd")),
        "label": label,
        "area_m2": _number(item.get("KesisimAlani")),
        "max_floors": _number(item.get("KatAdedi")) if (_number(item.get("KatAdedi")) or 0) > 0 else None,
        "max_height_m": _number(item.get("Yukseklik")) if (_number(item.get("Yukseklik")) or 0) > 0 else None,
        "density": None,
        "construction_order": _text(item.get("InsaatNizam")),
        "front_garden": _text(item.get("OnBahce")),
        "rear_garden": _text(item.get("ArkaBahce")),
        "side_garden": _text(item.get("YanBahce")),
        "plan_name": None,
        "phase": None,
        "description": None,
        "boundary_id": item.get("PlanSinirRef"),
        "taks": _number(item.get("Taks")),
        "kaks": _number(item.get("Kaks")),
        "taks_raw": item.get("Taks"),
        "kaks_raw": item.get("Kaks"),
        "updated_at": _text(item.get("TasdikTarihi")),
    }


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if ilce.casefold() not in {"esenyurt"}:
        return _empty("not_applicable", f"Esenyurt E-İmar yalnızca Esenyurt için sorgulanıyor; parsel ilçesi: {ilce or 'bilinmiyor'}.")
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", "Ada/parsel numarası olmadığı için Esenyurt sorgusu yapılamadı.")

    headers = {
        "User-Agent": USER_AGENT,
        "Referer": BASE,
        "Origin": "https://e-imar.esenyurt.bel.tr",
        "X-Requested-With": "XMLHttpRequest",
    }
    try:
        with httpx.Client(timeout=45, follow_redirects=True, verify=False, headers=headers) as client:
            client.get(BASE)
            search = client.post(
                f"{BASE}Home/ParselleriGetir",
                data={"mahalleid": "0", "ada": ada, "parsel": parsel_no},
            )
            search.raise_for_status()
            page = html.unescape(search.text)
            if "Bulunamadı" in search.text:
                return _empty("not_found", f"Esenyurt E-İmar'da {ada}/{parsel_no} ada/parsel kaydı bulunamadı.")
            guid_match = re.search(r"ParselBelgeGetir\('([^']+)'\)", page)
            if not guid_match:
                return _empty("not_found", f"Esenyurt E-İmar'da {ada}/{parsel_no} için parsel kimliği bulunamadı.")
            detail = client.post(f"{BASE}ImarBelgesi", data={"parsel_guid": guid_match.group(1)})
            detail.raise_for_status()
            records = _details(detail.text)
    except Exception as exc:
        return _empty("unavailable", f"Esenyurt E-İmar sorgusu başarısız: {exc}")

    if not records:
        return _empty("not_found", f"Esenyurt E-İmar'da {ada}/{parsel_no} için imar detayı bulunamadı.")
    head = records[0]
    plans = [_plan(item) for item in records]
    seen = set()
    unique = []
    for item in plans:
        key = (item.get("code"), item.get("label"), item.get("area_m2"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)

    result = _empty("found")
    result["parcel"] = {
        "adaparsel": f"{_text(head.get('AdaNo')) or ada}/{_text(head.get('ParselNo')) or parsel_no}",
        "ada": _text(head.get("AdaNo")) or ada,
        "parsel": _text(head.get("ParselNo")) or parsel_no,
        "alan_m2": _number(head.get("ParselAlani")) or _number(head.get("TapuAlan")),
        "idari_mahalle": _text(head.get("IdariMahalleAd")),
        "tapu_mahalle": _text(head.get("TapuMahalleAd")),
        "pafta": None,
        "lat": None,
        "lon": None,
        "updated_at": _text(head.get("TasdikTarihi")),
    }
    result["plan"] = unique
    result["taks"] = next((item.get("taks") for item in unique if item.get("taks") is not None), None)
    result["kaks"] = next((item.get("kaks") for item in unique if item.get("kaks") is not None), None)
    result["restrictions"] = []
    return result
