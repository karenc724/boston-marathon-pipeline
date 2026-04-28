"""
scraper_archive.py
──────────────────
Scrapes all finisher results for years 2001–2019 from the BAA's legacy
ColdFusion archive portal at:
    https://registration.baa.org/cfm_Archive/iframe_ArchiveSearch.cfm

Strategy:
  - POST a search with no name/time filters for a given year to get all results.
  - The portal paginates in blocks of 25 rows; we increment the 'next' offset
    until we get fewer rows than the page size.
  - Each row is parsed from the HTML table.

Output: data/raw/archive_{year}.csv  (one file per year)
"""

import logging
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

import config

log = logging.getLogger(__name__)

BASE_URL   = config.ARCHIVE_BASE_URL
PAGE_SIZE  = 25    # rows per page the portal returns


def _output_path(year: int) -> Path:
    return config.DATA_RAW / f"archive_{year}.csv"


@retry(stop=stop_after_attempt(config.MAX_RETRIES),
       wait=wait_exponential(multiplier=1, min=2, max=15))
def _fetch_page(session: requests.Session, year: int, offset: int) -> str:
    """POST to the archive search endpoint for one page of results."""
    payload = {
        "mode":            "results",
        "criteria":        "",
        "StoredProcParamsOn": "yes",
        "VarYearLow":      str(year),
        "VarYearHigh":     str(year),
        "VarLastName":     "",
        "VarFirstName":    "",
        "VarCity":         "",
        "VarState":        "0",
        "VarCountryOfRes": "0",
        "VarGenderID":     "0",       # 0 = all genders
        "VarBibNumber":    "",
        "VarAgeLow":       "0",
        "VarAgeHigh":      "0",
        "VarOfficialTimeLow":  "",
        "VarOfficialTimeHigh": "",
        "VarSortBy":       "FinishTime",
        "records":         str(PAGE_SIZE),
        "headerexists":    "Yes",
        "next":            str(offset),
    }
    response = session.post(
        BASE_URL,
        data=payload,
        timeout=config.REQUEST_TIMEOUT,
        headers={"User-Agent": "BostonMarathonResearch/1.0 (private analytics)"},
    )
    response.raise_for_status()
    return response.text


def _parse_table(html: str) -> list[dict]:
    """Parse the HTML results table into a list of row dicts."""
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table", {"class": "tablegrid_table"})
    if table is None:
        # Try generic table fallback
        table = soup.find("table")
    if table is None:
        return []

    rows = []
    headers = []
    for i, tr in enumerate(table.find_all("tr")):
        cells = [td.get_text(strip=True) for td in tr.find_all(["th", "td"])]
        if i == 0:
            headers = [h.lower().replace(" ", "_") for h in cells]
            continue
        if len(cells) == len(headers):
            rows.append(dict(zip(headers, cells)))

    return rows


def scrape_year(year: int, force: bool = False) -> Path:
    """
    Scrape all pages for *year* from the archive portal.

    Args:
        year:  Race year (2001–2019).
        force: Re-scrape even if a local CSV already exists.

    Returns:
        Path to the saved raw CSV.
    """
    out = _output_path(year)
    if out.exists() and not force:
        log.info("[%d] Already scraped — skipping. (use force=True to re-scrape)", year)
        return out

    log.info("[%d] Starting archive scrape…", year)
    session = requests.Session()
    all_rows: list[dict] = []
    offset = 1

    while True:
        log.debug("[%d] Fetching page at offset %d", year, offset)
        html = _fetch_page(session, year, offset)
        page_rows = _parse_table(html)

        if not page_rows:
            log.debug("[%d] No rows on page at offset %d — done.", year, offset)
            break

        all_rows.extend(page_rows)
        log.debug("[%d] Got %d rows (total so far: %d)", year, len(page_rows), len(all_rows))

        if len(page_rows) < PAGE_SIZE:
            break  # Last page

        offset += PAGE_SIZE
        time.sleep(config.REQUEST_DELAY_SECONDS)

    df = pd.DataFrame(all_rows)
    df.insert(0, "race_year", year)
    df.to_csv(out, index=False)
    log.info("[%d] Saved %d finishers to %s", year, len(df), out)
    return out


def run(years: list[int] | None = None, force: bool = False) -> list[Path]:
    """Scrape all archive years (default: 2001–2019)."""
    years = years or config.ARCHIVE_YEARS
    results = []
    for year in years:
        path = scrape_year(year, force=force)
        results.append(path)
        time.sleep(config.REQUEST_DELAY_SECONDS)
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
