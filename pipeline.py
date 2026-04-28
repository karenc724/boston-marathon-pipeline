"""
pipeline.py — Master orchestrator for the Boston Marathon ETL pipeline.

Usage:
  python pipeline.py --all                         # Full pipeline
  python pipeline.py --scrape-historical           # PDF only (1897–2000)
  python pipeline.py --scrape-archive              # Archive portal (2001–2019)
  python pipeline.py --scrape-modern               # Modern portal (2021–present)
  python pipeline.py --clean                       # Normalise raw CSVs
  python pipeline.py --load                        # Push to Snowflake
  python pipeline.py --load --mode upsert          # Incremental upsert
  python pipeline.py --year 2024                   # Re-scrape + reload one year
  python pipeline.py --force                       # Re-scrape even if cached
"""

import logging
import sys
from datetime import datetime

import click

import config

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(config.BASE_DIR / "pipeline.log"),
    ],
)
log = logging.getLogger("pipeline")


@click.command()
@click.option("--all",              "run_all",    is_flag=True, help="Run the full pipeline")
@click.option("--scrape-historical","hist",       is_flag=True, help="Download & parse 1897–2000 PDF")
@click.option("--scrape-archive",  "archive",    is_flag=True, help="Scrape 2001–2019 archive portal")
@click.option("--scrape-modern",   "modern",     is_flag=True, help="Scrape 2021–present modern portal")
@click.option("--clean",           "do_clean",   is_flag=True, help="Normalise raw CSVs → processed CSV")
@click.option("--load",            "do_load",    is_flag=True, help="Load processed CSV into Snowflake")
@click.option("--mode",            default="reload", type=click.Choice(["reload","upsert"]),
              show_default=True, help="Snowflake load mode")
@click.option("--year",            type=int,     default=None, help="Process a single year only")
@click.option("--force",           is_flag=True, help="Re-scrape even if local cache exists")
def main(run_all, hist, archive, modern, do_clean, do_load, mode, year, force):
    start = datetime.now()
    log.info("=" * 60)
    log.info("Boston Marathon Pipeline — started %s", start.isoformat())
    log.info("=" * 60)

    # ── Determine which stages to run ─────────────────────────────────────────
    if not any([run_all, hist, archive, modern, do_clean, do_load]):
        click.echo("No stage selected. Use --help to see options.")
        sys.exit(1)

    # ── Historical PDF (1897–2000) ─────────────────────────────────────────────
    if run_all or hist:
        if year is None or year <= 2000:
            log.info("── Stage: historical PDF scrape ──")
            from scrapers.scraper_historical_pdf import run as run_hist
            run_hist()

    # ── Archive portal (2001–2019) ────────────────────────────────────────────
    if run_all or archive:
        log.info("── Stage: archive portal scrape ──")
        from scrapers.scraper_archive import run as run_archive
        years = [year] if year and 2001 <= year <= 2019 else None
        run_archive(years=years, force=force)

    # ── Modern portal (2021–present) ──────────────────────────────────────────
    if run_all or modern:
        log.info("── Stage: modern portal scrape ──")
        from scrapers.scraper_modern import run as run_modern
        years = [year] if year and year >= 2021 else None
        run_modern(years=years, force=force)

    # ── Single-year shortcut ───────────────────────────────────────────────────
    if year and not any([run_all, hist, archive, modern]):
        log.info("── Auto-detecting year %d ──", year)
        if year <= 2000:
            from scrapers.scraper_historical_pdf import run as run_hist
            run_hist()
        elif year <= 2019:
            from scrapers.scraper_archive import scrape_year
            scrape_year(year, force=force)
        else:
            from scrapers.scraper_modern import scrape_year
            scrape_year(year, force=force)
        do_clean = True
        do_load  = True

    # ── Clean ─────────────────────────────────────────────────────────────────
    if run_all or do_clean:
        log.info("── Stage: clean ──")
        from loaders.cleaner import clean
        clean()

    # ── Load to Snowflake ─────────────────────────────────────────────────────
    if run_all or do_load:
        log.info("── Stage: Snowflake load (mode=%s) ──", mode)
        from loaders.snowflake_loader import load
        result = load(mode=mode)
        log.info("Snowflake load complete: %s", result)

    elapsed = (datetime.now() - start).total_seconds()
    log.info("=" * 60)
    log.info("Pipeline complete in %.1f seconds.", elapsed)
    log.info("=" * 60)


if __name__ == "__main__":
    main()
