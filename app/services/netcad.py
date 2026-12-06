import json
import re
from typing import Any

import httpx
from bs4 import BeautifulSoup

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
DISCLAIMER = "Sitede Gösterilen Veriler Bilgi Amaçlıdır. Resmî İşlemlerde KULLANILAMAZ!"


def _empty(status: str, source: str, base: str, reason: str | None = None) -> dict[str, Any]:
    result = {
        "status": status,
        "provider": "netcad",
        "source": source,
        "url": base,
        "disclaimer": DISCLAIMER,
    }
    if reason:
        result["reason"] = reason
    return result


def _number(value: Any) -> float | None:
    if value is None:
        return None
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(value).replace(".", "").replace(",", "."))
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _ratio(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-"}:
        return None
    match = re.search(r"\d+(?:[.,]\d+)?", text)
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


def _dms(value: str | None) -> tuple[float | None, float | None]:
    if not value:
        return None, None
    match = re.search(r"(\d+)°\s*(\d+)'?\s*([\d.]+)?\"?\s*N\s+(\d+)°\s*(\d+)'?\s*([\d.]+)?\"?\s*E", value)
    if not match:
        return None, None
    lat = int(match.group(1)) + int(match.group(2)) / 60 + float(match.group(3) or 0) / 3600
    lon = int(match.group(4)) + int(match.group(5)) / 60 + float(match.group(6) or 0) / 3600
    return lat, lon


def _records(page: str) -> list[dict[str, Any]]:
    try:
        values = json.loads(page)
    except (TypeError, ValueError):
        return []
    if not isinstance(values, list):
        return []
    return [
        {
            "adaparsel": str(item.get("ADAPARSEL") or ""),
            "mahalle": str(item.get("TAPU_MAH_ADI") or ""),
            "ada": str(item.get("ADA") or ""),
            "object_id": item.get("OBJECTID"),
        }
        for item in values
        if item.get("OBJECTID") is not None
    ]


def _pick(records: list[dict[str, Any]], parcel: dict[str, Any]) -> dict[str, Any] | None:
    if not records:
        return None
    target = _tokens(parcel.get("mahalle"))
    if target:
        best = None
        best_score = 0
        for record in records:
            candidate = _tokens(record.get("mahalle"))
            score = len(target & candidate)
            score += sum(1 for left in target for right in candidate if left in right or right in left)
            if score > best_score:
                best, best_score = record, score
        if best is not None:
            return best
    return records[0]


def _rows(page: str) -> dict[str, str]:
    soup = BeautifulSoup(page, "html.parser")
    values: dict[str, str] = {}
    for row in soup.select(".divTableRow"):
        cells = row.select(".divTableCell")
        if len(cells) < 2:
            continue
        label = " ".join(cells[0].stripped_strings).strip()
        value = " ".join(cells[1].stripped_strings).strip()
        if label and value and value != "EMPTYROW":
            values[label] = value
    return values


def _function(value: str | None) -> str | None:
    if not value or value.strip() == "-":
        return None
    text = re.sub(r"^\s*-\s*", "", value)
    lower = text.casefold()
    if "plan notları ektedir." in lower:
        text = text[lower.index("plan notları ektedir.") + len("plan notları ektedir.") :]
    text = re.sub(r"^.*?gösterir\.", "", text).strip(" .;:-")
    match = re.search(r"([A-ZÇĞİÖŞÜ][^.;]*?)\s*\(\d[\d.,]*\s*m²\)\s*$", text)
    if match:
        text = match.group(1).strip(" .;:-")
    return text or None


def lookup(parcel: dict[str, Any], base: str, source: str) -> dict[str, Any]:
    base = base.rstrip("/") + "/"
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", source, base, "Ada/parsel numarası olmadığı için sorgu yapılamadı.")
    adaparsel = f"{ada}/{parsel_no}"

    try:
        with httpx.Client(timeout=45, follow_redirects=True, verify=False, headers={"User-Agent": USER_AGENT, "Referer": base}) as client:
            page = client.get(base)
            page.raise_for_status()
            nonce = client.cookies.get("svc_nonce")
            headers = {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json, text/javascript, */*; q=0.01"}
            if nonce:
                headers["X-Service-Nonce"] = nonce
            search = client.get(
                f"{base}service/imarsvc.aspx",
                params={"type": "adaparsel", "adaparsel": adaparsel},
                headers=headers,
            )
            search.raise_for_status()
            records = _records(search.text)
            selected = _pick(records, parcel)
            if not selected:
                return _empty("not_found", source, base, f"{adaparsel} ada/parsel kaydı bulunamadı.")
            detail = client.get(
                f"{base}imar.aspx",
                params={"parselid": selected["object_id"]},
                headers={"X-Service-Nonce": nonce} if nonce else {},
            )
            detail.raise_for_status()
            values = _rows(detail.text)
    except Exception as exc:
        return _empty("unavailable", source, base, f"Sorgu başarısız: {exc}")

    plan_text = _function(values.get("Plan Fonksiyonu") or values.get("Plan Fonksiyon") or values.get("Fonksiyon"))
    area_value = values.get("Parsel Alanı ( 1 )") or values.get("Hesap Alanı") or values.get("Parsel Alanı")
    taks = _ratio(values.get("T.A.K.S.") or values.get("T.A.K.S"))
    kaks = _ratio(values.get("K.A.K.S (Emsal)"))
    floor = _number(values.get("Kat Adedi"))
    height = _number(values.get("Bina Yüksekliği"))
    lat, lon = _dms(values.get("Coğrafi Koordinat"))
    adaparsel_text = values.get("Ada/Parsel") or adaparsel
    match = re.search(r"(\d+)\s*/\s*(\d+)", adaparsel_text)
    parsed_ada = match.group(1) if match else ada
    parsed_parsel = match.group(2) if match else parsel_no
    plan_name = values.get("Mer'i İmar Planı")
    plan = {
        "code": None,
        "label": plan_text or "Belirtilmemiş",
        "area_m2": _number(area_value),
        "max_floors": floor if floor and floor > 0 else None,
        "max_height_m": height if height and height > 0 else None,
        "density": None,
        "construction_order": None if values.get("İnşaat Nizamı") in {"-", ""} else values.get("İnşaat Nizamı"),
        "front_garden": None if values.get("Ön Bahçe") in {"-", ""} else values.get("Ön Bahçe"),
        "rear_garden": None if values.get("Arka Bahçe") in {"-", ""} else values.get("Arka Bahçe"),
        "side_garden": None if values.get("Yan Bahçe") in {"-", ""} else values.get("Yan Bahçe"),
        "plan_name": None if plan_name in {"-", ""} else plan_name,
        "phase": None,
        "description": None if values.get("Açıklama") in {"-", ""} else values.get("Açıklama"),
        "boundary_id": None,
        "taks": taks,
        "kaks": kaks,
        "taks_raw": values.get("T.A.K.S."),
        "kaks_raw": values.get("K.A.K.S (Emsal)"),
        "updated_at": None if values.get("Tasdik Tarihi") in {"-", ""} else values.get("Tasdik Tarihi"),
    }
    restrictions = []
    for label in ("Kısıtlama", "Sit Açıklama", "Plan Notları"):
        value = values.get(label)
        if value and value != "-":
            restrictions.append({"label": label, "description": value})

    result = _empty("found", source, base)
    result["url"] = f"{base}imar.aspx?parselid={selected['object_id']}"
    result["parcel"] = {
        "adaparsel": f"{parsed_ada}/{parsed_parsel}",
        "ada": parsed_ada,
        "parsel": parsed_parsel,
        "alan_m2": _number(area_value),
        "idari_mahalle": values.get("İdari Mahalle") or selected.get("mahalle"),
        "tapu_mahalle": values.get("Tapu Kütüğü") or selected.get("mahalle"),
        "pafta": None if values.get("Pafta") in {"-", ""} else values.get("Pafta"),
        "lat": lat,
        "lon": lon,
        "updated_at": None if values.get("Tasdik Tarihi") in {"-", ""} else values.get("Tasdik Tarihi"),
        "object_id": selected["object_id"],
    }
    result["plan"] = [plan]
    result["taks"] = taks
    result["kaks"] = kaks
    result["restrictions"] = restrictions
    return result
