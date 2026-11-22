"""Rules baseline, logistic regression baseline, LightGBM, Isolation Forest, the hybrid, and the decision policy."""


def rules_baseline(features):
    """E.g. flag > 5 purchases in 10 minutes, or online > $1,000 from a new device."""
    raise NotImplementedError


def train_logistic_regression(X, y):
    raise NotImplementedError


def train_lightgbm(X_train, y_train, X_val, y_val):
    """Class weighting with scale_pos_weight; early stopping on validation AUPRC."""
    raise NotImplementedError


def train_isolation_forest(X):
    """Unsupervised: trained without labels. Returns a model whose score is higher for more unusual rows."""
    raise NotImplementedError


def decide(fraud_score, anomaly_score, thresholds):
    """DECLINE / REVIEW / APPROVE. Very unusual but low fraud score goes to REVIEW (the safety net)."""
    raise NotImplementedError
