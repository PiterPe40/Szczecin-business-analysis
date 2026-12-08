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

# Study areas (stage 2+). report_filter: column/value in the CEIDG "zarejestrowane" report;
# bdl_unit: GUS BDL unit id (level 6 = gmina), verified with /units/search on 2026-12-08.
AREAS: dict[str, dict] = {
    "szczecin": {"name": "Szczecin", "voivodeship": "zachodniopomorskie", "terc": "3262011",
                 "report_filter": ("Powiat", "Szczecin"), "bdl_unit": "023216562011"},
    "poznan": {"name": "Poznań", "voivodeship": "wielkopolskie", "terc": "3064011",
               "report_filter": ("Powiat", "Poznań"), "bdl_unit": "023016264011"},
    "gdansk": {"name": "Gdańsk", "voivodeship": "pomorskie", "terc": "2261011",
               "report_filter": ("Powiat", "Gdańsk"), "bdl_unit": "042214361011"},
}

# CEIDG daily reports are stored with the stage 1 snapshot (one download covers all three voivodeships).
def ceidg_reports_dir(snapshot: str) -> Path:
    return RAW_DIR / f"ceidg_szczecin_{snapshot}" / "reports"


BDL_BASE_URL = "https://bdl.stat.gov.pl/api/v1"
GUS_BDL_API_KEY = os.getenv("GUS_BDL_API_KEY", "")
# Documented limits (api.stat.gov.pl/Home/BdlApi, 2026-12-08), anonymous / registered:
# 5 / 10 per s, 100 / 500 per 15 min, 1 000 / 5 000 per 12 h. Stay below the anonymous 15-min limit.
BDL_MAX_REQUESTS_PER_HOUR = 300 if not GUS_BDL_API_KEY else 1500
