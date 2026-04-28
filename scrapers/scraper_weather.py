"""
scraper_weather.py  (v2 — April 2026)
──────────────────────────────────────
Builds race-day weather for all Boston Marathons 1897-2018.

Uses NOAA's free Access Data Service (no token required):
  https://www.ncei.noaa.gov/access/services/data/v1

Stations:
  - Boston Logan Airport (USW00014739) — 1936-2018
  - Blue Hill Observatory (USC00190736) — 1897-1935

Output: data/processed/race_day_weather.csv
"""

import time
import logging
import io
from datetime import date, timedelta
from pathlib import Path

import requests
import pandas as pd

log = logging.getLogger(__name__)

NOAA_API      = "https://www.ncei.noaa.gov/access/services/data/v1"
STATION_LOGAN    = "USW00014739"
STATION_BLUEHILL = "USC00190736"

OUTPUT_CSV = Path("data/processed/race_day_weather.csv")
OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)


def get_race_date(year: int):
    if year == 1918:
        return None
    if year < 1969:
        d = date(year, 4, 19)
        return date(year, 4, 20) if d.weekday() == 6 else d
    else:
        d = date(year, 4, 1)
        days_to_monday = (7 - d.weekday()) % 7
        first_monday = d + timedelta(days=days_to_monday)
        return first_monday + timedelta(weeks=2)


def fetch_weather(race_date: date, station: str) -> dict:
    """Fetch daily summary from NOAA Access Data Service (no token needed)."""
    params = {
        "dataset":    "daily-summaries",
        "stations":   station,
        "startDate":  race_date.isoformat(),
        "endDate":    race_date.isoformat(),
        "dataTypes":  "TMAX,TMIN,TAVG,PRCP,AWND,ADPT,WT01,WT03,WT04",
        "format":     "csv",
        "units":      "standard",
        "includeAttributes": "false",
    }
    try:
        r = requests.get(NOAA_API, params=params, timeout=30)
        r.raise_for_status()
        if not r.text.strip() or "No data" in r.text:
            return {}
        df = pd.read_csv(io.StringIO(r.text))
        if df.empty:
            return {}
        return df.iloc[0].to_dict()
    except Exception as e:
        log.warning("Fetch failed for %s: %s", race_date, e)
        return {}


def parse_row(raw: dict, race_date: date, year: int, station: str) -> dict:
    def get(key):
        v = raw.get(key)
        try:
            return float(v) / 10 if v not in (None, "", "nan") else None
        except:
            return None
    tmax = get("TMAX")
    tmin = get("TMIN")
    tmax = round(tmax * 9/5 + 32, 1) if tmax is not None else None
    tmin = round(tmin * 9/5 + 32, 1) if tmin is not None else None
    tavg_raw = get("TAVG")
    tavg = round(tavg_raw * 9/5 + 32, 1) if tavg_raw is not None else (
    round((tmax + tmin) / 2, 1) if tmax and tmin else None)
    
    prcp = get("PRCP")
    awnd = get("AWND")
    adpt = get("ADPT")
    adpt_f = round(adpt * 9/5 + 32, 1) if adpt is not None else None
    rain = str(raw.get("WT01", "")).strip() == "1"
    snow = str(raw.get("WT03", "")).strip() == "1" or str(raw.get("WT04", "")).strip() == "1"

    if not raw:
        conditions = "Unknown"
    elif snow:
        conditions = "Snow"
    elif rain:
        conditions = "Rain"
    elif tmax and tmax >= 65:
        conditions = "Warm/Clear"
    elif tmax and tmax < 45:
        conditions = "Cold/Clear"
    else:
        conditions = "Clear"

    return {
        "race_year":      year,
        "race_date":      race_date.isoformat() if race_date else None,
        "tmax_f":         tmax,
        "tmin_f":         tmin,
        "tavg_f":         tavg,
        "precip_in":      prcp,
        "wind_speed_mph": awnd,
        "dew_point_f": adpt_f,
        "conditions":     conditions,
        "source_station": station,
    }


def run():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    rows = []
    for year in range(1897, 2019):
        race_date = get_race_date(year)
        if race_date is None:
            log.info("[%d] Cancelled", year)
            rows.append({"race_year": year, "race_date": None,
                         "conditions": "Cancelled", "source_station": ""})
            continue

        station = STATION_LOGAN if year >= 1936 else STATION_BLUEHILL
        log.info("[%d] %s → station %s", year, race_date, station)
        raw = fetch_weather(race_date, station)
        rows.append(parse_row(raw, race_date, year, station))
        time.sleep(0.5)

    df = pd.DataFrame(rows)
    df.to_csv(OUTPUT_CSV, index=False)
    log.info("Done! %d rows → %s", len(df), OUTPUT_CSV)

    # Quick summary
    known = df[df["tmax_f"].notna()]
    log.info("Years with temperature data: %d / %d", len(known), len(df))
    return OUTPUT_CSV


if __name__ == "__main__":
    run()
