# Simulator Assumptions

Public data gives us the big trends (prices, online share, travel, unemployment). Card-level behavior and
fraud rates are not public, so we set them ourselves. Every such choice goes here with a reason.
Values live in `config/simulation.yaml`.

| Assumption | Value | Reason / source |
|---|---|---|
| Number of cardholders | 500 (dev: 100) | Fits a laptop; ~2–4M transactions over 7 years |
| Home cities | 12 metros across regions | Shared local merchants, enough people per area, keeps cross-state travel |
| Fraud rate | ~0.7% of transactions | Enough positives to learn from; stress-test at 0.1% |
| Share of fraud reported | 85% | |
| Report delay | 20–90 days | Disputes arrive weeks later |
| Account takeover start | January 2023 | The "new attack" a 2019–2021 model has never seen |
| Fraud type mix per year | | FTC trends, industry reports |
| Cost per false decline | $15 | |
| Purchases per day | | Sparkov |
| Amount by category | | Sparkov, scaled by CPI |
