import re
from typing import Any
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

import httpx
from shapely.geometry import Polygon

INDEX_URL = "https://ims.mamak.bel.tr/Projects/MAMAK/Pages/ECAP.aspx"
WFS_URL = "https://ims.mamak.bel.tr/handlers/wfsservice.ashx"
SOURCE = "Mamak Belediyesi EÇAP"
DISCLAIMER = "Yalnızca bilgi amaçlıdır. Herhangi bir resmi işte kullanılamaz."
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
    "Referer": INDEX_URL,
}
NS = {
    "wfs": "http://www.opengis.net/wfs",
    "gml": "http://www.opengis.net/gml",
    "netcad": "http://www.netcad.com.tr",
}


def _empty(status: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "provider": "mamak",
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


def _clean(value: Any) -> str | None:
    text = str(value or "").strip()
    return text if text and text not in {"-", "0"} else None


def _tokens(value: Any) -> set[str]:
    text = str(value or "").casefold()
    for source, target in {"ı": "i", "ü": "u", "ş": "s", "ğ": "g", "ö": "o", "ç": "c", "â": "a", "î": "i"}.items():
        text = text.replace(source, target)
    return {item for item in re.split(r"[^a-z0-9]+", text) if item and item not in {"mahalle", "mahallesi"}}


def _polygon(element: ET.Element | None) -> Polygon | None:
    if element is None:
        return None
    coordinates = element.find(".//gml:coordinates", NS)
    if coordinates is None or not (coordinates.text or "").strip():
        return None
    points: list[tuple[float, float]] = []
    for token in coordinates.text.split():
        values = token.replace(",", " ").split()
        if len(values) < 2:
            continue
        try:
            points.append((float(values[0]), float(values[1])))
        except ValueError:
            continue
    if len(points) < 3:
        return None
    polygon = Polygon(points)
    return polygon if polygon.is_valid and not polygon.is_empty else None


def _records(xml: str, typename: str) -> list[tuple[dict[str, str | None], Polygon | None]]:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    output = []
    for member in root.findall("gml:featureMember", NS):
        element = member.find(f".//netcad:{typename}", NS)
        if element is None:
            continue
        fields = {child.tag.split("}")[-1]: child.text for child in element}
        output.append((fields, _polygon(element.find("netcad:poly", NS))))
    return output


def _pick_parcel(records: list[tuple[dict[str, str | None], Polygon | None]], parcel: dict[str, Any]):
    if not records:
        return None
    target = _tokens(parcel.get("mahalle"))
    if target:
        best = None
        best_score = 0
        for record in records:
            candidate = _tokens(record[0].get("tapu_mah_adi")) | _tokens(record[0].get("aciklama"))
            score = len(target & candidate)
            score += sum(1 for left in target for right in candidate if left in right or right in left)
            if score > best_score:
                best, best_score = record, score
        if best is not None:
            return best
    return records[0]


def _label(code: str | None, netcad_pl: str | None = None) -> str:
    if netcad_pl:
        return netcad_pl.strip()
    if not code:
        return "Plan fonksiyonu"
    known = {
        "PL_KONUT_MESKUN": "Yerleşik Konut Alanı",
        "PL_KONUT": "Konut Alanı",
        "PL_TICARET": "Ticaret Alanı",
        "PL_KARMA": "Karma Kullanım",
        "PL_RESMI_KURUM": "Resmî Kurum Alanı",
        "PL_TRAFO_ALANI": "Trafo Alanı",
        "PL_AGACLANDIRILACAK": "Ağaçlandırılacak Alan",
        "PL_KANAL": "Kanal",
    }
    return known.get(code, code.replace("PL_", "").replace("_", " ").title())


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if ilce.casefold() != "mamak":
        return _empty("not_applicable", f"Mamak EÇAP yalnızca Mamak için sorgulanıyor; parsel ilçesi: {ilce or 'bilinmiyor'}.")
    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", "Ada/parsel numarası olmadığı için Mamak EÇAP sorgusu yapılamadı.")
    adaparsel = f"{ada}/{parsel_no}"
    filter_xml = (
        "<Filter><PropertyIsEqualTo>"
        "<PropertyName>adaparsel</PropertyName>"
        f"<Literal>{escape(adaparsel)}</Literal>"
        "</PropertyIsEqualTo></Filter>"
    )

    try:
        with httpx.Client(timeout=60, follow_redirects=True, verify=False, headers=HEADERS) as client:
            response = client.get(
                WFS_URL,
                params={
                    "Service": "WFS",
                    "VERSION": "1.0.0",
                    "REQUEST": "GETFEATURE",
                    "TYPENAME": "belnet:parsel",
                    "srsname": "EPSG:2321",
                    "filter": filter_xml,
                },
            )
            response.raise_for_status()
            parcels = _records(response.text, "parsel")
            selected = _pick_parcel(parcels, parcel)
            if not selected:
                return _empty("not_found", f"Mamak EÇAP'ta {adaparsel} ada/parsel kaydı bulunamadı.")
            fields, geometry = selected
            if geometry is None:
                return _empty("not_found", "Mamak EÇAP parsel geometrisi okunamadı.")
            minx, miny, maxx, maxy = geometry.bounds
            plan_response = client.get(
                WFS_URL,
                params={
                    "Service": "WFS",
                    "VERSION": "1.0.0",
                    "REQUEST": "GETFEATURE",
                    "TYPENAME": "belnet:geoplan_fonksiyon_1000",
                    "srsname": "EPSG:2321",
                    "BBOX": f"{minx},{miny},{maxx},{maxy}",
                    "maxFeatures": "200",
                },
            )
            plan_response.raise_for_status()
            plan_records = _records(plan_response.text, "geoplan_fonksiyon_1000")
    except Exception as exc:
        return _empty("unavailable", f"Mamak EÇAP sorgusu başarısız: {exc}")

    plans = []
    for plan_fields, plan_geometry in plan_records:
        if plan_geometry is None or not plan_geometry.intersects(geometry):
            continue
        intersection_area = plan_geometry.intersection(geometry).area
        if intersection_area <= 1:
            continue
        code = _clean(plan_fields.get("fonksiyon_adi"))
        plans.append(
            {
                "code": code,
                "label": _label(code, plan_fields.get("netcad_pl")),
                "area_m2": round(intersection_area, 2),
                "max_floors": _number(plan_fields.get("maks_kat_adedi")) or _number(plan_fields.get("kat_adedi")),
                "max_height_m": _number(plan_fields.get("maks_hmaks")) or _number(plan_fields.get("maks_yukseklik")),
                "density": None,
                "construction_order": _clean(plan_fields.get("insaat_nizami")),
                "front_garden": _clean(plan_fields.get("on_bahce")),
                "rear_garden": _clean(plan_fields.get("arka_bahce")),
                "side_garden": _clean(plan_fields.get("yan_bahce")),
                "plan_name": _clean(plan_fields.get("plan_adi")),
                "phase": _clean(plan_fields.get("etap_adi")),
                "description": _clean(plan_fields.get("aciklama")) or _clean(plan_fields.get("netcad_pl")),
                "boundary_id": _clean(plan_fields.get("sinir_id")),
                "taks": _number(plan_fields.get("maks_taks")) or _number(plan_fields.get("min_taks")),
                "kaks": _number(plan_fields.get("maks_kaks")) or _number(plan_fields.get("emsal")) or _number(plan_fields.get("min_kaks")),
                "taks_raw": plan_fields.get("maks_taks") or plan_fields.get("min_taks"),
                "kaks_raw": plan_fields.get("maks_kaks") or plan_fields.get("emsal") or plan_fields.get("min_kaks"),
                "updated_at": _clean(plan_fields.get("m_date")),
            }
        )

    plans.sort(key=lambda item: item["area_m2"] or 0, reverse=True)
    result = _empty("found")
    result["url"] = INDEX_URL
    result["parcel"] = {
        "adaparsel": fields.get("adaparsel") or adaparsel,
        "ada": fields.get("ada") or ada,
        "parsel": fields.get("parsel") or parsel_no,
        "alan_m2": round(geometry.area, 2),
        "idari_mahalle": fields.get("tapu_mah_adi"),
        "tapu_mahalle": fields.get("tapu_mah_adi"),
        "pafta": fields.get("paftaadi"),
        "lat": None,
        "lon": None,
        "updated_at": _clean(fields.get("m_date")),
        "object_id": fields.get("objectid"),
    }
    result["plan"] = plans
    result["taks"] = next((item.get("taks") for item in plans if item.get("taks") is not None), None)
    result["kaks"] = next((item.get("kaks") for item in plans if item.get("kaks") is not None), None)
    result["restrictions"] = []
    return result
