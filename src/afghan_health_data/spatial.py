"""Spatial join of points to polygons, without GIS libraries.

A point-in-polygon join (the same operation as geopandas.sjoin) written with
NumPy. Polygons come from GeoJSON (Polygon and MultiPolygon, holes allowed).
Coordinates are longitude/latitude. Points in no polygon get the label
"Unassigned"; they are counted, never dropped.
"""
import numpy as np
import pandas as pd

UNASSIGNED = "Unassigned"
_NAME_KEYS = ("shapeName", "NAME_1", "ADM1_EN", "name", "NAME")


def _points_in_ring(x, y, ring, chunk=256):
    """Even-odd (ray casting) test of many points against one closed ring."""
    x1, y1 = ring[:-1, 0], ring[:-1, 1]
    x2, y2 = ring[1:, 0], ring[1:, 1]
    dy = y2 - y1
    inside = np.zeros(len(x), dtype=bool)
    for start in range(0, len(x), chunk):
        px = x[start:start + chunk, None]
        py = y[start:start + chunk, None]
        straddle = (y1[None, :] > py) != (y2[None, :] > py)
        with np.errstate(divide="ignore", invalid="ignore"):
            x_cross = (x2 - x1)[None, :] * (py - y1[None, :]) / dy[None, :] + x1[None, :]
        inside[start:start + chunk] = (np.count_nonzero(straddle & (px < x_cross), axis=1) % 2) == 1
    return inside


def _polygons_of(geometry):
    """List of polygons; each is [exterior, hole, hole, ...] as arrays."""
    kind, coords = geometry.get("type"), geometry.get("coordinates", [])
    if kind == "Polygon":
        coords = [coords]
    elif kind != "MultiPolygon":
        return []
    return [[np.asarray(ring, dtype=float)[:, :2] for ring in poly] for poly in coords]


def _region_name(properties, name_property):
    if name_property:
        return str(properties[name_property])
    for key in _NAME_KEYS:
        if properties.get(key):
            return str(properties[key])
    raise KeyError(f"No name property found; tried {_NAME_KEYS}. Pass name_property=...")


def region_names(geojson, name_property=None):
    """List the region names in a GeoJSON FeatureCollection."""
    return [_region_name(f.get("properties", {}), name_property) for f in geojson["features"]]


def assign_regions(points, geojson, *, name_property=None, lon="lon", lat="lat", label="province"):
    """Add the name of the polygon each point lies in (a spatial join).

    Returns a copy of `points` with a new `label` column. Points outside every
    polygon, or with missing coordinates, are 'Unassigned'.
    """
    out = points.copy()
    x = pd.to_numeric(out[lon], errors="coerce").to_numpy(dtype=float)
    y = pd.to_numeric(out[lat], errors="coerce").to_numpy(dtype=float)
    valid = ~(np.isnan(x) | np.isnan(y))
    result = np.full(len(out), UNASSIGNED, dtype=object)
    todo = valid.copy()                      # points not yet assigned

    for feature in geojson["features"]:
        if not todo.any():
            break
        name = _region_name(feature.get("properties", {}), name_property)
        for poly in _polygons_of(feature.get("geometry") or {}):
            exterior, holes = poly[0], poly[1:]
            xmin, ymin = exterior.min(axis=0)
            xmax, ymax = exterior.max(axis=0)
            # cheap first test: only points inside the polygon's bounding box
            cand = np.flatnonzero(todo & (x >= xmin) & (x <= xmax) & (y >= ymin) & (y <= ymax))
            if cand.size == 0:
                continue
            hit = _points_in_ring(x[cand], y[cand], exterior)
            for hole in holes:
                if hit.any():
                    hit &= ~_points_in_ring(x[cand], y[cand], hole)
            chosen = cand[hit]
            result[chosen] = name
            todo[chosen] = False

    out[label] = result
    return out


def count_by_region(assigned, *, label="province", regions=None, by_type=None):
    """Count points per region, optionally split by a category column.

    regions: all region names; regions with no points are included with 0,
    which makes empty provinces (data gaps) visible.
    by_type: a column to split by (e.g. 'facility_type').
    """
    if by_type is None:
        counts = assigned.groupby(label).size().rename("n_facilities")
        if regions is not None:
            counts = counts.reindex(sorted(set(regions) | set(counts.index)), fill_value=0)
        return counts.sort_values(ascending=False, kind="stable").reset_index()

    table = pd.crosstab(assigned[label], assigned[by_type])
    if regions is not None:
        table = table.reindex(sorted(set(regions) | set(table.index)), fill_value=0)
    table["total"] = table.sum(axis=1)
    table = table.sort_values("total", ascending=False, kind="stable")
    table.columns.name = None
    return table.reset_index()
