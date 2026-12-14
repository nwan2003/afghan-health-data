import numpy as np
import pandas as pd
import pytest

from afghan_health_data import assign_regions, count_by_region
from afghan_health_data.spatial import UNASSIGNED, region_names


def square(x0, y0, x1, y1):
    """The corners of a rectangle, closed (first corner repeated at the end)."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def feature(name, geometry):
    return {"type": "Feature", "properties": {"shapeName": name}, "geometry": geometry}


# Three made-up "provinces", all easy to reason about:
#   West   a square from lon 60-65, lat 30-35
#   East   a square from lon 65-70, lat 30-35 with a square hole from 67-68, 32-33
#   Empty  a MultiPolygon (one part) at lon 70-72, lat 30-32; it never contains a test point
GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        feature("West", {"type": "Polygon", "coordinates": [square(60, 30, 65, 35)]}),
        feature("East", {"type": "Polygon", "coordinates": [square(65, 30, 70, 35), square(67, 32, 68, 33)]}),
        feature("Empty", {"type": "MultiPolygon", "coordinates": [[square(70, 30, 72, 32)]]}),
    ],
}


def points(*lon_lat):
    return pd.DataFrame(lon_lat, columns=["lon", "lat"])


def test_each_point_gets_the_province_it_is_inside():
    out = assign_regions(points((61, 31), (66, 31)), GEOJSON)
    assert out["province"].tolist() == ["West", "East"]


def test_multipolygon_regions_work_too():
    out = assign_regions(points((71, 31)), GEOJSON)
    assert out["province"].tolist() == ["Empty"]


def test_a_point_in_a_hole_is_not_inside_the_polygon():
    out = assign_regions(points((67.5, 32.5)), GEOJSON)
    assert out["province"].tolist() == [UNASSIGNED]


def test_points_outside_every_province_are_unassigned_not_dropped():
    out = assign_regions(points((0, 0), (80, 31)), GEOJSON)
    assert len(out) == 2
    assert out["province"].tolist() == [UNASSIGNED, UNASSIGNED]


def test_missing_coordinates_are_unassigned_not_dropped():
    out = assign_regions(points((float("nan"), 31), (61, 31)), GEOJSON)
    assert out["province"].tolist() == [UNASSIGNED, "West"]


def test_the_input_table_is_not_modified():
    df = points((61, 31))
    assign_regions(df, GEOJSON)
    assert "province" not in df.columns


def test_other_columns_and_row_order_are_kept():
    df = points((66, 31), (61, 31))
    df["name"] = ["B", "A"]
    out = assign_regions(df, GEOJSON)
    assert out["name"].tolist() == ["B", "A"]
    assert out["province"].tolist() == ["East", "West"]


def test_custom_column_names_and_name_property():
    geojson = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"P": "Zed"},
         "geometry": {"type": "Polygon", "coordinates": [square(0, 0, 1, 1)]}}]}
    df = pd.DataFrame({"x": [0.5], "y": [0.5]})
    out = assign_regions(df, geojson, name_property="P", lon="x", lat="y", label="region")
    assert out["region"].tolist() == ["Zed"]


def test_missing_name_property_gives_a_clear_error():
    geojson = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"foo": 1},
         "geometry": {"type": "Polygon", "coordinates": [square(0, 0, 1, 1)]}}]}
    with pytest.raises(KeyError):
        region_names(geojson)


def test_many_random_points_agree_with_a_simple_hand_written_rule():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"lon": rng.uniform(60, 70, 2000), "lat": rng.uniform(30, 35, 2000)})
    out = assign_regions(df, GEOJSON)
    expected = []
    for x, y in zip(df["lon"], df["lat"]):
        if 67 <= x <= 68 and 32 <= y <= 33:
            expected.append(UNASSIGNED)                 # inside the hole
        else:
            expected.append("West" if x < 65 else "East")
    assert out["province"].tolist() == expected


def test_region_names_lists_every_region():
    assert region_names(GEOJSON) == ["West", "East", "Empty"]


def test_counts_include_provinces_with_no_points():
    assigned = assign_regions(points((61, 31), (62, 32), (66, 31)), GEOJSON)
    counts = count_by_region(assigned, regions=region_names(GEOJSON))
    assert counts.set_index("province")["n_facilities"].to_dict() == {"West": 2, "East": 1, "Empty": 0}


def test_counts_show_unassigned_points_as_their_own_row():
    assigned = assign_regions(points((61, 31), (0, 0)), GEOJSON)
    counts = count_by_region(assigned, regions=region_names(GEOJSON)).set_index("province")["n_facilities"]
    assert counts[UNASSIGNED] == 1 and counts["West"] == 1


def test_counts_are_sorted_from_most_to_least():
    assigned = assign_regions(points((61, 31), (62, 32), (66, 31)), GEOJSON)
    counts = count_by_region(assigned, regions=region_names(GEOJSON))
    assert counts["n_facilities"].tolist() == [2, 1, 0]


def test_counts_can_be_split_by_a_category_with_a_total():
    assigned = assign_regions(points((61, 31), (62, 32)), GEOJSON)
    assigned["facility_type"] = ["hospital", "clinic"]
    table = count_by_region(assigned, regions=["West", "East"], by_type="facility_type").set_index("province")
    assert table.loc["West", "hospital"] == 1 and table.loc["West", "clinic"] == 1
    assert table.loc["West", "total"] == 2 and table.loc["East", "total"] == 0
