# Data Sources

Raw files are in `data/raw/` (PDF reports are not committed; download them from the links). Numbers copied by hand from the PDFs are in `data/reference/`.

## Collected

| Source | File | Used for | URL | Downloaded |
|---|---|---|---|---|
| BLS CPI via FRED | `CPIAUCSL.csv` (all items) | Overall price level | https://fred.stlouisfed.org/series/CPIAUCSL | 2026-11-26 |
| BLS CPI via FRED | `CUSR0000SAF11.csv` (food at home) | Grocery amounts | https://fred.stlouisfed.org/series/CUSR0000SAF11 | 2026-11-26 |
| BLS CPI via FRED | `CUSR0000SETB01.csv` (gasoline) | Gas amounts | https://fred.stlouisfed.org/series/CUSR0000SETB01 | 2026-11-26 |
| BLS CPI via FRED | `CUSR0000SETG01.csv` (airline fares) | Airline amounts | https://fred.stlouisfed.org/series/CUSR0000SETG01 | 2026-11-26 |
| Census via FRED | `ECOMPCTSA.csv` (e-commerce share, quarterly) | Online vs in-person mix | https://fred.stlouisfed.org/series/ECOMPCTSA | 2026-11-26 |
| BLS Consumer Expenditure Survey | `cu-income-quintiles-before-taxes-2021.xlsx` … `-2025.xlsx` (Table 1101, aggregate shares by income quintile) | Yearly spending per category for 5 income tiers (2022 baseline); 2023–2025 for the realism check | https://www.bls.gov/cex/tables/calendar-year/aggregate-group-share.htm | 2026-11-26 |
| Federal Reserve | Diary of Consumer Payment Choice findings, 2022–2025 editions (PDF) | Card payments per month, credit share, remote share, credit share by income | https://www.frbservices.org (search the report title) | 2026-11-26 |
| Federal Reserve Bank of Atlanta | `sdcpc_2021_report.pdf` (2021 Survey and Diary of Consumer Payment Choice) | Average credit card purchase value | https://www.atlantafed.org/banking-and-payments/consumer-payments | 2026-11-26 |
| Census via FRED | `RSAFS.csv`, `RSAFSNA.csv` (retail sales, seasonally adjusted and not), in `synthetic_data/inputs/` | Monthly seasonality | https://fred.stlouisfed.org/series/RSAFS | 2026-11-27 |
| Census | `2025_Gaz_zcta_national.txt` (ZIP Code Tabulation Areas Gazetteer) | ZIP lat/lon for homes and merchants | https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_zcta_national.zip | 2026-11-26 |
| BLS CE | `cu-all-detail-2021.xlsx` … `-2025.xlsx` (Table R-1, detailed means, all households) | Splitting broad rows: airline fares, lodging on trips, taxi, fast food vs full service; percent reporting | https://www.bls.gov/cex/tables/top-line-means.htm | 2026-11-26 |
| BLS CE | `cu-msa-{midwest,northeast,south,west}-2-year-average-*.xlsx` (2021–22, 2022–23, 2023–24) | Spending level per home metro (all 12 metros present) | https://www.bls.gov/cex/tables/geographic/mean.htm | 2026-11-26 |

## Not found (assumed instead)

| Source | Would have given | Instead |
|---|---|---|
| Federal Reserve Payments Study (recent years) | Share of card fraud in-person vs online | Assumed |
| FHWA NHTS 2022 | Average shopping trip distance | Assumed |

## Notes on the files
- CE Table 1101 gives aggregate dollars and each quintile's percent share, not means. Mean per household = aggregate × share ÷ consumer units in the quintile. Check: 2022 all-household total = $72,957.
- CE row names change between years (e.g. "Gasoline, other fuels, and motor oil" in 2021–2022 becomes "Gasoline and other fuels" from 2023). Footnote letters (b/, c/, …) mean different things in different years; treat any non-number as missing.
- FRED: October 2025 is blank in CPIAUCSL, CUSR0000SAF11 and CUSR0000SETG01 (BLS did not publish it, most likely because of the Oct–Nov 2025 government shutdown; the gas series does have a value). Fill by interpolating between September and November.
- CE detail tables (R-1) are long format: an item label row followed by Mean, SE, RSE, Percent Reporting rows (2025 adds a Share row). "Percent Reporting" is most likely for the survey's own reporting window (a quarter for [I] interview items, two weeks for [D] diary items), not a full year. Check the BLS CE glossary before using it as "share of households per year".
- MSA table metro names are short ("Dallas- Fort Worth", "Minneapolis- St. Paul"); each file also has a regional "All consumer units in the …" column.
- The Gazetteer file is pipe-delimited (`|`) and includes Puerto Rico ZIPs.
- The diary year is the October the diary was kept: the "2025 findings" report covers October 2024. No diary covers 2025 yet.
