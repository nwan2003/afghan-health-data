"""High-level functions that run the whole collection and save the results."""
import json
import time
from pathlib import Path

import pandas as pd

from . import boundaries, facilities, spatial, who, worldbank
from ._http import DownloadError, HttpClient
from .catalog import WHO_INDICATORS, WORLDBANK_INDICATORS
from .combine import combine_indicators, empty_table
from .coverage import coverage_report

STATUS_COLUMNS = ["source", "indicator_code", "status", "message", "n_raw_rows"]


def _as_pairs(codes):
    """Accept ["MH_12"] or [("MH_12", "name")] and return (code, name) pairs."""
    pairs = []
    for c in codes:
        pairs.append((c, None) if isinstance(c, str) else (c[0], c[1] if len(c) > 1 else None))
    return pairs


def _write_table(df, path_no_suffix, parquet):
    """Write CSV, and Parquet too when requested and pyarrow is installed."""
    csv_path = path_no_suffix.with_suffix(".csv")
    df.to_csv(csv_path, index=False)
    if parquet:
        try:
            df.to_parquet(path_no_suffix.with_suffix(".parquet"), index=False)
        except ImportError:
            pass          


def collect_indicators(who_codes=None, wb_codes=None, client=None, sources=("who", "worldbank")):
    """Download several indicators and combine them into one table.

    One failing indicator never stops the run: it is logged in the status table
    with status 'error' and the loop continues.

    Returns (data, status). `status` has one row per requested indicator:
    'ok', 'empty' (the source has nothing) or 'error'.
    """
    http = client if client is not None else HttpClient()
    tables, status = [], []

    plan = []
    if "who" in sources:
        plan.append(("WHO GHO", _as_pairs(WHO_INDICATORS if who_codes is None else who_codes)))
    if "worldbank" in sources:
        plan.append(("World Bank", _as_pairs(WORLDBANK_INDICATORS if wb_codes is None else wb_codes)))

    for source, pairs in plan:
        for code, name in pairs:
            try:
                if source == "WHO GHO":
                    raw = who.fetch_indicator(code, http)
                    table, n_raw = who.tidy(raw, name), len(raw)
                else:
                    rows = worldbank.fetch_indicator(code, http)
                    table, n_raw = worldbank.tidy(rows, name), len(rows)
            except DownloadError as exc:
                status.append((source, code, "error", str(exc), 0))
                continue
            status.append((source, code, "ok" if not table.empty else "empty", "", n_raw))
            tables.append(table)

    data = combine_indicators(*tables) if tables else empty_table()
    return data, pd.DataFrame(status, columns=STATUS_COLUMNS)


