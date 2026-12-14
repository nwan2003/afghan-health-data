"""Small cleaning helpers for labels."""
import re

import pandas as pd


COUNTRY_ISO3 = "AFG"
COUNTRY_NAME = "Afghanistan"

_SEX_MAP = {
    "SEX_BTSX": "both",
    "SEX_MLE": "male",
    "SEX_FMLE": "female",
}
_AGE_RANGE = re.compile(r"^AGEGROUP_YEARS(\d+)-(\d+)$")
_AGE_PLUS = re.compile(r"^AGEGROUP_YEARS(\d+)PLUS$")


def normalise_sex(code):
    """Map a WHO sex code to 'both', 'male' or 'female'.

    Anything else, including missing values, becomes 'not_specified'.

    >>> normalise_sex("SEX_FMLE")
    'female'
    >>> normalise_sex(None)
    'not_specified'
    """
    if code is None or (isinstance(code, float) and pd.isna(code)):
        return "not_specified"
    return _SEX_MAP.get(str(code).strip().upper(), "not_specified")


def parse_age_group(code):
    """Turn a WHO age-group code into a readable label.

    >>> parse_age_group("AGEGROUP_YEARS10-19")
    '10-19'
    >>> parse_age_group("AGEGROUP_YEARS70PLUS")
    '70+'
    >>> parse_age_group("AGEGROUP_YEARSALL")
    'all'
    >>> parse_age_group(None)
    'not_specified'
    """
    if code is None or (isinstance(code, float) and pd.isna(code)):
        return "not_specified"
    text = str(code).strip().upper()
    if m := _AGE_RANGE.match(text):
        return f"{m.group(1)}-{m.group(2)}"
    if m := _AGE_PLUS.match(text):
        return f"{m.group(1)}+"
    if text == "AGEGROUP_YEARSALL":
        return "all"
    return text.removeprefix("AGEGROUP_").lower()

def is_sex_code(code):
    """True if `code` looks like a WHO sex dimension value (starts with ``SEX_``)."""
    return isinstance(code, str) and code.upper().startswith("SEX_")


def is_age_code(code):
    """True if `code` looks like a WHO age-group dimension value (starts with ``AGEGROUP_``)."""
    return isinstance(code, str) and code.upper().startswith("AGEGROUP_")

_ARABIC_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def clean_text(value):
    """Strip whitespace, collapse repeated spaces and turn empty strings into None.

    >>> clean_text("  Kabul   City Hospital ")
    'Kabul City Hospital'
    >>> clean_text("   ") is None
    True
    """
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def has_arabic_script(text):
    """True if `text` contains Arabic-script letters (used by Dari and Pashto)."""
    return bool(text) and bool(_ARABIC_SCRIPT.search(str(text)))


# OpenStreetMap tags are inconsistent, so mapping common spellings onto a short list.
_FACILITY_TYPES = {
    "hospital": "hospital",
    "clinic": "clinic",
    "health_centre": "clinic",
    "health_center": "clinic",
    "health_post": "clinic",
    "birthing_center": "clinic",
    "midwife": "clinic",
    "doctor": "doctors",
    "doctors": "doctors",
    "dentist": "dentist",
    "pharmacy": "pharmacy",
    "laboratory": "laboratory",
}


def normalise_facility_type(*tags):
    """Pick one standard facility type from several raw OpenStreetMap tags.

    The first tag with a known type wins; a tag may hold several values
    separated by ';'. Unknown but present tags give 'other'; all missing
    gives 'unspecified'.

    >>> normalise_facility_type("hospital", None)
    'hospital'
    >>> normalise_facility_type(None, "Health Center")
    'clinic'
    >>> normalise_facility_type("yes", None)
    'other'
    >>> normalise_facility_type(None, None)
    'unspecified'
    """
    seen_any = False
    for tag in tags:
        text = clean_text(tag)
        if text is None:
            continue
        seen_any = True
        for part in re.split(r"[;,]", text):
            key = re.sub(r"[\s-]+", "_", part.strip().lower())
            if key in _FACILITY_TYPES:
                return _FACILITY_TYPES[key]
    return "other" if seen_any else "unspecified"