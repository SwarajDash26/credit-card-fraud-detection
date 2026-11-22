"""Point-in-time features. The same CardHistory code is used for training and for live scoring,
so a feature can only ever see transactions that happened before the current one.

Feature groups: transaction (amount, category, channel), time (hour, weekday, night),
history (count and total spent in the last 1h / 24h / 7d / 30d, minutes since last purchase),
relative (amount / card's 30-day average, amount / category median this month, CPI-adjusted amount,
new category for this card), location (distance from home, speed since last in-person purchase),
online (new device, AVS, CVV, shipping != billing), account (days since address change).
"""


class CardHistory:
    """Recent transactions for every card, updated one transaction at a time."""

    def features_for(self, txn):
        raise NotImplementedError

    def add(self, txn):
        raise NotImplementedError


def build_features(transactions, economy):
    """Walk transactions in time order: compute features from history, then add the transaction to it."""
    raise NotImplementedError
