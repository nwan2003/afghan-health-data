"""The list of indicators the package asks for.

The catalogue lets the coverage report show *gaps*: an indicator that was
requested but returned nothing still gets a row in the report.
"""
import pandas as pd

#: WHO Global Health Observatory indicators (code, name as listed by WHO).
WHO_INDICATORS = [
    ("MH_12", "Age-standardized suicide rates (per 100 000 population)"),
    ("SDGSUICIDE", "Crude suicide rates (per 100 000 population)"),
    ("SDG_SH_STA_SCIDEN", "Number of suicide deaths"),
    ("MDG_0000000026", "Maternal mortality ratio (per 100 000 live births)"),
    ("MORT_MATERNALNUM", "Number of maternal deaths"),
    ("GDO_q35", "Estimated population-based prevalence of depression"),
    ("MENTAL_HEALTH_SERVICE_COVERAGE", "Service coverage for people with mental health and neurological conditions"),
    ("MH_1", "Mental health policy"),
    ("MH_2", "Mental health plan"),
    ("MH_3", "Stand-alone mental health legislation"),
    ("MH_4", "Government expenditures on mental health as a percentage of total government expenditures on health (%)"),
    ("MH_6", "Psychiatrists working in mental health sector (per 100,000)"),
    ("MH_7", "Nurses working in mental health sector (per 100,000)"),
    ("MH_9", "Psychologists working in mental health sector (per 100,000)"),
    ("MH_10", "Mental health outpatient facilities (per 100,000)"),
    ("MH_16", "Beds in mental hospitals (per 100,000)"),
    ("MH_17", "Mental hospitals (per 100,000)"),
    ("MH_21", "Total workforce in mental health sector (per 100,000)"),
]

#: World Bank indicators (code, label).
WORLDBANK_INDICATORS = [
    ("SH.STA.MMRT", "Maternal mortality ratio (modeled estimate, per 100,000 live births)"),
    ("SH.STA.SUIC.P5", "Suicide mortality rate (per 100,000 population)"),
    ("SH.MED.PHYS.ZS", "Physicians (per 1,000 people)"),
    ("SH.MED.BEDS.ZS", "Hospital beds (per 1,000 people)"),
    ("SH.XPD.CHEX.GD.ZS", "Current health expenditure (% of GDP)"),
]


def catalog_frame():
    """Return the full catalogue as a table: source, indicator_code, indicator."""
    rows = [("WHO GHO", c, n) for c, n in WHO_INDICATORS]
    rows += [("World Bank", c, n) for c, n in WORLDBANK_INDICATORS]
    return pd.DataFrame(rows, columns=["source", "indicator_code", "indicator"])
