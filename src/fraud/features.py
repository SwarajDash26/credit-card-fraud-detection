# Feature engineering. Each feature only uses the customer's earlier transactions.
import argparse

import numpy as np
import pandas as pd

from fraud import paths

HOUR, DAY = 3600, 86400
GAP = 10 ** 10

CATEGORICAL = ["category", "channel", "entry_mode"]
FEATURES = [
    "amount", "category", "channel", "entry_mode", "hour", "day_of_week",
    "avs_mismatch", "cvv_mismatch", "ship_mismatch", "days_since_profile_change", "wallet_token_age_days",
    "n_past", "amount_z", "amt_vs_max", "amt_vs_cat_mean",
    "merchant_new", "category_new", "device_new", "state_new", "ship_zip_new",
    "dist_home_km", "dist_prev_km", "speed_kmh", "hour_share", "online_share_past", "device_age_days",
    "n_txn_1h", "n_txn_24h", "n_txn_7d", "sum_amt_24h", "mins_since_prev",
    "n_merchants_24h", "n_declines_24h", "n_tiny_24h",
    "device_n_customers", "shipzip_n_customers", "merchant_n_cards_24h", "merchant_fraud_rate",
    "card_age_days",
]
META = ["txn_id", "timestamp", "is_fraud", "fraud_type", "attack_id", "fraud_reported_date"]

PRIOR_RATE, PRIOR_WEIGHT = 0.0038, 20
TINY = 3.0


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


# One sorted array for all groups
def stacked_time(group, t):
    return pd.factorize(group)[0].astype(np.int64) * GAP + t


# Sum of values over earlier rows of the same group inside the time window
def window_sums(T, window, values):
    start = np.searchsorted(T, T - window, side="right")
    end = np.searchsorted(T, T, side="left")
    out = {}
    for name, v in values.items():
        cs = np.concatenate([[0.0], np.cumsum(v, dtype=np.float64)])
        out[name] = cs[end] - cs[start]
    return out


# Distinct keys among earlier rows of the same group inside the time window
def distinct_in_window(group, t, key, window):
    g = pd.factorize(group)[0]
    k = pd.factorize(key)[0]
    out = np.zeros(len(t), dtype=np.int32)
    counts = {}
    j = 0
    for i in range(len(t)):
        if i == 0 or g[i] != g[i - 1]:
            counts.clear()
            j = i
        while t[j] <= t[i] - window:
            c = counts[k[j]] - 1
            if c:
                counts[k[j]] = c
            else:
                del counts[k[j]]
            j += 1
        out[i] = len(counts)
        counts[k[i]] = counts.get(k[i], 0) + 1
    return out


# Distinct `who` values seen with this key before the current row
def distinct_seen_before(df, key, who):
    has = df[key].notna()
    first = has & ~df.duplicated([key, who])
    n = first.astype(int).groupby(df[key]).cumsum() - first.astype(int)
    return n.where(has)


