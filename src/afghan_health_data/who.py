"""Client for the WHO Global Health Observatory (GHO) OData API. No key needed."""
import json

import pandas as pd

from . import clean
from ._http import DownloadError, HttpClient
from .combine import COLUMNS, empty_table

GHO_BASE = "https://ghoapi.azureedge.net/api"


def _client(client):
    return client if client is not None else HttpClient()


def search_indicators(keyword, client=None, base_url=GHO_BASE):
    """Search WHO's indicator list by keyword; returns IndicatorCode and IndicatorName."""
    safe = keyword.replace("'", "''")        # a single quote would break the filter
    payload = _client(client).get_json(
        f"{base_url}/Indicator", params={"$filter": f"contains(IndicatorName,'{safe}')"}
    )
    rows = payload.get("value", [])
    if not rows:
        return pd.DataFrame(columns=["IndicatorCode", "IndicatorName"])
    return pd.DataFrame(rows)[["IndicatorCode", "IndicatorName"]]


def fetch_indicator(code, client=None, country="AFG", page_size=1000,
                    base_url=GHO_BASE, max_pages=200):
    """Download all raw rows of one WHO indicator for one country (all pages)."""
    http = _client(client)
    url = f"{base_url}/{code}"
    flt = f"SpatialDim eq '{country}'"
    rows = []
    seen = set()
    skip = 0

    def key(row):
        return str(row.get("Id")) if row.get("Id") is not None else json.dumps(row, sort_keys=True)

    for _ in range(max_pages):
        params = {"$filter": flt, "$top": page_size, "$skip": skip}
        try:
            payload = http.get_json(url, params=params)
        except DownloadError:
            if skip == 0:          # maybe the server dislikes paging: try one plain request
                payload = http.get_json(url, params={"$filter": flt})
                return pd.DataFrame(payload.get("value", []))
            raise
        batch = payload.get("value", [])
        new = [r for r in batch if key(r) not in seen]
        if not new:                # nothing new: stop (protects against endless loops)
            break
        seen.update(key(r) for r in new)
        rows.extend(new)
        if len(batch) < page_size:  # a short page means we reached the end
            break
        skip += page_size
    return pd.DataFrame(rows)

SOURCE_LABEL = "WHO GHO"
ATTRIBUTION = (
    "Source: World Health Organization, Global Health Observatory (GHO) "
    "https://www.who.int/data/gho. Values are reproduced exactly as published "
    "by WHO and have not been modified. Check WHO's terms of use before reuse."
)


def _split_dims(raw):
    """Sort the WHO Dim1/Dim2/Dim3 columns into sex, age group and 'other'."""
    n = len(raw)
    sex, age, other = ["not_specified"] * n, ["not_specified"] * n, [None] * n
    dim_cols = [c for c in ("Dim1", "Dim2", "Dim3") if c in raw.columns]
    for i in range(n):
        leftovers = []
        for c in dim_cols:
            v = raw.iloc[i][c]
            if v is None or (isinstance(v, float) and pd.isna(v)):
                continue
            if clean.is_sex_code(v):
                sex[i] = clean.normalise_sex(v)
            elif clean.is_age_code(v):
                age[i] = clean.parse_age_group(v)
            else:
                leftovers.append(str(v))
        other[i] = ";".join(leftovers) if leftovers else None
    return pd.DataFrame({"sex": sex, "age_group": age, "other_dimension": other}, index=raw.index)


def tidy(raw, indicator_name=None):
    """Convert raw WHO rows to the package's table layout.

    Only labels are cleaned. `value` is WHO's NumericValue exactly as reported
    (no rounding, interpolation or unit change).
    """
    if raw is None or raw.empty:
        return empty_table()
    dims = _split_dims(raw)

    def col(name):
        return raw[name] if name in raw.columns else pd.Series([pd.NA] * len(raw), index=raw.index)

    out = pd.DataFrame(
        {
            "source": SOURCE_LABEL,
            "indicator_code": col("IndicatorCode"),
            "indicator": indicator_name if indicator_name else col("IndicatorCode"),
            "country_iso3": col("SpatialDim"),
            "year": pd.to_numeric(col("TimeDim"), errors="coerce"),
            "sex": dims["sex"],
            "age_group": dims["age_group"],
            "other_dimension": dims["other_dimension"],
            "value": pd.to_numeric(col("NumericValue"), errors="coerce"),
            "low": pd.to_numeric(col("Low"), errors="coerce"),
            "high": pd.to_numeric(col("High"), errors="coerce"),
            "value_text": col("Value"),
        },
        index=raw.index,
    )
    return out[COLUMNS].reset_index(drop=True)