"""afghan-health-data: public health data about Afghanistan, in one tidy table.

Downloads indicators from the WHO Global Health Observatory and the World Bank,
health facilities from OpenStreetMap (counted by province with a spatial join),
and reports which indicators have data and which do not.

Quick start::

    import afghan_health_data as ahd

    wb = ahd.load_worldbank()                  # bundled, CC BY 4.0
    ahd.coverage_report(wb)                    # see the gaps
    who, status = ahd.rebuild_who("who_data")  # WHO data: download it yourself
"""
from . import boundaries, clean, facilities, spatial, who, worldbank
from ._http import DownloadError, HttpClient
from .boundaries import fetch_boundaries
from .catalog import WHO_INDICATORS, WORLDBANK_INDICATORS, catalog_frame
from .combine import COLUMNS, combine_indicators
from .coverage import coverage_report
from .data import load_combined, load_facilities, load_facilities_by_province, load_who, load_worldbank
from .facilities import clean_facilities, fetch_facilities
from .pipeline import build_dataset, build_shareable_data, collect_facilities, collect_indicators, rebuild_who
from .spatial import assign_regions, count_by_region

__version__ = "0.1.0"

__all__ = [
    "COLUMNS", "DownloadError", "HttpClient", "WHO_INDICATORS", "WORLDBANK_INDICATORS",
    "assign_regions", "build_dataset", "build_shareable_data", "catalog_frame",
    "clean_facilities", "collect_facilities", "collect_indicators", "combine_indicators",
    "count_by_region", "coverage_report", "fetch_boundaries", "fetch_facilities",
    "load_combined", "load_facilities", "load_facilities_by_province", "load_who",
    "load_worldbank", "rebuild_who",
]
