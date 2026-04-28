"""
scraper_historical_pdf.py
─────────────────────────
Downloads and parses the BAA's official historical PDF covering
the 1897–2000 Boston Marathons.

The PDF contains rows in the format:
    YEAR  GENDER  TIME  FIRST_NAME  LAST_NAME  RESIDENCE

Output: data/raw/historical_1897_2000.csv
"""

import logging
import re
import time
from pathlib import Path

import pandas as pd
import pdfplumber
import requests
from tenacity import retry, stop_after_attempt, wait_exponential

import config

log = logging.getLogger(__name__)

PDF_LOCAL_PATH = config.DATA_RAW / "BostonMarathonHistoricalResults.pdf"
OUTPUT_CSV     = config.DATA_RAW / "historical_1897_2000.csv"


@retry(stop=stop_after_attempt(config.MAX_RETRIES),
       wait=wait_exponential(multiplier=1, min=2, max=10))
def download_pdf() -> Path:
    """Download the historical PDF if not already cached locally."""
    if PDF_LOCAL_PATH.exists():
        log.info("PDF already cached at %s — skipping download.", PDF_LOCAL_PATH)
        return PDF_LOCAL_PATH

    log.info("Downloading historical PDF from %s", config.HISTORICAL_PDF_URL)
    response = requests.get(
        config.HISTORICAL_PDF_URL,
        timeout=config.REQUEST_TIMEOUT,
        headers={"User-Agent": "BostonMarathonResearch/1.0 (private analytics)"},
    )
    response.raise_for_status()

    PDF_LOCAL_PATH.write_bytes(response.content)
    log.info("Saved PDF (%d bytes) to %s", len(response.content), PDF_LOCAL_PATH)
    return PDF_LOCAL_PATH


def _parse_time(raw: str) -> str | None:
    """Normalise time strings; return None for 'N/A' or unparseable values."""
    raw = raw.strip()
    if raw.upper() in ("N/A", "", "—", "-"):
        return None
    # Accept HH:MM:SS or H:MM:SS
    if re.match(r"^\d{1,2}:\d{2}:\d{2}$", raw):
        return raw
    return None


def parse_pdf(pdf_path: Path) -> pd.DataFrame:
    """
    Extract rows from all pages of the PDF and return a clean DataFrame.

    The PDF has inconsistent whitespace and occasional OCR artifacts from
    the page-break copyright notice, so we apply several normalisation steps.
    """
    log.info("Parsing PDF: %s", pdf_path)
    rows = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            for line in text.splitlines():
                line = line.strip()
                # Skip header, copyright notices, and blank lines
                if not line or line.startswith("YEAR") or "prohibited" in line.lower():
                    continue
                row = _parse_line(line)
                if row:
                    rows.append(row)

    df = pd.DataFrame(rows, columns=[
        "year", "gender", "official_time", "first_name", "last_name", "residence"
    ])
    log.info("Extracted %d rows from PDF.", len(df))
    return df


# Regex: YEAR  GENDER  TIME  FIRSTNAME  LASTNAME  RESIDENCE
# TIME may be N/A; RESIDENCE may be multi-word
_LINE_RE = re.compile(
    r"^(?P<year>\d{4})\s+"
    r"(?P<gender>[MFW])\s+"
    r"(?P<time>\d{1,2}:\d{2}:\d{2}|N\/A)\s+"
    r"(?P<first>.+?)\s+"
    r"(?P<last>\S+)\s+"
    r"(?P<residence>.+)$",
    re.IGNORECASE,
)

# Some early lines are compacted (no spaces), e.g. "1900M 2:55:07 James Fay Massachusetts"
_COMPACT_RE = re.compile(
    r"^(?P<year>\d{4})(?P<gender>[MFW])\s+"
    r"(?P<time>\d{1,2}:\d{2}:\d{2}|N\/A)\s+"
    r"(?P<first>.+?)\s+"
    r"(?P<last>\S+)\s+"
    r"(?P<residence>.+)$",
    re.IGNORECASE,
)


def _parse_line(line: str) -> dict | None:
    for pattern in (_LINE_RE, _COMPACT_RE):
        m = pattern.match(line)
        if m:
            return {
                "year":          int(m.group("year")),
                "gender":        m.group("gender").upper().replace("W", "F"),
                "official_time": _parse_time(m.group("time")),
                "first_name":    m.group("first").strip(),
                "last_name":     m.group("last").strip(),
                "residence":     m.group("residence").strip(),
            }
    return None


def run() -> Path:
    """Full flow: download → parse → save CSV."""
    pdf_path = download_pdf()
    df = parse_pdf(pdf_path)

    df.to_csv(OUTPUT_CSV, index=False)
    log.info("Saved historical CSV to %s (%d rows)", OUTPUT_CSV, len(df))
    return OUTPUT_CSV


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
