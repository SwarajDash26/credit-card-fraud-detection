# Fraud attacks: six types
import numpy as np

import config as C
from legit import CAT_IDX, HOURS, NIGHT
from world import DAY, MONTH_START

SIGNALS = {
    "card_testing": ["burst", "tiny_amounts", "declines", "ring_device", "ring_merchant", "cashout"],
    "lost_stolen": ["odd_hour", "resale", "escalation", "new_stores", "far_from_home"],
    "counterfeit": ["impossible_travel", "resale", "odd_hour", "amount_high", "new_stores"],
    "online_stolen_number": ["ring_device", "ship_mismatch", "avs_fail", "resale", "night", "amount_high"],
    "account_takeover": ["fast_after_change", "new_device", "new_ship_address", "amount_high", "resale"],
    "wallet_provisioning": ["fresh_token", "far_from_home", "resale", "burst", "odd_hour"],
}


def pick_signals(kind, stealth, rng):
    sig = SIGNALS[kind]
    k = len(sig)
    lo, hi = {"low": (k - 1, k), "medium": (2, 3), "high": (1, 2)}[stealth]
    m = int(rng.integers(lo, hi + 1))
    return set(rng.choice(sig, size=min(m, k), replace=False))


# Everything a recipe needs about the victim and the world
class Ctx:

    def __init__(self, h, P, M, rng, all_zips, pools):
        self.h, self.P, self.M, self.rng, self.all_zips, self.pools = h, P, M, rng, all_zips, pools

    def month(self, t):
        return int(np.clip(np.searchsorted(MONTH_START, t, side="right") - 1, 0, len(MONTH_START) - 1))

    def amount(self, cat, t, metro=None, high=False):
        c = CAT_IDX[cat]
        mean = self.P.ticket[self.h.tier, self.month(t), c]
        if metro:
            mean *= self.P.city[metro][c]
        s = self.P.sigma[c]
        draws = self.rng.lognormal(np.log(mean) - s ** 2 / 2, s, 2 if high else 1)
        return round(float(max(draws.max(), 0.5)), 2)

    # Move t to a random hour on the same day
    def hour_time(self, t, cat, odd, online=False):
        key = "online" if online else (cat if cat in HOURS else "default")
        curve = NIGHT if odd else HOURS[key]
        day0 = t - (t % DAY)
        return int(day0 + self.rng.choice(24, p=curve) * 3600 + self.rng.integers(0, 3600))

    def cat(self, choices):
        names, p = zip(*choices.items())
        return self.rng.choice(names, p=np.array(p) / sum(p))

    def owner_cat(self, t, in_person=True):
        p = self.P.catp[self.h.tier, self.month(t)].copy()
        if in_person:
            p *= 1 - self.P.p_online[self.month(t)]
        return C.CATS[self.rng.choice(len(p), p=p / p.sum())]

    def fresh_device(self):
        self.pools["n_fresh"] += 1
        return f"F{self.pools['n_fresh']:06d}"

    def drop_zip(self):
        if self.rng.random() < 0.7:
            return self.rng.choice(self.pools["drop_zips"])
        return self.all_zips[self.rng.integers(0, len(self.all_zips))]

    def home(self, t):
        i = self.h.home_idx(np.array([t]))[0]
        return i, self.h.home_zip[i], self.h.home_lat[i], self.h.home_lon[i]

    def local_merchant(self, metro, cat, t, far=False, new=False, kernel=8.0):
        i, _, lat, lon = self.home(t)
        excl = self.h.pref[i].get(cat) if new else None
        if metro != self.h.metro:
            ids = self.M.local[(metro, cat)]
            return int(self.rng.choice(ids))
        m = self.M.near(metro, cat, lat, lon, self.rng, kernel_km=kernel, far=far, exclude=excl)
        return int(m[0])

    def row(self, t, cat, merchant, amount, online, entry, device="", ship="", avs="", cvv="",
            approved=True, token_age=np.nan):
        _, bz, _, _ = self.home(t)
        return dict(ts=int(t), merchant=merchant, cat=CAT_IDX[cat], amount=amount, online=online, entry=entry,
                    device=device, token_age=token_age, billing=bz, ship=ship, avs=avs, cvv=cvv,
                    approved=bool(approved))


