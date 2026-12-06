import re
from typing import Any

import fitz
import httpx

APPLICATION_CODE = "GISOFT_GIS_WEB_CLIENT"
DISCLAIMER = "GiSoft CBS E-İmar ekranındaki bilgiler bilgi amaçlıdır; resmî işlemlerde kullanılamaz."
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"

SITES: dict[str, tuple[str, str]] = {
    "beylikduzu": ("https://cbs.beylikduzu.istanbul/GiSoftGis/", "Beylikdüzü Belediyesi E-İmar"),
    "sariyer": ("https://cbs.sariyer.bel.tr/GiSoftGis/", "Sarıyer Belediyesi E-İmar"),
    "beykoz": ("https://cbs.beykoz.bel.tr/GiSoftGis/", "Beykoz Belediyesi E-İmar"),
    "kagithane": ("https://cbs.kagithane.bel.tr/GiSoftGis/", "Kağıthane Belediyesi E-İmar"),
    "sultanbeyli": ("https://cbs.sultanbeyli.bel.tr/GiSoftGis/", "Sultanbeyli Belediyesi E-İmar"),
}


def _empty(status: str, base: str, source: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "gisoft",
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
    text = str(value).strip()
    if text in {"", "-", "Belirtilmemiş"}:
        return None
    match = re.search(r"-?\d[\d.,]*", text)
    if not match:
        return None
    number = match.group(0)
    if "," in number and "." in number:
        if number.rfind(",") > number.rfind("."):
            number = number.replace(".", "").replace(",", ".")
        else:
            number = number.replace(",", "")
    elif "," in number:
        number = number.replace(",", ".")
    try:
        return float(number)
    except ValueError:
        return None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return None if text in {"", "-", "Belirtilmemiş"} else text


def _token(client: httpx.Client, base: str) -> str:
    response = client.get(f"{base}rest/application", params={"applicationCode": APPLICATION_CODE})
    response.raise_for_status()
    token = response.headers.get("X-Auth-Token")
    if not token:
        raise RuntimeError("GiSoft anonim oturum token'ı alınamadı.")
    return token


def _search(client: httpx.Client, base: str, token: str, ada: str, parsel: str) -> dict[str, Any] | None:
    response = client.post(
        f"{base}rest/entity/cache/list",
        headers={"X-Auth-Token": token, "Content-Type": "application/json;charset=UTF-8"},
        json={
            "entityAliasItemIndexMap": {"parcel": 0, "door": 0},
            "filterValue": f"{ada}/{parsel}",
            "maxResultCount": 20,
            "includeDeletedRecords": False,
        },
    )
    response.raise_for_status()
    models = [
        item
        for item in (response.json().get("entityCacheModelList") or [])
        if item.get("entityAlias") == "parcel"
    ]
    if not models:
        return None
    exact = f"{ada}/{parsel}"
    for item in models:
        if exact in str(item.get("label") or ""):
            return item
    return models[0]


def _pdf_text(pdf: bytes) -> str:
    with fitz.open(stream=pdf, filetype="pdf") as document:
        return "\n".join(page.get_text("text", sort=True) for page in document)


def _line_value(lines: list[str], label: str) -> str | None:
    for line in lines:
        if label in line:
            value = line.split(label, 1)[1].strip()
            return value or None
    return None


def _block_value(text: str, label: str, next_labels: tuple[str, ...] = ()) -> str | None:
    pattern = re.escape(label) + r"\s+([^\n]+)"
    match = re.search(pattern, text)
    if not match:
        return None
    value = match.group(1)
    for next_label in next_labels:
        value = value.split(next_label, 1)[0]
    return _text(value)


def _dms(text: str) -> tuple[float | None, float | None]:
    match = re.search(r"(\d+)°\s*(\d+)'?\s*([\d.]+)?\"?\s*N\s+(\d+)°\s*(\d+)'?\s*([\d.]+)?\"?\s*E", text)
    if not match:
        return None, None
    lat = int(match.group(1)) + int(match.group(2)) / 60 + float(match.group(3) or 0) / 3600
    lon = int(match.group(4)) + int(match.group(5)) / 60 + float(match.group(6) or 0) / 3600
    return lat, lon


def _parse(text: str, ada: str, parsel: str, base: str, source: str) -> dict[str, Any]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    header = next((line for line in lines if line.startswith("Mahalle") and "Pafta" in line and "Ada" in line), None)
    mahalle = pafta = None
    header_area = None
    header_ada = ada
    header_parsel = parsel
    if header:
        index = lines.index(header)
        values = lines[index + 1].split() if index + 1 < len(lines) else []
        if len(values) >= 5:
            mahalle, pafta, header_ada, header_parsel, header_area = values[:5]

    plan_name = _block_value(text, "Plan Adı", ("Plan Ölçeği", "Tasdik Tarihi"))
    function = _block_value(text, "Fonksiyon Adı", ("Kat Adedi", "Maks Kat Adedi"))
    function_label = function
    function_area = None
    if function:
        match = re.match(r"(.*?)\s*-\s*([\d.,]+)\s*m²", function)
        if match:
            function_label, function_area = match.group(1).strip(), _number(match.group(2))
    taks = kaks = emsal = None
    match = re.search(r"Taks\s+(\S+)\s+Kaks\s+(\S+)", text)
    if match:
        taks = _number(match.group(1))
        kaks = _number(match.group(2))
    match = re.search(r"Emsal\s+(\S+)", text)
    if match:
        emsal = _number(match.group(1))
    match = re.search(r"Kat Adedi\s+(\S+)\s+Maks Kat Adedi\s+(\S+)", text)
    max_floors = _number(match.group(2)) if match else None
    match = re.search(r"Hmaks\s+(\S+)", text)
    max_height = _number(match.group(1)) if match else None
    match = re.search(r"İnşaat Nizamı\s+(.+)", text)
    construction = _text(match.group(1)) if match else None
    match = re.search(r"Ön Bahçe Mesafesi\s+(\S+)", text)
    front = _text(match.group(1)) if match else None
    match = re.search(r"Arka Bahçe Mesafesi\s+(\S+)", text)
    rear = _text(match.group(1)) if match else None
    match = re.search(r"Yan Bahçe Mesafesi\s+(\S+)", text)
    side = _text(match.group(1)) if match else None
    match = re.search(r"Plan Ölçeği\s+(.+?)\s+Tasdik Tarihi\s+(\S+)", text)
    updated = match.group(2) if match else None
    lat, lon = _dms(text)
    area = _number(header_area)

    plan = {
        "code": None,
        "label": _text(function_label) or "Belirtilmemiş",
        "area_m2": function_area or area,
        "max_floors": max_floors if max_floors and max_floors > 0 else None,
        "max_height_m": max_height if max_height and max_height > 0 else None,
        "density": None,
        "construction_order": construction,
        "front_garden": front,
        "rear_garden": rear,
        "side_garden": side,
        "plan_name": _text(plan_name),
        "phase": None,
        "description": None,
        "boundary_id": None,
        "taks": taks,
        "kaks": kaks,
        "emsal": emsal,
        "updated_at": updated,
    }
    result = _empty("found", base, source)
    result["parcel"] = {
        "adaparsel": f"{header_ada}/{header_parsel}",
        "ada": header_ada,
        "parsel": header_parsel,
        "alan_m2": area,
        "idari_mahalle": _text(mahalle),
        "tapu_mahalle": _text(mahalle),
        "pafta": _text(pafta),
        "lat": lat,
        "lon": lon,
        "updated_at": updated,
    }
    result["plan"] = [plan]
    result["taks"] = taks
    result["kaks"] = kaks
    result["emsal"] = emsal
    result["restrictions"] = []
    return result


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    key = ilce.casefold()
    for source_key, target in {"ı": "i", "ü": "u", "ş": "s", "ğ": "g", "ö": "o", "ç": "c", "â": "a", "î": "i"}.items():
        key = key.replace(source_key, target)
    if key not in SITES:
        return _empty("not_applicable", "", "GiSoft E-İmar", f"GiSoft E-İmar bu ilçe için tanımlı değil: {ilce or 'bilinmiyor'}.")
    base, source = SITES[key]
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", base, source, "Ada/parsel numarası olmadığı için GiSoft sorgusu yapılamadı.")

    headers = {"User-Agent": USER_AGENT, "Referer": base}
    try:
        with httpx.Client(timeout=60, follow_redirects=True, verify=False, headers=headers) as client:
            token = _token(client, base)
            item = _search(client, base, token, ada, parsel_no)
            if not item:
                return _empty("not_found", base, source, f"{ada}/{parsel_no} ada/parsel kaydı bulunamadı.")
            entity_id = (item.get("entityIdList") or [None])[0]
            if not entity_id:
                return _empty("not_found", base, source, "GiSoft parsel kimliği bulunamadı.")
            report = client.get(f"{base}rest/entity/report/parcel/2/{entity_id}", headers={"X-Auth-Token": token})
            report.raise_for_status()
            files = report.json()
            if not files:
                return _empty("not_found", base, source, "GiSoft imar raporu üretilemedi.")
            pdf = client.get(f"{base}rest/file/download/{files[0]}?isAttachment=false", headers={"X-Auth-Token": token})
            pdf.raise_for_status()
            text = _pdf_text(pdf.content)
    except Exception as exc:
        return _empty("unavailable", base, source, f"GiSoft E-İmar sorgusu başarısız: {exc}")

    return _parse(text, ada, parsel_no, base, source)
