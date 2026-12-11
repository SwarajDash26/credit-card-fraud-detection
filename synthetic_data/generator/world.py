# Merchants and cardholders
import numpy as np
import pandas as pd

import config as C
from clean import haversine_km

DAY = 86400
T0 = int(pd.Timestamp(C.START).timestamp())
T1 = int((pd.Timestamp(C.END) + pd.Timedelta(days=1)).timestamp())
MONTHS = pd.period_range(C.START, C.END, freq="M")
MONTH_START = np.array([int(m.start_time.timestamp()) for m in MONTHS])
MONTH_DAYS = np.array([m.days_in_month for m in MONTHS])
MONTH_YEAR = np.array([m.year for m in MONTHS])
MONTH_NUM = np.array([m.month for m in MONTHS])

LOCAL_COUNT = {"grocery": 25, "restaurant": 80, "fast_food": 50, "gas": 30, "pharmacy": 15,
               "discount_store": 15, "electronics": 8, "clothing": 25, "home_improvement": 8,
               "gift_cards": 6, "jewelry": 10, "hotel": 25, "airline": 2, "digital_goods": 10}
ONLINE_COUNT = {"online_retail": 12, "digital_goods": 25, "airline": 8, "hotel": 6, "rideshare": 3,
                "electronics": 6, "clothing": 20, "jewelry": 4, "home_improvement": 4, "discount_store": 4,
                "gift_cards": 6, "pharmacy": 3, "grocery": 3, "restaurant": 4, "fast_food": 3}
PREF_LOCAL = {"grocery": 3, "restaurant": 10, "fast_food": 6, "gas": 4, "pharmacy": 2, "discount_store": 3,
              "electronics": 2, "clothing": 4, "home_improvement": 2, "gift_cards": 2, "jewelry": 2,
              "airline": 1, "digital_goods": 3}
PREF_ONLINE = {"online_retail": 3, "digital_goods": 5, "clothing": 4}
SKIMMERS_PER_METRO = 2
RING_MERCHANTS = 6


def make_merchants(zips, rng):
    rows = []
    mid = 0
    for metro, (state, *_rest) in C.METROS.items():
        z = zips[zips.metro == metro].reset_index(drop=True)
        for cat, n in LOCAL_COUNT.items():
            pick = z.iloc[rng.integers(0, len(z), n)]
            for k, (_, r) in enumerate(pick.iterrows()):
                jlat, jlon = rng.normal(0, 0.004, 2)
                rows.append([f"M{mid:05d}", cat, C.CATEGORIES[cat], False, metro, r.state, r.zip,
                             r.lat + jlat, r.lon + jlon, cat == "gas" and k < SKIMMERS_PER_METRO, False])
                mid += 1
    for cat, n in ONLINE_COUNT.items():
        for k in range(n):
            rows.append([f"M{mid:05d}", cat, C.CATEGORIES[cat], True, "", "", "", np.nan, np.nan, False,
                         cat == "digital_goods" and k < RING_MERCHANTS])
            mid += 1
    return pd.DataFrame(rows, columns=["merchant_id", "category", "mcc", "is_online", "metro", "state", "zip",
                                       "lat", "lon", "has_skimmer", "low_friction"])


# Fast lookups
class MerchantIndex:

    def __init__(self, m):
        self.df = m
        self.lat, self.lon = m.lat.values, m.lon.values
        self.local = {k: g.index.values for k, g in m[~m.is_online].groupby(["metro", "category"])}
        self.online = {k: g.index.values for k, g in m[m.is_online].groupby("category")}
        self.skimmers = {k: g.index.values for k, g in m[m.has_skimmer].groupby("metro")}
        self.ring = m.index[m.low_friction].values

    def near(self, metro, cat, lat, lon, rng, kernel_km=8.0, far=False, exclude=None, size=1):
        ids = self.local.get((metro, cat))
        if ids is None:
            return None
        d = haversine_km(lat, lon, self.lat[ids], self.lon[ids])
        w = (d > 15).astype(float) + 1e-6 if far else np.exp(-d / kernel_km) + 1e-9
        if exclude is not None:
            w = w * ~np.isin(ids, exclude) + 1e-12
        return rng.choice(ids, size=size, p=w / w.sum())


