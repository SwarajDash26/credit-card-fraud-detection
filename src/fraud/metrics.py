# Evaluation metrics
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

FALSE_DECLINE_COST = 15.0


def auprc(y, scores):
    return average_precision_score(y, scores)


# Flag the riskiest `rate` share of transactions in each group (quarter)
def flag_top(scores, groups, rate):
    s = pd.Series(np.asarray(scores))
    thr = s.groupby(np.asarray(groups)).transform(lambda x: x.quantile(1 - rate))
    return (s >= thr).values


# The card is blocked at the first flagged row of an attack
def dollars_stopped(df, flagged):
    is_f = df.is_fraud.values == 1
    f = df.loc[is_f, ["attack_id", "timestamp", "amount"]].assign(flag=flagged[is_f].astype(int)).sort_values("timestamp")
    blocked = f.groupby("attack_id").flag.cummax().astype(bool)
    return f.amount[blocked].sum(), f.amount.sum()


def summary(df, flagged):
    y = df.is_fraud.values == 1
    tp, fp = int((flagged & y).sum()), int((flagged & ~y).sum())
    stopped, total = dollars_stopped(df, flagged)
    return dict(transactions=len(df), fraud_rows=int(y.sum()), flagged=int(flagged.sum()), true_flags=tp,
                false_alarms=fp, precision=float(tp / max(flagged.sum(), 1)), recall=float(tp / max(y.sum(), 1)),
                fraud_dollars=round(total, 2), fraud_dollars_stopped=round(stopped, 2),
                share_dollars_stopped=float(stopped / total) if total else np.nan,
                false_alarm_cost=fp * FALSE_DECLINE_COST, net_benefit=round(stopped - fp * FALSE_DECLINE_COST, 2))


# Wilson 95% interval for k/n
def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


# Recall per fraud type; an attack counts as caught if any of its rows is flagged
def recall_by_fraud_type(df, flagged):
    is_f = df.is_fraud.values == 1
    f = df.loc[is_f, ["fraud_type", "attack_id"]].assign(flag=flagged[is_f])
    att = f.groupby(["fraud_type", "attack_id"]).flag.any().groupby("fraud_type").agg(["sum", "size"])
    out = pd.DataFrame({"fraud_rows": f.groupby("fraud_type").size(), "row_recall": f.groupby("fraud_type").flag.mean(),
                        "attacks": att["size"], "attacks_caught": att["sum"]})
    out["attack_catch_rate"] = out.attacks_caught / out.attacks
    ci = [wilson(k, n) for k, n in zip(out.attacks_caught, out.attacks)]
    out["ci_low"], out["ci_high"] = [c[0] for c in ci], [c[1] for c in ci]
    return out.sort_values("attacks", ascending=False)
