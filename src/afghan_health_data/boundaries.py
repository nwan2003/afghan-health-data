"""Download province (ADM1) or district (ADM2) boundaries for Afghanistan.

Source: geoBoundaries (https://www.geoboundaries.org), release gbOpen.
The API gives each boundary's licence in the field `boundaryLicense`.
"""
import json

from ._http import DownloadError, HttpClient

GB_API = "https://www.geoboundaries.org/api/current"


def fetch_boundaries(client=None, *, iso3="AFG", level="ADM1", release="gbOpen",
                     simplified=True, api_url=GB_API):
    """Download administrative boundaries as GeoJSON.

    level: 'ADM1' = provinces, 'ADM2' = districts.
    simplified: use the smaller, faster geometry when the API offers one.

    Returns (geojson, metadata): the FeatureCollection and the API's metadata
    record (licence, source, year, download links).
    """
    http = client if client is not None else HttpClient()
    meta = http.get_json(f"{api_url}/{release}/{iso3}/{level}/")
    if isinstance(meta, list):
        if not meta:
            raise DownloadError(f"geoBoundaries has no {level} boundary for {iso3}")
        meta = meta[0]
    url = (meta.get("simplifiedGeometryGeoJSON") if simplified else None) or meta.get("gjDownloadURL")
    if not url:
        raise DownloadError("geoBoundaries metadata has no GeoJSON download link")
    geojson = json.loads(http.get_bytes(url))
    if geojson.get("type") != "FeatureCollection":
        raise DownloadError(f"Expected a FeatureCollection from {url}")
    return geojson, meta
