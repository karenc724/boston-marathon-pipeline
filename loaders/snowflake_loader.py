"""
snowflake_loader.py
───────────────────
Bulk-loads the cleaned CSV into Snowflake using the internal stage + COPY INTO
pattern for maximum throughput.

Flow:
  1. Connect to Snowflake
  2. PUT the cleaned CSV to an internal named stage
  3. COPY INTO the target table (with PURGE after success)
  4. Run a quick row-count validation
  5. Optionally merge (UPSERT) instead of truncate+reload

Usage:
  python snowflake_loader.py               # Full reload
  python snowflake_loader.py --mode upsert # Merge new rows only
"""

import logging
from pathlib import Path

import snowflake.connector
from snowflake.connector import DictCursor

import config
from loaders.cleaner import OUTPUT_CSV

log = logging.getLogger(__name__)

STAGE_NAME = "BOSTON_MARATHON_STAGE"


def get_connection() -> snowflake.connector.SnowflakeConnection:
    """Return an authenticated Snowflake connection."""
    return snowflake.connector.connect(
        account=config.SNOWFLAKE_ACCOUNT,
        user=config.SNOWFLAKE_USER,
        password=config.SNOWFLAKE_PASSWORD,
        role=config.SNOWFLAKE_ROLE,
        warehouse=config.SNOWFLAKE_WAREHOUSE,
        database=config.SNOWFLAKE_DATABASE,
        schema=config.SNOWFLAKE_SCHEMA,
    )


def load(csv_path: Path = OUTPUT_CSV, mode: str = "reload") -> dict:
    """
    Load *csv_path* into Snowflake.

    Args:
        csv_path: Path to the cleaned CSV.
        mode:     'reload'  → truncate table then COPY INTO (default)
                  'upsert'  → MERGE INTO on (race_year, bib_number)

    Returns:
        Dict with rows_loaded and rows_in_table counts.
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"Cleaned CSV not found: {csv_path}")

    log.info("Connecting to Snowflake account: %s", config.SNOWFLAKE_ACCOUNT)
    conn = get_connection()
    cur = conn.cursor(DictCursor)

    table = f"{config.SNOWFLAKE_DATABASE}.{config.SNOWFLAKE_SCHEMA}.{config.SNOWFLAKE_TABLE}"

    # 1. Stage the file
    log.info("Staging %s → @%s", csv_path.name, STAGE_NAME)
    cur.execute(f"PUT file://{csv_path.resolve()} @{STAGE_NAME} AUTO_COMPRESS=TRUE OVERWRITE=TRUE")

    if mode == "reload":
        log.info("Truncating table %s", table)
        cur.execute(f"TRUNCATE TABLE {table}")

        log.info("Running COPY INTO…")
        cur.execute(f"""
            COPY INTO {table}
            FROM @{STAGE_NAME}/{csv_path.name}.gz
            FILE_FORMAT = (
                TYPE = CSV
                FIELD_OPTIONALLY_ENCLOSED_BY = '"'
                SKIP_HEADER = 1
                NULL_IF = ('', 'None', 'NULL')
                EMPTY_FIELD_AS_NULL = TRUE
            )
            PURGE = TRUE
            ON_ERROR = CONTINUE
        """)

    elif mode == "upsert":
        # Load CSV to a temp table first, then MERGE
        temp = f"{table}_STAGING"
        cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {temp} LIKE {table}")
        cur.execute(f"""
            COPY INTO {temp}
            FROM @{STAGE_NAME}/{csv_path.name}.gz
            FILE_FORMAT = (
                TYPE = CSV
                FIELD_OPTIONALLY_ENCLOSED_BY = '"'
                SKIP_HEADER = 1
                NULL_IF = ('', 'None', 'NULL')
                EMPTY_FIELD_AS_NULL = TRUE
            )
            PURGE = TRUE
        """)
        log.info("Merging staging → %s", table)
        cur.execute(f"""
            MERGE INTO {table} tgt
            USING {temp} src
              ON  tgt.RACE_YEAR  = src.RACE_YEAR
              AND tgt.BIB_NUMBER = src.BIB_NUMBER
            WHEN MATCHED THEN UPDATE SET
                tgt.OFFICIAL_TIME         = src.OFFICIAL_TIME,
                tgt.OFFICIAL_TIME_SECONDS = src.OFFICIAL_TIME_SECONDS,
                tgt.OVERALL_RANK          = src.OVERALL_RANK,
                tgt.GENDER_RANK           = src.GENDER_RANK,
                tgt.DIVISION_RANK         = src.DIVISION_RANK
            WHEN NOT MATCHED THEN INSERT VALUES (
                src.RACE_YEAR, src.ERA, src.BIB_NUMBER,
                src.FIRST_NAME, src.LAST_NAME, src.FULL_NAME,
                src.GENDER, src.AGE,
                src.CITY, src.STATE, src.COUNTRY_OF_RES, src.COUNTRY_OF_CTZ,
                src.OFFICIAL_TIME, src.OFFICIAL_TIME_SECONDS,
                src.OVERALL_RANK, src.GENDER_RANK, src.DIVISION_RANK,
                src.PACE, src.HALF_SPLIT, src.SOURCE_FILE
            )
        """)

    else:
        raise ValueError(f"Unknown mode: {mode!r}. Use 'reload' or 'upsert'.")

    # Validate
    cur.execute(f"SELECT COUNT(*) AS cnt FROM {table}")
    count_row = cur.fetchone()
    total_rows = count_row["CNT"] if count_row else 0
    log.info("Rows in %s after load: %d", table, total_rows)

    cur.close()
    conn.close()

    return {"rows_in_table": total_rows}


if __name__ == "__main__":
    import argparse
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="reload", choices=["reload", "upsert"])
    args = parser.parse_args()
    load(mode=args.mode)
