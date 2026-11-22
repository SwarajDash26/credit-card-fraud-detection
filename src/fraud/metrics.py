"""Evaluation metrics for rare fraud. Accuracy is never reported."""


def auprc(y_true, scores):
    raise NotImplementedError


def precision_at_k_per_day(df, scores, k):
    raise NotImplementedError


def recall_at_fpr(y_true, scores, fpr=0.005):
    raise NotImplementedError


def dollar_result(df, decisions, false_decline_cost):
    """Fraud dollars stopped minus a cost per legitimate purchase declined."""
    raise NotImplementedError


def recall_by_fraud_type(df, flagged):
    raise NotImplementedError
