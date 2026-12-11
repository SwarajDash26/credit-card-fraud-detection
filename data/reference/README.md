# Reference numbers extracted by hand

These CSVs hold numbers read from PDF reports in `data/raw/`. The PDFs have no machine-readable tables, so the values were copied from the charts and text. Each value can be checked against the page listed.

| File | Source | Where in the source |
|---|---|---|
| `diary_payments_by_year.csv` | 2025 Findings from the Diary of Consumer Payment Choice | Figure 1 (payments per month), Figure 2 (share by instrument), Figure 3 (remote share of purchases and P2P) |
| `diary_instrument_share_by_income_2024.csv` | 2025 Findings from the Diary of Consumer Payment Choice | Figure 10, page 13 |
| `payment_facts.csv` | 2021 Survey and Diary of Consumer Payment Choice report; 2025 Diary findings | `location` column |

Notes:
- Diary "year" is the October in which the diary was kept. The report titled 2025 covers October 2024.
- Counts are per consumer (one adult), not per household, and include bills and person-to-person payments unless stated otherwise.
- Blank cells: the chart did not label that value (2017 credit share).
- Figure 1 labels only cash, credit, debit and ACH counts; check, mobile app and other counts are not labeled.