def rebuild_who(out_dir="who_data", codes=None, client=None, parquet=False):
    """Rebuild the WHO part of the dataset on your own computer.

    The package does not ship WHO data (WHO's terms do not allow changing or
    freely redistributing it). This downloads it straight from WHO, keeps the
    values exactly as published, and writes into `out_dir`:

    * who_indicators.csv: the tidy table
    * who_status.csv: ok / empty / error for each indicator
    * WHO_ATTRIBUTION.txt: the credit line to keep with the data

    Returns (data, status).
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    data, status = collect_indicators(who_codes=codes, client=client, sources=("who",))
    _write_table(data, out / "who_indicators", parquet)
    _write_table(status, out / "who_status", parquet)
    stamp = time.strftime("%Y-%m-%d")
    (out / "WHO_ATTRIBUTION.txt").write_text(f"{who.ATTRIBUTION}\nRetrieved: {stamp} from {who.GHO_BASE}\n")
    return data, status


def collect_facilities(client=None):
    """Download, clean and count health facilities by province.

    Steps: download the OpenStreetMap export from HDX, clean it, download the
    province boundaries, run the spatial join, count per province.

    Returns a dict: `facilities` (clean table with a `province` column),
    `by_province` (counts, including provinces with 0), `by_province_type`
    (counts split by facility type) and `meta` (licences and sources).
    """
    http = client if client is not None else HttpClient()
    raw, package = facilities.fetch_facilities(http)
    clean_df = facilities.clean_facilities(raw)
    geojson, bmeta = boundaries.fetch_boundaries(http)
    assigned = spatial.assign_regions(clean_df, geojson)
    names = spatial.region_names(geojson)
    meta = {
        "facilities": {
            "source": "HDX hotosm_afg_health_facilities (OpenStreetMap)",
            "license": package.get("license_title"),
            "metadata_modified": package.get("metadata_modified"),
            "attribution": facilities.ATTRIBUTION,
            "rows_dropped": clean_df.attrs.get("dropped", {}),
        },
        "boundaries": {
            "source": "geoBoundaries gbOpen ADM1",
            "license": bmeta.get("boundaryLicense"),
            "boundary_source": bmeta.get("boundarySource"),
            "year": bmeta.get("boundaryYearRepresented"),
        },
        "n_unassigned": int((assigned["province"] == spatial.UNASSIGNED).sum()),
    }
    return {
        "facilities": assigned,
        "by_province": spatial.count_by_region(assigned, regions=names),
        "by_province_type": spatial.count_by_region(assigned, regions=names, by_type="facility_type"),
        "meta": meta,
    }


def build_dataset(out_dir="afghan_health_output", *, sources=("who", "worldbank", "facilities"),
                  client=None, who_codes=None, wb_codes=None, parquet=False):
    """Run everything and save the results (one function, no manual steps).

    Writes into `out_dir`: indicators.csv (WHO + World Bank), indicator_status.csv,
    coverage_report.csv, facilities.csv, facilities_by_province.csv,
    facilities_by_province_type.csv and provenance.json (sources, licences,
    retrieval date). Returns the same tables as a dict of DataFrames.
    """
    http = client if client is not None else HttpClient()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    provenance = {"retrieved": time.strftime("%Y-%m-%d"), "attribution": []}

    ind_sources = tuple(s for s in sources if s in ("who", "worldbank"))
    if ind_sources:
        data, status = collect_indicators(who_codes, wb_codes, http, ind_sources)
        cat = None
        if who_codes is not None or wb_codes is not None:
            rows = [("WHO GHO", c, n or c) for c, n in _as_pairs(who_codes or [])]
            rows += [("World Bank", c, n or c) for c, n in _as_pairs(wb_codes or [])]
            cat = pd.DataFrame(rows, columns=["source", "indicator_code", "indicator"])
        report = coverage_report(data, status, cat)
        result.update(indicators=data, status=status, coverage=report)
        _write_table(data, out / "indicators", parquet)
        _write_table(status, out / "indicator_status", parquet)
        _write_table(report, out / "coverage_report", parquet)
        if "who" in ind_sources:
            provenance["attribution"].append(who.ATTRIBUTION)
        if "worldbank" in ind_sources:
            provenance["attribution"].append(worldbank.ATTRIBUTION)

    if "facilities" in sources:
        fac = collect_facilities(http)
        result.update(facilities=fac["facilities"], by_province=fac["by_province"],
                      by_province_type=fac["by_province_type"])
        _write_table(fac["facilities"], out / "facilities", parquet)
        _write_table(fac["by_province"], out / "facilities_by_province", parquet)
        _write_table(fac["by_province_type"], out / "facilities_by_province_type", parquet)
        provenance["facilities"] = fac["meta"]
        provenance["attribution"].append(facilities.ATTRIBUTION)

    (out / "provenance.json").write_text(json.dumps(provenance, indent=2, default=str))
    return result

def build_shareable_data(data_dir=None, client=None):
    """Build the files that ship inside the package: everything except WHO.

    Run once before publishing (`afghan-health-data build-shareable`). Writes
    worldbank_indicators.csv (CC BY 4.0), facilities.csv and
    facilities_by_province.csv (ODbL, derived from OpenStreetMap) and
    provenance.json into the package's data/ folder. WHO data are never
    written here, so the published package contains no WHO data.
    """
    from .data import data_dir as default_dir

    target = Path(data_dir) if data_dir else default_dir()
    target.mkdir(parents=True, exist_ok=True)
    http = client if client is not None else HttpClient()

    wb_data, wb_status = collect_indicators(client=http, sources=("worldbank",))
    fac = collect_facilities(http)
    wb_data.to_csv(target / "worldbank_indicators.csv", index=False)
    fac["facilities"].to_csv(target / "facilities.csv", index=False)
    fac["by_province"].to_csv(target / "facilities_by_province.csv", index=False)
    provenance = {
        "retrieved": time.strftime("%Y-%m-%d"),
        "worldbank": {"license": "CC BY 4.0", "attribution": worldbank.ATTRIBUTION,
                      "status": wb_status.to_dict("records")},
        "facilities": fac["meta"],
        "who": "Not included. Use afghan_health_data.rebuild_who().",
    }
    (target / "provenance.json").write_text(json.dumps(provenance, indent=2, default=str))
    return {"worldbank": wb_data, **fac}