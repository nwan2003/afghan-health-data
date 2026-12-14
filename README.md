# afghan-health-data

A Python package that downloads public health data about Afghanistan from three
sources, cleans it, and combines it into one tidy table. It also reports which
indicators have data and which do not, so the gaps are visible immediately.

Afghanistan has solid data on some things (suicide rates, maternal mortality)
and almost none on others (mental-health prevalence, spending, service
coverage). The package makes that easy to see instead of leaving researchers to
find it out by manually.

**Project type:** Data project, option B (substantial data collection from several sources).

| Source | Used for | Licence | Shipped in the package? |
| --- | --- | --- | --- |
| [WHO Global Health Observatory](https://www.who.int/data/gho) (OData API) | indicators by year, sex and age group | [WHO terms of use](https://www.who.int/about/policies/publishing/data-policy/terms-and-conditions) | **No.** Rebuild it yourself with `rebuild_who()` |
| [World Bank Indicators API](https://api.worldbank.org/v2) | indicators by year | CC BY 4.0 | Yes (snapshot) |
| [Health Facilities of Afghanistan](https://data.humdata.org/dataset/hotosm_afg_health_facilities) (OpenStreetMap, via HDX) | facility locations | ODbL | Yes (cleaned snapshot and counts) |
| [geoBoundaries](https://www.geoboundaries.org) ADM1 | province outlines for the spatial join | Public Domain (per its metadata) | No (downloaded when needed) |

## Install
From TestPyPI:

    pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ afghan-health-data

Or directly from GitHub:

    pip install git+https://github.com/nwan2003/afghan-health-data.git

Or with uv:

    uv pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ afghan-health-data

## Documentation

https://afghan-health-data.readthedocs.io/en/latest/

```bash
pip install afghan-health-data
```

While testing, from TestPyPI:

```bash
pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple afghan-health-data
```

Or straight from GitHub:

```bash
pip install git+https://github.com/nwan2003/afghan-health-data
```

Optional: Parquet output
needs `pyarrow` (`pip install pyarrow`) and is skipped if it is missing.

### API keys

**None needed.** All four sources are open. The package is a polite client:

* every download is cached on disk (default `~/.cache/afghan_health_data`; change it
  with the environment variable `AFGHAN_HEALTH_CACHE`), so each page is downloaded once;
* it pauses between requests and retries timeouts, rate limits (429) and server errors;
* it identifies itself with a User-Agent. To add your e-mail to it, set `AFGHAN_HEALTH_CONTACT`.

## Quick start

```python
import afghan_health_data as ahd

# 1. The data that ships with the package (World Bank + OpenStreetMap)
wb = ahd.load_worldbank()
ahd.coverage_report(wb)                    # which indicators have data, which years, which groups
ahd.load_facilities_by_province()          # facilities per province (spatial join already done)

# 2. Rebuild the WHO part yourself (WHO data are not redistributed here)
who, status = ahd.rebuild_who("who_data")  # writes who_indicators.csv, who_status.csv, WHO_ATTRIBUTION.txt

# 3. Combine and see the gaps
combined = ahd.load_combined("who_data/who_indicators.csv")
ahd.coverage_report(combined, status)

# 4. Or do everything in one call
results = ahd.build_dataset("output")
```

From the command line:

```bash
afghan-health-data rebuild-who --out who_data
afghan-health-data build --out output
afghan-health-data --refresh build         # ignore the download cache
```

## What is in the combined table

One row per source, indicator, year and group:

| column | meaning |
| --- | --- |
| `source` | `WHO GHO` or `World Bank` |
| `indicator_code`, `indicator` | code and name |
| `country_iso3` | `AFG` |
| `year` | integer year |
| `sex` | `both`, `male`, `female` or `not_specified` |
| `age_group` | e.g. `all`, `10-19`, `70+`, or `not_specified` |
| `other_dimension` | any other WHO dimension, kept as text |
| `value` | the number, **exactly as reported** (never rounded, converted or filled in) |
| `low`, `high` | confidence bounds where the source gives them |
| `value_text` | the source's text value (WHO's formatted value, World Bank observation status) |

## The coverage report

`coverage_report()` has one row per indicator you asked for, with `status`:

* `ok`: the indicator has data (with number of observations, first and last year, sexes and age groups);
* `empty`: the source answered but has no data for Afghanistan;
* `error`: the download failed (the reason is in the status table);
* `not_loaded`: that source was not part of this run.

## Facilities counted by province (spatial join)

1. The cleaned OpenStreetMap points (longitude and latitude) are matched to province
   outlines from geoBoundaries with a **point-in-polygon spatial join**
   (`afghan_health_data.spatial`, written with NumPy; no GIS library needed).
2. Points that fall inside no province are labelled `Unassigned`, never dropped.
3. Provinces with no mapped facility stay in the counts with 0, because an empty province
   is itself a data gap.
4. The file's own province label (`adm1_hdx`) is kept so the join can be cross-checked.

### What the bundled snapshot shows (retrieved 2026-12-12)

* 641 facilities are mapped in OpenStreetMap, and 153 of them have no name.
* Mapping is very uneven: Kabul has 244 and six provinces have none
  (Farah, Faryab, Nuristan, Sar-e Pol, Takhar, Uruzgan).
* 27 points sit just outside the geoBoundaries outline in the far north-east
  (Badakhshan). They are the individual departments of one hospital complex, so a
  single complex counts as many "facilities". They are reported as `Unassigned`.
* The province outlines are labelled as representing the year 2007.

OpenStreetMap is volunteer-mapped: the counts show **what is mapped**, not how many
facilities exist or work.

## The WHO data and WHO's terms

WHO's terms do not allow changing its data without permission and limit use to public-health
purposes. To stay inside them, this package:

* does **not** include any WHO data in the published files (a test checks this);
* downloads WHO data only when *you* call `rebuild_who()`;
* never edits a WHO value (only column names and dimension codes are relabelled; a test checks this too);
* writes the credit line next to the data (`WHO_ATTRIBUTION.txt`).

Please read the [WHO terms](https://www.who.int/about/policies/publishing/data-policy/terms-and-conditions) before reusing the data.

## Replicating the data collection

The *Data collection* page of the documentation and the vignette
(`notebooks/vignette.ipynb`) explain every step. To refresh the data files shipped in
the package (developers only): `afghan-health-data build-shareable`.

## Development

```bash
uv sync
uv run pytest                          # tests run offline: no network, no API key
uv run sphinx-build -b html docs docs/_build
```

## Licence

Code: MIT (see `LICENSE`). The data keep the licences of their sources, listed in
`src/afghan_health_data/data/ATTRIBUTION.md`.
