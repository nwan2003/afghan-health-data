Usage
=====

Bundled data (World Bank and OpenStreetMap)
-------------------------------------------

.. code-block:: python

   import afghan_health_data as ahd

   wb = ahd.load_worldbank()
   ahd.coverage_report(wb)
   ahd.load_facilities_by_province()

Rebuild the WHO part
--------------------

WHO data are not shipped with the package. Download them yourself:

.. code-block:: python

   who, status = ahd.rebuild_who("who_data")
   combined = ahd.load_combined("who_data/who_indicators.csv")
   ahd.coverage_report(combined, status)

``rebuild_who`` keeps every WHO value exactly as published and writes
``WHO_ATTRIBUTION.txt`` with the credit line.

Everything in one call
----------------------

.. code-block:: python

   results = ahd.build_dataset("output")

This writes the combined indicator table, the coverage report, the cleaned
facilities with a ``province`` column, counts per province and per facility
type, and ``provenance.json``.

The coverage report
-------------------

``status`` is one of:

``ok``
   the indicator has data;
``empty``
   the source answered but has no data for Afghanistan;
``error``
   the download failed (the reason is in the status table);
``not_loaded``
   that source was not part of this run.

The spatial join
----------------

.. code-block:: python

   gj, meta = ahd.fetch_boundaries()                       # province outlines
   assigned = ahd.assign_regions(facilities_table, gj)     # adds a "province" column
   ahd.count_by_region(assigned, regions=ahd.spatial.region_names(gj))

Command line
------------

.. code-block:: bash

   afghan-health-data rebuild-who --out who_data
   afghan-health-data build --out output
   afghan-health-data --refresh build