def card_testing(x, start, sig):
    r = x.rng
    dev = r.choice(x.pools["ring_devices"]) if "ring_device" in sig else x.fresh_device()
    merch = int(r.choice(x.M.ring)) if "ring_merchant" in sig else int(r.choice(x.M.online["digital_goods"]))
    if "burst" in sig:
        scenario, n, gap = "a_burst", int(r.integers(5, 21)), lambda: 20 + r.exponential(60)
    elif r.random() < 0.5:
        scenario, n, gap = "b_account_testing", int(r.integers(1, 3)), lambda: r.exponential(600)
    else:
        scenario, n, gap = "c_slow", int(r.integers(3, 9)), lambda: r.exponential(2400)
    t = x.hour_time(start, "digital_goods", odd=r.random() < 0.5, online=True)
    rows = []
    for i in range(n):
        if "tiny_amounts" in sig:
            amt = 0.0 if r.random() < 0.31 else round(float(r.uniform(0.5, 5)), 2)
        else:
            amt = round(float(r.uniform(5, 25)), 2)
        last = i == n - 1
        declined = ("declines" in sig) and (not last) and r.random() < 0.6
        rows.append(x.row(t, "digital_goods", merch, amt, True, "keyed", dev, "",
                          avs="N" if declined and r.random() < 0.4 else "Y",
                          cvv="N" if declined else "Y", approved=not declined))
        t += int(gap())
    if "cashout" in sig:
        for _ in range(int(r.integers(1, 4))):
            t += int(r.uniform(0.5, 72) * 3600)
            cat = x.cat({"gift_cards": .8, "electronics": .2})
            ship = "" if cat == "gift_cards" and r.random() < 0.5 else x.drop_zip()
            rows.append(x.row(t, cat, int(r.choice(x.M.online[cat])), x.amount(cat, t), True, "keyed",
                              dev, ship, avs="Y" if r.random() < 0.5 else "N", cvv="Y", approved=r.random() < 0.75))
    return rows, scenario, {}


RESALE_IN_PERSON = {"electronics": .08, "gift_cards": .37, "jewelry": .03, "discount_store": .37, "gas": .15}


def lost_stolen(x, start, sig):
    r = x.rng
    theft = x.hour_time(start, "default", odd="odd_hour" in sig)
    block = theft + int(r.uniform(0.5, 3) * DAY)
    n = int(r.integers(2, 8))
    t = theft + int(r.exponential(45 * 60))
    rows = []
    for i in range(n):
        if t >= block:
            break
        cat = x.cat(RESALE_IN_PERSON) if "resale" in sig else x.owner_cat(t)
        if cat not in ("gas", "electronics", "gift_cards", "jewelry", "discount_store", "grocery", "restaurant",
                       "fast_food", "pharmacy", "clothing", "home_improvement"):
            cat = "discount_store"
        amt = x.amount(cat, t, x.h.metro)
        if "escalation" in sig:
            amt = round(amt * (0.3 if i == 0 else min(1 + 0.25 * i, 2.0)), 2)
        m = x.local_merchant(x.h.metro, cat, t, far="far_from_home" in sig, new="new_stores" in sig)
        ok = r.random() >= (0.3 if amt > 500 else 0.12)
        rows.append(x.row(t, cat, m, amt, False, "tap" if r.random() < 0.6 else "chip", approved=ok))
        t += int(r.exponential(50 * 60))
    gap_end = block + int(r.uniform(3, 7) * DAY)
    return rows, "a_smash_and_grab" if n > 6 else "b_cautious", {"block": block, "gap": (theft, gap_end)}


