# Normal (non-fraud) spending
import numpy as np
import pandas as pd

import config as C
from world import DAY, MONTH_DAYS, MONTH_NUM, MONTH_START, MONTH_YEAR, MONTHS

CAT_IDX = {c: i for i, c in enumerate(C.CATS)}
NC = len(C.CATS)
TRIP_CATS = {"restaurant", "fast_food", "gas", "grocery", "discount_store", "pharmacy", "clothing"}


# Hour-of-day weights built from a few peaks (assumed)
def hour_curve(peaks, floor=0.004):
    h = np.arange(24) + 0.5
    w = np.full(24, floor)
    for mu, a, sd in peaks:
        w += a * np.exp(-0.5 * ((h - mu) / sd) ** 2)
    w[1:5] *= 0.3
    return w / w.sum()


HOURS = {
    "grocery": hour_curve([(11, .5, 2.5), (17.5, .5, 2)]),
    "restaurant": hour_curve([(12.5, .35, 1.2), (19, .65, 1.8)]),
    "fast_food": hour_curve([(8, .25, 1.2), (12.5, .45, 1.3), (18.5, .3, 2)]),
    "gas": hour_curve([(8, .4, 2), (17, .6, 2.5)]),
    "hotel": hour_curve([(10, .8, 1.5), (15, .2, 3)]),
    "default": hour_curve([(13, .5, 3), (18, .5, 2.5)]),
    "online": hour_curve([(12, .4, 3), (20.5, .6, 2.5)], floor=0.012),
}
NIGHT = hour_curve([(2, .6, 2), (23, .4, 1.5)], floor=0.01)
WEEKDAY = np.array([.13, .13, .14, .14, .16, .16, .14])
TAP_SHARE = {2022: .20, 2023: .26, 2024: .32, 2025: .37}
WALLET_USE = 0.40
SWIPE = {"gas": .06}


class Params:
    def __init__(self):
        ty = pd.read_csv(C.INTER / "params_tier_year.csv")
        mo = pd.read_csv(C.INTER / "monthly.csv")
        cf = pd.read_csv(C.INTER / "city_factors.csv")
        nm = len(MONTHS)
        tiers = ["q1", "q2", "q3", "q4", "q5"]
        self.count = np.zeros((5, nm))
        self.catp = np.zeros((5, nm, NC))
        self.ticket = np.zeros((5, nm, NC))
        self.sigma = np.array([C.TICKET[c][1] for c in C.CATS])
        cpi = mo[[f"cpi_{c}" for c in C.CATS]].values
        gift = np.array([C.GIFT_CARD_SEASON.get(m, 1.0) for m in MONTH_NUM])
        gift = gift / np.mean([C.GIFT_CARD_SEASON.get(m, 1.0) for m in range(1, 13)])
        for ti, t in enumerate(tiers):
            for mi in range(nm):
                g = ty[(ty.tier == t) & (ty.year == MONTH_YEAR[mi])].set_index("category").loc[C.CATS]
                self.count[ti, mi] = g.purchases_per_month.iloc[0] * mo.seasonal[mi]
                p = g.count_share.values.copy()
                p[CAT_IDX["gift_cards"]] *= gift[mi]
                self.catp[ti, mi] = p / p.sum()
                self.ticket[ti, mi] = g.ticket_mean_2022usd.values * cpi[mi]
        self.city = {m: cf[cf.metro == m].set_index("category").loc[C.CATS, "factor"].values for m in C.METROS}
        diary = pd.read_csv(C.REF / "diary_payments_by_year.csv").set_index("year")
        self.online_target = {y: diary.loc[min(y, 2024), "remote_share_of_purchases_pct"]
                              / (100 - diary.loc[min(y, 2024), "cash_share_pct"]) for y in C.YEARS}
        base = np.array([C.ONLINE_BASE[c] for c in C.CATS])
        trend = mo.ecom_trend.values[:, None] * np.array([c in C.ONLINE_TRENDED for c in C.CATS])[None, :]
        trend = np.where(trend == 0, 1.0, trend)
        fixed = np.array([c in C.ONLINE_FIXED for c in C.CATS])
        self.online_scale = {}
        p_on = np.zeros((nm, NC))
        for y in C.YEARS:
            sel = MONTH_YEAR == y
            mix = (self.catp[:, sel] * self.count[:, sel, None]).sum(axis=0)
            lo, hi = 0.1, 5.0
            for _ in range(60):
                s = (lo + hi) / 2
                p = np.where(fixed[None, :], base[None, :], np.minimum(1, base[None, :] * trend[sel] * s))
                lo, hi = (s, hi) if (p * mix).sum() / mix.sum() < self.online_target[y] else (lo, s)
            self.online_scale[y] = round(s, 3)
            p_on[sel] = p
        self.p_online = p_on


