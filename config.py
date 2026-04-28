"""
config.py — Central configuration for the Boston Marathon pipeline.

All secrets are read from environment variables (or a .env file).
Never commit credentials to source control.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # Reads from .env if present

# ── Project paths ──────────────────────────────────────────────────────────────
BASE_DIR        = Path(__file__).parent
DATA_RAW        = BASE_DIR / "data" / "raw"
DATA_PROCESSED  = BASE_DIR / "data" / "processed"

DATA_RAW.mkdir(parents=True, exist_ok=True)
DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

# ── Scraping ───────────────────────────────────────────────────────────────────
# Polite scraping defaults — increase delays if you receive 429s
REQUEST_DELAY_SECONDS  = 2.0     # Pause between requests
REQUEST_TIMEOUT        = 30      # HTTP timeout in seconds
MAX_RETRIES            = 3       # Retry attempts on failure

# 1897–2000: single PDF from the BAA
HISTORICAL_PDF_URL = (
    "https://www.baa.org/wp-content/uploads/docs/2025-06/"
    "BostonMarathonHistoricalResults.pdf"
)

# 2001–2019: BAA ColdFusion archive portal
ARCHIVE_BASE_URL = "https://registration.baa.org/cfm_Archive/iframe_ArchiveSearch.cfm"
ARCHIVE_YEARS    = list(range(2001, 2020))  # 2020 was cancelled

# 2021–present: BAA modern results portal (year-specific subdomain)
# Pattern: https://registration.baa.org/{year}/cf/Public/iframe_ResultsSearch.cfm
MODERN_BASE_URL  = "https://registration.baa.org/{year}/cf/Public/iframe_ResultsSearch.cfm"
MODERN_YEARS     =  [2022, 2023, 2025] # Update upper bound each year

# ── Snowflake ──────────────────────────────────────────────────────────────────
SNOWFLAKE_ACCOUNT   = os.getenv("SNOWFLAKE_ACCOUNT",   "")   # e.g. xy12345.us-east-1
SNOWFLAKE_USER      = os.getenv("SNOWFLAKE_USER",      "")
SNOWFLAKE_PASSWORD  = os.getenv("SNOWFLAKE_PASSWORD",  "")
SNOWFLAKE_ROLE      = os.getenv("SNOWFLAKE_ROLE",      "SYSADMIN")
SNOWFLAKE_WAREHOUSE = os.getenv("SNOWFLAKE_WAREHOUSE",  "COMPUTE_WH")
SNOWFLAKE_DATABASE  = os.getenv("SNOWFLAKE_DATABASE",  "BOSTON_MARATHON")
SNOWFLAKE_SCHEMA    = os.getenv("SNOWFLAKE_SCHEMA",    "PUBLIC")
SNOWFLAKE_TABLE     = os.getenv("SNOWFLAKE_TABLE",     "RESULTS")

# ── Logging ────────────────────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