def counterfeit(x, start, sig):
    r = x.rng
    skim_t = x.hour_time(start - int(r.uniform(7, 40) * DAY), "gas", odd=False)
    skimmer = int(r.choice(x.M.skimmers[x.h.metro]))
    pre = [x.row(skim_t, "gas", skimmer, x.amount("gas", skim_t, x.h.metro), False,
                 "swipe" if r.random() < 0.5 else "chip")]
    far = "impossible_travel" in sig
    metro = r.choice([m for m in C.METROS if m != x.h.metro]) if far else x.h.metro
    t = x.hour_time(start, "default", odd="odd_hour" in sig)
    rows = []
    for _ in range(int(r.integers(2, 7))):
        cat = x.cat({"electronics": .1, "gift_cards": .45, "discount_store": .4, "jewelry": .05}) if "resale" in sig \
            else x.cat({"grocery": .3, "gas": .3, "discount_store": .25, "clothing": .15})
        m = x.local_merchant(metro, cat, t, new="new_stores" in sig)
        rows.append(x.row(t, cat, m, x.amount(cat, t, metro, high="amount_high" in sig), False, "swipe",
                          approved=r.random() >= 0.2))
        t += int(r.exponential(6 * 3600))
    return rows, "a_other_metro" if far else "b_same_city", {"pre_rows": pre, "skimmer": skimmer}


def online_stolen_number(x, start, sig):
    r = x.rng
    dev = r.choice(x.pools["cnp_devices"]) if "ring_device" in sig else x.fresh_device()
    ship_mm = "ship_mismatch" in sig
    t = x.hour_time(start, "online", odd="night" in sig, online=True)
    rows = []
    for _ in range(int(r.integers(1, 9))):
        if ship_mm:
            cat = x.cat({"electronics": .1, "gift_cards": .4, "jewelry": .05, "clothing": .45}) if "resale" in sig \
                else x.cat({"online_retail": .5, "clothing": .3, "home_improvement": .2})
            ship = x.drop_zip()
        else:
            cat = x.cat({"gift_cards": .6, "airline": .15, "digital_goods": .25}) if "resale" in sig \
                else x.cat({"digital_goods": .7, "rideshare": .3})
            ship = ""
        rows.append(x.row(t, cat, int(r.choice(x.M.online[cat])), x.amount(cat, t, high="amount_high" in sig), True,
                          "keyed", dev, ship, avs="N" if "avs_fail" in sig else "Y",
                          cvv="Y" if r.random() < 0.9 else "", approved=r.random() >= 0.25))
        t += int(r.exponential(10 * 3600))
    return rows, "a_reship" if ship_mm else "b_digital", {}


def account_takeover(x, start, sig):
    r = x.rng
    change = int(start)
    x.h.profile_t.append(change)
    first = change + int(r.uniform(1, 24) * 3600) if "fast_after_change" in sig else change + int(r.uniform(5, 20) * DAY)
    dev = x.fresh_device() if "new_device" in sig else \
        x.h.device_at(np.array([first]), np.array([True]))[0]
    ship = x.drop_zip() if "new_ship_address" in sig else x.h._zips.zip.values[r.integers(0, len(x.h._zips))]
    n = int(r.integers(2, 9))
    span = r.uniform(1, 8) * DAY
    t = x.hour_time(first, "online", odd=False, online=True)
    rows = []
    for _ in range(n):
        cat = x.cat({"electronics": .1, "gift_cards": .45, "jewelry": .05, "home_improvement": .4}) if "resale" in sig \
            else x.cat({"online_retail": .6, "clothing": .4})
        rows.append(x.row(t, cat, int(r.choice(x.M.online[cat])), x.amount(cat, t, high="amount_high" in sig), True,
                          "keyed", dev, ship, avs="Y", cvv="", approved=r.random() >= 0.15))
        t += int(r.exponential(span / n))
    scen = "a_address_change" if "new_ship_address" in sig else r.choice(["b_phone_email", "c_replacement_card"])
    return rows, scen, {}


