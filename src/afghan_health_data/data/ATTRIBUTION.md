# Data in this folder and its licences

These files are created by `afghan-health-data build-shareable` and contain
**no WHO data**.

| File | Source | Licence | Credit |
| --- | --- | --- | --- |
| `worldbank_indicators.csv` | World Bank Indicators API | CC BY 4.0 | World Bank Open Data, https://data.worldbank.org |
| `facilities.csv`, `facilities_by_province.csv` | Health Facilities of Afghanistan, OpenStreetMap export by HOT on HDX | ODbL 1.0 | (c) OpenStreetMap contributors, https://www.openstreetmap.org/copyright |
| `provenance.json` | this package | MIT | retrieval date, licences, rows removed during cleaning |

The two facility files are a *derived database* of OpenStreetMap data (cleaned,
with a province column added). Under the ODbL they stay under the ODbL: keep the
credit above and share any further derivative under the same licence. Province
polygons (geoBoundaries, public domain) were used only to compute the
`province` column and are not redistributed here.

WHO data: not included. Use `afghan_health_data.rebuild_who()` and read
https://www.who.int/about/policies/publishing/data-policy/terms-and-conditions.
