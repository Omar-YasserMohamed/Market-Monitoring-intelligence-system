
-- RESTAURANT CHAIN DATA WAREHOUSE
-- Star Schema: Sales Fact
-- Grain: One row per menu item per customer order line
-- Database: MySQL 8.0.16+
-- IMPORTANT:
-- 1) This script creates missing objects; it does NOT migrate
--    or alter tables that already exist.
-- 2) Back up an existing database before changing its schema.
-- 3) SCD Type 2 is supported by the dimension columns and
--    current-row uniqueness rules; ETL must implement the
--    version-closing and new-version insertion logic.
-- =========================================================
-- 1. DATABASE
CREATE DATABASE datawarehouse;
USE datawarehouse;

-- =========================================================
-- 2. DIMENSION TABLES
-- =========================================================

-- 2.1 DIM DATE
CREATE TABLE IF NOT EXISTS dim_date (
    date_key INT NOT NULL PRIMARY KEY,       -- Recommended: YYYYMMDD
    full_date DATE NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    quarter TINYINT NOT NULL,
    year SMALLINT NOT NULL,
    UNIQUE KEY uq_dim_date_full_date (full_date),
    CONSTRAINT chk_dim_date_quarter CHECK (quarter BETWEEN 1 AND 4)
) ;

-- 2.2 DIM TIME
CREATE TABLE IF NOT EXISTS dim_time (
    time_key INT NOT NULL PRIMARY KEY,       -- Recommended: HHMMSS
    full_time TIME NOT NULL,
    hour TINYINT NOT NULL,
    minute TINYINT NOT NULL,
    day_period VARCHAR(20) NOT NULL,
    UNIQUE KEY uq_dim_time_full_time (full_time),
    CONSTRAINT chk_dim_time_hour CHECK (hour BETWEEN 0 AND 23),
    CONSTRAINT chk_dim_time_minute CHECK (minute BETWEEN 0 AND 59),
    CONSTRAINT chk_dim_time_day_period
        CHECK (day_period IN ('Morning', 'Afternoon', 'Evening', 'Night'))
);

-- 2.3 DIM BRANCH (SCD TYPE 2)
CREATE TABLE IF NOT EXISTS dim_branch (
    branch_key INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    branch_id INT NOT NULL,                 -- Source/business key
    branch_name VARCHAR(100) NOT NULL,
    city VARCHAR(100) NOT NULL,
    region VARCHAR(100),
    effective_from DATE NOT NULL,
    effective_to DATE DEFAULT NULL,         -- Exclusive end date; NULL = current
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    current_branch_id INT GENERATED ALWAYS AS (
        CASE WHEN is_current = TRUE THEN branch_id ELSE NULL END
    ) STORED,
    UNIQUE KEY uq_dim_branch_current (current_branch_id),
    KEY idx_dim_branch_business_key (branch_id),
    CONSTRAINT chk_dim_branch_dates CHECK (
        (effective_to IS NULL OR effective_to > effective_from)
        AND ((is_current = TRUE AND effective_to IS NULL)
          OR (is_current = FALSE AND effective_to IS NOT NULL))
    )
);

-- 2.4 DIM CUSTOMER (SCD TYPE 2)
-- customer_key = 0 is reserved for Guest / unknown customer.
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    customer_id INT DEFAULT NULL,            -- Source/business key; NULL for Guest
    customer_name VARCHAR(100) NOT NULL,
    registration_date DATE DEFAULT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE DEFAULT NULL,          -- Exclusive end date; NULL = current
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    current_customer_id INT GENERATED ALWAYS AS (
        CASE
            WHEN is_current = TRUE AND customer_id IS NOT NULL
            THEN customer_id
            ELSE NULL
        END
    ) STORED,
    UNIQUE KEY uq_dim_customer_current (current_customer_id),
    KEY idx_dim_customer_business_key (customer_id),
    CONSTRAINT chk_dim_customer_dates CHECK (
        (effective_to IS NULL OR effective_to > effective_from)
        AND ((is_current = TRUE AND effective_to IS NULL)
          OR (is_current = FALSE AND effective_to IS NOT NULL))
    )
) ;