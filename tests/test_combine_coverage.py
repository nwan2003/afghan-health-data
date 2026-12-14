import pandas as pd
import pytest

from afghan_health_data import combine_indicators, coverage_report, who, worldbank
from afghan_health_data.combine import COLUMNS

WHO_RAW = pd.DataFrame([
    {"IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2000, "Dim1": "SEX_BTSX", "NumericValue": 6.4},
    {"IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2000, "Dim1": "SEX_FMLE", "NumericValue": 4.8},
    {"IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2000, "Dim1": "SEX_MLE", "NumericValue": 8.3},
])
WB_ROWS = [
    {"indicator": {"id": "SH.STA.MMRT", "value": "MMR"}, "countryiso3code": "AFG", "date": "2023", "value": 521.0},
    {"indicator": {"id": "SH.STA.MMRT", "value": "MMR"}, "countryiso3code": "AFG", "date": "2022", "value": 551.0},
]


@pytest.fixture
def combined():
    return combine_indicators(who.tidy(WHO_RAW, "Suicide rate"), worldbank.tidy(WB_ROWS, "Maternal mortality"))


# ---- combine -----------------------------------------------------------------
def test_combine_stacks_both_sources_with_the_standard_columns(combined):
    assert list(combined.columns) == COLUMNS
    assert set(combined["source"]) == {"WHO GHO", "World Bank"}
    assert len(combined) == 5


def test_combine_makes_year_an_integer(combined):
    assert str(combined["year"].dtype) == "Int64"


def test_combine_sorts_rows(combined):
    assert combined["source"].tolist() == sorted(combined["source"].tolist())


def test_combine_removes_exact_duplicates():
    t = who.tidy(WHO_RAW)
    assert len(combine_indicators(t, t)) == len(t)


def test_combine_of_nothing_is_an_empty_table_with_the_columns():
    out = combine_indicators()
    assert out.empty and list(out.columns) == COLUMNS
    assert combine_indicators(pd.DataFrame()).empty


# ---- coverage report -----------------------------------------------------------
CATALOG = pd.DataFrame(
    [("WHO GHO", "MH_12", "Suicide rate"), ("World Bank", "SH.STA.MMRT", "MMR"),
     ("WHO GHO", "MH_4", "Mental health spending"), ("WHO GHO", "BROKEN", "Broken code")],
    columns=["source", "indicator_code", "indicator"],
)
STATUS = pd.DataFrame(
    [("WHO GHO", "MH_4", "empty", "", 0), ("WHO GHO", "BROKEN", "error", "HTTP 404", 0)],
    columns=["source", "indicator_code", "status", "message", "n_raw_rows"],
)


def test_indicator_with_data_is_described(combined):
    rep = coverage_report(combined, STATUS, CATALOG).set_index("indicator_code")
    row = rep.loc["MH_12"]
    assert row["status"] == "ok" and row["n_obs"] == 3 and row["n_years"] == 1
    assert row["sexes"] == "both, female, male" and bool(row["has_sex_breakdown"])


def test_year_range_is_reported(combined):
    rep = coverage_report(combined, STATUS, CATALOG).set_index("indicator_code")
    assert rep.loc["SH.STA.MMRT", "year_min"] == 2022 and rep.loc["SH.STA.MMRT", "year_max"] == 2023
    assert not bool(rep.loc["SH.STA.MMRT", "has_sex_breakdown"])


def test_requested_indicator_without_data_is_a_gap_row(combined):
    rep = coverage_report(combined, STATUS, CATALOG).set_index("indicator_code")
    assert rep.loc["MH_4", "status"] == "empty" and rep.loc["MH_4", "n_obs"] == 0


def test_failed_download_is_reported_as_error_not_empty(combined):
    rep = coverage_report(combined, STATUS, CATALOG).set_index("indicator_code")
    assert rep.loc["BROKEN", "status"] == "error"


def test_without_status_a_source_that_was_not_loaded_is_not_loaded(combined):
    catalog = pd.DataFrame([("World Bank", "SH.MED.PHYS.ZS", "Physicians"), ("Other", "X", "x")],
                           columns=["source", "indicator_code", "indicator"])
    rep = coverage_report(combined, None, catalog).set_index("indicator_code")
    assert rep.loc["SH.MED.PHYS.ZS", "status"] == "empty"   # World Bank was loaded, nothing came back
    assert rep.loc["X", "status"] == "not_loaded"           # that source was never loaded
