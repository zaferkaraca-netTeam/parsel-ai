import html
import re
from typing import Any

import httpx

from . import esenyurt

SITES: dict[str, tuple[str, str]] = {
    "inegol": ("https://eimar.inegol.bel.tr/", "İnegöl Belediyesi E-İmar"),
}
DISCLAIMER = "Bursa e-İmar ekranındaki bilgiler bilgi amaçlıdır; resmî işlemlerde kullanılamaz."
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def _empty(status: str, source: str, base: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "bursa_eimar",
        "source": source,
        "url": base,
        "disclaimer": DISCLAIMER,
    }
    if reason:
        result["reason"] = reason
    return result


def _key(value: Any) -> str:
    text = str(value or "").strip().replace("İ", "i").casefold()
    for source, target in {"i̇": "i", "ı": "i", "ü": "u", "ş": "s", "ğ": "g", "ö": "o", "ç": "c", "â": "a", "î": "i"}.items():
        text = text.replace(source, target)
    return text


def _value(text: str, label: str) -> str | None:
    match = re.search(re.escape(label) + r"\s*([^<]+)", text)
    return esenyurt._text(html.unescape(match.group(1))) if match else None


def _header_value(text: str, label: str) -> str | None:
    match = re.search(re.escape(label) + r"\s*:?\s*</span>\s*([^<]+)", text)
    return esenyurt._text(html.unescape(match.group(1))) if match else None


def _guid(response: httpx.Response) -> str | None:
    try:
        data = response.json()
        if isinstance(data, dict) and data.get("tekSonuc") and data.get("guid"):
            return str(data["guid"])
    except ValueError:
        pass
    match = re.search(r"ParselBelgeGetir\(['\"]([^'\"]+)", html.unescape(response.text))
    return match.group(1) if match else None


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    key = _key(ilce)
    if key not in SITES:
        return _empty("not_applicable", "Bursa E-İmar", "", f"Bursa E-İmar bu ilçe için tanımlı değil: {ilce or 'bilinmiyor'}.")
    base, source = SITES[key]
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", source, base, "Ada/parsel numarası olmadığı için sorgu yapılamadı.")

    headers = {"User-Agent": USER_AGENT, "Referer": base}
    try:
        with httpx.Client(timeout=60, follow_redirects=True, verify=False, headers=headers) as client:
            client.get(base)
            search = client.post(
                f"{base}Home/ParselleriGetir",
                data={"mahalleid": "0", "ada": ada, "parsel": parsel_no},
                headers={"X-Requested-With": "XMLHttpRequest"},
            )
            search.raise_for_status()
            guid = _guid(search)
            if not guid:
                return _empty("not_found", source, base, f"{ada}/{parsel_no} ada/parsel kaydı bulunamadı.")
            check = client.post(f"{base}ParselKontrol", data={"parsel_guid": guid}, headers={"X-Requested-With": "XMLHttpRequest"})
            check.raise_for_status()
            if check.text.strip() != "Tamam":
                return _empty("not_found", source, base, f"{ada}/{parsel_no} için imar belgesi bulunamadı.")
            report = client.get(f"{base}ImarBelgesi", params={"id": guid})
            report.raise_for_status()
            details = esenyurt._details(report.text)
    except Exception as exc:
        return _empty("unavailable", source, base, f"{source} sorgusu başarısız: {exc}")

    if not details:
        return _empty("not_found", source, base, f"{ada}/{parsel_no} için imar detayı bulunamadı.")
    plans = [esenyurt._plan(item) for item in details]
    seen = set()
    unique = []
    for item in plans:
        key = (item.get("code"), item.get("label"), item.get("area_m2"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)

    page = html.unescape(search.text)
    header = _header_value(page, "Ada/Parsel")
    header_match = re.search(r"([0-9]+)\s*/\s*([0-9]+)", header or "")
    mahalle = _header_value(page, "Mahalle")
    tapu_mahalle = _header_value(page, "Tapu Mahalle")
    area_match = re.search(r"Alan:\s*</span>\s*([\d.,]+)", page)
    result = _empty("found", source, base)
    result["url"] = f"{base}ImarBelgesi?id={guid}"
    result["parcel"] = {
        "adaparsel": f"{header_match.group(1)}/{header_match.group(2)}" if header_match else f"{ada}/{parsel_no}",
        "ada": header_match.group(1) if header_match else ada,
        "parsel": header_match.group(2) if header_match else parsel_no,
        "alan_m2": esenyurt._number(area_match.group(1)) if area_match else None,
        "idari_mahalle": mahalle,
        "tapu_mahalle": tapu_mahalle or mahalle,
        "pafta": None,
        "lat": None,
        "lon": None,
        "updated_at": next((item.get("updated_at") for item in unique if item.get("updated_at")), None),
        "object_id": guid,
    }
    result["plan"] = unique
    result["taks"] = next((item.get("taks") for item in unique if item.get("taks") is not None), None)
    result["kaks"] = next((item.get("kaks") for item in unique if item.get("kaks") is not None), None)
    result["restrictions"] = []
    return result
