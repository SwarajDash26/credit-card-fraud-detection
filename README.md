# Credit Card Fraud Detection on Synthetic US Transactions

CS205 final project, Fall 2026.

## Abstract

Real card transaction data is private, so we built our own. Using public data from the Federal Reserve, the Bureau of Labor Statistics and the Census Bureau, we simulated 1.5 million credit card purchases made by 2,000 cardholders in 12 US metros between 2022 and 2025, and added six types of fraud based on published fraud research. On top of that dataset we built features that compare each purchase with the customer's own history, and trained a LightGBM model under the same limits a bank has: fraud is only confirmed weeks after it happens, and the model is retrained every quarter. Tested on all of 2025, the model reaches an AUPRC of 0.92 and catches 77% of fraud transactions while flagging only 0.3% of all purchases.

## Data sources

- Federal Reserve: Diary of Consumer Payment Choice (2022-2025) and the 2021 Survey and Diary of Consumer Payment Choice (Atlanta Fed): purchases per month, credit card share, online share, average purchase size, share of people hit by fraud
- U.S. Bureau of Labor Statistics: Consumer Expenditure Survey (spending by income group, category and metro area) and the Consumer Price Index
- U.S. Census Bureau: e-commerce share and monthly retail sales (via FRED), ZIP code gazetteer
- Fraud behaviour: Federal Reserve Payments Study, Kansas City Fed research, Visa and industry reports

Files, links and download dates are listed in `docs/SOURCES.md`. Fraud research notes are in `docs/FRAUD_RESEARCH.md`.

## Synthetic dataset

`synthetic_data/output/transactions.parquet`: 1,499,903 rows x 27 columns, one row per card purchase.

- 2,000 cardholders in 5 income tiers and 12 metros, about 2,800 cards, 3,695 merchants, Jan 2022 to Dec 2025
- 16 spending categories; online share grows from 23% to 27%
- 5,649 fraud rows (0.38%) from 969 attacks; about 11% of cardholders are hit each year, matching the Fed survey
- Fraud types: card testing, online use of a stolen card number, counterfeit (skimmed) card, lost or stolen card, account takeover, phone-wallet fraud
- Fraud is reported 20 to 90 days later (85% are reported); the card is then replaced

Main columns: `timestamp`, `cardholder_id`, `card_id`, `merchant_id`, `category`, `amount`, `channel` (online / in person), `entry_mode` (chip, tap, swipe, wallet, keyed), merchant location, `billing_zip`, `shipping_zip`, `device_id`, `avs_match`, `cvv_match`, `days_since_profile_change`, `wallet_token_age_days`, `approved`. Labels: `is_fraud`, `fraud_type`, `attack_id`, `fraud_reported_date`.

The generator was built only from 2022 spending data, and its 2023-2025 spending growth matches the BLS survey within about 2%. All realism checks are in `synthetic_data/generator/checks.py`.

## Feature engineering

A single purchase says little on its own, so each row gets columns that describe the customer's past. Every feature uses only earlier transactions (we checked this by deleting future rows and confirming nothing changed). 39 features in four groups:

- Habits: amount compared with the customer's usual amount, first visit to a merchant, new device, distance from home, travel speed since the last purchase, how unusual the hour is
- Velocity: purchases and dollars in the last 1 hour, 24 hours and 7 days, tiny test charges, recent declines
- Shared across customers: how many customers used the same device or shipped to the same ZIP, the merchant's past reported fraud rate
- Row and account: category, channel, entry mode, AVS/CVV result, days since the profile was changed, phone-wallet token age

Code: `src/fraud/features.py`.

## Modeling methodology

- Model: LightGBM (gradient-boosted trees), no resampling. Settings were tuned on a validation period with early stopping.
- Time-based split, never random. Tuning: train Apr 2022 to Jun 2024, validate Jul to Dec 2024. Test: all of 2025, retraining at the start of each quarter on all earlier data.
- Label delay: a training row counts as fraud only if it was reported before the training cutoff, like at a real bank.
- Two features (`n_past`, `card_age_days`) are left out. They track the calendar date, and together with label delay they taught the model that recent transactions are never fraud.
- Metric: AUPRC, since accuracy is meaningless at 0.38% fraud. The model flags the riskiest 0.3% of transactions each quarter; this rate was chosen on validation by dollars saved minus $15 per false alarm.

Code: `src/fraud/train.py`, `models.py`, `evaluation.py`, `metrics.py`.

## Results (2025 test)

| Metric | Value |
|---|---|
| AUPRC | 0.919 (random: 0.0035) |
| Precision at 0.3% flagged | 91% (1,138 fraud, 115 false alarms) |
| Recall | 77% of 1,471 fraud rows |
| Fraud dollars stopped | 85% |
| AUPRC by quarter | 0.92, 0.89, 0.93, 0.92 |

Share of attacks caught by type: account takeover 100%, card testing 98%, online stolen number 96%, phone-wallet 92%, counterfeit 89%, lost/stolen 74%.

On validation, the same model without the history features scores 0.47 instead of 0.92. Results are on synthetic data, so real-world performance would be lower. Full tables are in `reports/results/`, charts in `reports/figures/`.

## How to run

Python 3.11 or newer.

```bash
pip install -e .
```

1. Generate the dataset (about 2 minutes). The raw public data is in `data/raw/`.

```bash
cd synthetic_data
python generator/clean.py
python generator/params.py
python generator/generate.py
python generator/checks.py        # optional: realism checks
python generator/eda_report.py    # optional: EDA figures
```

2. Build features and train the model (about 10 minutes).

```bash
cd ../src
python -m fraud.features
python -m fraud.train
```

To load the dataset in Python:

```python
import pandas as pd
df = pd.read_parquet("synthetic_data/output/transactions.parquet")
```

Outputs: features in `data/processed/`, metrics in `reports/results/`, charts in `reports/figures/`.

## Future work

Beyond this class, we would like to try adding an unsupervised anomaly-detection layer on top of the LightGBM model, to see whether it helps catch new kinds of fraud that have not been reported yet.
