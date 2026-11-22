# Data Sources

Record every file we download. Data gets revised, so the download date matters.
FRED series download as CSV: `https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES_ID>`.

| Source | Series / file | Used for | URL | Downloaded |
|---|---|---|---|---|
| BLS CPI via FRED | CPIAUCSL (all items) | Overall price level | | |
| BLS CPI via FRED | CUSR0000SAF11 (food at home) | Grocery amounts | | |
| BLS CPI via FRED | CUSR0000SETB01 (gasoline) | Gas amounts | | |
| BLS CPI via FRED | CUSR0000SETG01 (airline fares) | Airline amounts | | |
| Census via FRED | ECOMPCTSA (e-commerce share, quarterly) | Online vs in-store | | |
| Census via FRED | RSFSDP (restaurant sales) | COVID shock, restaurant volume | | |
| Census via FRED | RSNSR (nonstore retail sales) | Online volume | | |
| BLS via FRED | UNRATE (unemployment) | Purchases per day | | |
| TSA | Checkpoint travel numbers | Travel volume | | |
| Federal Reserve | Diary of Consumer Payment Choice | Tap / chip / swipe mix | | |
| BEA | Regional Price Parities by state | State price levels | | |
| SimpleMaps or Census Gazetteer | US cities with lat/lon | Home and merchant locations | | |
| BLS | Consumer Expenditure Survey | Category spending shares | | |
| FTC | Consumer Sentinel Network Data Book (2019–2025) | Fraud trends by year and state | | |
| Kaggle | Sparkov "Credit Card Transactions Fraud Detection" | Reference and fallback dataset | | |

Confirm each FRED series ID on fred.stlouisfed.org before downloading.
SimpleMaps' free data is CC BY 4.0 and requires attribution.
