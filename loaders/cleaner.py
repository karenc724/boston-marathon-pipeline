"""
cleaner.py — normalises all raw CSVs into one unified processed CSV.
"""

import logging
from pathlib import Path
import pandas as pd
import config

log = logging.getLogger(__name__)
OUTPUT_CSV = config.DATA_PROCESSED / "boston_marathon_results.csv"

HISTORICAL_RENAME = {
    "year": "race_year", "gender": "gender", "official_time": "official_time",
    "first_name": "first_name", "last_name": "last_name", "residence": "country_of_res",
}

ARCHIVE_RENAME = {
    "race_year": "race_year", "bib_no.": "bib_number", "name": "full_name",
    "age": "age", "m/f": "gender", "city": "city", "state": "state",
    "country": "country_of_res", "citizen": "country_of_ctz",
    "official_time": "official_time", "overall": "overall_rank",
    "gender_place": "gender_rank", "division_place": "division_rank", "pace": "pace",
}

MODERN_RENAME = {
    "race_year": "race_year", "fullbibnumber": "bib_number", "officialtime": "official_time",
    "overallrank": "overall_rank", "genderrank": "gender_rank", "divisionrank": "division_rank",
    "formattedsortname": "full_name", "ageonraceday": "age", "city": "city",
    "stateabbrev": "state", "countryofresabbrev": "country_of_res",
    "countryofctzabbrev": "country_of_ctz", "gender": "gender", "pace": "pace",
    "halftime": "half_split",
}

CANONICAL_COLS = [
    "race_year", "era", "bib_number", "first_name", "last_name", "full_name",
    "gender", "age", "city", "state", "country_of_res", "country_of_ctz",
    "official_time", "official_time_seconds", "overall_rank", "gender_rank",
    "division_rank", "pace", "half_split", "source_file",
]


def time_to_seconds(t):
    import re
    if not t or pd.isna(t):
        return None
    t = str(t).strip()
    m = re.match(r"^(\d{1,2}):(\d{2}):(\d{2})$", t)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    return None


def _load_historical():
    path = config.DATA_RAW / "historical_1897_2000.csv"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path, dtype=str)
    df.rename(columns=HISTORICAL_RENAME, inplace=True)
    df["era"] = "HISTORICAL"
    df["source_file"] = path.name
    usa_states = {
        "Alabama","Alaska","Arizona","Arkansas","California","Colorado","Connecticut",
        "Delaware","Florida","Georgia","Hawaii","Idaho","Illinois","Indiana","Iowa",
        "Kansas","Kentucky","Louisiana","Maine","Maryland","Massachusetts","Michigan",
        "Minnesota","Mississippi","Missouri","Montana","Nebraska","Nevada",
        "New Hampshire","New Jersey","New Mexico","New York","North Carolina",
        "North Dakota","Ohio","Oklahoma","Oregon","Pennsylvania","Rhode Island",
        "South Carolina","South Dakota","Tennessee","Texas","Utah","Vermont",
        "Virginia","Washington","West Virginia","Wisconsin","Wyoming","USA",
    }
    df["country_of_res"] = df["country_of_res"].apply(
        lambda r: "USA" if str(r).strip() in usa_states else str(r).strip()
    )
    return df


def _load_era(pattern, rename_map, era):
    files = sorted(config.DATA_RAW.glob(pattern))
    if not files:
        return pd.DataFrame()
    frames = []
    for f in files:
        df = pd.read_csv(f, dtype=str)
        df.columns = [c.lower().strip() for c in df.columns]
        rename_lower = {k.lower(): v for k, v in rename_map.items()}
        df.rename(columns=rename_lower, inplace=True)
        df["era"] = era
        df["source_file"] = f.name
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _split_full_name(df):
    mask = df["full_name"].notna() & df["first_name"].isna()
    if mask.any():
        parts = df.loc[mask, "full_name"].str.strip().str.split(r"\s+", n=1, expand=True)
        df.loc[mask, "last_name"] = parts.get(0, "")
        df.loc[mask, "first_name"] = parts.get(1, "")
    return df


def _normalise_gender(g):
    if pd.isna(g):
        return None
    g = str(g).strip().upper()
    if g in ("M", "MALE"):
        return "M"
    if g in ("F", "W", "FEMALE", "WOMAN"):
        return "F"
    return None


def clean():
    log.info("Loading raw data...")
    historical = _load_historical()
    archive = _load_era("archive_*.csv", ARCHIVE_RENAME, "ARCHIVE")
    modern = _load_era("modern_*.csv", MODERN_RENAME, "MODERN")

    frames = [f for f in [historical, archive, modern] if not f.empty]
    if not frames:
        raise RuntimeError("No raw data found.")

    df = pd.concat(frames, ignore_index=True)
    log.info("Combined raw rows: %d", len(df))

    df = _split_full_name(df)
    df["gender"] = df["gender"].apply(_normalise_gender)

    # Use nullable float — safe with NaNs, no astype needed
    for col in ["race_year", "age", "overall_rank", "gender_rank", "division_rank"]:
        df[col] = pd.to_numeric(df.get(col), errors="coerce")

    df["official_time_seconds"] = df["official_time"].apply(time_to_seconds)

    for col in ["first_name", "last_name", "city", "state"]:
        if col in df.columns:
            df[col] = df[col].str.strip().str.title()

    for col in CANONICAL_COLS:
        if col not in df.columns:
            df[col] = None

    df = df[CANONICAL_COLS]

    before = len(df)
    mask_bib = df["bib_number"].notna()
    df_bib = df[mask_bib].drop_duplicates(subset=["race_year", "bib_number"], keep="first")
    df_nobib = df[~mask_bib]
    df = pd.concat([df_bib, df_nobib], ignore_index=True)
    log.info("Deduplication: %d → %d rows", before, len(df))

    # Derive race_year from source_file where null (archive era)
    mask = df["race_year"].isnull() & df["source_file"].str.startswith("archive_")
    df.loc[mask, "race_year"] = pd.to_numeric(df.loc[mask, "source_file"].str.extract(r"(\d{4})")[0])   

    df.sort_values(["race_year", "overall_rank", "official_time_seconds"],
                   na_position="last", inplace=True)
    df.reset_index(drop=True, inplace=True)

    df.to_csv(OUTPUT_CSV, index=False)
    log.info("Saved cleaned data to %s (%d rows)", OUTPUT_CSV, len(df))
    return OUTPUT_CSV


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    clean()