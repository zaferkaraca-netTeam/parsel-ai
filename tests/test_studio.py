import pytest

from app.services import studio


def test_parse_geojson_polygon():
    content = (
        b'{"type":"Feature","properties":{"name":"Test Parsel"},'
        b'"geometry":{"type":"Polygon","coordinates":[[[29.0,41.0],[29.001,41.0],'
        b'[29.001,41.001],[29.0,41.0]]]}}'
    )
    data = studio.parse_upload("parsel.geojson", content)
    assert data["title"] == "Test Parsel"
    assert data["area_m2"] > 4000
    assert data["vertex_count"] == 3
    assert data["geojson"]["geometry"]["type"] == "Polygon"


def test_parse_kml_polygon():
    content = (
        b'<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        b'<Placemark><name>KML Parsel</name><Polygon><outerBoundaryIs><LinearRing><coordinates>'
        b'29.0,41.0,0 29.001,41.0,0 29.001,41.001,0 29.0,41.0,0'
        b'</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark></Document></kml>'
    )
    data = studio.parse_upload("parsel.kml", content)
    assert data["title"] == "KML Parsel"
    assert data["area_m2"] > 4000


def test_parse_gpx_track():
    content = (
        b'<?xml version="1.0"?><gpx><trk><name>GPX Parsel</name><trkseg>'
        b'<trkpt lat="41.0" lon="29.0"/><trkpt lat="41.0" lon="29.001"/>'
        b'<trkpt lat="41.001" lon="29.001"/></trkseg></trk></gpx>'
    )
    data = studio.parse_upload("parsel.gpx", content)
    assert data["title"] == "GPX Parsel"
    assert data["vertex_count"] == 3


def test_parse_csv_lat_lon():
    content = b"lat,lon\n41.0,29.0\n41.0,29.001\n41.001,29.001\n"
    data = studio.parse_upload("parsel.csv", content)
    assert data["area_m2"] > 4000


def test_parse_dxf_lwpolyline():
    content = (
        b"0\nLWPOLYLINE\n8\n0\n90\n4\n70\n1\n10\n29.0\n20\n41.0\n"
        b"10\n29.001\n20\n41.0\n10\n29.001\n20\n41.001\n10\n29.0\n20\n41.0\n0\nENDSEC\n"
    )
    data = studio.parse_upload("parsel.dxf", content)
    assert data["vertex_count"] == 3


def test_rejects_unsupported_and_invalid():
    with pytest.raises(studio.StudioError):
        studio.parse_upload("parsel.pdf", b"not supported")
    with pytest.raises(studio.StudioError):
        studio.parse_upload("parsel.geojson", b'{"type":"Point","coordinates":[29,41]}')
    with pytest.raises(studio.StudioError):
        studio.parse_upload("parsel.csv", b"lat,lon\n41,29\n")


def test_normalize_share_roundtrip():
    geometry = {
        "type": "Polygon",
        "coordinates": [[[29.0, 41.0], [29.001, 41.0], [29.001, 41.001], [29.0, 41.0]]],
    }
    data = studio.normalize_share({"title": "Paylaşım", "subtitle": "İstanbul / Şile", "geometry": geometry})
    assert data["title"] == "Paylaşım"
    assert data["subtitle"] == "İstanbul / Şile"
    assert data["ring"][0] == [29.0, 41.0]
