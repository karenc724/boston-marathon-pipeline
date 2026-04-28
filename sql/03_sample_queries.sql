-- ============================================================
-- sql/03_sample_queries.sql
-- Example analytics queries for the Boston Marathon dataset
-- ============================================================

USE DATABASE BOSTON_MARATHON;
USE SCHEMA PUBLIC;

-- ── 1. All-time winning times per year (both genders) ────────
SELECT
    RACE_YEAR,
    GENDER,
    FULL_NAME,
    COUNTRY_OF_RES,
    OFFICIAL_TIME,
    OFFICIAL_TIME_SECONDS
FROM CHAMPIONS
ORDER BY RACE_YEAR, GENDER;


-- ── 2. Course record progression (men) ──────────────────────
SELECT
    RACE_YEAR,
    FULL_NAME,
    COUNTRY_OF_RES,
    OFFICIAL_TIME,
    OFFICIAL_TIME_SECONDS,
    LAG(OFFICIAL_TIME_SECONDS) OVER (ORDER BY RACE_YEAR) AS prev_record_seconds,
    OFFICIAL_TIME_SECONDS - LAG(OFFICIAL_TIME_SECONDS) OVER (ORDER BY RACE_YEAR) AS delta_seconds
FROM CHAMPIONS
WHERE GENDER = 'M'
  AND OFFICIAL_TIME_SECONDS = MIN(OFFICIAL_TIME_SECONDS)
      OVER (ORDER BY RACE_YEAR ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
ORDER BY RACE_YEAR;


-- ── 3. Total finishers & gender split by year ────────────────
SELECT *
FROM YEAR_SUMMARY
ORDER BY RACE_YEAR;


-- ── 4. Average finish time by age group (recent decade) ──────
SELECT
    FLOOR(AGE / 5) * 5                          AS age_bucket_start,
    FLOOR(AGE / 5) * 5 + 4                      AS age_bucket_end,
    GENDER,
    COUNT(*)                                     AS finishers,
    AVG(OFFICIAL_TIME_SECONDS)                   AS avg_seconds,
    TO_TIME(AVG(OFFICIAL_TIME_SECONDS)::INT)     AS avg_time_formatted
FROM RESULTS
WHERE RACE_YEAR >= 2015
  AND AGE IS NOT NULL
  AND OFFICIAL_TIME_SECONDS IS NOT NULL
GROUP BY 1, 2, 3
ORDER BY GENDER, age_bucket_start;


-- ── 5. Top 10 countries by total finishers (modern era) ──────
SELECT
    COUNTRY_OF_RES,
    COUNT(*)     AS total_finishers,
    COUNT_IF(GENDER = 'M') AS male,
    COUNT_IF(GENDER = 'F') AS female,
    ROUND(AVG(OFFICIAL_TIME_SECONDS) / 60, 1) AS avg_finish_minutes
FROM RESULTS
WHERE ERA IN ('ARCHIVE', 'MODERN')
  AND COUNTRY_OF_RES IS NOT NULL
GROUP BY 1
ORDER BY 2 DESC
LIMIT 10;


-- ── 6. Year-over-year finishing time percentiles ─────────────
SELECT
    RACE_YEAR,
    GENDER,
    PERCENTILE_CONT(0.10) WITHIN GROUP (ORDER BY OFFICIAL_TIME_SECONDS) AS p10_seconds,
    PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY OFFICIAL_TIME_SECONDS) AS p25_seconds,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY OFFICIAL_TIME_SECONDS) AS median_seconds,
    PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY OFFICIAL_TIME_SECONDS) AS p75_seconds,
    PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY OFFICIAL_TIME_SECONDS) AS p90_seconds
FROM RESULTS
WHERE ERA IN ('ARCHIVE', 'MODERN')
  AND OFFICIAL_TIME_SECONDS IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2;


-- ── 7. Runners who have finished multiple times ───────────────
-- (requires name matching — not exact, but a useful approximation)
SELECT
    UPPER(TRIM(FIRST_NAME || ' ' || LAST_NAME)) AS runner_name,
    COUNTRY_OF_RES,
    COUNT(DISTINCT RACE_YEAR)                    AS years_finished,
    ARRAY_AGG(RACE_YEAR) WITHIN GROUP (ORDER BY RACE_YEAR) AS years,
    MIN(OFFICIAL_TIME_SECONDS)                   AS best_time_seconds,
    AVG(OFFICIAL_TIME_SECONDS)                   AS avg_time_seconds
FROM RESULTS
WHERE FIRST_NAME IS NOT NULL AND LAST_NAME IS NOT NULL
GROUP BY 1, 2
HAVING COUNT(DISTINCT RACE_YEAR) >= 5
ORDER BY years_finished DESC, best_time_seconds;


-- ── 8. Half-marathon split efficiency (2021+) ────────────────
-- Measures positive/negative split behaviour
SELECT
    RACE_YEAR,
    GENDER,
    BIB_NUMBER,
    OFFICIAL_TIME_SECONDS,
    -- Convert half split to seconds
    (SPLIT_PART(HALF_SPLIT,':',1)::INT * 3600
     + SPLIT_PART(HALF_SPLIT,':',2)::INT * 60
     + SPLIT_PART(HALF_SPLIT,':',3)::INT)        AS half_seconds,
    OFFICIAL_TIME_SECONDS - 2 * (
        SPLIT_PART(HALF_SPLIT,':',1)::INT * 3600
        + SPLIT_PART(HALF_SPLIT,':',2)::INT * 60
        + SPLIT_PART(HALF_SPLIT,':',3)::INT
    )                                             AS second_half_delta_seconds,
    CASE
        WHEN OFFICIAL_TIME_SECONDS < 2 * half_seconds THEN 'Negative Split'
        WHEN OFFICIAL_TIME_SECONDS > 2 * half_seconds THEN 'Positive Split'
        ELSE 'Even Split'
    END                                           AS split_type
FROM RESULTS
WHERE ERA = 'MODERN'
  AND HALF_SPLIT IS NOT NULL
  AND HALF_SPLIT != ''
  AND OFFICIAL_TIME_SECONDS IS NOT NULL
ORDER BY RACE_YEAR, OVERALL_RANK;
