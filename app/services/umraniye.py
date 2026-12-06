import re
from typing import Any

import httpx
from bs4 import BeautifulSoup

INDEX_URL = "https://webgis.umraniye.bel.tr/imardurumu/index.aspx"
SERVICE_URL = "https://webgis.umraniye.bel.tr/imardurumu/service/imarsvc.aspx"
IMAR_URL = "https://webgis.umraniye.bel.tr/imardurumu/imar.aspx"
SOURCE = "Ümraniye Belediyesi E-İmar"
DISCLAIMER = "YALNIZCA BİLGİ AMAÇLIDIR. Herhangi bir resmi işlem için kullanılamaz."
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def _empty(status: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "umraniye",
        "source": SOURCE,
        "url": INDEX_URL,
        "disclaimer": DISCLAIMER,
    }
    if reason:
        result["reason"] = reason
    return result


def _number(value: Any) -> float | None:
    if value is None:
        return None
    match = re.search(r"\d+(?:[.,]\d+)?", str(value))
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
    if text in {"", "-"}:
        return None
    values = re.findall(r"\d+(?:[.,]\d+)?", text)
    if not values:
        return None
    try:
        return float(values[-1].replace(",", "."))
    except ValueError:
        return None


def _dms(value: str | None) -> tuple[float | None, float | None]:
    if not value:
        return None, None
    match = re.search(r"(\d+)°\s*(\d+)'?\s*([\d.]+)?\"?\s*N\s+(\d+)°\s*(\d+)'?\s*([\d.]+)?\"?\s*E", value)
    if not match:
        return None, None
    lat = int(match.group(1)) + int(match.group(2)) / 60 + float(match.group(3) or 0) / 3600
    lon = int(match.group(4)) + int(match.group(5)) / 60 + float(match.group(6) or 0) / 3600
    return lat, lon


def _rows(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "html.parser")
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


def _function(value: str | None) -> tuple[str | None, float | None]:
    if not value:
        return None, None
    match = re.match(r"^(.*?)\s*\(([\d.,]+)\s*m²\)", value)
    if match:
        return match.group(1).strip(), _number(match.group(2))
    return value.strip(), None


def _name_tokens(value: Any) -> set[str]:
    text = str(value or "").casefold().replace("ı", "i").replace("ü", "u").replace("ş", "s").replace("ğ", "g").replace("ö", "o").replace("ç", "c")
    return {item for item in re.split(r"[^a-z0-9]+", text) if item and item not in {"mahalle", "mahallesi", "adali"}}


def _pick(records: list[dict[str, Any]], parcel: dict[str, Any]) -> dict[str, Any] | None:
    if not records:
        return None
    target = _name_tokens(parcel.get("mahalle"))
    if target:
        best = None
        best_score = 0
        for record in records:
            candidate = _name_tokens(record.get("TAPU_MAH_ADI"))
            score = len(target & candidate)
            score += sum(1 for left in target for right in candidate if left in right or right in left)
            if score > best_score:
                best, best_score = record, score
        if best is not None:
            return best
    return records[0]


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if ilce.casefold() != "ümraniye":
        return _empty("not_applicable", f"Ümraniye E-İmar yalnızca Ümraniye için sorgulanıyor; parsel ilçesi: {ilce or 'bilinmiyor'}.")
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", "Ada/parsel numarası olmadığı için Ümraniye E-İmar sorgusu yapılamadı.")

    try:
        with httpx.Client(timeout=40, follow_redirects=True, verify=False) as client:
            page = client.get(INDEX_URL, headers={"User-Agent": USER_AGENT})
            page.raise_for_status()
            nonce = client.cookies.get("svc_nonce")
            if not nonce:
                raise RuntimeError("Ümraniye servis oturumu alınamadı.")
            headers = {
                "User-Agent": USER_AGENT,
                "Referer": INDEX_URL,
                "X-Service-Nonce": nonce,
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "application/json, text/javascript, */*; q=0.01",
            }
            search = client.get(
                SERVICE_URL,
                params={"type": "adaparsel", "adaparsel": f"{ada}/{parsel_no}"},
                headers=headers,
            )
            search.raise_for_status()
            records = search.json()
            record = _pick(records if isinstance(records, list) else [], parcel)
            if not record:
                return _empty("not_found", f"Ümraniye E-İmar'da {ada}/{parsel_no} ada/parsel kaydı bulunamadı.")
            object_id = record.get("OBJECTID")
            if object_id is None:
                return _empty("not_found", "Ümraniye E-İmar parsel kimliği bulunamadı.")
            report = client.get(IMAR_URL, params={"parselid": object_id}, headers=headers)
            report.raise_for_status()
            attrs = _rows(report.text)
    except Exception as exc:
        return _empty("unavailable", f"Ümraniye E-İmar sorgusu başarısız: {exc}")

    function_label, function_area = _function(attrs.get("Fonksiyon (Parselin Fonksiyonda Kalan Alanı)"))
    taks_raw = attrs.get("T.A.K.S")
    kaks_raw = attrs.get("K.A.K.S (Emsal)")
    taks = _ratio(taks_raw)
    kaks = _ratio(kaks_raw)
    max_floors = _number(attrs.get("Kat Adedi"))
    lat, lon = _dms(attrs.get("Coğrafi Koordinat"))
    plan = [
        {
            "code": None,
            "label": function_label,
            "area_m2": function_area,
            "max_floors": max_floors,
            "max_height_m": _number(attrs.get("Bina Yüksekliği")),
            "density": None,
            "construction_order": attrs.get("İnşaat Nizamı"),
            "front_garden": attrs.get("Ön Bahçe"),
            "rear_garden": attrs.get("Arka Bahçe"),
            "side_garden": attrs.get("Yan Bahçe"),
            "plan_name": attrs.get("Mer'i İmar Planı"),
            "phase": attrs.get("Etap Bilgisi"),
            "description": attrs.get("Açıklama"),
            "taks": taks,
            "kaks": kaks,
            "taks_raw": taks_raw,
            "kaks_raw": kaks_raw,
            "boundary_id": object_id,
            "updated_at": attrs.get("Tasdik Tarihi"),
        }
    ]
    restrictions = []
    if attrs.get("Kısıtlama"):
        restrictions.append({"label": "Kısıtlama", "description": attrs["Kısıtlama"]})

    result = _empty("found")
    result["url"] = f"{IMAR_URL}?parselid={object_id}"
    result["parcel"] = {
        "adaparsel": f"{ada}/{parsel_no}",
        "ada": ada,
        "parsel": parsel_no,
        "alan_m2": _number(attrs.get("Parsel Alanı")),
        "idari_mahalle": attrs.get("İdari Mahalle") or record.get("TAPU_MAH_ADI"),
        "tapu_mahalle": attrs.get("Tapu Kütüğü") or record.get("TAPU_MAH_ADI"),
        "pafta": attrs.get("Pafta"),
        "lat": lat,
        "lon": lon,
        "updated_at": attrs.get("Tasdik Tarihi"),
        "object_id": object_id,
        "sokak": attrs.get("Cadde / Sokak"),
        "kapi_no": attrs.get("Kapı No"),
    }
    result["plan"] = plan
    result["taks"] = taks
    result["kaks"] = kaks
    result["restrictions"] = restrictions
    result["attributes"] = attrs
    return result
