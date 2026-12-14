"""End-to-end tests. Every download is faked, but with the real web addresses."""
import io
import json
import zipfile

import pytest

import afghan_health_data as ahd
from afghan_health_data import data as data_module
from conftest import FakeResponse, make_client


def zipped(name, content):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(name, content)
    return buf.getvalue()


def square(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


WHO_ROWS = {"value": [
    {"Id": 1, "IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2000, "Dim1": "SEX_BTSX", "NumericValue": 6.4},
    {"Id": 2, "IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2000, "Dim1": "SEX_FMLE", "NumericValue": 4.8},
]}
WB_ROWS = [{"page": 1, "pages": 1}, [
    {"indicator": {"id": "SH.STA.MMRT", "value": "MMR"}, "countryiso3code": "AFG", "date": "2023", "value": 521.0},
    {"indicator": {"id": "SH.STA.MMRT", "value": "MMR"}, "countryiso3code": "AFG", "date": "2022", "value": 551.0},
]]
PROVINCES = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"shapeName": "West"},
     "geometry": {"type": "Polygon", "coordinates": [square(60, 30, 65, 35)]}},
    {"type": "Feature", "properties": {"shapeName": "East"},
     "geometry": {"type": "Polygon", "coordinates": [square(65, 30, 70, 35)]}},
    {"type": "Feature", "properties": {"shapeName": "Empty"},
     "geometry": {"type": "Polygon", "coordinates": [square(70, 30, 72, 32)]}},
]}


def pt(lon, lat, **props):
    return {"type": "Feature", "properties": props, "geometry": {"type": "Point", "coordinates": [lon, lat]}}


FACILITIES = {"type": "FeatureCollection", "features": [
    pt(61, 31, id="node/1", name_en="A", amenity="hospital"),
    pt(62, 32, id="node/2", name_en="B", amenity="clinic"),
    pt(66, 31, id="node/3", name_en="C", amenity="clinic"),
    pt(75, 40, id="node/4", name_en="Far outside Afghanistan", amenity="clinic"),       # removed by cleaning
    pt(64.9, 36, id="node/5", name_en="In Afghanistan, outside every province", amenity="pharmacy"),
]}

HDX_PACKAGE = {"success": True, "result": {
    "license_title": "Open Database License (ODC-ODbL)", "metadata_modified": "2026-12-03T00:00:00",
    "resources": [{"name": "Health Facilities (OSM), GeoJSON", "format": "GeoJSON", "download_url": "https://hdx.test/f.zip"}]}}


@pytest.fixture
def routes():
    return [
        ("ghoapi.azureedge.net/api/MH_12", WHO_ROWS),
        ("ghoapi.azureedge.net/api/MH_4", {"value": []}),
        ("ghoapi.azureedge.net/api/NOPE", FakeResponse(404)),
        ("api.worldbank.org/v2/country/AFG/indicator/SH.STA.MMRT", WB_ROWS),
        ("data.humdata.org/api/action/package_show", HDX_PACKAGE),
        ("hdx.test/f.zip", zipped("f.geojson", json.dumps(FACILITIES).encode())),
        ("geoboundaries.org/api/current/gbOpen/AFG/ADM1", {
            "boundaryLicense": "Public Domain", "boundarySource": "test", "boundaryYearRepresented": "2007",
            "simplifiedGeometryGeoJSON": "https://gb.test/adm1.geojson"}),
        ("gb.test/adm1.geojson", PROVINCES),
    ]


WHO_SET = [("MH_12", "Suicide rate"), ("MH_4", "Mental health spending"), ("NOPE", "Does not exist")]
WB_SET = [("SH.STA.MMRT", "Maternal mortality ratio")]