# Timestamps (seconds) for purchases
def draw_times(cats_by_month, online, rng):
    n = len(online)
    ts = np.empty(n, dtype=np.int64)
    pos = 0
    for mi, cats in enumerate(cats_by_month):
        k = len(cats)
        if k == 0:
            continue
        days = np.arange(MONTH_DAYS[mi])
        wd = MONTHS[mi].start_time.dayofweek
        w = WEEKDAY[(wd + days) % 7]
        day = rng.choice(days, size=k, p=w / w.sum())
        ts[pos:pos + k] = MONTH_START[mi] + day * DAY
        pos += k
    cats = np.concatenate(cats_by_month) if n else np.array([], int)
    hours = np.empty(n, dtype=np.int64)
    for key, curve in HOURS.items():
        if key == "online":
            mask = online
        elif key == "default":
            mask = ~online & ~np.isin(cats, [CAT_IDX[c] for c in ["grocery", "restaurant", "fast_food", "gas", "hotel"]])
        else:
            mask = ~online & (cats == CAT_IDX[key])
        if mask.any():
            hours[mask] = rng.choice(24, size=mask.sum(), p=curve)
    return ts + hours * 3600 + rng.integers(0, 3600, n)


# All normal purchases for holder h
def simulate_legit(h, P, M, all_zips, rng):
    nm = len(MONTHS)
    lam = P.count[h.tier] * h.personal
    n_m = rng.poisson(lam)
    cats_by_month = [rng.choice(NC, size=n_m[mi], p=P.catp[h.tier, mi]) for mi in range(nm)]
    month_of = np.repeat(np.arange(nm), n_m)
    cats = np.concatenate(cats_by_month)
    n = len(cats)
    online = rng.random(n) < P.p_online[month_of, cats]
    ts = draw_times(cats_by_month, online, rng)

    moves = h.home_t[1:]
    if len(moves):
        k = rng.integers(2, 6, len(moves))
        ex_t = np.concatenate([m + rng.uniform(1, 21, kk) * DAY for m, kk in zip(moves, k)]).astype(np.int64)
        ex_t = ex_t[(ex_t >= MONTH_START[0]) & (ex_t < MONTH_START[-1] + MONTH_DAYS[-1] * DAY)]
        ex_c = rng.choice([CAT_IDX["home_improvement"], CAT_IDX["online_retail"], CAT_IDX["electronics"]],
                          len(ex_t), p=[.5, .35, .15])
        cats = np.concatenate([cats, ex_c])
        online = np.concatenate([online, np.ones(len(ex_t), bool)])
        ts = np.concatenate([ts, ex_t])
        month_of = np.searchsorted(MONTH_START, ts, side="right") - 1
        n = len(cats)

    metro = np.full(n, h.metro, dtype=object)
    hotel_rows = np.where(~online & (cats == CAT_IDX["hotel"]))[0]
    trip = np.zeros(n, bool)
    for r in hotel_rows:
        dest = rng.choice([m for m in C.METROS if m != h.metro])
        start = ts[r] - int(rng.integers(1, 6)) * DAY
        inwin = (ts >= start) & (ts <= ts[r]) & ~online & np.isin(cats, [CAT_IDX[c] for c in TRIP_CATS])
        inwin[r] = True
        metro[inwin] = dest
        trip |= inwin

    merch = np.full(n, -1, dtype=np.int64)
    hidx = h.home_idx(ts)
    for c in range(NC):
        cname = C.CATS[c]
        rows = np.where(cats == c)[0]
        if len(rows) == 0:
            continue
        on = online[rows]
        r_on = rows[on]
        if len(r_on):
            pref = h.pref_online.get(cname, M.online[cname][:1])
            use_pref = rng.random(len(r_on)) < 0.8
            merch[r_on] = np.where(use_pref, rng.choice(pref, len(r_on)), rng.choice(M.online[cname], len(r_on)))
        r_ip = rows[~on]
        for r in r_ip[trip[r_ip]]:
            ids = M.local.get((metro[r], cname))
            merch[r] = rng.choice(ids) if ids is not None else rng.choice(M.online[cname])
        r_home = r_ip[~trip[r_ip]]
        for hi in np.unique(hidx[r_home]):
            rr = r_home[hidx[r_home] == hi]
            pref = h.pref[hi].get(cname)
            if pref is None:
                ids = M.local.get((h.metro, cname))
                merch[rr] = rng.choice(ids, len(rr))
                continue
            rank_w = 1 / np.arange(1, len(pref) + 1) ** 0.8
            choice = rng.choice(pref, len(rr), p=rank_w / rank_w.sum())
            other = rng.random(len(rr)) < 0.15
            if other.any():
                choice[other] = M.near(h.metro, cname, h.home_lat[hi], h.home_lon[hi], rng,
                                       kernel_km=15, size=int(other.sum()))
            merch[rr] = choice

    city = np.array([P.city[m] for m in metro])[np.arange(n), cats] if n else np.array([])
    mean = P.ticket[h.tier, month_of, cats] * np.where(online, 1.0, city)
    sig = P.sigma[cats]
    amount = np.round(rng.lognormal(np.log(mean) - sig ** 2 / 2, sig), 2)
    amount = np.maximum(amount, 0.5)

    year = MONTH_YEAR[month_of]
    entry = np.full(n, "chip", dtype=object)
    entry[online] = "keyed"
    ip = ~online
    wallet = ip & (h.wallet_from is not None) & (ts >= (h.wallet_from or 0)) & (rng.random(n) < WALLET_USE)
    swipe_p = np.where(cats == CAT_IDX["gas"], SWIPE["gas"], 0.02)
    swipe = ip & ~wallet & (rng.random(n) < swipe_p)
    tap_p = np.array([TAP_SHARE[y] for y in year]) * h.tap_pref
    tap = ip & ~wallet & ~swipe & (rng.random(n) < tap_p)
    entry[wallet], entry[swipe], entry[tap] = "wallet", "swipe", "tap"

    use_laptop = rng.random(n) < 0.4
    device = np.where(online | wallet, h.device_at(ts, use_laptop & ~wallet & (cats != CAT_IDX["rideshare"])), "")
    token_age = np.where(wallet, h.token_age(ts), np.nan)
    billing = h.home_zip[hidx]
    physical = online & np.isin(cats, [CAT_IDX[c] for c in C.PHYSICAL_GOODS])
    ship = np.where(physical, billing, "").astype(object)
    u = rng.random(n)
    gift = physical & (u < 0.05)
    work = physical & (u >= 0.05) & (u < 0.08)
    ship[gift] = all_zips[rng.integers(0, len(all_zips), gift.sum())]
    ship[work] = h._zips.zip.values[rng.integers(0, len(h._zips), work.sum())]
    avs = np.where(online, np.where(rng.random(n) < 0.97, "Y", "N"), "")
    v = rng.random(n)
    cvv = np.where(online, np.where(v < 0.40, "", np.where(v < 0.99, "Y", "N")), "")
    p_decl = 0.008 + {0: .012, 1: .006}.get(h.tier, 0) + 0.9 * (cvv == "N") + 0.3 * (avs == "N")
    approved = rng.random(n) >= np.minimum(p_decl, 0.95)

    return dict(ts=ts, merchant=merch, cat=cats, amount=amount, online=online, entry=entry, device=device,
                token_age=token_age, billing=billing, ship=ship, avs=avs, cvv=cvv, approved=approved)
