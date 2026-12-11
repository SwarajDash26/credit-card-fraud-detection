# Train LightGBM, pick the flag rate on validation, then test on 2025 with quarterly retraining.
# Run from src/:  python -m fraud.train
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve

from fraud import evaluation as E, metrics as M, models as MD, paths
from fraud.features import FEATURES

ROW_ONLY = ["amount", "category", "channel", "entry_mode", "hour", "day_of_week", "avs_mismatch", "cvv_mismatch",
            "ship_mismatch", "days_since_profile_change", "wallet_token_age_days"]
# n_past and card_age_days track the calendar date. With label delay the newest training rows hold
# unreported fraud labelled 0, so these two let the model learn "recent = not fraud". Left out.
TIME_PROXIES = ["n_past", "card_age_days"]
MODEL_FEATURES = [c for c in FEATURES if c not in TIME_PROXIES]
GRID = [dict(num_leaves=15, min_child_samples=100), dict(num_leaves=31, min_child_samples=100),
        dict(num_leaves=31, min_child_samples=400), dict(num_leaves=63, min_child_samples=200)]
RATES = [0.001, 0.002, 0.003, 0.005, 0.0075, 0.01, 0.015, 0.02]
BLUE, ORANGE, GRAY, INK = "#2a78d6", "#eb6834", "#9aa0a6", "#333333"


def style(ax, title, xlabel="", ylabel=""):
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.set_xlabel(xlabel, color=INK)
    ax.set_ylabel(ylabel, color=INK)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)


def save(fig, name):
    paths.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(paths.FIGURES / name, dpi=150)
    plt.close(fig)


def quarter_of(ts):
    return ts.dt.year.astype(str) + "Q" + ts.dt.quarter.astype(str)


def fit_on_validation(df, tr, va, y_tr, y_va, cols, params):
    m, it = MD.train_lightgbm(df.loc[tr, cols], y_tr, params, X_val=df.loc[va, cols], y_val=y_va)
    p = m.predict_proba(df.loc[va, cols], num_iteration=it)[:, 1]
    return M.auprc(y_va, p), it, p


