"""The shared table layout and the function that stacks sources into one table."""
import pandas as pd

#: Columns of the combined indicator table, in this order.
COLUMNS = [
    "source",
    "indicator_code",
    "indicator",
    "country_iso3",
    "year",
    "sex",
    "age_group",
    "other_dimension",
    "value",
    "low",
    "high",
    "value_text",
]


def empty_table():
    """Return an empty table with the standard columns."""
    return pd.DataFrame({c: pd.Series(dtype="object") for c in COLUMNS})


def combine_indicators(*tables):
    """Stack several tidy tables into one, sorted and with consistent types.

    Missing columns are filled with NA. Values are never changed.
    """
    frames = [t for t in tables if t is not None and not t.empty]
    if not frames:
        return empty_table()
    out = pd.concat([t.reindex(columns=COLUMNS) for t in frames], ignore_index=True)
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    for col in ("value", "low", "high"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.drop_duplicates(ignore_index=True)
    return out.sort_values(
        ["source", "indicator_code", "year", "sex", "age_group"], ignore_index=True
    )
