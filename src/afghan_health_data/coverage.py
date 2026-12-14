"""The coverage report: which indicators have data, for which years and groups."""
import pandas as pd

from .catalog import catalog_frame

REPORT_COLUMNS = [
    "source", "indicator_code", "indicator", "status", "n_obs", "n_years",
    "year_min", "year_max", "sexes", "age_groups", "has_sex_breakdown",
]


def coverage_report(data, status=None, catalog=None):
    """Summarise what the combined table contains, including what is missing.

    Parameters
    ----------
    data : the combined indicator table.
    status : table of download results (source, indicator_code, status), optional.
        Lets the report tell 'empty' (source has no data) from 'error' (download failed).
    catalog : the indicators you asked for (source, indicator_code, indicator), optional.

    Returns one row per indicator. `status` is 'ok', 'empty', 'error' or 'not_loaded'.
    """
    catalog = catalog_frame() if catalog is None else catalog
    rows = []
    seen = set()
    loaded_sources = set(data["source"]) if not data.empty else set()

    def stat_for(source, code):
        if status is None or status.empty:
            return None
        hit = status[(status["source"] == source) & (status["indicator_code"] == code)]
        return hit.iloc[0]["status"] if not hit.empty else None

    # 1. indicators that have data
    for (source, code), g in data.groupby(["source", "indicator_code"], sort=False):
        seen.add((source, code))
        sexes = sorted(set(g["sex"]) - {"not_specified"})
        ages = sorted(set(g["age_group"]) - {"not_specified"})
        years = g["year"].dropna()
        rows.append({
            "source": source,
            "indicator_code": code,
            "indicator": g["indicator"].iloc[0],
            "status": "ok",
            "n_obs": int(g["value"].notna().sum()),
            "n_years": int(years.nunique()),
            "year_min": int(years.min()) if len(years) else pd.NA,
            "year_max": int(years.max()) if len(years) else pd.NA,
            "sexes": ", ".join(sexes),
            "age_groups": ", ".join(ages),
            "has_sex_breakdown": bool({"male", "female"} <= set(sexes)),
        })

    # 2. indicators we asked for but that have NO data: these are the gaps
    for r in catalog.itertuples(index=False):
        if (r.source, r.indicator_code) in seen:
            continue
        st = stat_for(r.source, r.indicator_code)
        if st is None:
            st = "empty" if r.source in loaded_sources else "not_loaded"
        rows.append({
            "source": r.source,
            "indicator_code": r.indicator_code,
            "indicator": r.indicator,
            "status": st if st != "ok" else "empty",
            "n_obs": 0,
            "n_years": 0,
            "year_min": pd.NA,
            "year_max": pd.NA,
            "sexes": "",
            "age_groups": "",
            "has_sex_breakdown": False,
        })

    report = pd.DataFrame(rows, columns=REPORT_COLUMNS)
    return report.sort_values(["source", "status", "indicator_code"], ignore_index=True)