# ---- indicators -----------------------------------------------------------------
def test_one_bad_indicator_does_not_stop_the_run(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    data, status = ahd.collect_indicators(WHO_SET, WB_SET, client)
    assert status.set_index("indicator_code")["status"].to_dict() == {
        "MH_12": "ok", "MH_4": "empty", "NOPE": "error", "SH.STA.MMRT": "ok"}
    assert set(data["source"]) == {"WHO GHO", "World Bank"}


def test_the_error_message_is_kept_in_the_status_table(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    _, status = ahd.collect_indicators(WHO_SET, WB_SET, client)
    assert "404" in status.set_index("indicator_code").loc["NOPE", "message"]


def test_a_source_can_be_skipped(tmp_path, routes):
    client, session = make_client(routes, tmp_path)
    ahd.collect_indicators(WHO_SET, WB_SET, client, sources=("worldbank",))
    assert not any("ghoapi" in call[0] for call in session.calls)


# ---- rebuild_who ------------------------------------------------------------------
def test_rebuild_who_writes_only_who_files(tmp_path, routes):
    client, session = make_client(routes, tmp_path)
    out = tmp_path / "who_out"
    data, _ = ahd.rebuild_who(out, codes=WHO_SET, client=client)
    assert set(data["source"]) == {"WHO GHO"}
    assert sorted(p.name for p in out.iterdir()) == ["WHO_ATTRIBUTION.txt", "who_indicators.csv", "who_status.csv"]
    assert not any("worldbank" in call[0] for call in session.calls)


def test_rebuild_who_writes_the_credit_line(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    ahd.rebuild_who(tmp_path / "w", codes=WHO_SET, client=client)
    text = (tmp_path / "w" / "WHO_ATTRIBUTION.txt").read_text()
    assert "World Health Organization" in text and "exactly as published" in text


def test_who_values_survive_the_round_trip_through_the_csv_file(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    data, _ = ahd.rebuild_who(tmp_path / "w", codes=WHO_SET, client=client)
    back = ahd.load_who(tmp_path / "w" / "who_indicators.csv")
    assert back["value"].tolist() == data["value"].tolist() == [6.4, 4.8]


# ---- facilities ---------------------------------------------------------------------
def test_facilities_are_counted_by_province_with_empty_ones_kept(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    result = ahd.collect_facilities(client)
    counts = result["by_province"].set_index("province")["n_facilities"].to_dict()
    assert counts == {"West": 2, "East": 1, "Empty": 0, "Unassigned": 1}


def test_facility_metadata_records_licences_and_the_unassigned_count(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    meta = ahd.collect_facilities(client)["meta"]
    assert meta["n_unassigned"] == 1
    assert meta["facilities"]["license"].startswith("Open Database")
    assert meta["boundaries"]["license"] == "Public Domain" and meta["boundaries"]["year"] == "2007"
    assert meta["facilities"]["rows_dropped"]["outside_bbox"] == 1


# ---- the whole thing -------------------------------------------------------------------
def test_build_dataset_writes_every_file(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    out = tmp_path / "out"
    result = ahd.build_dataset(out, client=client, who_codes=WHO_SET, wb_codes=WB_SET)
    assert {"indicators.csv", "indicator_status.csv", "coverage_report.csv", "facilities.csv",
            "facilities_by_province.csv", "facilities_by_province_type.csv", "provenance.json"} <= {
        p.name for p in out.iterdir()}
    cov = result["coverage"].set_index("indicator_code")
    assert cov.loc["MH_4", "status"] == "empty" and cov.loc["NOPE", "status"] == "error"


def test_provenance_lists_every_credit_line(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    ahd.build_dataset(tmp_path / "o", client=client, who_codes=WHO_SET, wb_codes=WB_SET)
    prov = json.loads((tmp_path / "o" / "provenance.json").read_text())
    joined = " ".join(prov["attribution"])
    assert "World Health Organization" in joined and "World Bank" in joined and "OpenStreetMap" in joined


def test_a_second_build_uses_the_cache(tmp_path, routes):
    client, session = make_client(routes, tmp_path)
    ahd.build_dataset(tmp_path / "a", client=client, who_codes=WHO_SET, wb_codes=WB_SET)
    before = len(session.calls)
    ahd.build_dataset(tmp_path / "b", client=client, who_codes=WHO_SET, wb_codes=WB_SET)
    repeated = session.calls[before:]
    assert repeated and all("NOPE" in call[0] for call in repeated)   # errors are never cached


# ---- the data that ships with the package ----------------------------------------------------
def test_shareable_build_contains_no_who_data(tmp_path, routes):
    client, _ = make_client(routes, tmp_path)
    target = tmp_path / "pkgdata"
    ahd.build_shareable_data(target, client=client)
    assert {p.name for p in target.iterdir()} == {
        "worldbank_indicators.csv", "facilities.csv", "facilities_by_province.csv", "provenance.json"}
    for f in target.glob("*.csv"):
        assert "WHO GHO" not in f.read_text()


def test_loaders_read_from_the_data_folder(tmp_path, routes, monkeypatch):
    client, _ = make_client(routes, tmp_path)
    target = tmp_path / "pkgdata"
    ahd.build_shareable_data(target, client=client)
    monkeypatch.setattr(data_module, "data_dir", lambda: target)
    wb = ahd.load_worldbank()
    assert set(wb["source"]) == {"World Bank"}
    assert len(ahd.load_facilities()) == 4
    assert "province" in ahd.load_facilities_by_province().columns


def test_loader_explains_how_to_fix_a_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(data_module, "data_dir", lambda: tmp_path)
    with pytest.raises(FileNotFoundError, match="build-shareable"):
        ahd.load_worldbank()


def test_the_real_shipped_data_contains_no_who_rows():
    """The published package must not contain WHO data (WHO's terms)."""
    files = list(data_module.data_dir().glob("*.csv"))
    assert files, "run `afghan-health-data build-shareable` first"
    for f in files:
        assert "WHO GHO" not in f.read_text(encoding="utf-8"), f"{f.name} contains WHO data"
