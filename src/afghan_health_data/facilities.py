"""Health facilities of Afghanistan from OpenStreetMap, via the HDX export.

Dataset: https://data.humdata.org/dataset/hotosm_afg_health_facilities
Licence: ODbL (credit "OpenStreetMap contributors").
"""
import io
import json
import zipfile

import numpy as np
import pandas as pd

from ._http import DownloadError, HttpClient

from . import clean

HDX_API = "https://data.humdata.org/api/action"
HDX_DATASET = "hotosm_afg_health_facilities"
ATTRIBUTION = "Data (c) OpenStreetMap contributors, ODbL 1.0; exported by HOT via HDX."

#: Rough bounding box of Afghanistan (lon_min, lat_min, lon_max, lat_max).
AFG_BBOX = (60.3, 29.2, 75.1, 38.7)


def find_resource(package, fmt="GeoJSON"):
    """Pick the file of an HDX dataset by its format (default GeoJSON).

    Falls back to a file whose name contains the format text.
    """
    resources = package.get("resources", [])
    matches = [r for r in resources if str(r.get("format", "")).lower() == fmt.lower()]
    if not matches:
        matches = [r for r in resources if fmt.lower() in str(r.get("name", "")).lower()]
    for res in matches:
        if res.get("download_url"):
            return res
    found = [(r.get("name"), r.get("format")) for r in resources]
    raise DownloadError(f"No downloadable {fmt!r} resource; available: {found}")


def read_geojson(content):
    """Return the features from GeoJSON bytes, or from a zip that holds a GeoJSON file."""
    if content[:2] == b"PK":                      # zip files start with these two letters
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            members = [n for n in zf.namelist() if n.lower().endswith((".geojson", ".json"))]
            if not members:
                raise DownloadError("The zip file contains no .geojson file")
            content = zf.read(members[0])
    data = json.loads(content)
    return data.get("features", [])


def _centroid(geometry):
    """Longitude/latitude of a point, or the vertex mean of a polygon's outer ring."""
    kind, coords = geometry.get("type"), geometry.get("coordinates")
    if not coords:
        return None
    try:
        if kind == "Point":
            return float(coords[0]), float(coords[1])
        if kind == "Polygon":
            ring = np.asarray(coords[0], dtype=float)
        elif kind == "MultiPolygon":
            ring = np.asarray(coords[0][0], dtype=float)
        else:
            return None
    except (TypeError, ValueError, IndexError):
        return None
    return float(ring[:, 0].mean()), float(ring[:, 1].mean())


def features_to_frame(features):
    """Flatten GeoJSON features into one row each: the tags plus lon/lat.

    Building outlines are reduced to the mean of their outer-ring corners.
    The column `geometry_type` says whether a row was a 'point' or a 'polygon'.
    """
    rows = []
    for f in features:
        geom = f.get("geometry") or {}
        xy = _centroid(geom)
        if xy is None:
            continue
        row = dict(f.get("properties") or {})
        row["lon"], row["lat"] = xy
        row["geometry_type"] = "point" if geom.get("type") == "Point" else "polygon"
        rows.append(row)
    return pd.DataFrame(rows)

def fetch_facilities(client=None, *, dataset=HDX_DATASET, api_url=HDX_API):
    """Download the raw facility table and the dataset's HDX description.

    Returns (raw, package): `raw` has all OpenStreetMap columns plus lon, lat and
    geometry_type; `package` has the licence, modified date and so on.
    """
    http = client if client is not None else HttpClient()
    payload = http.get_json(f"{api_url}/package_show", params={"id": dataset})
    if not payload.get("success", True) or "result" not in payload:
        raise DownloadError(f"HDX could not find dataset {dataset!r}")
    package = payload["result"]
    resource = find_resource(package, "GeoJSON")
    features = read_geojson(http.get_bytes(resource["download_url"]))
    return features_to_frame(features), package

