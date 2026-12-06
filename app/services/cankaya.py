import html
import json
import re
from typing import Any

import httpx
from bs4 import BeautifulSoup

INDEX_URL = "https://imardurumu.cankaya.bel.tr/"
SEARCH_URL = "https://imardurumu.cankaya.bel.tr/Home/ParselleriGetir"
DETAIL_URL = "https://imardurumu.cankaya.bel.tr/ImarBelgesi"
SOURCE = "Çankaya Belediyesi E-İmar"
DISCLAIMER = "Bilgi amaçlıdır. Resmi belge yerine geçmez."
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
    "Referer": INDEX_URL,
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _empty(status: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "cankaya",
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


def _pick_block(blocks: list[dict[str, Any]], parcel: dict[str, Any]) -> dict[str, Any] | None:
    if not blocks:
        return None
    target = _tokens(parcel.get("mahalle"))
    if target:
        best = None
        best_score = 0
        for block in blocks:
            candidate = _tokens(block.get("mahalle")) | _tokens(block.get("tapu_mahalle"))
            score = len(target & candidate)
            score += sum(1 for left in target for right in candidate if left in right or right in left)
            if score > best_score:
                best, best_score = block, score
        if best is not None:
            return best
    return blocks[0]


def _blocks(page: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(page, "html.parser")
    result = []
    for block in soup.select("div.d-flex.align-items-center.mb-6"):
        text = " ".join(block.stripped_strings)
        raw = html.unescape(str(block))
        guid_match = re.search(r"ParselBelgeGetir\(['\"]([^'\"]+)['\"]\)", raw)
        if not guid_match:
            continue
        mahalle_match = re.search(r"Mahalle:\s*(.*?)\s*Tapu Mahalle:", text)
        tapu_match = re.search(r"Tapu Mahalle:\s*(.*?)\s*Ada/Parsel:", text)
        ada_parsel_match = re.search(r"Ada/Parsel:\s*([0-9]+\s*/\s*[0-9]+)", text)
        alan_match = re.search(r"Alan:\s*([\d.,]+)", text)
        if not ada_parsel_match:
            continue
        result.append(
            {
                "guid": guid_match.group(1),
                "mahalle": mahalle_match.group(1).strip() if mahalle_match else None,
                "tapu_mahalle": tapu_match.group(1).strip() if tapu_match else None,
                "ada_parsel": re.sub(r"\s*/\s*", "/", ada_parsel_match.group(1)),
                "alan_m2": _number(alan_match.group(1) if alan_match else None),
            }
        )
    return result


def _details(page: str) -> list[dict[str, Any]]:
    match = re.search(r"var details = (\[.*?\]);", page, re.S)
    if not match:
        return []
    try:
        values = json.loads(match.group(1))
    except (TypeError, ValueError):
        return []
    return values if isinstance(values, list) else []


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if ilce.casefold() != "çankaya":
        return _empty("not_applicable", f"Çankaya E-İmar yalnızca Çankaya için sorgulanıyor; parsel ilçesi: {ilce or 'bilinmiyor'}.")
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", "Ada/parsel numarası olmadığı için Çankaya E-İmar sorgusu yapılamadı.")

    try:
        with httpx.Client(timeout=60, follow_redirects=True, verify=False, headers=HEADERS) as client:
            client.get(INDEX_URL)
            search = client.post(
                SEARCH_URL,
                data={"mahalleid": "0", "ada": ada, "parsel": parsel_no},
            )
            search.raise_for_status()
            blocks = _blocks(search.text)
            block = _pick_block(blocks, parcel)
            if not block:
                return _empty("not_found", f"Çankaya E-İmar'da {ada}/{parsel_no} ada/parsel kaydı bulunamadı.")
            detail = client.post(DETAIL_URL, data={"parsel_guid": block["guid"]})
            detail.raise_for_status()
            records = _details(detail.text)
    except Exception as exc:
        return _empty("unavailable", f"Çankaya E-İmar sorgusu başarısız: {exc}")

    if not records:
        return _empty("not_found", f"Çankaya E-İmar'da {ada}/{parsel_no} için imar detayı bulunamadı.")

    plans = []
    for item in records:
        code = item.get("FonksiyonAdi")
        label = (item.get("TamAd") or code or "Plan fonksiyonu").strip()
        plans.append(
            {
                "code": code,
                "label": label,
                "area_m2": _number(item.get("KesisimAlani") or item.get("ParselAlani")),
                "max_floors": _number(item.get("KatAdedi")),
                "max_height_m": _number(item.get("Yukseklik")),
                "density": None,
                "construction_order": item.get("InsaatNizam"),
                "front_garden": item.get("OnBahce"),
                "rear_garden": item.get("ArkaBahce"),
                "side_garden": item.get("YanBahce"),
                "plan_name": None,
                "phase": None,
                "description": item.get("Yencok"),
                "boundary_id": item.get("PlanSinirRef"),
                "taks": _number(item.get("Taks")),
                "kaks": _number(item.get("Kaks")),
                "taks_raw": item.get("Taks"),
                "kaks_raw": item.get("Kaks"),
                "updated_at": item.get("TasdikTarihi") if item.get("TasdikTarihi", "").strip() not in {"", "|"} else None,
            }
        )

    first = records[0]
    lat = lon = None
    try:
        point = first["FonksiyonGeometry"]["Coordinate"]
        lat, lon = float(point["Y"]), float(point["X"])
    except Exception:
        pass

    result = _empty("found")
    result["url"] = f"{DETAIL_URL}?id={block['guid']}"
    result["parcel"] = {
        "adaparsel": block["ada_parsel"],
        "ada": str(first.get("AdaNo") or ada),
        "parsel": str(first.get("ParselNo") or parsel_no),
        "alan_m2": _number(first.get("ParselAlani")) or _number(first.get("TapuAlan")) or block.get("alan_m2"),
        "idari_mahalle": first.get("IdariMahalleAd") or block.get("mahalle"),
        "tapu_mahalle": first.get("TapuMahalleAd") or block.get("tapu_mahalle"),
        "pafta": None,
        "lat": lat,
        "lon": lon,
        "updated_at": first.get("TasdikTarihi") if str(first.get("TasdikTarihi") or "").strip() not in {"", "|"} else None,
        "object_id": block["guid"],
    }
    result["plan"] = plans
    result["taks"] = next((item.get("taks") for item in plans if item.get("taks") is not None), None)
    result["kaks"] = next((item.get("kaks") for item in plans if item.get("kaks") is not None), None)
    result["restrictions"] = []
    return result
