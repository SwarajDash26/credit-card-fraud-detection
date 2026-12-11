# Paths and settings for the synthetic data generator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
RAW = PROJECT / "data" / "raw"
REF = PROJECT / "data" / "reference"
INPUTS = ROOT / "inputs"
INTER = ROOT / "intermediate"
OUT = ROOT / "output"

SEED = 42
START = "2022-01-01"
END = "2025-12-31"
YEARS = [2022, 2023, 2024, 2025]
N_CARDHOLDERS = {"full": 2000, "dev": 200}

METROS = {
    "New York":      ("NY", 40.7128, -74.0060, "northeast", "newyork"),
    "Boston":        ("MA", 42.3601, -71.0589, "northeast", "boston"),
    "Chicago":       ("IL", 41.8781, -87.6298, "midwest", "chicago"),
    "Atlanta":       ("GA", 33.7490, -84.3880, "south", "atlanta"),
    "Miami":         ("FL", 25.7617, -80.1918, "south", "miami"),
    "Dallas":        ("TX", 32.7767, -96.7970, "south", "dallas"),
    "Houston":       ("TX", 29.7604, -95.3698, "south", "houston"),
    "Los Angeles":   ("CA", 34.0522, -118.2437, "west", "losangeles"),
    "San Francisco": ("CA", 37.7749, -122.4194, "west", "sanfrancisco"),
    "Seattle":       ("WA", 47.6062, -122.3321, "west", "seattle"),
    "Phoenix":       ("AZ", 33.4484, -112.0740, "west", "phoenix"),
    "Denver":        ("CO", 39.7392, -104.9903, "west", "denver"),
}
METRO_RADIUS_KM = 40

CATEGORIES = {
    "grocery": "5411", "restaurant": "5812", "fast_food": "5814", "gas": "5541",
    "pharmacy": "5912", "discount_store": "5310", "online_retail": "5999", "digital_goods": "5815",
    "electronics": "5732", "clothing": "5651", "home_improvement": "5200", "gift_cards": "5947",
    "jewelry": "5944", "airline": "4511", "hotel": "7011", "rideshare": "4121",
}
CATS = list(CATEGORIES)

CARD_HOLDING_SHARE = 0.76  # SDCPC 2021
PURCHASE_SHARE_OF_PAYMENTS = 28 / 36  # 28 purchases + 8 bills a month, SDCPC 2021
AVG_CREDIT_TICKET_2021 = 68.0  # SDCPC 2021

# assumed (mean, sigma) per category; rescaled later to match Diary counts and CE dollars
TICKET = {
    "grocery": (50, .70), "restaurant": (48, .60), "fast_food": (13, .50), "gas": (42, .40),
    "pharmacy": (28, .80), "discount_store": (42, .80), "online_retail": (45, .90),
    "digital_goods": (16, .80), "electronics": (210, .90), "clothing": (65, .70),
    "home_improvement": (75, .90), "gift_cards": (50, .60), "jewelry": (180, .90),
    "airline": (360, .60), "hotel": (260, .60), "rideshare": (24, .50),
}

# assumed 2022 online share per category
ONLINE_BASE = {
    "online_retail": 1.0, "digital_goods": 0.92, "airline": 0.85, "rideshare": 1.0, "hotel": 0.30,
    "electronics": 0.35, "clothing": 0.25, "jewelry": 0.20, "home_improvement": 0.12,
    "discount_store": 0.08, "gift_cards": 0.30, "pharmacy": 0.05, "grocery": 0.04,
    "restaurant": 0.03, "fast_food": 0.05, "gas": 0.0,
}
ONLINE_FIXED = {"online_retail", "rideshare"}
ONLINE_TRENDED = {"electronics", "clothing", "jewelry", "home_improvement", "discount_store",
                  "gift_cards", "pharmacy", "grocery"}
PHYSICAL_GOODS = {"online_retail", "electronics", "clothing", "jewelry", "home_improvement",
                  "discount_store", "pharmacy", "grocery", "gift_cards"}

GIFT_CARD_SHARE = 0.015
GIFT_CARD_SEASON = {11: 2.0, 12: 4.0}
CITY_SHRINK = 0.75
PERSONAL_SIGMA = 0.4

MONTHLY_COMPROMISE = 0.01  # about 11% of cardholders a year, SDCPC 2021
REPORTED_SHARE = 0.85
REPORT_DELAY_DAYS = (20, 90)
STEALTH_P = {"low": .4, "medium": .4, "high": .2}
# share of attacks by type (assumed)
FRAUD_MIX = {
    2022: {"card_testing": .28, "lost_stolen": .15, "counterfeit": .17, "online_stolen_number": .40,
           "account_takeover": 0, "wallet_provisioning": 0},
    2023: {"card_testing": .25, "lost_stolen": .14, "counterfeit": .15, "online_stolen_number": .36,
           "account_takeover": .10, "wallet_provisioning": 0},
    2024: {"card_testing": .22, "lost_stolen": .13, "counterfeit": .12, "online_stolen_number": .33,
           "account_takeover": .10, "wallet_provisioning": .10},
}
FRAUD_MIX[2025] = FRAUD_MIX[2024]
