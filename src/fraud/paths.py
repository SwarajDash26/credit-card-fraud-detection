from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "simulation.yaml"

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
SIMULATED = ROOT / "data" / "simulated"
MODELS = ROOT / "models"
FIGURES = ROOT / "reports" / "figures"
RESULTS = ROOT / "reports" / "results"


def load_config():
    return yaml.safe_load(CONFIG.read_text())
