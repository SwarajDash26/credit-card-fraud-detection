"""The simulated world: cardholders living in the home metros, and the merchants they buy from.

Cardholder fields: card_id, age, income_band, home city/state/zip/lat/lon, credit_limit,
account_open_date, purchases_per_day, category_weights, active_hours, online_tendency,
tap_adopter, travel_rate, device_ids.
Merchant fields: merchant_id, category, mcc, city, state, lat, lon, is_online, price range.
"""

CATEGORIES = {
    "grocery": "5411",
    "restaurant": "5812",
    "fast_food": "5814",
    "gas": "5541",
    "pharmacy": "5912",
    "discount_store": "5310",
    "online_retail": "5999",
    "digital_goods": "5815",
    "electronics": "5732",
    "clothing": "5651",
    "home_improvement": "5200",
    "gift_cards": "5947",
    "jewelry": "5944",
    "airline": "4511",
    "hotel": "7011",
    "rideshare": "4121",
}


def make_cardholders(n, config, rng):
    raise NotImplementedError


def make_merchants(config, rng):
    raise NotImplementedError
