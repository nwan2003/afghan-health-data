import pytest

from afghan_health_data.clean import (
    clean_text,
    has_arabic_script,
    is_age_code,
    is_sex_code,
    normalise_facility_type,
    normalise_sex,
    parse_age_group,
)


@pytest.mark.parametrize(
    "code, expected",
    [
        ("SEX_BTSX", "both"),
        ("SEX_MLE", "male"),
        ("SEX_FMLE", "female"),
        ("sex_fmle", "female"),          # upper/lower case does not matter
        ("RESIDENCE_URBAN", "not_specified"),
        (None, "not_specified"),
    ],
)
def test_normalise_sex(code, expected):
    assert normalise_sex(code) == expected


@pytest.mark.parametrize(
    "code, expected",
    [
        ("AGEGROUP_YEARS10-19", "10-19"),
        ("AGEGROUP_YEARS70PLUS", "70+"),
        ("AGEGROUP_YEARSALL", "all"),
        ("AGEGROUP_MONTHS0-11", "months0-11"),   # unknown pattern: prefix removed, lower-cased
        (None, "not_specified"),
    ],
)
def test_parse_age_group(code, expected):
    assert parse_age_group(code) == expected


def test_dimension_code_detectors():
    assert is_sex_code("SEX_MLE") and not is_sex_code("AGEGROUP_YEARSALL")
    assert is_age_code("AGEGROUP_YEARS10-19") and not is_age_code("SEX_MLE")
    assert not is_sex_code(None) and not is_age_code(None)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("  Kabul   City Hospital ", "Kabul City Hospital"),
        ("   ", None),
        ("", None),
        (None, None),
        (float("nan"), None),
    ],
)
def test_clean_text(value, expected):
    assert clean_text(value) == expected


def test_arabic_script_detection():
    assert has_arabic_script("کلینیک تخصصی عرفان")
    assert not has_arabic_script("Clinic erfan")
    assert not has_arabic_script(None)


@pytest.mark.parametrize(
    "tags, expected",
    [
        (("hospital", None), "hospital"),
        ((None, "Health Center"), "clinic"),       # spelling and case are normalised
        ((None, "clinic;doctor"), "clinic"),       # several values: first known one wins
        (("yes", None), "other"),                  # tag present but not a known type
        ((None, None), "unspecified"),             # nothing at all
        (("doctors", "dentist"), "doctors"),       # the first tag that is known wins
    ],
)
def test_normalise_facility_type(tags, expected):
    assert normalise_facility_type(*tags) == expected
