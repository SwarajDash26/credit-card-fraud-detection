"""Walk-forward evaluation with realistic label delay.

Retrain at the start of each quarter using only labels the bank would know by that date,
score the quarter, repeat. Strategies: frozen, all history, last 12 months.
"""


def labels_known_by(df, date):
    """Fraud counts as fraud only if fraud_reported_date <= date; otherwise it looks legitimate."""
    raise NotImplementedError


def walk_forward(features, strategy, config):
    raise NotImplementedError
