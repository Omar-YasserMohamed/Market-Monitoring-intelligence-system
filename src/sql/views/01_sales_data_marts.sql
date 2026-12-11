USE restaurant_dwh;

-- Sales overview has one row for the whole restaurant chain.
CREATE OR REPLACE VIEW vw_sales_overview AS
SELECT
    COUNT(DISTINCT order_id) AS total_orders,
    SUM(quantity) AS total_items_sold,
    SUM(gross_sales_amount) AS gross_sales,
    SUM(discount_amount) AS total_discounts,
    SUM(net_sales_amount) AS net_sales,
    ROUND(SUM(net_sales_amount) / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS average_order_value,
    ROUND(SUM(net_sales_amount) / NULLIF(SUM(quantity), 0), 2) AS average_net_sales_per_item,
    ROUND(SUM(discount_amount) / NULLIF(SUM(gross_sales_amount), 0) * 100, 2) AS discount_rate
FROM fact_sales_order_item;

-- Monthly sales use the calendar fields that the date dimension actually has.
CREATE OR REPLACE VIEW vw_monthly_sales AS
SELECT
    d.calendar_year,
    d.quarter_number,
    d.month_number,
    d.month_name,
    SUM(f.gross_sales_amount) AS gross_sales,
    SUM(f.discount_amount) AS discounts,
    SUM(f.net_sales_amount) AS net_sales,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity) AS items_sold
FROM fact_sales_order_item f
JOIN dim_date d ON f.order_date_key = d.date_key
GROUP BY d.calendar_year, d.quarter_number, d.month_number, d.month_name;

CREATE OR REPLACE VIEW vw_branch_sales AS
SELECT
    b.branch_id,
    b.branch_name,
    b.city,
    SUM(f.net_sales_amount) AS net_sales,
    SUM(f.gross_sales_amount) AS gross_sales,
    SUM(f.discount_amount) AS discounts,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity) AS items_sold,
    ROUND(SUM(f.net_sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS average_order_value
FROM fact_sales_order_item f
JOIN dim_branch b ON f.branch_key = b.branch_key
GROUP BY b.branch_id, b.branch_name, b.city;

CREATE OR REPLACE VIEW vw_product_sales AS
SELECT
    m.item_id,
    m.item_name,
    m.category,
    m.cuisine,
    SUM(f.quantity) AS total_quantity_sold,
    SUM(f.net_sales_amount) AS net_sales,
    SUM(f.gross_sales_amount) AS gross_sales,
    SUM(f.discount_amount) AS discounts,
    COUNT(DISTINCT f.order_id) AS total_orders
FROM fact_sales_order_item f
JOIN dim_food_menu m ON f.food_item_key = m.food_item_key
GROUP BY m.item_id, m.item_name, m.category, m.cuisine;

CREATE OR REPLACE VIEW vw_category_sales AS
SELECT
    m.category,
    SUM(f.quantity) AS items_sold,
    SUM(f.net_sales_amount) AS net_sales,
    COUNT(DISTINCT f.order_id) AS total_orders
FROM fact_sales_order_item f
JOIN dim_food_menu m ON f.food_item_key = m.food_item_key
GROUP BY m.category;

CREATE OR REPLACE VIEW vw_day_period_sales AS
SELECT
    t.day_period,
    SUM(f.net_sales_amount) AS net_sales,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity) AS items_sold
FROM fact_sales_order_item f
JOIN dim_time t ON f.order_time_key = t.time_key
GROUP BY t.day_period;

CREATE OR REPLACE VIEW vw_daily_sales AS
SELECT
    d.full_date,
    d.day_name,
    d.month_name,
    d.calendar_year,
    SUM(f.net_sales_amount) AS net_sales,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity) AS items_sold
FROM fact_sales_order_item f
JOIN dim_date d ON f.order_date_key = d.date_key
GROUP BY d.full_date, d.day_name, d.month_name, d.calendar_year;

CREATE OR REPLACE VIEW vw_customer_sales AS
SELECT
    c.customer_id,
    c.customer_name,
    SUM(f.net_sales_amount) AS total_spending,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity) AS total_items,
    ROUND(SUM(f.net_sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS average_order_value
FROM fact_sales_order_item f
JOIN dim_customer c ON f.customer_key = c.customer_key
WHERE f.customer_key IS NOT NULL
GROUP BY c.customer_id, c.customer_name;

CREATE OR REPLACE VIEW vw_customer_type_sales AS
SELECT
    CASE WHEN f.customer_key IS NULL THEN 'Guest' ELSE 'Registered' END AS customer_type,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.net_sales_amount) AS net_sales,
    SUM(f.quantity) AS items_sold
FROM fact_sales_order_item f
GROUP BY CASE WHEN f.customer_key IS NULL THEN 'Guest' ELSE 'Registered' END;

CREATE OR REPLACE VIEW vw_sales_heatmap AS
SELECT
    d.day_name,
    DAYOFWEEK(d.full_date) AS day_number,
    t.hour_number AS hour,
    SUM(f.net_sales_amount) AS net_sales,
    COUNT(DISTINCT f.order_id) AS total_orders
FROM fact_sales_order_item f
JOIN dim_date d ON f.order_date_key = d.date_key
JOIN dim_time t ON f.order_time_key = t.time_key
GROUP BY d.day_name, DAYOFWEEK(d.full_date), t.hour_number;