def poisson_times(rate_per_year, rng, start=T0, end=T1):
    n = rng.poisson(rate_per_year * (end - start) / (365 * DAY))
    return np.sort(rng.integers(start, end, n))


# One cardholder
class Holder:

    def __init__(self, i, zips, merchants, rng):
        self.id = f"H{i:05d}"
        self.tier = int(rng.integers(0, 5))
        self.metro = rng.choice(list(C.METROS))
        self.state = C.METROS[self.metro][0]
        self.personal = float(rng.lognormal(-C.PERSONAL_SIGMA ** 2 / 2, C.PERSONAL_SIGMA))
        self.tap_pref = float(rng.uniform(0.3, 1.7))
        self.has_laptop = rng.random() < 0.6
        z = zips[zips.metro == self.metro]
        self._zips = z
        self.wallet_from = None
        if rng.random() < 0.32:
            self.wallet_from = T0 - 30 * DAY if rng.random() < 0.55 else int(rng.integers(T0, T1))
        moves = poisson_times(0.08, rng)
        self.home_t = np.concatenate([[T0 - 10 * 365 * DAY], moves])
        homes = z.iloc[rng.integers(0, len(z), len(self.home_t))]
        self.home_zip, self.home_lat, self.home_lon = homes.zip.values, homes.lat.values, homes.lon.values
        other = poisson_times(0.10, rng)
        self.profile_t = list(np.sort(np.concatenate([[T0 - int(rng.integers(30, 1500)) * DAY], moves, other])))
        self.phone_t = np.concatenate([[T0 - 400 * DAY], poisson_times(0.5, rng)])
        self.phone_id = [f"D{i:05d}P{k}" for k in range(len(self.phone_t))]
        self.laptop_t = np.concatenate([[T0 - 400 * DAY], poisson_times(0.33, rng)])
        self.laptop_id = [f"D{i:05d}L{k}" for k in range(len(self.laptop_t))]
        self.pref = [self._pick_prefs(merchants, h, rng) for h in range(len(self.home_t))]
        self.pref_online = {c: rng.choice(merchants.online[c], size=min(PREF_ONLINE.get(c, 2), len(merchants.online[c])),
                                          replace=False) for c in merchants.online}
        self.card_start, self.card_ids = [T0 - 365 * DAY], [f"{self.id}C0"]
        self.gaps = []

    def _pick_prefs(self, merchants, h, rng):
        out = {}
        for c, k in PREF_LOCAL.items():
            ids = merchants.local[(self.metro, c)]
            d = haversine_km(self.home_lat[h], self.home_lon[h], merchants.lat[ids], merchants.lon[ids])
            w = np.exp(-d / 8.0) + 1e-9
            out[c] = rng.choice(ids, size=min(k, len(ids)), replace=False, p=w / w.sum())
        return out

    def home_idx(self, t):
        return np.searchsorted(self.home_t, t, side="right") - 1

    def device_at(self, t, laptop):
        p = np.searchsorted(self.phone_t, t, side="right") - 1
        l = np.searchsorted(self.laptop_t, t, side="right") - 1
        phone = np.array(self.phone_id)[p]
        lap = np.array(self.laptop_id)[l]
        return np.where(laptop & self.has_laptop, lap, phone)

    def card_at(self, t):
        return np.array(self.card_ids)[np.searchsorted(self.card_start, t, side="right") - 1]

    def days_since_profile(self, t):
        pt = np.array(sorted(self.profile_t))
        return (t - pt[np.searchsorted(pt, t, side="right") - 1]) / DAY

    # Days since the phone-wallet token was created
    def token_age(self, t):
        if self.wallet_from is None:
            return np.full(len(t), np.nan)
        ev = np.sort(np.concatenate([[self.wallet_from], self.phone_t[self.phone_t > self.wallet_from],
                                     np.array(self.card_start)[np.array(self.card_start) > self.wallet_from]]))
        idx = np.searchsorted(ev, t, side="right") - 1
        return np.where(idx >= 0, (t - ev[np.maximum(idx, 0)]) / DAY, np.nan)
