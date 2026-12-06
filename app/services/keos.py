import re
import html
from typing import Any
from xml.etree import ElementTree as ET

import httpx

KEOS_PAGE = "https://keos.etimesgut.bel.tr/keos/"
KEOS_SERVICE = "https://keos.etimesgut.bel.tr/Netgis7/ncwebgisservice.asmx/RunXML"
KEOS_WORKSPACE = "REHBER6"
DISCLAIMER = "Sitede Gösterilen Veriler Bilgi Amaçlıdır. Resmî İşlemlerde KULLANILAMAZ!"
HEADERS = {
    "Accept": "text/xml, application/xml, */*",
    "Origin": "https://keos.etimesgut.bel.tr",
    "Referer": KEOS_PAGE,
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
}

LABELS = {
    "PL_KENTSELSERVISALAN": "Kentsel Servis Alanı",
    "PL_PASIF_YESIL": "Pasif Yeşil Alan",
    "PL_ACIK_SPOR_TES": "Açık Spor Tesisi",
    "PL_ILKOKUL_ALANI": "İlkokul Alanı",
    "PL_KONUT": "Konut Alanı",
    "PL_TICARET": "Ticaret Alanı",
    "PL_KARMA": "Karma Kullanım",
    "PL_DONATI": "Donatı Alanı",
    "PL_PARK": "Park",
    "PL_YOL": "Yol",
}


class KeosError(RuntimeError):
    pass


def _number(value: Any) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).strip().replace(",", "."))
    except ValueError:
        return None


def _first_number(record: dict[str, str | None], keys: tuple[str, ...]) -> float | None:
    for key in keys:
        value = _number(record.get(key))
        if value is not None:
            return value
    return None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _label(code: str | None) -> str:
    if not code:
        return "Belirtilmemiş"
    return LABELS.get(code, code.replace("PL_", "").replace("_", " ").title())


def _session(client: httpx.Client) -> str:
    response = client.get(KEOS_PAGE)
    response.raise_for_status()
    match = re.search(r'"SessionId":"([^"]+)"', response.text)
    if not match:
        raise KeosError("KEOS oturum kimliği alınamadı.")
    return match.group(1)


def _records(client: httpx.Client, session_id: str, layer: str, filter_xml: str, limit: int = 100) -> list[dict[str, str | None]]:
    data_xml = (
        '<GetInfo version="2.0">'
        "<CountOnly>False</CountOnly>"
        f"<LayerName>{html.escape(layer)}</LayerName>"
        f"<Filter>{filter_xml}</Filter>"
        f"<MaxRecordCount>{limit}</MaxRecordCount>"
        "</GetInfo>"
    )
    response = client.post(
        KEOS_SERVICE,
        data={
            "WorkSpace": KEOS_WORKSPACE,
            "ServiceName": "CONMAN.GETINFO",
            "SessionId": session_id,
            "DataXML": data_xml,
            "ServiceDependency": "",
        },
        headers=HEADERS,
    )
    response.raise_for_status()
    outer = ET.fromstring(response.text)
    inner_text = (outer.text or "").strip()
    if not inner_text:
        return []
    table = ET.fromstring(inner_text)
    records: list[dict[str, str | None]] = []
    for record in table.findall("./Data/Record"):
        item: dict[str, str | None] = {}
        for child in record:
            item[child.tag] = _text(child.text)
        records.append(item)
    return records


def _equal(field: str, value: str) -> str:
    return (
        '<PropertyIsEqualTo regularExpressions="false">'
        f"<PropertyName>{html.escape(field)}</PropertyName>"
        f"<Literal>{html.escape(value)}</Literal>"
        "</PropertyIsEqualTo>"
    )


def _intersects(easting: float, northing: float, buffer_m: float = 0) -> str:
    if buffer_m <= 0:
        gml = (
            '<gml:Point srsName="EPSG:2321" xmlns:gml="http://www.opengis.net/gml">'
            f'<coordinates decimal="." cs="," ts=" ">{easting:.6f},{northing:.6f}</coordinates>'
            "</gml:Point>"
        )
    else:
        west, east = easting - buffer_m, easting + buffer_m
        south, north = northing - buffer_m, northing + buffer_m
        gml = (
            '<gml:Polygon srsName="EPSG:2321" xmlns:gml="http://www.opengis.net/gml">'
            "<outerBoundaryIs><LinearRing><coordinates decimal=\".\" cs=\",\" ts=\" \">"
            f"{west:.6f},{south:.6f} {west:.6f},{north:.6f} {east:.6f},{north:.6f} "
            f"{east:.6f},{south:.6f} {west:.6f},{south:.6f}"
            "</coordinates></LinearRing></outerBoundaryIs></gml:Polygon>"
        )
    return f"<Intersects><PropertyName>Geometry</PropertyName>{gml}</Intersects>"


def _best_parcel(records: list[dict[str, str | None]], parcel: dict[str, Any]) -> dict[str, str | None] | None:
    if not records:
        return None
    mahalle_id = str(parcel.get("mahalle_id") or "").strip()
    mahalle = str(parcel.get("mahalle") or "").strip().casefold()
    for record in records:
        if mahalle_id and str(record.get("mahalleref") or "").strip() == mahalle_id:
            return record
    for record in records:
        names = {
            str(record.get("idari_mah_adi") or "").strip().casefold(),
            str(record.get("tapu_mah_adi") or "").strip().casefold(),
        }
        if mahalle and mahalle in names:
            return record
    return records[0]


