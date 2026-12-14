import io
import json
import zipfile

import pandas as pd
import pytest

from afghan_health_data import DownloadError, boundaries, clean_facilities, facilities
from conftest import make_client


def point(lon, lat, **properties):
    return {"type": "Feature", "properties": properties, "geometry": {"type": "Point", "coordinates": [lon, lat]}}


def zipped(name, content):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(name, content)
    return buf.getvalue()


# Features with the same column names as the real HDX file (id, name_en, name_fa, adm1_name, ...)
FEATURES = [
    point(61, 31, id="node/1", name_en="Herat Hospital", amenity="hospital", adm1_name="Hirat"),
    point(62, 32, id="node/2", name="کلینیک صحی", name_fa="کلینیک صحی", amenity="clinic", operator_type="private"),
    point(66, 31, id="node/3", name="Hole Clinic", healthcare="clinic;doctor"),
    point(66, 31, id="node/3", name="Hole Clinic", healthcare="clinic;doctor"),     # same id again: duplicate
    point(0, 0, id="node/5", name="Null Island", amenity="hospital"),               # far outside Afghanistan
    {"type": "Feature", "properties": {"id": "node/6", "name": "No geometry"}, "geometry": None},
    {"type": "Feature", "properties": {"id": "way/7", "name_latin": "shfkhnh", "amenity": "hospital"},
     "geometry": {"type": "Polygon", "coordinates": [[[61, 33], [61.2, 33], [61.2, 33.2], [61, 33.2], [61, 33]]]}},
]


def raw_frame():
    return facilities.features_to_frame(FEATURES)


# ---- reading the file ---------------------------------------------------------
def test_features_without_a_location_are_skipped():
    assert len(raw_frame()) == len(FEATURES) - 1


def test_each_row_says_whether_it_was_a_point_or_an_outline():
    raw = raw_frame().set_index("id")
    assert raw.loc["node/1", "geometry_type"] == "point"
    assert raw.loc["way/7", "geometry_type"] == "polygon"


def test_an_outline_is_reduced_to_its_centre():
    raw = raw_frame().set_index("id")
    assert 61 <= raw.loc["way/7", "lon"] <= 61.2 and 33 <= raw.loc["way/7", "lat"] <= 33.2


def test_read_geojson_accepts_plain_and_zipped_files():
    body = json.dumps({"type": "FeatureCollection", "features": FEATURES}).encode()
    assert len(facilities.read_geojson(body)) == len(FEATURES)
    assert len(facilities.read_geojson(zipped("a.geojson", body))) == len(FEATURES)


def test_a_zip_without_geojson_is_an_error():
    with pytest.raises(DownloadError):
        facilities.read_geojson(zipped("notes.txt", b"hello"))


# ---- cleaning -------------------------------------------------------------------
def test_cleaning_removes_and_counts_bad_rows():
    out = clean_facilities(raw_frame())
    assert out.attrs["dropped"] == {"no_coordinates": 0, "outside_bbox": 1, "duplicates": 1}
    assert set(out["osm_id"]) == {"node/1", "node/2", "node/3", "way/7"}


def test_facility_type_is_standardised():
    by_id = clean_facilities(raw_frame()).set_index("osm_id")
    assert by_id.loc["node/1", "facility_type"] == "hospital"
    assert by_id.loc["node/3", "facility_type"] == "clinic"      # "clinic;doctor" -> the first known value


def test_local_name_and_operator_are_kept():
    by_id = clean_facilities(raw_frame()).set_index("osm_id")
    assert by_id.loc["node/2", "name_local"] == "کلینیک صحی"
    assert by_id.loc["node/2", "operator_type"] == "private"


def test_hdx_province_label_is_kept_for_cross_checking():
    by_id = clean_facilities(raw_frame()).set_index("osm_id")
    assert by_id.loc["node/1", "adm1_hdx"] == "Hirat"


def test_name_choice_english_then_latin_script_then_transliteration_then_anything():
    raw = pd.DataFrame([
        {"id": "a", "name": "کلینیک", "name_en": "Clinic", "lon": 65.0, "lat": 33.0},
        {"id": "b", "name": "Plain Name", "lon": 65.0, "lat": 33.1},
        {"id": "c", "name": "شفاخانه", "name_latin": "shfkhnh", "lon": 65.0, "lat": 33.2},
        {"id": "d", "name": "شفاخانه", "lon": 65.0, "lat": 33.3},
        {"id": "e", "lon": 65.0, "lat": 33.4},
    ])
    out = clean_facilities(raw).set_index("osm_id")
    assert out.loc["a", "name"] == "Clinic" and out.loc["a", "name_local"] == "کلینیک"
    assert out.loc["b", "name"] == "Plain Name"
    assert out.loc["c", "name"] == "shfkhnh"
    assert out.loc["d", "name"] == "شفاخانه" and out.loc["d", "name_script"] == "arabic"
    assert pd.isna(out.loc["e", "name"]) and out.loc["e", "name_script"] == "none"


