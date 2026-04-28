"""
scraper_modern.py
─────────────────
Scrapes all finisher results for 2021-present from the BAA's modern
year-specific results portal.

URL pattern (per year):
  https://registration.baa.org/{year}/cf/Public/iframe_ResultsSearch.cfm

The modern portal is structurally similar to the archive portal but uses
slightly different field names and may include additional split data
(5K, 10K, Half, etc.) in the detail view.

Output: data/raw/modern_{year}.csv  (one file per year)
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

PAGE_SIZE = 25


def _url(year: int) -> str:
    return config.MODERN_BASE_URL.format(year=year)


def _output_path(year: int) -> Path:
    return config.DATA_RAW / f"modern_{year}.csv"


@retry(stop=stop_after_attempt(config.MAX_RETRIES),
       wait=wait_exponential(multiplier=1, min=2, max=15))
def _fetch_page(session: requests.Session, year: int, offset: int) -> str:
    """POST to the modern results endpoint for one page of results."""
    payload = {
        "mode":                "results",
        "criteria":            "",
        "StoredProcParamsOn":  "yes",
        "VarAgeLow":           "0",
        "VarAgeHigh":          "0",
        "VarGenderID":         "0",
        "VarBibNumber":        "",
        "VarLastName":         "",
        "VarFirstName":        "",
        "VarStateList":        "0",
        "VarCountryOfResList": "0",
        "VarCountryOfCtzList": "0",
        "VarReportingSegID":   "0",
        "VarAwardsDivID":      "0",
        "QualClassID":         "0",
        "VarCityList":         "",
        "VarZipList":          "",
        "records":             str(PAGE_SIZE),
        "headerexists":        "Yes",
        "queryname":           "SearchResults",
        "next":                str(offset),
        # Tablefields define which columns come back; keep broad
        "tablefields": (
            "FullBibNumber,OfficialTime,OverallRank,GenderRank,DivisionRank,"
            "FormattedSortName,AgeOnRaceDay,City,StateAbbrev,"
            "CountryOfResAbbrev,CountryOfCtzAbbrev,Gender,"
            "Pace,HalfTime"
        ),
    }
    response = session.post(
        _url(year),
        data=payload,
        timeout=config.REQUEST_TIMEOUT,
        headers={"User-Agent": "BostonMarathonResearch/1.0 (private analytics)"},
    )
    response.raise_for_status()
    return response.text


def _parse_table(html: str) -> list[dict]:
    """Parse HTML results table → list of row dicts."""
    soup = BeautifulSoup(html, "lxml")

    # Try the specific class first, fall back to any table
    table = soup.find("table", {"class": "tablegrid_table"}) or soup.find("table")
    if not table:
        return []

    rows, headers = [], []
    for i, tr in enumerate(table.find_all("tr")):
        cells = [td.get_text(strip=True) for td in tr.find_all(["th", "td"])]
        if i == 0:
            headers = [h.lower().replace(" ", "_").replace("/", "_") for h in cells]
            continue
        if cells and len(cells) == len(headers):
            rows.append(dict(zip(headers, cells)))

    return rows


def scrape_year(year: int, force: bool = False) -> Path:
    """
    Scrape all pages for *year* from the modern portal.

    Args:
        year:  Race year (2021+).
        force: Re-scrape even if a local CSV already exists.

    Returns:
        Path to the saved raw CSV.
    """
    out = _output_path(year)
    if out.exists() and not force:
        log.info("[%d] Already scraped — skipping.", year)
        return out

    log.info("[%d] Starting modern portal scrape…", year)
    session = requests.Session()
    all_rows: list[dict] = []
    offset = 1

    while True:
        log.debug("[%d] Fetching page at offset %d", year, offset)
        html = _fetch_page(session, year, offset)
        page_rows = _parse_table(html)

        if not page_rows:
            log.debug("[%d] Empty page at offset %d — done.", year, offset)
            break

        all_rows.extend(page_rows)
        if len(page_rows) < PAGE_SIZE:
            break

        offset += PAGE_SIZE
        time.sleep(config.REQUEST_DELAY_SECONDS)

    df = pd.DataFrame(all_rows)
    df.insert(0, "race_year", year)
    df.to_csv(out, index=False)
    log.info("[%d] Saved %d finishers to %s", year, len(df), out)
    return out


def run(years: list[int] | None = None, force: bool = False) -> list[Path]:
    """Scrape all modern years (default: 2021–present)."""
    years = years or config.MODERN_YEARS
    results = []
    for year in years:
        path = scrape_year(year, force=force)
        results.append(path)
        time.sleep(config.REQUEST_DELAY_SECONDS)
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
