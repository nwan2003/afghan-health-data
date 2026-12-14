import pytest

from afghan_health_data import DownloadError, worldbank
from afghan_health_data.combine import COLUMNS
from conftest import make_client

BASE = "https://api.worldbank.test/v2"


def wb_row(year, value):
    """One row shaped like the real World Bank answer."""
    return {"indicator": {"id": "SH.STA.MMRT", "value": "Maternal mortality ratio"},
            "country": {"id": "AF", "value": "Afghanistan"}, "countryiso3code": "AFG",
            "date": str(year), "value": value, "obs_status": "", "decimal": 0}


ONE_PAGE = [{"page": 1, "pages": 1, "per_page": 1000, "total": 3},
            [wb_row(2023, 521.0), wb_row(2022, 551.0), wb_row(2021, None)]]


def test_tidy_has_the_standard_columns():
    tidy = worldbank.tidy(ONE_PAGE[1])
    assert list(tidy.columns) == COLUMNS
    assert set(tidy["source"]) == {"World Bank"}
    assert set(tidy["country_iso3"]) == {"AFG"}


def test_tidy_drops_years_without_a_value_and_makes_years_numbers():
    tidy = worldbank.tidy(ONE_PAGE[1])
    assert tidy["year"].tolist() == [2023, 2022]       # 2021 had value None
    assert tidy["value"].tolist() == [521.0, 551.0]


def test_tidy_has_no_sex_or_age_breakdown():
    tidy = worldbank.tidy(ONE_PAGE[1])
    assert set(tidy["sex"]) == {"not_specified"} and set(tidy["age_group"]) == {"not_specified"}


def test_tidy_uses_the_name_you_give_or_the_one_from_the_api():
    assert set(worldbank.tidy(ONE_PAGE[1], "My name")["indicator"]) == {"My name"}
    assert set(worldbank.tidy(ONE_PAGE[1])["indicator"]) == {"Maternal mortality ratio"}


def test_tidy_of_nothing_is_empty():
    assert worldbank.tidy([]).empty


def test_fetch_returns_the_rows(tmp_path):
    client, session = make_client([("api.worldbank.test", ONE_PAGE)], tmp_path)
    rows = worldbank.fetch_indicator("SH.STA.MMRT", client, base_url=BASE)
    assert len(rows) == 3
    assert session.calls[0][0] == f"{BASE}/country/AFG/indicator/SH.STA.MMRT"


def test_fetch_follows_every_page(tmp_path):
    def answer(url, params):
        page = params["page"]
        return [{"page": page, "pages": 3}, [wb_row(2000 + page, float(page))]]

    client, session = make_client([("api.worldbank.test", answer)], tmp_path)
    rows = worldbank.fetch_indicator("I", client, base_url=BASE)
    assert len(rows) == 3 and len(session.calls) == 3


def test_api_error_message_becomes_a_download_error(tmp_path):
    error = [{"message": [{"id": "120", "key": "Invalid value",
                           "value": "The provided parameter value is not valid"}]}]
    client, _ = make_client([("api.worldbank.test", error)], tmp_path)
    with pytest.raises(DownloadError, match="World Bank API error"):
        worldbank.fetch_indicator("NOT.REAL", client, base_url=BASE)


def test_unexpected_response_becomes_a_download_error(tmp_path):
    client, _ = make_client([("api.worldbank.test", {"surprise": True})], tmp_path)
    with pytest.raises(DownloadError, match="Unexpected"):
        worldbank.fetch_indicator("I", client, base_url=BASE)


def test_indicator_with_no_data_returns_no_rows(tmp_path):
    client, _ = make_client([("api.worldbank.test", [{"page": 1, "pages": 0}, None])], tmp_path)
    assert worldbank.fetch_indicator("I", client, base_url=BASE) == []