def build_features(tx, cards, zips):
    d = tx.sort_values(["cardholder_id", "timestamp", "txn_id"], kind="stable").reset_index(drop=True)
    t = d.timestamp.values.astype("datetime64[s]").astype(np.int64)
    g = d.groupby("cardholder_id", sort=False)
    F = pd.DataFrame(index=d.index)

    F["amount"] = d.amount
    for c in CATEGORICAL:
        F[c] = d[c]
    F["hour"] = d.timestamp.dt.hour
    F["day_of_week"] = d.timestamp.dt.dayofweek
    F["avs_mismatch"] = (d.avs_match == "N").astype(np.int8)
    F["cvv_mismatch"] = (d.cvv_match == "N").astype(np.int8)
    F["ship_mismatch"] = (d.shipping_zip.notna() & (d.shipping_zip != d.billing_zip)).astype(np.int8)
    F["days_since_profile_change"] = d.days_since_profile_change
    F["wallet_token_age_days"] = d.wallet_token_age_days

    n_past = g.cumcount()
    F["n_past"] = n_past
    T = stacked_time(d.cardholder_id, t)
    w90 = window_sums(T, 90 * DAY, {"n": np.ones(len(d)), "s": d.amount.values, "s2": d.amount.values ** 2})
    n90 = w90["n"]
    with np.errstate(invalid="ignore", divide="ignore"):
        mean90 = w90["s"] / n90
        var90 = np.where(n90 > 1, (w90["s2"] - w90["s"] ** 2 / n90) / (n90 - 1), 0.0)
        std90 = np.sqrt(np.clip(var90, 0, None))
        spread = np.maximum(std90, np.maximum(0.25 * mean90, 1.0))
        F["amount_z"] = np.where(n90 >= 3, (d.amount - mean90) / spread, np.nan)
    prev_max = g.amount.cummax().groupby(d.cardholder_id).shift()
    F["amt_vs_max"] = d.amount / prev_max.clip(lower=1)
    gc = d.groupby(["cardholder_id", "category"], sort=False).amount
    cat_n = gc.cumcount()
    cat_mean = (gc.cumsum() - d.amount) / cat_n.replace(0, np.nan)
    F["amt_vs_cat_mean"] = d.amount / cat_mean.clip(lower=1)

    def is_new(col):
        has = d[col].notna()
        return (~d.duplicated(["cardholder_id", col])).astype(float).where(has)

    F["merchant_new"] = is_new("merchant_id")
    F["category_new"] = is_new("category")
    F["device_new"] = is_new("device_id")
    F["state_new"] = is_new("merchant_state")
    F["ship_zip_new"] = is_new("shipping_zip")

    z = zips.drop_duplicates("zip").set_index("zip")
    F["dist_home_km"] = haversine_km(d.billing_zip.map(z.lat), d.billing_zip.map(z.lon), d.merchant_lat, d.merchant_lon)

    ip = d.channel == "in_person"
    di = d[ip]
    gi = di.groupby("cardholder_id", sort=False)
    plat, plon = gi.merchant_lat.shift(), gi.merchant_lon.shift()
    pt = gi.timestamp.shift()
    dist_prev = haversine_km(plat, plon, di.merchant_lat, di.merchant_lon)
    hours = (di.timestamp - pt).dt.total_seconds() / HOUR
    F["dist_prev_km"] = dist_prev.reindex(d.index)
    F["speed_kmh"] = (dist_prev / hours.clip(lower=1 / 60)).reindex(d.index)

    hr = F.hour.values
    onehot = np.zeros((len(d), 24), dtype=np.int32)
    onehot[np.arange(len(d)), hr] = 1
    cum = pd.DataFrame(onehot).groupby(d.cardholder_id.values, sort=False).cumsum().values - onehot
    near = sum(cum[np.arange(len(d)), (hr + k) % 24] for k in (-1, 0, 1))
    del onehot, cum
    with np.errstate(invalid="ignore", divide="ignore"):
        F["hour_share"] = np.where(n_past > 0, near / n_past, np.nan)
    online = (d.channel == "online").astype(int)
    F["online_share_past"] = ((online.groupby(d.cardholder_id).cumsum() - online) / n_past.replace(0, np.nan))
    first_dev = d.groupby(["cardholder_id", "device_id"], sort=False).timestamp.transform("min")
    F["device_age_days"] = (d.timestamp - first_dev).dt.total_seconds() / DAY

    v = window_sums(T, DAY, {"n24": np.ones(len(d)), "s24": d.amount.values,
                             "dec": (~d.approved).astype(float).values,
                             "tiny": (d.amount < TINY).astype(float).values})
    F["n_txn_1h"] = window_sums(T, HOUR, {"n": np.ones(len(d))})["n"]
    F["n_txn_24h"] = v["n24"]
    F["n_txn_7d"] = window_sums(T, 7 * DAY, {"n": np.ones(len(d))})["n"]
    F["sum_amt_24h"] = v["s24"]
    F["n_declines_24h"] = v["dec"]
    F["n_tiny_24h"] = v["tiny"]
    F["mins_since_prev"] = g.timestamp.diff().dt.total_seconds() / 60
    F["n_merchants_24h"] = distinct_in_window(d.cardholder_id.values, t, d.merchant_id.values, DAY)

    order = np.lexsort((d.txn_id.values, t))
    o = d.iloc[order]
    F.loc[o.index, "device_n_customers"] = distinct_seen_before(o, "device_id", "cardholder_id").values
    away = o.shipping_zip.notna() & (o.shipping_zip != o.billing_zip)
    n_ship = distinct_seen_before(o.assign(ship_away=o.shipping_zip.where(away)), "ship_away", "cardholder_id")
    F.loc[o.index, "shipzip_n_customers"] = np.where(away, n_ship, np.where(o.shipping_zip.notna(), 0, np.nan))

    m = d.sort_values(["merchant_id", "timestamp", "txn_id"], kind="stable")
    tm = m.timestamp.values.astype("datetime64[s]").astype(np.int64)
    F.loc[m.index, "merchant_n_cards_24h"] = distinct_in_window(m.merchant_id.values, tm, m.card_id.values, DAY)

    n_at_merchant = m.groupby("merchant_id", sort=False).cumcount().values
    rep = d[d.is_fraud.eq(1) & d.fraud_reported_date.notna()]
    codes = {k: i for i, k in enumerate(pd.unique(m.merchant_id))}
    ev = np.sort(rep.merchant_id.map(codes).values.astype(np.int64) * GAP
                 + rep.fraud_reported_date.values.astype("datetime64[s]").astype(np.int64))
    mc = m.merchant_id.map(codes).values.astype(np.int64) * GAP
    known = np.searchsorted(ev, mc + tm, side="left") - np.searchsorted(ev, mc, side="left")
    F.loc[m.index, "merchant_fraud_rate"] = (known + PRIOR_RATE * PRIOR_WEIGHT) / (n_at_merchant + PRIOR_WEIGHT)

    issued = pd.to_datetime(cards.set_index("card_id").active_from)
    F["card_age_days"] = (d.timestamp - d.card_id.map(issued)).dt.total_seconds() / DAY

    for c in CATEGORICAL:
        F[c] = F[c].astype("category")
    out = pd.concat([d[META], F[FEATURES]], axis=1)
    return out.sort_values(["timestamp", "txn_id"], kind="stable").reset_index(drop=True)


def load_inputs():
    tx = pd.read_parquet(paths.TRANSACTIONS)
    cards = pd.read_csv(paths.CARDS)
    zips = pd.read_csv(paths.ZIPS, dtype={"zip": str})
    return tx, cards, zips


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=0, help="only the first N cardholders (quick test)")
    args = ap.parse_args()
    tx, cards, zips = load_inputs()
    out_path = paths.FEATURES
    if args.sample:
        keep = sorted(tx.cardholder_id.unique())[: args.sample]
        tx = tx[tx.cardholder_id.isin(keep)]
        out_path = paths.PROCESSED / f"features_sample{args.sample}.parquet"
    f = build_features(tx, cards, zips)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    f.to_parquet(out_path, index=False)
    print(f"wrote {out_path}  rows {len(f):,}  features {len(FEATURES)}")


if __name__ == "__main__":
    main()
