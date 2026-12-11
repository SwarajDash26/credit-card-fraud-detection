# Step 1: clean the raw BLS, Census and FRED files into tidy tables
import re
import warnings

import numpy as np
import pandas as pd

from config import INPUTS, INTER, METROS, METRO_RADIUS_KM, RAW

warnings.filterwarnings("ignore", category=UserWarning)


def fred_monthly(series_id, folder=RAW):
    df = pd.read_csv(folder / f"{series_id}.csv", na_values=["", "."])
    df.columns = ["month", "value"]
    df["month"] = pd.to_datetime(df["month"]).dt.to_period("M")
    df = df.set_index("month")["value"].astype(float)
    return df.interpolate(limit_area="inside")


def clean_prices():
    cpi = pd.DataFrame({
        "cpi_all": fred_monthly("CPIAUCSL"),
        "cpi_food_home": fred_monthly("CUSR0000SAF11"),
        "cpi_gas": fred_monthly("CUSR0000SETB01"),
        "cpi_airfare": fred_monthly("CUSR0000SETG01"),
    }).loc["2021-01":"2025-12"]
    base = cpi.loc["2022-01":"2022-12"].mean()
    idx = (cpi / base).add_suffix("_idx")
    out = pd.concat([cpi, idx], axis=1)
    out.index = out.index.astype(str)
    return out.rename_axis("month").reset_index()


def clean_ecommerce():
    q = pd.read_csv(RAW / "ECOMPCTSA.csv")
    q.columns = ["date", "ecom_share_pct"]
    q["date"] = pd.to_datetime(q["date"]) + pd.DateOffset(months=1)
    m = q.set_index("date").resample("MS").mean().interpolate().loc["2021-01":"2025-12"]
    m = m.reindex(pd.date_range("2021-01-01", "2025-12-01", freq="MS")).ffill().bfill()
    m.index = m.index.to_period("M").astype(str)
    return m.rename_axis("month").reset_index()


def clean_seasonal():
    nsa, sa = fred_monthly("RSAFSNA", INPUTS), fred_monthly("RSAFS", INPUTS)
    f = (nsa / sa).loc["2021-01":"2025-12"]
    f = f / f.groupby(f.index.year).transform("mean")
    out = f.rename("seasonal").to_frame()
    out.index = out.index.astype(str)
    return out.rename_axis("month").reset_index()


QUINTILE_LABEL_ALIASES = {"Gasoline and other fuels": "Gasoline, other fuels, and motor oil"}


# CE footnote letters (a/, b/, c/, d/) and blanks -> NaN
def to_num(v):
    if isinstance(v, (int, float, np.integer, np.floating)) and not pd.isna(v):
        return float(v)
    return np.nan


def clean_quintiles(year):
    df = pd.read_excel(RAW / f"cu-income-quintiles-before-taxes-{year}.xlsx", header=None)
    df[0] = df[0].astype(str).str.strip()
    cu_row = df[df[0].str.startswith("Number of consumer units")].iloc[0]
    cu = np.array([to_num(v) for v in cu_row[1:7]]) * 1000
    inc = df[df[0] == "Income before taxes"].iloc[0]
    start = df.index[df[0] == "Annual aggregate expenditures"][0]
    stop = df.index[df[0].str.startswith("Sources of")][0]
    rows = []
    for _, r in df.loc[start:stop - 1].iterrows():
        label = QUINTILE_LABEL_ALIASES.get(r[0], r[0])
        agg = to_num(r[1])
        if label == "nan" or np.isnan(agg):
            continue
        shares = np.array([to_num(v) for v in r[2:7]])
        miss = np.isnan(shares)
        if miss.sum() == 1:
            shares[miss] = 100 - np.nansum(shares)
        means = agg * 1e6 * shares / 100 / cu[1:]
        all_mean = agg * 1e6 / cu[0]
        means[np.isnan(means)] = all_mean
        rows.append([year, label, all_mean, *means])
    out = pd.DataFrame(rows, columns=["year", "item", "all", "q1", "q2", "q3", "q4", "q5"])
    out = out.drop_duplicates("item")
    tier_income = [to_num(v) for v in inc[2:7]]
    return out, tier_income