def _col(df, name):
    """A column of the table, or a column of None if it does not exist."""
    if name in df.columns:
        return df[name]
    return pd.Series([None] * len(df), index=df.index, dtype=object)


def _first_present(series_list):
    """Row by row, the first non-empty (cleaned) value from several columns."""
    out = pd.Series([None] * len(series_list[0]), index=series_list[0].index, dtype=object)
    for s in series_list:
        out = out.where(out.notna(), s.map(clean.clean_text))
    return out


def clean_facilities(raw, bbox=AFG_BBOX):
    """Turn the raw OpenStreetMap export into one tidy row per facility.

    Steps: lower-case the column names; drop rows with no coordinates or outside
    Afghanistan's bounding box; collect the multilingual names into `name`
    (English if possible), `name_local` (Dari/Pashto script) and `name_script`;
    standardise `facility_type` from the amenity and healthcare tags; drop
    duplicates. The number of rows removed for each reason is stored in
    `result.attrs['dropped']`. HDX's own province label is kept as `adm1_hdx`
    so the spatial join can be cross-checked against it.
    """
    dropped = {"no_coordinates": 0, "outside_bbox": 0, "duplicates": 0}
    cols = ["osm_id", "name", "name_local", "name_script", "facility_type",
            "operator_type", "adm1_hdx", "lon", "lat", "geometry_type"]
    if raw is None or raw.empty:
        empty = pd.DataFrame(columns=cols)
        empty.attrs["dropped"] = dropped
        return empty

    df = raw.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    lon = pd.to_numeric(df["lon"], errors="coerce")
    lat = pd.to_numeric(df["lat"], errors="coerce")
    no_xy = lon.isna() | lat.isna()
    dropped["no_coordinates"] = int(no_xy.sum())
    xmin, ymin, xmax, ymax = bbox
    outside = ~no_xy & ~((lon >= xmin) & (lon <= xmax) & (lat >= ymin) & (lat <= ymax))
    dropped["outside_bbox"] = int(outside.sum())
    keep = ~no_xy & ~outside
    df, lon, lat = df[keep], lon[keep], lat[keep]

    name_main = _first_present([_col(df, "name")])
    name_en = _first_present([_col(df, "name_en")])
    name_latin = _first_present([_col(df, "name_latin")])
    arabic_main = name_main.map(clean.has_arabic_script).astype(bool)

    # English name first, then a Latin-script main name, then the transliteration, then anything
    best = name_en.where(name_en.notna(), name_main.where(~arabic_main, None))
    best = best.where(best.notna(), name_latin)
    best = best.where(best.notna(), name_main)

    local_candidates = _first_present([_col(df, "name_fa"), _col(df, "name_ps"), _col(df, "name")])
    local = local_candidates.where(local_candidates.map(clean.has_arabic_script).astype(bool), None)
    script = np.where(best.map(clean.has_arabic_script).astype(bool), "arabic",
                      np.where(best.notna(), "latin_or_other", "none"))

    out = pd.DataFrame({
        "osm_id": _col(df, "id"),
        "name": best,
        "name_local": local,
        "name_script": script,
        "facility_type": [clean.normalise_facility_type(a, h)
                          for a, h in zip(_col(df, "amenity"), _col(df, "healthcare"))],
        "operator_type": _first_present([_col(df, "operator_type")]),
        "adm1_hdx": _first_present([_col(df, "adm1_name")]),
        "lon": lon,
        "lat": lat,
        "geometry_type": _col(df, "geometry_type"),
    }).reset_index(drop=True)

    before = len(out)
    has_id = out["osm_id"].notna()
    out = pd.concat([out[has_id].drop_duplicates(subset=["osm_id"]),
                     out[~has_id].drop_duplicates(subset=["name", "lon", "lat"])],
                    ignore_index=True)
    dropped["duplicates"] = before - len(out)
    out.attrs["dropped"] = dropped
    return out