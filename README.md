# Boston Marathon Data Pipeline

A fully repeatable ETL pipeline that collects, cleans, and loads Boston Marathon
results (1897–present) into Snowflake for advanced analytics.

---

## Data Sources

| Era | Source | Format | Coverage |
|-----|--------|---------|----------|
| 1897–2000 | BAA Historical PDF | PDF → CSV | Top finishers per year |
| 2001–2019 | BAA Archive CFM portal | HTML scrape | All finishers |
| 2020–present | BAA Public Results portal | HTML scrape | All finishers |

> **Note on 2020**: The 2020 Boston Marathon was cancelled (COVID-19). The BAA
> held a virtual event in September 2020 with limited data available.

---

## Project Structure

```
boston_marathon/
├── README.md                    # This file
├── requirements.txt             # Python dependencies
├── config.py                    # Configuration (DB creds, paths, URLs)
├── pipeline.py                  # Master orchestrator — run this
│
├── scrapers/
│   ├── __init__.py
│   ├── scraper_historical_pdf.py   # 1897–2000 from BAA PDF
│   ├── scraper_archive.py          # 2001–2019 from BAA CFM archive
│   └── scraper_modern.py           # 2020–present from BAA results portal
│
├── loaders/
│   ├── __init__.py
│   ├── cleaner.py               # Normalization, deduplication, type casting
│   └── snowflake_loader.py      # Bulk-loads cleaned CSV → Snowflake
│
├── sql/
│   ├── 01_create_schema.sql     # Snowflake DDL
│   ├── 02_create_stage.sql      # Internal stage for file staging
│   └── 03_sample_queries.sql    # Example analytics queries
│
├── data/
│   ├── raw/                     # Raw scraped files (gitignored)
│   └── processed/               # Cleaned CSVs ready for Snowflake
│
└── docs/
    └── data_dictionary.md       # Field definitions
```

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure credentials
Copy and edit the config:
```bash
cp config.py.example config.py
# Edit config.py with your Snowflake credentials
```

### 3. Set up Snowflake schema
```bash
snowsql -f sql/01_create_schema.sql
snowsql -f sql/02_create_stage.sql
```

### 4. Run the full pipeline
```bash
# Full historical + modern scrape + load
python pipeline.py --all

# Or run individual stages:
python pipeline.py --scrape-historical    # 1897–2000 PDF only
python pipeline.py --scrape-archive       # 2001–2019 archive only
python pipeline.py --scrape-modern        # 2020–present only
python pipeline.py --clean                # Clean all raw data
python pipeline.py --load                 # Load to Snowflake
python pipeline.py --year 2024            # Re-run a single year
```

---

## Output Schema

All data lands in a single Snowflake table: `BOSTON_MARATHON.PUBLIC.RESULTS`

See `docs/data_dictionary.md` for field-level definitions and
`sql/01_create_schema.sql` for the full DDL.

---

## Scheduling / Refresh

After the initial historical load, the pipeline only needs to run once a year
(typically in April, post-race). A sample cron:

```
# Run every year on April 22nd at 06:00 UTC
0 6 22 4 * cd /path/to/boston_marathon && python pipeline.py --year $(date +%Y)
```

Or use Snowflake Tasks / dbt to orchestrate downstream transformations.

---

## Legal / Terms of Use

The BAA states: *"Publishing or re-posting of Boston Marathon results, without
the expressed written consent of the Boston Athletic Association, is strictly
prohibited."* This pipeline is intended for **private analytical use only**.
Do not republish raw data or expose it publicly. Review the BAA's Terms of
Service before use.
