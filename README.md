# US Credit Card Fraud Detection

CS205 final project (Fall 2026), research track.

Fraud keeps changing. We build a simulator of US credit card transactions from 2019 to 2025, grounded in
real public economic data (prices, online shopping, travel, unemployment, COVID). We train a fraud model
on the early years and measure how it degrades as prices, payment habits and attacks change. Then we test
whether an anomaly detector catches what it misses, whether retraining recovers performance without
cheating, and whether inflation-proof features reduce the damage.

**Status:** skeleton only. Every function raises `NotImplementedError`; the dashboard pages show placeholders.

## How it fits together

1. **Data:** real economic series → monthly economy table → simulated cardholders, merchants and transactions,
   with four labeled fraud types. The Kaggle Sparkov dataset is the reference and fallback.
2. **Models:** LightGBM (supervised) learns known fraud; Isolation Forest (unsupervised) flags anything unusual.
   The hybrid feeds the anomaly score into LightGBM and sends "unusual but low fraud score" transactions to review.
3. **Evaluation:** time-based splits only, walk-forward retraining with realistic label delay,
   and a 2025 H2 holdout run once at the end.
4. **Dashboard:** dataset, distributions, results, and a page to launch fraud scenarios.

## Run order

| Step | Script | Produces |
|---|---|---|
| 0 | `pipeline/00_prepare_sparkov.py` | Sparkov in our transaction format |
| 1 | `pipeline/01_download_sources.py` | Raw economic series in `data/raw/economy/` |
| 2 | `pipeline/02_build_economy_table.py` | `data/processed/economy.csv` (monthly, 2019–2025) |
| 3 | `pipeline/03_build_world.py` | Cardholders and merchants |
| 4 | `pipeline/04_simulate_transactions.py` | `data/simulated/transactions.parquet` |
| 5 | `pipeline/05_check_realism.py` | Simulated-vs-real charts |
| 6 | `pipeline/06_build_features.py` | Point-in-time features |
| 7 | `pipeline/07_train_and_compare.py` | E1: model comparison |
| 8 | `pipeline/08_walk_forward.py` | E2–E5: drift, retraining, features, fraud types |
| 9 | `pipeline/09_final_holdout.py` | Final numbers (run once) |

Steps 6–7 also run on Sparkov (`--source sparkov`), so models can be built before the simulator is ready.

## Repo layout

```
config/simulation.yaml   simulator and evaluation settings (all assumptions in one place)
src/fraud/               shared code used by the pipeline and the dashboard
  schema.py              the transaction format everyone agrees on
  paths.py               folder paths and config loading
  sparkov.py             Sparkov -> our format
  economy.py             economic data download and monthly table
  world.py               cardholders, merchants, categories (MCC codes)
  simulate.py            normal day-by-day spending
  attacks.py             the four fraud types
  features.py            point-in-time features (same code for training and live scoring)
  models.py              rules, logistic regression, LightGBM, Isolation Forest, hybrid, decisions
  metrics.py             AUPRC, precision@K, recall at fixed FPR, dollar result, per-type recall
  evaluation.py          walk-forward with label delay
pipeline/                numbered scripts, run in order
dashboard/               Streamlit app: Home + 4 pages
data/                    raw, processed and simulated data (not committed)
models/                  trained models (not committed)
reports/                 figures and result tables (committed)
notebooks/               exploration only; final logic lives in src/
docs/                    SOURCES.md, ASSUMPTIONS.md
AI_USAGE.md              AI tools used, how they helped, what went wrong
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -e .
```

Run a pipeline step with `python pipeline/04_simulate_transactions.py`, and the dashboard with
`streamlit run dashboard/Home.py`.

Sparkov must be downloaded manually from Kaggle (needs a login) into `data/raw/sparkov/`.

## Working rules

- Commit small and often; never commit data, trained models or `.env`.
- Change `src/fraud/schema.py` only after agreeing with your partner.
- Split by time, never randomly. Don't look at the 2025 H2 holdout until the end.
- Every simulator assumption goes in `docs/ASSUMPTIONS.md`; every data source in `docs/SOURCES.md`.
- Log AI tool use as you go in `AI_USAGE.md`.
