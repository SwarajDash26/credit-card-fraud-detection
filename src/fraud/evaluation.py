# Time splits, label delay and quarterly walk-forward
import pandas as pd

from fraud.models import train_lightgbm

TRAIN_START = pd.Timestamp("2022-04-01")
TUNE_CUTOFF = pd.Timestamp("2024-07-01")
VAL_END = pd.Timestamp("2025-01-01")
QUARTERS = [("Q1", "2025-01-01", "2025-04-01"), ("Q2", "2025-04-01", "2025-07-01"),
            ("Q3", "2025-07-01", "2025-10-01"), ("Q4", "2025-10-01", "2026-01-01")]


# Fraud is labelled 1 only if it was reported before `date`
def labels_known_by(df, date):
    return ((df.is_fraud == 1) & (df.fraud_reported_date < pd.Timestamp(date))).astype(int)


def period(df, start, end):
    return (df.timestamp >= pd.Timestamp(start)) & (df.timestamp < pd.Timestamp(end))


# Retrain at each 2025 quarter start and score that quarter
def walk_forward(df, cols, params, n_estimators):
    preds, models = [], {}
    for name, start, end in QUARTERS:
        tr, te = period(df, TRAIN_START, start), period(df, start, end)
        y = labels_known_by(df[tr], start)
        model, _ = train_lightgbm(df.loc[tr, cols], y, params, n_estimators)
        models[name] = model
        preds.append(pd.DataFrame({"quarter": name, "score": model.predict_proba(df.loc[te, cols])[:, 1]},
                                  index=df.index[te]))
        print(f"{name}: trained on {tr.sum():,} rows / {y.sum():,} known fraud, scored {te.sum():,} rows")
    return pd.concat(preds), models