def main(quick=False):
    df = pd.read_parquet(paths.FEATURES)
    who = pd.read_parquet(paths.TRANSACTIONS, columns=["txn_id", "cardholder_id"]).set_index("txn_id").cardholder_id
    if quick:
        df = df[df.txn_id.map(who).isin(sorted(who.unique())[:400])].reset_index(drop=True)
    cols = MODEL_FEATURES
    tr = E.period(df, E.TRAIN_START, E.TUNE_CUTOFF)
    va = E.period(df, E.TUNE_CUTOFF, E.VAL_END)
    y_tr = E.labels_known_by(df[tr], E.TUNE_CUTOFF)
    y_va = df.is_fraud[va]
    print(f"train {tr.sum():,} rows, {y_tr.sum():,} known fraud; validation {va.sum():,} rows, {y_va.sum():,} fraud")
    R = {"split": {"train": "2022-04-01..2024-06-30", "validation": "2024-07-01..2024-12-31",
                   "train_rows": int(tr.sum()), "train_known_fraud": int(y_tr.sum()),
                   "val_rows": int(va.sum()), "val_fraud": int(y_va.sum())}}

    print("tuning")
    tuning, val_preds = [], []
    for p in GRID:
        ap, it, pred = fit_on_validation(df, tr, va, y_tr, y_va, cols, p)
        tuning.append({**p, "trees": it, "val_auprc": round(float(ap), 4)})
        val_preds.append(pred)
        print(p, "trees", it, "val AUPRC", round(ap, 4))
    tuning = pd.DataFrame(tuning)
    b = int(tuning.val_auprc.idxmax())
    params = {"num_leaves": int(tuning.num_leaves[b]), "min_child_samples": int(tuning.min_child_samples[b])}
    trees = int(tuning.trees[b])
    R["tuning"] = tuning.to_dict("records")
    R["chosen"] = {**params, "trees": trees, "val_auprc": float(tuning.val_auprc[b])}

    row_ap, _, _ = fit_on_validation(df, tr, va, y_tr, y_va, ROW_ONLY, params)
    print("single-row features only:", round(float(row_ap), 4), "all features:", float(tuning.val_auprc[b]))
    R["validation_comparison"] = {"random_baseline": round(float(y_va.mean()), 4),
                                  "single_row_features": round(float(row_ap), 4), "all_features": float(tuning.val_auprc[b])}

    # learning curve on a share of training customers
    ch = df.txn_id.map(who)
    people = np.random.default_rng(0).permutation(ch[tr].unique())
    lc = []
    for frac in [0.25, 0.5, 0.75, 1.0]:
        keep = tr & ch.isin(people[: int(len(people) * frac)])
        y_k = E.labels_known_by(df[keep], E.TUNE_CUTOFF)
        ap, _, _ = fit_on_validation(df, keep, va, y_k, y_va, cols, params)
        lc.append({"share_of_customers": frac, "train_known_fraud": int(y_k.sum()), "val_auprc": round(float(ap), 4)})
        print("learning curve", lc[-1])
    R["learning_curve"] = lc

    # flag rate with the best net benefit on validation
    dv = df[va].reset_index(drop=True)
    qv = quarter_of(dv.timestamp)
    rate_rows = []
    for r in RATES:
        s = M.summary(dv, M.flag_top(val_preds[b], qv, r))
        rate_rows.append({"flag_rate": r, **{k: s[k] for k in
                                             ["precision", "recall", "share_dollars_stopped", "false_alarms", "net_benefit"]}})
    rate_tab = pd.DataFrame(rate_rows)
    rate = float(rate_tab.flag_rate[rate_tab.net_benefit.idxmax()])
    print(rate_tab.round(3).to_string(index=False))
    print("flag rate:", rate)
    R["flag_rate_validation"] = rate_tab.round(4).to_dict("records")
    R["flag_rate"] = rate

    print("walk-forward 2025")
    pred, wf_models = E.walk_forward(df, cols, params, trees)
    te = df.loc[pred.index].assign(score=pred.score, quarter=pred.quarter)
    te["flagged"] = M.flag_top(te.score.values, te.quarter.values, rate)
    flagged = te.flagged.values
    R["test_2025"] = {"auprc": round(float(M.auprc(te.is_fraud, te.score)), 4), **M.summary(te, flagged)}
    per_q = pd.DataFrame([{"quarter": q, "auprc": round(M.auprc(g.is_fraud, g.score), 4), **M.summary(g, g.flagged.values)}
                          for q, g in te.groupby("quarter")])
    per_type = M.recall_by_fraud_type(te, flagged)
    R["test_by_quarter"] = per_q.round(4).to_dict("records")
    R["test_by_type"] = per_type.round(4).reset_index().to_dict("records")

    q1 = te[te.quarter == "Q1"]
    contrib = wf_models["Q1"].predict(q1[cols], pred_contrib=True)[:, :-1]
    shap = pd.Series(np.abs(contrib).mean(0), index=cols).sort_values(ascending=False)
    R["top_features_mean_abs_shap"] = shap.head(15).round(4).to_dict()

    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "metrics.json").write_text(json.dumps(R, indent=2, default=float))
    per_q.to_csv(paths.RESULTS / "test_by_quarter.csv", index=False)
    per_type.to_csv(paths.RESULTS / "test_by_type.csv")
    tuning.to_csv(paths.RESULTS / "tuning.csv", index=False)
    rate_tab.to_csv(paths.RESULTS / "flag_rate_validation.csv", index=False)
    te[["txn_id", "timestamp", "quarter", "score", "flagged", "is_fraud", "fraud_type", "attack_id", "amount"]] \
        .to_parquet(paths.PROCESSED / "predictions_2025.parquet", index=False)

    prec, rec, _ = precision_recall_curve(te.is_fraud, te.score)
    fig, ax = plt.subplots(figsize=(6, 4.2))
    ax.plot(rec, prec, color=BLUE, lw=2, label=f"LightGBM (AUPRC {R['test_2025']['auprc']:.2f})")
    ax.axhline(te.is_fraud.mean(), color=GRAY, lw=1, ls="--", label=f"random ({te.is_fraud.mean():.2%})")
    ax.scatter([R["test_2025"]["recall"]], [R["test_2025"]["precision"]], color=ORANGE, s=60, zorder=3,
               label=f"cutoff (flag top {rate:.1%})")
    style(ax, "Precision-recall, 2025 test", "Recall", "Precision")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.legend(frameon=False, loc="lower left")
    save(fig, "m01_pr_curve_2025.png")

    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.bar(per_q.quarter, per_q.auprc, color=BLUE, width=0.55)
    for x, v in zip(per_q.quarter, per_q.auprc):
        ax.text(x, v + 0.01, f"{v:.2f}", ha="center", color=INK)
    style(ax, "AUPRC by 2025 quarter", "", "AUPRC")
    ax.set_ylim(0, 1)
    save(fig, "m02_auprc_by_quarter.png")

    pt = per_type.sort_values("attack_catch_rate")
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    ax.barh(pt.index, pt.attack_catch_rate, color=BLUE, height=0.55)
    ax.errorbar(pt.attack_catch_rate, pt.index,
                xerr=[(pt.attack_catch_rate - pt.ci_low).clip(lower=0), (pt.ci_high - pt.attack_catch_rate).clip(lower=0)],
                fmt="none", ecolor=INK, capsize=3, lw=1)
    for i, (v, n) in enumerate(zip(pt.attack_catch_rate, pt.attacks)):
        ax.text(0.02, i, f"{v:.0%}  (n={n})", va="center", color="white", fontsize=9)
    style(ax, "Attacks caught by type, 2025 (95% interval)", "Share of attacks caught", "")
    ax.grid(axis="x", color="#e5e5e5")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 1.05)
    save(fig, "m03_attacks_caught_by_type.png")

    top = shap.head(15)[::-1]
    fig, ax = plt.subplots(figsize=(6.5, 4.8))
    ax.barh(top.index, top.values, color=BLUE, height=0.6)
    style(ax, "Top features (mean |SHAP|, Q1 2025 model)", "Mean absolute contribution (log-odds)", "")
    ax.grid(axis="x", color="#e5e5e5")
    ax.grid(axis="y", visible=False)
    save(fig, "m04_top_features_shap.png")

    lcd = pd.DataFrame(lc)
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.plot(lcd.train_known_fraud, lcd.val_auprc, color=BLUE, lw=2, marker="o", ms=8)
    for x, v, f_ in zip(lcd.train_known_fraud, lcd.val_auprc, lcd.share_of_customers):
        ax.annotate(f"{f_:.0%} of customers", (x, v), textcoords="offset points", xytext=(0, 10), ha="center",
                    fontsize=8, color=INK)
    style(ax, "Learning curve", "Known fraud rows in training", "Validation AUPRC")
    ax.set_ylim(min(lcd.val_auprc) - 0.1, 1)
    save(fig, "m05_learning_curve.png")

    vc = R["validation_comparison"]
    labels = ["random", "single-row\nfeatures", "all features"]
    vals = [vc["random_baseline"], vc["single_row_features"], vc["all_features"]]
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    ax.bar(labels, vals, color=[GRAY, ORANGE, BLUE], width=0.55)
    for x, v in zip(labels, vals):
        ax.text(x, v + 0.01, f"{v:.3f}", ha="center", color=INK, fontsize=9)
    style(ax, "Validation AUPRC (Jul-Dec 2024)", "", "AUPRC")
    ax.set_ylim(0, 1)
    save(fig, "m06_validation_comparison.png")

    t = R["test_2025"]
    print(f"test 2025: AUPRC {t['auprc']:.3f}, precision {t['precision']:.3f}, recall {t['recall']:.3f}, "
          f"dollars stopped {t['share_dollars_stopped']:.3f}")
    print(per_q.round(3).to_string(index=False))
    print(per_type.round(3).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="400 cardholders only")
    main(ap.parse_args().quick)
