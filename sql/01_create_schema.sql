-- ============================================================
-- sql/01_create_schema.sql
-- Boston Marathon Analytics — Snowflake DDL
-- ============================================================
-- Run once to bootstrap the database, schema, and results table.
-- ============================================================

-- Create database (skip if using an existing one)
CREATE DATABASE IF NOT EXISTS BOSTON_MARATHON
    DATA_RETENTION_TIME_IN_DAYS = 7
    COMMENT = 'Boston Marathon historical results — 1897 to present';

USE DATABASE BOSTON_MARATHON;
USE SCHEMA PUBLIC;

-- ── Main results table ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS RESULTS (
    -- Identity
    RACE_YEAR               INT           NOT NULL COMMENT 'Calendar year of the race',
    ERA                     VARCHAR(10)   NOT NULL COMMENT 'Data source era: HISTORICAL | ARCHIVE | MODERN',
    BIB_NUMBER              VARCHAR(20)             COMMENT 'Bib number (null for 1897–2000)',

    -- Runner demographics
    FIRST_NAME              VARCHAR(100),
    LAST_NAME               VARCHAR(100),
    FULL_NAME               VARCHAR(200)            COMMENT 'Full formatted name from source',
    GENDER                  VARCHAR(1)              COMMENT 'M or F',
    AGE                     INT                     COMMENT 'Age on race day',
    CITY                    VARCHAR(100),
    STATE                   VARCHAR(50),
    COUNTRY_OF_RES          VARCHAR(100)            COMMENT 'Country of residence',
    COUNTRY_OF_CTZ          VARCHAR(100)            COMMENT 'Country of citizenship',

    -- Finish data
    OFFICIAL_TIME           VARCHAR(10)             COMMENT 'HH:MM:SS finish time',
    OFFICIAL_TIME_SECONDS   INT                     COMMENT 'Finish time in total seconds (for math)',
    OVERALL_RANK            INT                     COMMENT 'Overall finishing position',
    GENDER_RANK             INT                     COMMENT 'Position within gender',
    DIVISION_RANK           INT                     COMMENT 'Position within age division',
    PACE                    VARCHAR(10)             COMMENT 'Min/mile pace string',
    HALF_SPLIT              VARCHAR(10)             COMMENT 'Half-marathon split (HH:MM:SS)',

    -- Lineage
    SOURCE_FILE             VARCHAR(200)            COMMENT 'Raw CSV filename this row came from',

    -- Clustering for common query patterns
    CONSTRAINT PK_RESULTS PRIMARY KEY (RACE_YEAR, BIB_NUMBER)
        DEFERRABLE INITIALLY DEFERRED   -- allows nulls for historical rows
)
CLUSTER BY (RACE_YEAR, GENDER)
COMMENT = 'One row per finisher per year. 1897–2000 data is top-finishers only (from BAA PDF); 2001+ is all finishers.';

-- ── Convenience views ─────────────────────────────────────────

-- Champions view: overall winner per year per gender
CREATE OR REPLACE VIEW CHAMPIONS AS
    SELECT
        RACE_YEAR,
        GENDER,
        FIRST_NAME,
        LAST_NAME,
        FULL_NAME,
        COUNTRY_OF_RES,
        OFFICIAL_TIME,
        OFFICIAL_TIME_SECONDS,
        AGE
    FROM RESULTS
    WHERE OVERALL_RANK = 1
       OR (ERA = 'HISTORICAL' AND OFFICIAL_TIME_SECONDS = MIN(OFFICIAL_TIME_SECONDS)
           OVER (PARTITION BY RACE_YEAR, GENDER))
    QUALIFY ROW_NUMBER() OVER (PARTITION BY RACE_YEAR, GENDER ORDER BY OFFICIAL_TIME_SECONDS) = 1
    ORDER BY RACE_YEAR, GENDER;

-- Year summary stats
CREATE OR REPLACE VIEW YEAR_SUMMARY AS
    SELECT
        RACE_YEAR,
        ERA,
        COUNT(*)                                        AS total_finishers,
        COUNT_IF(GENDER = 'M')                          AS male_finishers,
        COUNT_IF(GENDER = 'F')                          AS female_finishers,
        AVG(OFFICIAL_TIME_SECONDS)                      AS avg_time_seconds,
        MIN(OFFICIAL_TIME_SECONDS)                      AS winning_time_seconds,
        ROUND(AVG(AGE), 1)                              AS avg_age,
        COUNT(DISTINCT COUNTRY_OF_RES)                  AS countries_represented
    FROM RESULTS
    GROUP BY RACE_YEAR, ERA
    ORDER BY RACE_YEAR;
