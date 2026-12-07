"""Project-wide paths and constants."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUTS_DIR = ROOT / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"
DUCKDB_PATH = DATA_DIR / "szczecin.duckdb"

# Szczecin — gmina miejska, TERYT TERC (7 digits: woj 32, powiat 62, gmina 01, type 1)
SZCZECIN_TERC = "3262011"
SZCZECIN_GMINA = "Szczecin"

CEIDG_BASE_URL = os.getenv("CEIDG_BASE_URL", "https://dane.biznes.gov.pl/api/ceidg/v3")
CEIDG_API_TOKEN = os.getenv("CEIDG_API_TOKEN", "")

# Documented API limit: 1000 requests per 60 minutes. Stay safely below it.
CEIDG_MAX_REQUESTS_PER_HOUR = 900
