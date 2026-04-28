"""
scraper_weather_openmeteo.py
─────────────────────────────
Fetches race-day weather for all Boston Marathons 1940-2018
using the Open-Meteo historical weather API (no API key required).

For each race year, pulls hourly data for race hours (8am-2pm)
and averages into a single race-day record.

Fields captured:
  temp_avg_f, temp_max_f, temp_min_f
  humidity_avg_pct
  dew_point_avg_f
  precip_total_in
  wind_speed_avg_mph, wind_speed_max_mph
  wbgt_f (calculated from temp + humidity)
  conditions

Output: data/processed/race_day_weather_v2.csv
"""

import time
import logging
from datetime import date, timedelta
from pathlib import Path
import math

import requests
import pandas as pd

log = logging.getLogger(__name__)

API_URL = "https://archive-api.open-meteo.com/v1/archive"

# Boston coordinates
LAT = 42.3601
LON = -71.0589

OUTPUT_CSV = Path("data/processed/race_day_weather_v2.csv")
OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)

# Race hours to average (8am start, most runners finish by 2pm)
RACE_HOURS = {"08", "09", "10", "11", "12", "13", "14"}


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


def calculate_wbgt(temp_f: float, humidity_pct: float) -> float:
    """
    Calculate simplified WBGT from temperature and relative humidity.
    Uses the Steadman (1984) approximation.
    Returns WBGT in Fahrenheit.
    """
    temp_c = (temp_f - 32) * 5/9
    # Saturation vapor pressure (hPa)
    e_sat = 6.105 * math.exp(25.27 * temp_c / (237.3 + temp_c))
    # Actual vapor pressure
    e_act = e_sat * (humidity_pct / 100)
    # WBGT in Celsius
    wbgt_c = 0.567 * temp_c + 0.393 * e_act + 3.94
    # Convert to Fahrenheit
    return round(wbgt_c * 9/5 + 32, 1)


def get_conditions(temp_f: float, precip_in: float, humidity_pct: float) -> str:
    if precip_in and precip_in > 0.05:
        return "Rain"
    elif temp_f < 45:
        return "Cold/Clear"
    elif temp_f >= 65:
        return "Warm/Clear"
    else:
        return "Clear"


def fetch_year(race_date: date) -> dict:
    """Fetch hourly weather for race day and average race hours."""
    params = {
        "latitude":           LAT,
        "longitude":          LON,
        "start_date":         race_date.isoformat(),
        "end_date":           race_date.isoformat(),
        "hourly":             "temperature_2m,relative_humidity_2m,dew_point_2m,precipitation,wind_speed_10m",
        "temperature_unit":   "fahrenheit",
        "wind_speed_unit":    "mph",
        "precipitation_unit": "inch",
        "timezone":           "America/New_York",
    }
    try:
        r = requests.get(API_URL, params=params, timeout=30)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log.warning("API error for %s: %s", race_date, e)
        return {}


def parse_year(data: dict, race_date: date, year: int) -> dict:
    """Extract and average race-hour observations."""
    if not data or "hourly" not in data:
        return {
            "race_year": year, "race_date": race_date.isoformat(),
            "conditions": "Unknown", "data_source": "open-meteo"
        }

    hourly = data["hourly"]
    times  = hourly["time"]
    temps  = hourly["temperature_2m"]
    humid  = hourly["relative_humidity_2m"]
    dew    = hourly["dew_point_2m"]
    precip = hourly["precipitation"]
    wind   = hourly["wind_speed_10m"]

    # Filter to race hours
    race_idx = [i for i, t in enumerate(times) if t[11:13] in RACE_HOURS]

    def avg(lst):
        vals = [lst[i] for i in race_idx if lst[i] is not None]
        return round(sum(vals) / len(vals), 1) if vals else None

    def total(lst):
        vals = [lst[i] for i in race_idx if lst[i] is not None]
        return round(sum(vals), 3) if vals else None

    def mx(lst):
        vals = [lst[i] for i in race_idx if lst[i] is not None]
        return round(max(vals), 1) if vals else None

    def mn(lst):
        vals = [lst[i] for i in race_idx if lst[i] is not None]
        return round(min(vals), 1) if vals else None

    temp_avg  = avg(temps)
    temp_max  = mx(temps)
    temp_min  = mn(temps)
    hum_avg   = avg(humid)
    dew_avg   = avg(dew)
    prcp      = total(precip)
    wind_avg  = avg(wind)
    wind_max  = mx(wind)

    wbgt = calculate_wbgt(temp_avg, hum_avg) if temp_avg and hum_avg else None
    cond = get_conditions(temp_avg, prcp, hum_avg) if temp_avg else "Unknown"

    return {
        "race_year":        year,
        "race_date":        race_date.isoformat(),
        "temp_avg_f":       temp_avg,
        "temp_max_f":       temp_max,
        "temp_min_f":       temp_min,
        "humidity_avg_pct": hum_avg,
        "dew_point_avg_f":  dew_avg,
        "precip_total_in":  prcp,
        "wind_avg_mph":     wind_avg,
        "wind_max_mph":     wind_max,
        "wbgt_f":           wbgt,
        "conditions":       cond,
        "data_source":      "open-meteo",
    }


def run():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")

    rows = []
    # Open-Meteo goes back to 1940
    for year in range(1940, 2019):
        race_date = get_race_date(year)

        if race_date is None:
            log.info("[%d] Cancelled — skipping", year)
            rows.append({"race_year": year, "race_date": None,
                         "conditions": "Cancelled", "data_source": "open-meteo"})
            continue

        log.info("[%d] Fetching %s...", year, race_date)
        data = fetch_year(race_date)
        row  = parse_year(data, race_date, year)
        rows.append(row)
        time.sleep(0.3)

    df = pd.DataFrame(rows)
    df.to_csv(OUTPUT_CSV, index=False)

    known = df["wbgt_f"].notna().sum()
    log.info("Done! %d rows, %d with WBGT → %s", len(df), known, OUTPUT_CSV)
    return OUTPUT_CSV


if __name__ == "__main__":
    run()
