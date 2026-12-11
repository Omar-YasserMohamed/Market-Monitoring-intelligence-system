# Project Plan (2-Person Batch Architecture)
**Project:** Restaurant Chain Monitoring & Analytics Platform  
**Architecture:** Batch Medallion Lakehouse (`Bronze -> Silver -> Gold`) + Dimensional Star Schema + BI  
**Team Size:** 2 Members (Streaming/Kafka removed)

---

## 1. Architecture Overview (Batch-Only)

```text
[25 Source CSVs (data/)]
        │
        ▼  (Person 1: Batch Ingestion)
[Bronze Layer: Raw Unmutated Data (data/bronze/)]
        │
        ▼  (Person 1: Spark Cleaning, Typing & Deduplication)
[Silver Layer: Clean Snappy-Parquet (data/silver/)]
        │
        ▼  (Person 1: Spark Business Aggregations & KPIs)
[Gold Layer: Analytical Tables (data/gold/)]
        │
        ▼  (Person 2: Idempotent Loader)
[PostgreSQL Star Schema & Data Marts]
        │
        ▼  (Person 2: Orchestration + Dashboards)
[Airflow DAGs + Metabase / Power BI Dashboards]
```

*(Note: Apache Kafka and live streaming simulators are removed from scope. All 25 datasets from `data/sample_manifest.csv` are processed in batch.)*

---

## 2. Team Roles & Responsibilities (2-Person Split)

### Person 1: Omar — Data Ingestion, Lakehouse & Spark ETL Engineer
* **Git Branch:** `feature/lakehouse-etl`
* **Domain:** `Source CSVs -> Bronze -> Silver -> Gold`
* **Deliverables:**
  1. **Bronze Ingestion (`src/etl/ingest_bronze.py`)**:
     * Ingest all 25 CSV datasets (`data/*.csv`) into `data/bronze/` preserving raw data with ingestion metadata/date partitioning.
  2. **Silver Transformation (`src/spark_jobs/bronze_to_silver/`)**:
     * Enforce strict schemas and data types across all 25 tables.
     * Parse datetime columns (`order_datetime`, `status_datetime`, `dispatched_at`, `received_at`, etc.).
     * Deduplicate primary keys (`order_id`, `order_item_id`, `request_id`, etc.) and handle nulls/invalid values.
     * Output clean **Snappy-Parquet** datasets to `data/silver/`.
  3. **Gold Business Aggregations (`src/spark_jobs/silver_to_gold/`)**:
     * **Sales & Branch KPIs:** Total orders, revenue, AOV, peak ordering hours/days, top/bottom menu items per branch.
     * **Order Lifecycle Durations:** Calculate Acceptance Time (`Accepted - Placed`), Prep Time (`Ready - Accepted`), Driver Waiting Time (`PickedUp - Ready`), Delivery Time (`Delivered - PickedUp`), and Total Fulfillment Time.
     * **Replenishment & Nearest-First Allocation:** Fulfillment rate, unfulfilled quantities, warehouse allocation efficiency by distance, consolidation/shipment durations.
     * **Inventory & Procurement:** Consumption rates, stockout counts, supplier lead times, and unit cost comparisons.
  4. **Data Quality Checks (`src/quality_tests/`)**:
     * Assert 0% null primary keys, 0% duplicate IDs, and valid financial totals before Gold output.

---

### Person 2: Data Warehouse, Orchestration & BI Engineer
* **Git Branch:** `feature/dwh-bi`
* **Domain:** `Gold -> PostgreSQL Star Schema -> Orchestration -> BI Dashboards`
* **Deliverables:**
  1. **PostgreSQL Star Schema DDL (`src/sql/ddl/`)**:
     * **Dimensions:** `dim_branches`, `dim_warehouses`, `dim_customers`, `dim_food_menu`, `dim_inventory_items`, `dim_suppliers`, `dim_procurement_officers`, `dim_date`.
     * **Facts:** `fact_orders`, `fact_order_items`, `fact_order_lifecycle`, `fact_replenishment_requests`, `fact_warehouse_allocations`, `fact_shipments`, `fact_purchase_orders`, `fact_inventory_movements`.
  2. **Idempotent Loader & Data Marts (`src/sql/loaders/`, `src/sql/views/`)**:
     * Load Silver/Gold Parquet tables into PostgreSQL using atomic transactions / upserts so re-runs never create duplicates.
     * Create pre-aggregated SQL Data Mart views for fast dashboard queries.
  3. **Pipeline Orchestration (`dags/`)**:
     * Automate `Bronze -> Silver -> Gold -> PostgreSQL` execution (via Airflow DAGs or scheduled pipeline runner) with retries and execution logging.
  4. **BI Dashboards (Metabase / Power BI)**:
     * Answer all 4 categories of business questions in `docs/Business Understanding.pdf`:
       1. Branch Performance & Sales
       2. Order & Delivery Performance (5-stage delays)
       3. Inventory & Replenishment
       4. Procurement & Suppliers

---

## 3. Data Scope (All 25 Tables in `data/sample_manifest.csv`)
1. **Master / Reference:** `branches`, `warehouses`, `branch_warehouse_distances`, `food_menu`, `menu_prices`, `customers`, `inventory_items`, `menu_item_ingredients`, `suppliers`, `procurement_officers`
2. **Sales & Lifecycle:** `orders`, `order_items`, `order_status_history`
3. **Replenishment & Allocation:** `replenishment_requests`, `replenishment_request_items`, `replenishment_status_history`, `warehouse_allocations`
4. **Shipments:** `shipments`, `shipment_items`
5. **Inventory:** `branch_inventory`, `branch_inventory_transactions`, `warehouse_inventory`, `inventory_movements`
6. **Procurement:** `purchase_orders`, `purchase_order_items`
