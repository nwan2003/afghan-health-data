Data collection
===============

This page describes how the data are collected so that someone else can repeat
it. Every step is code in the package; nothing is downloaded or edited by hand.

Sources and access
------------------

.. list-table::
   :header-rows: 1

   * - Source
     - Access
     - Notes
   * - WHO GHO
     - OData API ``https://ghoapi.azureedge.net/api/<CODE>`` with the filter ``SpatialDim eq 'AFG'``
     - No key. Paged with ``$top`` and ``$skip``. Not redistributed.
   * - World Bank
     - ``https://api.worldbank.org/v2/country/AFG/indicator/<CODE>?format=json``
     - No key. Paged with ``page`` and ``per_page``. CC BY 4.0.
   * - Health facilities
     - HDX CKAN API ``package_show?id=hotosm_afg_health_facilities``, then the resource whose format is GeoJSON
     - OpenStreetMap export, ODbL. The file link is read from the API answer, not hard-coded.
   * - Province boundaries
     - geoBoundaries API ``/api/current/gbOpen/AFG/ADM1/``
     - The simplified GeoJSON is used for the join. Public domain according to its metadata.

Steps
-----

1. **Download** (``afghan_health_data._http``). One ``HttpClient`` makes every request:
   it sends a User-Agent, pauses between requests, retries timeouts, 429 and 5xx
   responses with exponential backoff, raises a clear error on other failures, and
   saves each response on disk so every URL is downloaded only once. Failed
   responses are never cached.
2. **Page through results** (``who.fetch_indicator`` and ``worldbank.fetch_indicator``).
3. **Clean** (``clean`` and ``facilities.clean_facilities``). Sex and age-group codes
   become readable labels (regular expressions such as ``AGEGROUP_YEARS10-19``); text
   is stripped; names in several languages are collected into ``name`` (English first)
   and ``name_local`` (Arabic script, for Dari and Pashto); the inconsistent ``amenity``
   and ``healthcare`` tags become one ``facility_type``; rows without coordinates or
   outside Afghanistan, and duplicates, are removed and counted.
4. **Combine** (``combine.combine_indicators``) into one table with a fixed set of columns.
5. **Spatial join** (``spatial.assign_regions``). Each facility point is tested against each
   province outline (ray casting; holes and multi-part polygons are supported).
   Points inside no province are labelled ``Unassigned``.
6. **Coverage report** (``coverage.coverage_report``). Built from the list of indicators
   that were *requested* (``catalog``), so indicators with no data appear as ``empty`` or
   ``error`` rows instead of disappearing.
7. **Save** (``pipeline.build_dataset``) as CSV, optionally Parquet, plus
   ``provenance.json`` with the licences and the retrieval date.

Known limitations
-----------------

* OpenStreetMap coverage is uneven. The counts show what volunteers mapped, not how many
  facilities exist or work. In the snapshot, six provinces have no mapped facility.
* Some facility complexes are mapped as many separate points (one per department), which
  inflates the count for that place.
* The facility export is a snapshot, and the province outlines are labelled as representing 2007.
* A few points near the border fall outside the province outlines and are reported as
  ``Unassigned``.
* Indicator codes change over time. If a code stops working it appears as ``error`` in the
  status table and the rest of the run continues.
* WHO values are used as published. WHO estimates are modelled and may be revised.

Reproducing the shipped files
-----------------------------

.. code-block:: bash

   afghan-health-data --refresh build-shareable

This rewrites ``worldbank_indicators.csv``, ``facilities.csv``, ``facilities_by_province.csv``
and ``provenance.json`` in ``src/afghan_health_data/data``.
