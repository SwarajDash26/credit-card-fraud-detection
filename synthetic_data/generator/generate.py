# Step 3: generate the dataset
import argparse
import time

import numpy as np
import pandas as pd

import config as C
from fraud import Ctx, schedule_attacks
from legit import Params, simulate_legit
from world import DAY, Holder, MerchantIndex, make_merchants

COLS = ["ts", "card", "merchant", "cat", "amount", "online", "entry", "device", "token_age", "billing", "ship",
        "avs", "cvv", "dsp", "approved", "is_fraud", "fraud_type", "attack_id", "report"]


def holder_rows(h, x, P, M, all_zips, rng, counter):
    fraud_rows, pre_rows, log = schedule_attacks(h, x, counter)
    L = simulate_legit(h, P, M, all_zips, rng)
    L = {k: v.astype(object) if v.dtype.kind == "U" else v for k, v in L.items()}
    keep = np.ones(len(L["ts"]), bool)
    for a, b in h.gaps:
        keep &= ~((L["ts"] >= a) & (L["ts"] < b))
    L = {k: v[keep] for k, v in L.items()}
    n = len(L["ts"])
    L.update(card=h.card_at(L["ts"]), is_fraud=np.zeros(n, np.int8), fraud_type=np.full(n, "", object),
             attack_id=np.full(n, "", object), report=np.full(n, -1, np.int64))
    extra = []
    for rw in pre_rows:
        rw.update(card=h.card_at(np.array([rw["ts"]]))[0], is_fraud=0, fraud_type="", attack_id="", report=-1)
        extra.append(rw)
    for rw in fraud_rows:
        rw["report"] = -1 if rw["report"] is None else rw["report"]
        extra.append(rw)
    if extra:
        E = {k: np.array([rw[k] for rw in extra]) for k in extra[0]}
        L = {k: np.concatenate([L[k], E[k].astype(L[k].dtype) if L[k].dtype != object else E[k].astype(object)])
             for k in L}
    L["dsp"] = h.days_since_profile(L["ts"])
    L["holder"] = np.full(len(L["ts"]), h.id, object)
    return L, log


def main(dev=False):
    t_start = time.time()
    rng = np.random.default_rng(C.SEED)
    out = C.OUT / "dev" if dev else C.OUT
    out.mkdir(parents=True, exist_ok=True)
    zips = pd.read_csv(C.INTER / "metro_zips.csv", dtype={"zip": str})
    all_zips = zips.zip.values
    merchants = make_merchants(zips, rng)
    M = MerchantIndex(merchants)
    P = Params()
    print(f"online scale by year {P.online_scale}")
    pools = {"ring_devices": [f"R{i:03d}" for i in range(40)], "cnp_devices": [f"N{i:03d}" for i in range(60)],
             "drop_zips": rng.choice(all_zips, 150, replace=False), "n_fresh": 0}
    n_h = C.N_CARDHOLDERS["dev" if dev else "full"]
    parts, logs, holders, cards = [], [], [], []
    counter = [0]
    for i in range(n_h):
        h = Holder(i, zips, M, rng)
        x = Ctx(h, P, M, rng, all_zips, pools)
        L, log = holder_rows(h, x, P, M, all_zips, rng, counter)
        parts.append(L)
        logs += log
        holders.append(dict(cardholder_id=h.id, tier=f"q{h.tier + 1}", metro=h.metro, state=h.state,
                            home_zip_2022=h.home_zip[0], n_moves=len(h.home_t) - 1, personal_activity=round(h.personal, 3),
                            wallet_user=h.wallet_from is not None, has_laptop=h.has_laptop))
        for k, (s, cid) in enumerate(zip(h.card_start, h.card_ids)):
            cards.append(dict(card_id=cid, cardholder_id=h.id, active_from=s,
                              active_to=h.card_start[k + 1] if k + 1 < len(h.card_start) else None))
        if (i + 1) % 250 == 0:
            print(f"  {i + 1}/{n_h} cardholders, {time.time() - t_start:.0f}s")

    D = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    m = merchants
    df = pd.DataFrame({
        "timestamp": pd.to_datetime(D["ts"], unit="s"),
        "card_id": D["card"].astype(str), "cardholder_id": D["holder"].astype(str),
        "merchant_id": m.merchant_id.values[D["merchant"]],
        "category": np.array(C.CATS)[D["cat"].astype(int)],
        "mcc": m.mcc.values[D["merchant"]],
        "amount": D["amount"].astype(float),
        "channel": np.where(D["online"].astype(bool), "online", "in_person"),
        "entry_mode": D["entry"].astype(str),
        "merchant_city": m.metro.values[D["merchant"]], "merchant_state": m.state.values[D["merchant"]],
        "merchant_zip": m.zip.values[D["merchant"]],
        "merchant_lat": m.lat.values[D["merchant"]].round(5), "merchant_lon": m.lon.values[D["merchant"]].round(5),
        "billing_zip": D["billing"].astype(str), "shipping_zip": D["ship"].astype(str),
        "device_id": D["device"].astype(str),
        "wallet_token_age_days": D["token_age"].astype(float).round(2),
        "avs_match": D["avs"].astype(str), "cvv_match": D["cvv"].astype(str),
        "days_since_profile_change": D["dsp"].astype(float).round(2),
        "approved": D["approved"].astype(bool),
        "is_fraud": D["is_fraud"].astype(np.int8),
        "fraud_type": D["fraud_type"].astype(str),
        "attack_id": D["attack_id"].astype(str),
        "fraud_reported_date": pd.to_datetime(np.where(D["report"].astype(np.int64) > 0, D["report"], np.nan), unit="s"),
    })
    lo, hi = pd.Timestamp(C.START), pd.Timestamp(C.END) + pd.Timedelta(days=1)
    df = df[(df.timestamp >= lo) & (df.timestamp < hi)]
    df = df.sort_values(["timestamp", "card_id"]).reset_index(drop=True)
    df.insert(0, "txn_id", [f"T{i:08d}" for i in range(len(df))])
    for c in ["merchant_city", "merchant_state", "merchant_zip", "shipping_zip", "device_id", "avs_match",
              "cvv_match", "fraud_type", "attack_id"]:
        df[c] = df[c].replace("", None)
    df.to_parquet(out / "transactions.parquet", index=False)

    att = pd.DataFrame(logs)
    for c in ["start_ts", "last_ts", "report_ts", "card_reissued_ts"]:
        att[c] = pd.to_datetime(att[c], unit="s")
    att["skimmer_merchant"] = att["skimmer_merchant"].map(lambda v: m.merchant_id.values[int(v)] if pd.notna(v) else None)
    att.to_csv(out / "attacks.csv", index=False)
    pd.DataFrame(holders).to_csv(out / "cardholders.csv", index=False)
    cd = pd.DataFrame(cards)
    for c in ["active_from", "active_to"]:
        cd[c] = pd.to_datetime(cd[c], unit="s")
    cd.to_csv(out / "cards.csv", index=False)
    merchants.drop(columns=[]).to_csv(out / "merchants.csv", index=False)
    print(f"done: {len(df):,} rows, {df.is_fraud.sum():,} fraud ({df.is_fraud.mean():.3%}), "
          f"{len(att)} attacks, {time.time() - t_start:.0f}s -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", action="store_true")
    main(ap.parse_args().dev)