def test_rows_without_coordinates_are_dropped_and_counted():
    raw = pd.DataFrame([{"id": "a", "lon": None, "lat": 33.0}, {"id": "b", "lon": 65.0, "lat": 33.0}])
    out = clean_facilities(raw)
    assert out["osm_id"].tolist() == ["b"]
    assert out.attrs["dropped"]["no_coordinates"] == 1


def test_messy_column_names_and_text_are_cleaned():
    raw = pd.DataFrame([{" Name ": "  A   B ", "AMENITY": "Hospital", "lon": "65", "lat": "33"}])
    out = clean_facilities(raw)
    assert out["name"].iloc[0] == "A B"
    assert out["facility_type"].iloc[0] == "hospital"


def test_cleaning_nothing_gives_an_empty_table():
    assert clean_facilities(pd.DataFrame()).empty


# ---- finding and downloading the file ---------------------------------------------
PACKAGE = {"success": True, "result": {
    "license_title": "Open Database License (ODC-ODbL)",
    "resources": [
        {"name": "Report", "format": "HTML", "download_url": "https://hdx.test/report.html"},
        {"name": "Health Facilities (OSM), GeoJSON", "format": "GeoJSON", "download_url": "https://hdx.test/data.zip"},
    ]}}


def test_the_file_is_found_by_its_format():
    assert facilities.find_resource(PACKAGE["result"])["download_url"] == "https://hdx.test/data.zip"


def test_a_missing_format_lists_what_is_available():
    with pytest.raises(DownloadError, match="available"):
        facilities.find_resource(PACKAGE["result"], "KML")


def test_a_resource_without_a_link_is_an_error():
    with pytest.raises(DownloadError):
        facilities.find_resource({"resources": [{"name": "x", "format": "GeoJSON", "download_url": ""}]})


def test_fetch_uses_the_link_from_the_hdx_answer(tmp_path):
    body = zipped("f.geojson", json.dumps({"type": "FeatureCollection", "features": FEATURES}).encode())
    client, session = make_client([("package_show", PACKAGE), ("hdx.test/data.zip", body)], tmp_path)
    raw, package = facilities.fetch_facilities(client, api_url="https://hdx.test/api/action")
    assert package["license_title"].startswith("Open Database")
    assert len(raw) == len(FEATURES) - 1
    assert any("data.zip" in call[0] for call in session.calls)
    assert not any("report.html" in call[0] for call in session.calls)


def test_unknown_dataset_is_a_download_error(tmp_path):
    client, _ = make_client([("package_show", {"success": False})], tmp_path)
    with pytest.raises(DownloadError, match="could not find"):
        facilities.fetch_facilities(client, api_url="https://hdx.test/api/action")


# ---- boundaries -------------------------------------------------------------------
SQUARE = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"shapeName": "A"},
          "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}}]}


def test_boundaries_use_the_simplified_file_when_offered(tmp_path):
    meta = {"boundaryLicense": "Public Domain", "simplifiedGeometryGeoJSON": "https://gb.test/small.geojson",
            "gjDownloadURL": "https://gb.test/full.geojson"}
    client, session = make_client([("api/current", meta), ("small.geojson", SQUARE)], tmp_path)
    geojson, got_meta = boundaries.fetch_boundaries(client, api_url="https://gb.test/api/current")
    assert geojson["type"] == "FeatureCollection" and got_meta["boundaryLicense"] == "Public Domain"
    assert not any("full.geojson" in call[0] for call in session.calls)


def test_boundaries_can_use_the_full_resolution_file(tmp_path):
    meta = {"simplifiedGeometryGeoJSON": "https://gb.test/small.geojson", "gjDownloadURL": "https://gb.test/full.geojson"}
    client, session = make_client([("api/current", meta), ("full.geojson", SQUARE)], tmp_path)
    boundaries.fetch_boundaries(client, simplified=False, api_url="https://gb.test/api/current")
    assert any("full.geojson" in call[0] for call in session.calls)


def test_boundaries_without_a_download_link_is_an_error(tmp_path):
    client, _ = make_client([("api/current", {"boundaryLicense": "x"})], tmp_path)
    with pytest.raises(DownloadError, match="no GeoJSON"):
        boundaries.fetch_boundaries(client, api_url="https://gb.test/api/current")
