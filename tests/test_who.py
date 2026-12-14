import pandas as pd

from afghan_health_data import who
from afghan_health_data.combine import COLUMNS
from conftest import FakeResponse, make_client

BASE = "https://ghoapi.test/api"

# Rows shaped like the real WHO API answer (copied from the structure you saw for MH_12 / SDGSUICIDE)
RAW_ROWS = [
    {"Id": 1, "IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2000, "Dim1": "SEX_BTSX",
     "Dim2": None, "Value": "6.4 [3.1-12.9]", "NumericValue": 6.4, "Low": 3.1, "High": 12.9},
    {"Id": 2, "IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2000, "Dim1": "SEX_FMLE",
     "Dim2": None, "Value": "4.8", "NumericValue": 4.8, "Low": None, "High": None},
    {"Id": 3, "IndicatorCode": "MH_12", "SpatialDim": "AFG", "TimeDim": 2001, "Dim1": "SEX_MLE",
     "Dim2": "AGEGROUP_YEARS70PLUS", "Value": "8.3", "NumericValue": 8.3041234, "Low": None, "High": None},
]


def test_tidy_has_the_standard_columns():
    tidy = who.tidy(pd.DataFrame(RAW_ROWS), "Suicide rate")
    assert list(tidy.columns) == COLUMNS
    assert set(tidy["source"]) == {"WHO GHO"}
    assert set(tidy["indicator"]) == {"Suicide rate"}


def test_tidy_never_changes_a_who_value():
    # WHO's terms: values must be reproduced exactly. 8.3041234 must not be rounded.
    tidy = who.tidy(pd.DataFrame(RAW_ROWS))
    assert tidy["value"].tolist() == [6.4, 4.8, 8.3041234]
    assert tidy["low"].iloc[0] == 3.1 and tidy["high"].iloc[0] == 12.9
    assert tidy["value_text"].iloc[0] == "6.4 [3.1-12.9]"


def test_tidy_translates_sex_and_age_codes():
    tidy = who.tidy(pd.DataFrame(RAW_ROWS))
    assert tidy["sex"].tolist() == ["both", "female", "male"]
    assert tidy["age_group"].tolist() == ["not_specified", "not_specified", "70+"]


def test_tidy_keeps_unknown_dimensions_as_text():
    raw = pd.DataFrame([{"IndicatorCode": "X", "SpatialDim": "AFG", "TimeDim": 2020,
                         "Dim1": "RESIDENCEAREATYPE_URB", "NumericValue": 1.0}])
    tidy = who.tidy(raw)
    assert tidy["other_dimension"].iloc[0] == "RESIDENCEAREATYPE_URB"
    assert tidy["sex"].iloc[0] == "not_specified"


def test_tidy_of_nothing_is_an_empty_table_with_the_right_columns():
    tidy = who.tidy(pd.DataFrame())
    assert tidy.empty and list(tidy.columns) == COLUMNS


def test_fetch_gets_every_page(tmp_path):
    rows = [{"Id": i, "TimeDim": 2000 + i, "NumericValue": float(i)} for i in range(5)]

    def answer_page(url, params):               # the fake server honours $skip and $top
        return {"value": rows[params["$skip"]: params["$skip"] + params["$top"]]}

    client, session = make_client([("ghoapi.test/api/X", answer_page)], tmp_path)
    raw = who.fetch_indicator("X", client, page_size=2, base_url=BASE)
    assert len(raw) == 5
    assert len(session.calls) == 3               # pages of 2, 2 and 1


def test_fetch_stops_if_the_server_ignores_paging(tmp_path):
    rows = [{"Id": i, "TimeDim": 2000 + i} for i in range(3)]
    client, session = make_client([("ghoapi.test/api/X", {"value": rows})], tmp_path)
    raw = who.fetch_indicator("X", client, page_size=3, base_url=BASE)
    assert len(raw) == 3                         # the repeated page brought nothing new
    assert len(session.calls) == 2               # so it stopped instead of looping forever


def test_fetch_falls_back_when_the_server_rejects_paging(tmp_path):
    def handler(url, params):
        return FakeResponse(400) if "$top" in params else {"value": [{"Id": 1, "TimeDim": 2020}]}

    client, _ = make_client([("ghoapi.test/api/X", handler)], tmp_path)
    assert len(who.fetch_indicator("X", client, base_url=BASE)) == 1


def test_fetch_only_asks_for_the_requested_country(tmp_path):
    client, session = make_client([("ghoapi.test/api/X", {"value": []})], tmp_path)
    who.fetch_indicator("X", client, country="AFG", base_url=BASE)
    assert session.calls[0][1]["$filter"] == "SpatialDim eq 'AFG'"


def test_indicator_with_no_data_gives_an_empty_table(tmp_path):
    client, _ = make_client([("ghoapi.test/api/MH_4", {"value": []})], tmp_path)
    raw = who.fetch_indicator("MH_4", client, base_url=BASE)
    assert raw.empty and who.tidy(raw).empty


def test_search_escapes_single_quotes(tmp_path):
    answer = {"value": [{"IndicatorCode": "A", "IndicatorName": "n"}]}
    client, session = make_client([("ghoapi.test/api/Indicator", answer)], tmp_path)
    out = who.search_indicators("it's", client, base_url=BASE)
    assert "it''s" in session.calls[0][1]["$filter"]
    assert out.iloc[0]["IndicatorCode"] == "A"
