# Step 4: compare the generated data with real sources
import argparse
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.tree import DecisionTreeClassifier

import config as C
import params as PR

lines = []


def say(s=""):
    print(s)
    lines.append(str(s))


def check(name, sim, target, tol):
    ok = abs(sim / target - 1) <= tol
    say(f"  {'PASS' if ok else 'FLAG'} {name}: simulated {sim:,.2f} vs target {target:,.2f} (tolerance +/-{tol:.0%})")
    return ok


def main(dev=False):
    out = C.OUT / "dev" if dev else C.OUT
    df = pd.read_parquet(out / "transactions.parquet")
    att = pd.read_csv(out / "attacks.csv", parse_dates=["start_ts"])
    holders = pd.read_csv(out / "cardholders.csv")
    df["year"] = df.timestamp.dt.year
    legit = df[df.is_fraud == 0]
    n_h = len(holders)
    tiers = holders.set_index("cardholder_id").tier
    legit = legit.assign(tier=legit.cardholder_id.map(tiers))

    say(f"DATASET {out}")
    say(f"  rows {len(df):,} | columns {df.shape[1]} | cardholders {n_h:,} | cards {df.card_id.nunique():,} | "
        f"merchants {df.merchant_id.nunique():,}")
    say(f"  fraud rows {df.is_fraud.sum():,} ({df.is_fraud.mean():.3%}) | attacks {len(att):,} | "
        f"fraud $ share {df.amount[df.is_fraud == 1].sum() / df.amount.sum():.3%}")
    say(f"  rows by year: {(df.year.value_counts(normalize=True).sort_index() * 100).round(1).to_dict()}")

    say("\n1. purchases per cardholder per month vs Diary")
    diary = pd.read_csv(C.REF / "diary_payments_by_year.csv").set_index("year")
    for y in C.YEARS:
        sim = (legit.year == y).sum() / n_h / 12
        tgt = diary.loc[min(y, 2024), "credit_per_month"] * C.PURCHASE_SHARE_OF_PAYMENTS / C.CARD_HOLDING_SHARE
        check(f"{y}", sim, tgt, 0.10)
    pt = legit.groupby(["tier", "year"]).size().unstack() / (n_h / 5) / 12
    say("  by tier (rows / cardholder / month):\n" + pt.round(1).to_string())

    say("\n2. average ticket 2022 vs SDCPC")
    cpi = pd.read_csv(C.INTER / "prices_monthly.csv")
    infl = cpi[cpi.month.str[:4] == "2022"].cpi_all.mean() / cpi[cpi.month.str[:4] == "2021"].cpi_all.mean()
    check("avg credit purchase 2022", legit[legit.year == 2022].amount.mean(), C.AVG_CREDIT_TICKET_2021 * infl, 0.15)
    say(f"  median ticket by year: {legit.groupby('year').amount.median().round(2).to_dict()}")
    say(f"  mean ticket by year:   {legit.groupby('year').amount.mean().round(2).to_dict()}")
    say(f"  mean ticket by tier 2022: {legit[legit.year == 2022].groupby('tier').amount.mean().round(1).to_dict()}")

    say("\n3. spending growth vs CE 2023-2025 (not used by the simulator)")
    r = PR.detail_ratios()
    ce = {y: PR.card_able_spend(PR.ce_items(y), r).values.sum() for y in [2022, 2023, 2024, 2025]}
    spend = legit.groupby("year").amount.sum()
    share = diary.credit_share_pct
    for y in [2023, 2024, 2025]:
        sim_g = spend[y] / spend[2022]
        ce_g = ce[y] / ce[2022] * share[min(y, 2024)] / share[2022]
        check(f"card $ {y} / 2022", sim_g, ce_g, 0.08)

    say("\n4. online share vs Diary")
    for y in C.YEARS:
        d = diary.loc[min(y, 2024)]
        check(f"{y}", (legit[legit.year == y].channel == "online").mean(),
              d.remote_share_of_purchases_pct / (100 - d.cash_share_pct), 0.10)

    say("\n5. in-person entry mode")
    ip = legit[legit.channel == "in_person"]
    em = ip.groupby("year").entry_mode.value_counts(normalize=True).unstack().round(3)
    say(em.to_string())
    check("phone wallet share of in-person 2024 (Diary 2025 findings: 11%)", em.loc[2024, "wallet"], 0.11, 0.20)

    say("\n6. category mix (% of rows, % of dollars)")
    cm = pd.DataFrame({"rows": legit.category.value_counts(normalize=True) * 100,
                       "dollars": legit.groupby("category").amount.sum() / legit.amount.sum() * 100}).round(1)
    say(cm.sort_values("rows", ascending=False).to_string())

    say("\n7. fraud")
    f = df[df.is_fraud == 1]
    hit = att.groupby(att.start_ts.dt.year).cardholder_id.nunique() / n_h
    say(f"  share of cardholders hit per year: {(hit * 100).round(1).to_dict()} (SDCPC 2021: 11% of consumers)")
    by = pd.DataFrame({"attacks": att.fraud_type.value_counts(), "rows": f.fraud_type.value_counts()})
    by["rows_per_attack"] = (by.rows / by.attacks).round(1)
    say(by.to_string())
    say("  attack mix by year (%):\n" + (pd.crosstab(att.start_ts.dt.year, att.fraud_type, normalize="index") * 100).round(0).to_string())
    say(f"  stealth: {att.stealth.value_counts(normalize=True).round(2).to_dict()}")
    real_f = f[~((f.fraud_type == "card_testing") & (f.category == "digital_goods"))]
    ratio = real_f.amount.mean() / legit.amount.mean()
    check("fraud mean amount / normal (excl. card-test pings; Atlanta Fed $128 vs $88 = 1.45)", ratio, 1.45, 0.25)
    onl = f[f.channel == "online"].amount.sum() / f.amount.sum()
    say(f"  online share of fraud dollars: {onl:.0%} (design assumption 70%, sensitivity 60-85%)")
    say(f"  declined: normal {1 - legit.approved.mean():.2%} | fraud {1 - f.approved.mean():.1%}")
    say(f"  reported: {f.fraud_reported_date.notna().mean():.0%} of fraud rows (design 85%)")

    say("\n8. depth-2 tree on single-row fields (should be weak)")
    X = pd.DataFrame({
        "amount": df.amount, "online": (df.channel == "online").astype(int),
        "swipe": (df.entry_mode == "swipe").astype(int), "wallet": (df.entry_mode == "wallet").astype(int),
        "hour": df.timestamp.dt.hour, "avs_n": (df.avs_match == "N").astype(int),
        "cvv_n": (df.cvv_match == "N").astype(int), "declined": (~df.approved).astype(int),
        "ship_mismatch": (df.shipping_zip.notna() & (df.shipping_zip != df.billing_zip)).astype(int),
        "days_since_profile": df.days_since_profile_change,
        "token_age": df.wallet_token_age_days.fillna(-1),
        "cat": df.category.astype("category").cat.codes,
    })
    tr, te = df.year <= 2024, df.year == 2025
    tree = DecisionTreeClassifier(max_depth=2, class_weight="balanced", random_state=0).fit(X[tr], df.is_fraud[tr])
    ap = average_precision_score(df.is_fraud[te], tree.predict_proba(X[te])[:, 1])
    say(f"  AUPRC depth-2 tree: {ap:.3f} (base rate {df.is_fraud[te].mean():.4f}); "
        f"{'OK, not trivially separable' if ap < 0.6 else 'FLAG: too easy, revise recipes'}")
    deep = DecisionTreeClassifier(max_depth=8, min_samples_leaf=50, class_weight="balanced", random_state=0)
    deep.fit(X[tr], df.is_fraud[tr])
    say(f"  (reference) depth-8 tree, same fields: AUPRC {average_precision_score(df.is_fraud[te], deep.predict_proba(X[te])[:, 1]):.3f}")
    imp = pd.Series(tree.feature_importances_, X.columns).sort_values(ascending=False)
    say(f"  depth-2 tree splits on: {imp[imp > 0].round(2).to_dict()}")

    say("\n9. LightGBM with simple history features")
    import lightgbm as lgb
    from clean import haversine_km
    d = df.sort_values(["cardholder_id", "timestamp"]).copy()
    z = pd.read_csv(C.INTER / "metro_zips.csv", dtype={"zip": str}).drop_duplicates("zip").set_index("zip")
    d["dist_home_km"] = haversine_km(d.billing_zip.map(z.lat), d.billing_zip.map(z.lon), d.merchant_lat, d.merchant_lon)
    g = d.groupby("cardholder_id")
    d["device_new"] = (d.device_id.notna() & ~d.duplicated(["cardholder_id", "device_id"])).astype(int)
    d["merchant_new"] = (~d.duplicated(["cardholder_id", "merchant_id"])).astype(int)
    d["amt_vs_past_mean"] = d.amount / (g.amount.cumsum() - d.amount).div(g.cumcount().replace(0, np.nan)).fillna(d.amount)
    ts = d.timestamp.values.astype("int64") // 10 ** 9
    cnt = np.zeros(len(d))
    for _, idx in g.indices.items():
        t = ts[idx]
        cnt[idx] = np.arange(len(t)) - np.searchsorted(t, t - 86400)
    d["n_last_24h"] = cnt
    feats = X.columns.tolist() + ["dist_home_km", "device_new", "merchant_new", "amt_vs_past_mean", "n_last_24h"]
    Xd = X.loc[d.index].assign(**{c: d[c] for c in feats if c not in X.columns})
    y = d.is_fraud
    trd, ted = d.year <= 2024, d.year == 2025
    mdl = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=15, min_child_samples=100,
                             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, random_state=0)
    mdl.fit(Xd[trd], y[trd])
    p = mdl.predict_proba(Xd[ted])[:, 1]
    say(f"  AUPRC LightGBM: {average_precision_score(y[ted], p):.3f}")
    res = d[ted].assign(p=p)
    thr = np.quantile(p, 1 - 0.005)
    per = res[res.is_fraud == 1].groupby("fraud_type").p.apply(lambda s: (s >= thr).mean()).round(2)
    say(f"  recall per type when flagging the top 0.5% of 2025 rows: {per.to_dict()}")
    imp = pd.Series(mdl.feature_importances_, feats).sort_values(ascending=False).head(8)
    say(f"  top features (split count): {imp.to_dict()}")

    (out / "checks_report.txt").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", action="store_true")
    main(ap.parse_args().dev)
