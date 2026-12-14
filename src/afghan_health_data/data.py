"""Load the data files that ship with the package (World Bank and OpenStreetMap only)."""
from pathlib import Path

import pandas as pd

from .combine import combine_indicators


def data_dir():
    """Folder that holds the bundled data files."""
    return Path(__file__).parent / "data"


def _read(name, **kwargs):
    path = data_dir() / name
    if not path.exists():
        raise FileNotFoundError(
            f"{name} is not in this installation. If you are developing the package, create it "
            "with `afghan-health-data build-shareable`; otherwise reinstall the package."
        )
    return pd.read_csv(path, **kwargs)


def load_worldbank():
    """World Bank indicators for Afghanistan (CC BY 4.0), in the combined table layout."""
    return combine_indicators(_read("worldbank_indicators.csv"))


def load_facilities():
    """Cleaned health facilities with a `province` column (OpenStreetMap, ODbL)."""
    return _read("facilities.csv")


def load_facilities_by_province():
    """Facility counts per province (OpenStreetMap, ODbL)."""
    return _read("facilities_by_province.csv")


def load_who(path):
    """Read a who_indicators.csv that you created with `rebuild_who`."""
    return combine_indicators(pd.read_csv(path))


def load_combined(who_csv=None):
    """Bundled World Bank data, plus your own WHO file if you give its path."""
    parts = [load_worldbank()]
    if who_csv is not None:
        parts.append(load_who(who_csv))
    return combine_indicators(*parts)
