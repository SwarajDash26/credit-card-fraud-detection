# File paths
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"
RESULTS = ROOT / "reports" / "results"

SYNTH = ROOT / "synthetic_data"
TRANSACTIONS = SYNTH / "output" / "transactions.parquet"
CARDS = SYNTH / "output" / "cards.csv"
ZIPS = SYNTH / "intermediate" / "metro_zips.csv"
FEATURES = PROCESSED / "features.parquet"
