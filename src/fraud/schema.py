"""The transaction format shared by the simulator, the Sparkov loader, the models and the dashboard.

Agree on changes with your partner before editing: every step depends on these columns.
"""

TRANSACTION_COLUMNS = {
    "txn_id": "string",
    "timestamp": "datetime64[ns]",
    "card_id": "string",
    "merchant_id": "string",
    "category": "string",
    "mcc": "string",
    "amount": "float64",
    "channel": "string",                 # chip / swipe / tap / online
    "merchant_city": "string",           # blank for online
    "merchant_state": "string",
    "merchant_lat": "float64",
    "merchant_lon": "float64",
    "device_id": "string",               # online only
    "billing_zip": "string",
    "shipping_zip": "string",            # online only
    "avs_match": "string",               # Y / N / blank
    "cvv_match": "string",               # Y / N / blank
    "days_since_address_change": "float64",
    "approved": "bool",
    "is_fraud": "int8",
    "fraud_type": "string",              # evaluation only, never a model feature
    "fraud_reported_date": "datetime64[ns]",  # blank if never reported
}

LABEL_COLUMNS = ["is_fraud", "fraud_type", "fraud_reported_date"]