def _center(record: dict[str, str | None]) -> tuple[float, float] | None:
    easting = _number(record.get("OBJ_CENTREOFMASS_Y"))
    northing = _number(record.get("OBJ_CENTREOFMASS_X"))
    if easting is not None and northing is not None:
        return easting, northing
    x1 = _number(record.get("CLLX"))
    x2 = _number(record.get("CURX"))
    y1 = _number(record.get("CLLY"))
    y2 = _number(record.get("CURY"))
    if None not in (x1, x2, y1, y2):
        return (y1 + y2) / 2, (x1 + x2) / 2
    return None


def _plan_record(record: dict[str, str | None]) -> dict[str, Any]:
    code = record.get("fonksiyon_adi")
    return {
        "code": code,
        "label": _label(code),
        "area_m2": _number(record.get("fonksiyon_alan")),
        "max_floors": _number(record.get("maks_kat_adedi")) or _number(record.get("kat_adedi")),
        "max_height_m": _number(record.get("maks_hmaks")),
        "density": record.get("yogunluk"),
        "construction_order": record.get("insaat_nizami"),
        "front_garden": record.get("yan_bahce"),
        "rear_garden": record.get("arka_bahce"),
        "plan_name": record.get("plan_adi"),
        "phase": record.get("etap_adi"),
        "description": record.get("aciklama"),
        "boundary_id": record.get("nc_sinir_id"),
        "taks": _first_number(record, ("taks", "maks_taks", "taks_orani", "taban_alan_katsayisi", "taban_alan_katsayi")),
        "kaks": _first_number(record, ("kaks", "maks_kaks", "kaks_orani", "emsal", "emsal_degeri", "kat_alan_katsayisi", "kat_alan_katsayi")),
        "updated_at": record.get("m_date"),
    }


def _empty(status: str, reason: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": status,
        "source": "Etimesgut Belediyesi KEOS / NetGIS",
        "url": KEOS_PAGE,
        "disclaimer": DISCLAIMER,
    }
    if reason:
        result["reason"] = reason
    return result


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if ilce.casefold() != "etimesgut":
        return _empty("not_applicable", f"KEOS yalnızca Etimesgut için sorgulanıyor; parsel ilçesi: {ilce or 'bilinmiyor'}.")

    ada = str(parcel.get("ada") or "").strip()
    parsel_no = str(parcel.get("parsel") or "").strip()
    if not ada or not parsel_no:
        return _empty("not_found", "Ada/parsel numarası olmadığı için KEOS sorgusu yapılamadı.")

    try:
        with httpx.Client(timeout=35, follow_redirects=True) as client:
            session_id = _session(client)
            adaparsel = f"{ada}/{parsel_no}"
            records = _records(client, session_id, "kentrehberi_parsel", _equal("adaparsel", adaparsel))
            if not records:
                records = _records(
                    client,
                    session_id,
                    "kentrehberi_parsel",
                    f"<And>{_equal('ada', ada)}{_equal('parsel', parsel_no)}</And>",
                )
            record = _best_parcel(records, parcel)
            if not record:
                return _empty("not_found", f"KEOS'ta {adaparsel} ada/parsel kaydı bulunamadı.")

            center = _center(record)
            if not center:
                return _empty("not_found", "KEOS parsel kaydında merkez koordinatı bulunamadı.")

            plan_records = _records(client, session_id, "geoplan_fonksiyon_1000", _intersects(*center))
            if not plan_records:
                plan_records = _records(client, session_id, "geoplan_fonksiyon_1000", _intersects(*center, buffer_m=5))
            restrictions = _records(client, session_id, "geoplan_sinir_kisitlama", _intersects(*center))

        plan = [_plan_record(item) for item in plan_records]
        seen: set[tuple[str | None, str | None]] = set()
        unique_plan = []
        for item in plan:
            key = (item.get("code"), item.get("boundary_id"))
            if key in seen:
                continue
            seen.add(key)
            unique_plan.append(item)

        result = _empty("found")
        result["parcel"] = {
            "adaparsel": record.get("adaparsel"),
            "ada": record.get("ada"),
            "parsel": record.get("parsel"),
            "alan_m2": _number(record.get("alan")),
            "idari_mahalle": record.get("idari_mah_adi"),
            "tapu_mahalle": record.get("tapu_mah_adi"),
            "mahalle_ref": record.get("mahalleref"),
            "pafta": record.get("paftaadi") or record.get("yerel_paftaadi"),
            "lat": _number(record.get("lati")),
            "lon": _number(record.get("longi")),
            "center_epsg2321": {"easting": center[0], "northing": center[1]},
            "updated_at": record.get("m_date"),
        }
        result["plan"] = unique_plan
        result["taks"] = next((item.get("taks") for item in unique_plan if item.get("taks") is not None), None)
        result["kaks"] = next((item.get("kaks") for item in unique_plan if item.get("kaks") is not None), None)
        result["restrictions"] = restrictions
        return result
    except Exception as exc:
        return _empty("unavailable", f"KEOS sorgusu başarısız: {exc}")