def wallet_provisioning(x, start, sig):
    r = x.rng
    prov = int(start)
    first = prov + int(r.uniform(0.2, 6) * 3600) if "fresh_token" in sig else prov + int(r.uniform(10, 40) * DAY)
    far = "far_from_home" in sig
    metro = r.choice([m for m in C.METROS if m != x.h.metro]) if far else x.h.metro
    dev = x.fresh_device()
    t = first
    if "odd_hour" in sig or "fresh_token" not in sig:
        t = x.hour_time(first, "default", odd="odd_hour" in sig)
        if t < prov:
            t += DAY
    rows = []
    for _ in range(int(r.integers(3, 9))):
        cat = x.cat({"electronics": .08, "gift_cards": .44, "jewelry": .03, "discount_store": .45}) if "resale" in sig \
            else x.cat({"grocery": .3, "restaurant": .2, "gas": .2, "clothing": .3})
        m = x.local_merchant(metro, cat, t, new=True)
        rows.append(x.row(t, cat, m, x.amount(cat, t, metro), False, "wallet", dev,
                          token_age=(t - prov) / DAY, approved=r.random() >= 0.15))
        t += int(r.exponential((30 * 60) if "burst" in sig else 14 * 3600))
    return rows, "a_fast" if "fresh_token" in sig else "b_delayed", {}


ATTACKS = {"card_testing": card_testing, "lost_stolen": lost_stolen, "counterfeit": counterfeit,
           "online_stolen_number": online_stolen_number, "account_takeover": account_takeover,
           "wallet_provisioning": wallet_provisioning}


# Walk the holder's months; each month the current card is compromised with ~1% probability
def schedule_attacks(h, x, attack_counter):
    r = x.rng
    fraud_rows, pre_rows, log = [], [], []
    busy_until = 0
    types = list(ATTACKS)
    for mi, ms in enumerate(MONTH_START):
        year = 2022 + mi // 12
        if ms < busy_until or r.random() >= C.MONTHLY_COMPROMISE:
            continue
        start = int(ms + r.integers(0, 28 * DAY))
        if start < busy_until:
            continue
        mix = C.FRAUD_MIX[year]
        kind = r.choice(types, p=np.array([mix[t] for t in types]))
        stealth = r.choice(list(C.STEALTH_P), p=list(C.STEALTH_P.values()))
        sig = pick_signals(kind, stealth, r)
        card = h.card_at(np.array([start]))[0]
        rows, scenario, extra = ATTACKS[kind](x, start, sig)
        if not rows:
            continue
        attack_counter[0] += 1
        aid = f"A{attack_counter[0]:05d}"
        last = max(rw["ts"] for rw in rows)
        reported = r.random() < C.REPORTED_SHARE
        report = last + int(r.uniform(*C.REPORT_DELAY_DAYS) * DAY) if reported else None
        for rw in rows:
            rw.update(card=card, is_fraud=1, fraud_type=kind, attack_id=aid, report=report)
        fraud_rows += rows
        pre_rows += extra.get("pre_rows", [])
        if kind == "lost_stolen":
            new_at = extra["block"]
            h.gaps.append(extra["gap"])
        else:
            new_at = report
        if new_at is not None:
            h.card_start.append(int(new_at))
            h.card_ids.append(f"{h.id}C{len(h.card_ids)}")
            busy_until = new_at
        else:
            busy_until = last + 30 * DAY
        log.append(dict(attack_id=aid, cardholder_id=h.id, card_id=card, fraud_type=kind, scenario=scenario,
                        stealth=stealth, signals_shown=";".join(sorted(sig)), start_ts=start, last_ts=last,
                        n_rows=len(rows), reported=reported, report_ts=report, card_reissued_ts=new_at,
                        skimmer_merchant=extra.get("skimmer")))
    return fraud_rows, pre_rows, log
