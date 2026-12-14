"""Client for the World Bank Indicators API (v2). No key needed."""

import pandas as pd

from . import clean
from ._http import DownloadError, HttpClient
from .combine import COLUMNS, empty_table

WB_BASE = "https://api.worldbank.org/v2"


def fetch_indicator(code, client=None, country="AFG", per_page=1000,
                    base_url=WB_BASE, max_pages=100):
    """Download all rows of one World Bank indicator for one country.

    Follows the API's paging and returns a list of raw row dictionaries
    (empty if there is no data).
    """
    http = client if client is not None else HttpClient()
    rows = []
    page = 1
    while page <= max_pages:
        payload = http.get_json(
            f"{base_url}/country/{country}/indicator/{code}",
            params={"format": "json", "per_page": per_page, "page": page},
        )
        if not isinstance(payload, list) or not payload:
            raise DownloadError(f"Unexpected World Bank response for {code}")
        if len(payload) == 1:       # the API reports errors as [{"message": [...]}]
            first = payload[0]
            message = first.get("message", first) if isinstance(first, dict) else first
            raise DownloadError(f"World Bank API error for {code}: {message}")
        meta, data = payload[0], payload[1] or []
        rows.extend(data)
        if page >= int(meta.get("pages", 1)):
            break
        page += 1
    return rows
SOURCE_LABEL = "World Bank"


def tidy(rows, indicator_name=None):
    """Convert raw World Bank rows to the package's table layout.

    Years with no value are dropped; the coverage report shows indicators with no data at all.
    """
    if not rows:
        return empty_table()
    raw = pd.DataFrame(rows)
    value = pd.to_numeric(raw.get("value"), errors="coerce")
    ind = raw["indicator"].apply(lambda d: d.get("id") if isinstance(d, dict) else None)
    ind_name = raw["indicator"].apply(lambda d: d.get("value") if isinstance(d, dict) else None)
    out = pd.DataFrame(
        {
            "source": SOURCE_LABEL,
            "indicator_code": ind,
            "indicator": indicator_name or ind_name,
            "country_iso3": raw.get("countryiso3code", clean.COUNTRY_ISO3),
            "year": pd.to_numeric(raw["date"], errors="coerce"),
            "sex": "not_specified",
            "age_group": "not_specified",
            "other_dimension": None,
            "value": value,
            "low": pd.NA,
            "high": pd.NA,
            "value_text": raw.get("obs_status"),
        }
    )
    out["country_iso3"] = out["country_iso3"].replace("", clean.COUNTRY_ISO3).fillna(clean.COUNTRY_ISO3)
    out = out[value.notna()]
    return out[COLUMNS].reset_index(drop=True)

ATTRIBUTION = "Source: World Bank Open Data, https://data.worldbank.org (CC BY 4.0)."