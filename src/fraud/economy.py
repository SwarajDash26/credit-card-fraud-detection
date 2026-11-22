"""Real economic data (2019–2025) that drives the simulator month by month.

FRED series download as CSV without an API key:
https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES_ID>
Confirm each series ID on fred.stlouisfed.org; list every source in docs/SOURCES.md.
"""

FRED_SERIES = {
    "cpi_all": "CPIAUCSL",
    "cpi_food_home": "CUSR0000SAF11",
    "cpi_gas": "CUSR0000SETB01",
    "cpi_airfare": "CUSR0000SETG01",
    "ecommerce_share": "ECOMPCTSA",   # quarterly
    "restaurant_sales": "RSFSDP",
    "online_retail_sales": "RSNSR",
    "unemployment_rate": "UNRATE",
}


def download_fred(series_id, out_dir):
    raise NotImplementedError


def build_economy_table(raw_dir):
    """One row per month, 2019-01 to 2025-12. Price and sales columns indexed so January 2019 = 1.00."""
    raise NotImplementedError
