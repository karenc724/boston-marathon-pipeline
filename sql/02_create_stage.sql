-- ============================================================
-- sql/02_create_stage.sql
-- Creates the internal named stage used by the Python loader.
-- ============================================================

USE DATABASE BOSTON_MARATHON;
USE SCHEMA PUBLIC;

-- Internal stage with CSV file format
CREATE STAGE IF NOT EXISTS BOSTON_MARATHON_STAGE
    FILE_FORMAT = (
        TYPE = CSV
        FIELD_OPTIONALLY_ENCLOSED_BY = '"'
        SKIP_HEADER = 1
        NULL_IF = ('', 'None', 'NULL')
        EMPTY_FIELD_AS_NULL = TRUE
        COMPRESSION = GZIP
    )
    COMMENT = 'Internal stage for Boston Marathon ETL pipeline';

-- List current contents (useful for debugging)
-- LIST @BOSTON_MARATHON_STAGE;
