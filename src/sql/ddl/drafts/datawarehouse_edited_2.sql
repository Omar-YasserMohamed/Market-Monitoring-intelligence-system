-- 2.5 DIM MENU ITEM (SCD TYPE 2)
CREATE TABLE IF NOT EXISTS dim_menu_item (
    item_key INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    item_id INT NOT NULL,                   -- Source/business key
    item_name VARCHAR(100) NOT NULL,
    category VARCHAR(100) NOT NULL,
    cuisine VARCHAR(100),
    effective_from DATE NOT NULL,
    effective_to DATE DEFAULT NULL,         -- Exclusive end date; NULL = current
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    current_item_id INT GENERATED ALWAYS AS (
        CASE WHEN is_current = TRUE THEN item_id ELSE NULL END
    ) STORED,
    UNIQUE KEY uq_dim_menu_item_current (current_item_id),
    KEY idx_dim_menu_item_business_key (item_id),
    CONSTRAINT chk_dim_menu_item_dates CHECK (
        (effective_to IS NULL OR effective_to > effective_from)
        AND ((is_current = TRUE AND effective_to IS NULL)
          OR (is_current = FALSE AND effective_to IS NOT NULL))
    )
);

-- =========================================================
-- 3. GUEST CUSTOMER
-- Explicitly insert key 0 into the AUTO_INCREMENT dimension.
-- =========================================================
SET @OLD_SQL_MODE = @@SESSION.sql_mode;
SET SESSION sql_mode = CONCAT_WS(',', @@SESSION.sql_mode, 'NO_AUTO_VALUE_ON_ZERO');

INSERT IGNORE INTO dim_customer (
    customer_key,
    customer_id,
    customer_name,
    registration_date,
    effective_from,
    effective_to,
    is_current
)
VALUES (
    0,
    NULL,
    'Guest',
    NULL,
    '1900-01-01',
    NULL,
    TRUE
);

SET SESSION sql_mode = @OLD_SQL_MODE;

-- =========================================================
-- 4. FACT TABLE
-- =========================================================
CREATE TABLE IF NOT EXISTS fact_sales (
    sales_key BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,

    -- Degenerate dimensions
    order_id BIGINT NOT NULL,
    order_line_number INT NOT NULL,

    -- Dimension foreign keys
    date_key INT NOT NULL,
    time_key INT NOT NULL,
    branch_key INT NOT NULL,
    customer_key INT NOT NULL DEFAULT 0,
    item_key INT NOT NULL,

    -- Measures (unit_price is the price at transaction time)
    quantity INT NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    gross_sales_amount DECIMAL(12,2) NOT NULL,
    discount_amount DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    net_sales_amount DECIMAL(12,2) NOT NULL,

    -- Prevent duplicate order lines
    CONSTRAINT uq_fact_sales_order_line
        UNIQUE (order_id, order_line_number),

    -- Foreign keys
    CONSTRAINT fk_sales_date
        FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT fk_sales_time
        FOREIGN KEY (time_key) REFERENCES dim_time(time_key)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT fk_sales_branch
        FOREIGN KEY (branch_key) REFERENCES dim_branch(branch_key)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT fk_sales_customer
        FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT fk_sales_item
        FOREIGN KEY (item_key) REFERENCES dim_menu_item(item_key)
        ON UPDATE RESTRICT ON DELETE RESTRICT,

    -- Business rules; adapt if returns/refunds are stored in this fact.
    CONSTRAINT chk_sales_order_line CHECK (order_line_number > 0),
    CONSTRAINT chk_sales_quantity CHECK (quantity > 0),
    CONSTRAINT chk_sales_unit_price CHECK (unit_price >= 0),
    CONSTRAINT chk_sales_gross CHECK (
        gross_sales_amount = ROUND(quantity * unit_price, 2)
    ),
    CONSTRAINT chk_sales_discount CHECK (
        discount_amount >= 0 AND discount_amount <= gross_sales_amount
    ),
    CONSTRAINT chk_sales_net CHECK (
        net_sales_amount = gross_sales_amount - discount_amount
    )
) ;

-- =========================================================
-- 5. PERFORMANCE INDEXES
-- The UNIQUE index on (order_id, order_line_number) already
-- supports lookups by order_id. InnoDB also creates/uses
-- indexes for foreign keys. These composite indexes support
-- common analytical filter/grouping patterns.
-- =========================================================

-- Create each index only if it does not already exist.
SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
     WHERE TABLE_SCHEMA = DATABASE()
       AND TABLE_NAME = 'fact_sales'
       AND INDEX_NAME = 'idx_sales_date_branch') = 0,
    'CREATE INDEX idx_sales_date_branch ON fact_sales(date_key, branch_key)',
    'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
     WHERE TABLE_SCHEMA = DATABASE()
       AND TABLE_NAME = 'fact_sales'
       AND INDEX_NAME = 'idx_sales_item_date') = 0,
    'CREATE INDEX idx_sales_item_date ON fact_sales(item_key, date_key)',
    'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
     WHERE TABLE_SCHEMA = DATABASE()
       AND TABLE_NAME = 'fact_sales'
       AND INDEX_NAME = 'idx_sales_customer_date') = 0,
    'CREATE INDEX idx_sales_customer_date ON fact_sales(customer_key, date_key)',
    'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- =========================================================
-- 6. VALIDATION QUERIES
-- =========================================================
SHOW TABLES;

DESCRIBE dim_date;
DESCRIBE dim_time;
DESCRIBE dim_branch;
DESCRIBE dim_customer;
DESCRIBE dim_menu_item;
DESCRIBE fact_sales;

SELECT *
FROM dim_customer
WHERE customer_key = 0;

SHOW INDEX FROM fact_sales;

SELECT
    TABLE_NAME,
    COLUMN_NAME,
    CONSTRAINT_NAME,
    REFERENCED_TABLE_NAME,
    REFERENCED_COLUMN_NAME
FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = DATABASE()
  AND REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY TABLE_NAME, CONSTRAINT_NAME;

-- =========================================================
-- END OF SCHEMA SCRIPT
-- =========================================================