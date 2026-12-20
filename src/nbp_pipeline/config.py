"""Central configuration: API settings, storage paths and data-quality thresholds."""

import os
from datetime import date
from pathlib import Path

# --- Paths -------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("NBP_DATA_DIR", PROJECT_ROOT / "data"))

FX_DIR = DATA_DIR / "fx_rates"                 # one CSV per year: fx_rates_YYYY.csv
GOLD_FILE = DATA_DIR / "gold" / "gold_prices.csv"
REFERENCE_DIR = DATA_DIR / "reference"         # static lookup tables (currency names)
EXPORT_DIR = DATA_DIR / "exports"              # analytics outputs (CSV for Power BI)
SITE_EXPORT_DIR = EXPORT_DIR / "site"          # compact JSON for the portfolio website
SQL_DIR = PROJECT_ROOT / "sql"

# --- NBP API -----------------------------------------------------------------
API_BASE = "https://api.nbp.pl/api"
FX_TABLE = "A"                     # table A: average (mid) rates of the most traded currencies
FX_START_DATE = date(2002, 1, 2)   # first table A available in the API
GOLD_START_DATE = date(2013, 1, 2) # first gold price available in the API
MAX_RANGE_DAYS = 93                # API rejects longer ranges with HTTP 400
REQUEST_TIMEOUT = 30               # seconds
USER_AGENT = "nbp-fx-pipeline/1.0 (data analyst portfolio project)"

# --- Data quality ------------------------------------------------------------
MAJOR_CURRENCIES = ("EUR", "USD", "CHF", "GBP")  # must be present in every table
# Historical range of table A: 14 currencies (Mar 2002 - Jan 2003) up to 37 (2011-2013).
MIN_CURRENCIES_PER_TABLE = 12
MAX_CURRENCIES_PER_TABLE = 45
# Largest plausible one-day move of a major currency vs PLN. The biggest real move
# in the history is CHF on 2015-01-15 (SNB removed the EUR/CHF floor), roughly +17%.
MAX_DAILY_MOVE_FX = 0.25
MAX_DAILY_MOVE_GOLD = 0.20
MAX_DATA_AGE_DAYS = 7              # fail the run if the newest table is older than this
