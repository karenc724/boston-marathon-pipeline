# Data Dictionary — `BOSTON_MARATHON.PUBLIC.RESULTS`

One row per finisher per race year.

| Column | Type | Nullable | Description | Available From |
|---|---|---|---|---|
| `RACE_YEAR` | INT | No | Calendar year of the race | 1897 |
| `ERA` | VARCHAR(10) | No | `HISTORICAL` (1897–2000), `ARCHIVE` (2001–2019), `MODERN` (2021+) | 1897 |
| `BIB_NUMBER` | VARCHAR(20) | Yes | Runner's bib number. Null for 1897–2000 historical data. | 2001 |
| `FIRST_NAME` | VARCHAR(100) | Yes | Given name | 1897 |
| `LAST_NAME` | VARCHAR(100) | Yes | Family name | 1897 |
| `FULL_NAME` | VARCHAR(200) | Yes | Full formatted name as returned by the BAA portal | 2001 |
| `GENDER` | VARCHAR(1) | Yes | `M` or `F`. Women first competed officially in 1972. | 1897 |
| `AGE` | INT | Yes | Age on race day | 2001 |
| `CITY` | VARCHAR(100) | Yes | City of residence | 2001 |
| `STATE` | VARCHAR(50) | Yes | State/province of residence | 2001 |
| `COUNTRY_OF_RES` | VARCHAR(100) | Yes | Country of residence. For 1897–2000 US states are normalised to `USA`. | 1897 |
| `COUNTRY_OF_CTZ` | VARCHAR(100) | Yes | Country of citizenship | 2001 |
| `OFFICIAL_TIME` | VARCHAR(10) | Yes | Finish time string in `H:MM:SS` or `HH:MM:SS` format | 1897 |
| `OFFICIAL_TIME_SECONDS` | INT | Yes | Finish time in total seconds. Use for arithmetic and sorting. | 1897 |
| `OVERALL_RANK` | INT | Yes | Overall finishing position across all genders | 2001 |
| `GENDER_RANK` | INT | Yes | Finishing position within gender | 2001 |
| `DIVISION_RANK` | INT | Yes | Finishing position within age division | 2001 |
| `PACE` | VARCHAR(10) | Yes | Average pace per mile (min:sec format) | 2001 |
| `HALF_SPLIT` | VARCHAR(10) | Yes | Half-marathon split time (HH:MM:SS) | 2021 |
| `SOURCE_FILE` | VARCHAR(200) | Yes | Name of the raw CSV file this row originated from | 1897 |

---

## Notes

### Historical data (1897–2000)
The BAA PDF includes only **top finishers** per year, not all participants. Early
years (1897–1905) typically list 10–15 finishers; by the 1990s the PDF covers
more. Many early records have `N/A` times.

Women were barred from official entry until **1972**. Kathrine Switzer ran
unofficially in **1967**; she would not appear in the official results for that year.

### 2020
The 2020 Boston Marathon was **cancelled** due to COVID-19. A virtual event was
held in September 2020 but is not included in this dataset.

### Name matching across years
Name-based multi-year analysis (e.g. query #7) is approximate. Common issues:
- Nicknames vs. legal names
- Hyphenated surnames
- Transliteration differences for international runners

For best results, match on `(FIRST_NAME, LAST_NAME, GENDER, COUNTRY_OF_RES)`.

### Time zones
All times are race-local (Eastern Time). No timezone conversion is needed for
finish time comparisons.