DETAIL_ITEMS = [
    "Food away from home",
    "Food and nonalcoholic beverages at fast food (new UCC Q20221) [D]",
    "Other lodging [I]", "Lodging on out of town trips [I]",
    "Public and other transportation [I]", "Airline fares [I]",
    "Taxi fares and limousine services [I]", "Taxi fares and limousine services on trips [I]",
    "Other apparel products and services", "Jewelry [I]", "Watches [I]",
    "Audio and visual equipment and services", "Cable and satellite television services [I]",
    "Rental, streaming, and downloading videos [I]", "Streaming and downloading audio [I]",
    "Video game software [I]",
    "Miscellaneous household equipment", "Computers and computer hardware for nonbusiness use [I]",
    "Computer accessories [D]", "Computer software [D]",
    "Pets", "Pet food [D]", "Pet purchase, supplies, and medicines [D]",
    "Personal care products and services", "Personal care products",
]


def clean_detail(year=2022):
    df = pd.read_excel(RAW / f"cu-all-detail-{year}.xlsx", header=None)
    labels = df[0].astype(str).str.strip()
    rows = []
    for item in DETAIL_ITEMS:
        hit = df.index[labels == item]
        if len(hit) == 0:
            rows.append([year, item, np.nan])
            continue
        i = hit[0]
        mean = to_num(df.iloc[i + 1, 1]) if str(df.iloc[i + 1, 0]).strip() == "Mean" else np.nan
        rows.append([year, item, mean])
    return pd.DataFrame(rows, columns=["year", "item", "mean"])


def norm(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def clean_msa(period="2023-2024"):
    rows = []
    for region in ["northeast", "midwest", "south", "west"]:
        df = pd.read_excel(RAW / f"cu-msa-{region}-2-year-average-{period}.xlsx", header=None)
        head = df.iloc[2].map(norm)
        labels = df[0].astype(str).str.strip().map(lambda s: QUINTILE_LABEL_ALIASES.get(s, s))
        for metro, (_, _, _, reg, key) in METROS.items():
            if reg != region:
                continue
            col = [j for j, h in enumerate(head) if h.startswith(key)][0]
            for i, lab in labels.items():
                v = to_num(df.iloc[i, col])
                if not np.isnan(v) and lab != "nan":
                    rows.append([metro, lab, v])
    out = pd.DataFrame(rows, columns=["metro", "item", "mean"])
    return out.drop_duplicates(["metro", "item"])


NY_STATE_BY_PREFIX = [("07", "NJ"), ("08", "NJ"), ("06", "CT")]


def zip_state(z, metro):
    st = METROS[metro][0]
    if metro == "New York":
        for p, s in NY_STATE_BY_PREFIX:
            if z.startswith(p):
                return s
    if metro == "Chicago" and z[:3] in {"463", "464"}:
        return "IN"
    return st


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def clean_zips():
    g = pd.read_csv(RAW / "2025_Gaz_zcta_national.txt", sep="|", dtype={"GEOID": str})
    g.columns = g.columns.str.strip()
    g = g[["GEOID", "INTPTLAT", "INTPTLONG", "ALAND_SQMI"]]
    g.columns = ["zip", "lat", "lon", "land_sqmi"]
    rows = []
    for metro, (st, lat, lon, _, _) in METROS.items():
        d = haversine_km(lat, lon, g["lat"].values, g["lon"].values)
        sub = g[(d <= METRO_RADIUS_KM) & (g["land_sqmi"] > 0)].copy()
        sub["metro"] = metro
        sub["dist_center_km"] = d[sub.index]
        sub["state"] = [zip_state(z, metro) for z in sub["zip"]]
        rows.append(sub)
    return pd.concat(rows, ignore_index=True)


def main():
    INTER.mkdir(parents=True, exist_ok=True)
    clean_prices().to_csv(INTER / "prices_monthly.csv", index=False)
    clean_ecommerce().to_csv(INTER / "ecommerce_monthly.csv", index=False)
    clean_seasonal().to_csv(INTER / "seasonal_monthly.csv", index=False)
    q_all, incomes = [], {}
    for y in range(2021, 2026):
        q, inc = clean_quintiles(y)
        q_all.append(q)
        incomes[y] = inc
    pd.concat(q_all).to_csv(INTER / "ce_quintile_means.csv", index=False)
    pd.DataFrame(incomes, index=["q1", "q2", "q3", "q4", "q5"]).to_csv(INTER / "ce_tier_income.csv")
    clean_detail(2022).to_csv(INTER / "ce_detail_2022.csv", index=False)
    clean_msa().to_csv(INTER / "ce_msa_2023_2024.csv", index=False)
    clean_zips().to_csv(INTER / "metro_zips.csv", index=False)
    print("cleaned tables written to", INTER)


if __name__ == "__main__":
    main()
