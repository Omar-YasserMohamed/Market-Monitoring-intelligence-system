# Project Progress Log
**Project:** Restaurant Chain Monitoring & Analytics Platform  
**Architecture:** Solo batch medallion lakehouse (`Bronze -> Silver -> Gold`) + MySQL DWH + BI
**Last Updated:** 2026-12-11

---

## Completed Milestones

### 1. Project Structure & Cleanup
- Organized repository folders (`data/`, `docs/`, `scripts/`, `src/spark_jobs/`, `src/sql/`, `src/quality_tests/`, `src/utils/`).
- Removed unused streaming, Kafka, MinIO, Docker, and Airflow files (`src/streaming/`, `contracts/`, `docker-compose.yml`, `.env*`, `dags/`, `plugins/`, `logs/`).
- Configured `.gitignore` and local Python virtual environment (`venv`).

### 2. Business Understanding & 25-Table Dataset Verified
- Aligned scope with `docs/Business Understanding.pdf` (Single Restaurant Chain: 5 branches, 4 warehouses, 250 menu items, 20,000 customers, 100,000 orders, 5-stage order lifecycle, replenishment & procurement).
- Verified all 25 CSV datasets listed in `data/sample_manifest.csv` are present in `data/`.

### 3. Replanned for Solo Batch Architecture
- Cancelled Kafka/streaming scope.
- Created `docs/PROJECT_PLAN_SOLO.md` and updated `GIT_WORKFLOW.md` & `TASKS.md` to put lakehouse, DWH, loader, views, and BI work under Omar on `feature/lakehouse-etl`.
- Replaced the superseded market-data project guide with `docs/Project_Documentation.md` and a rendered `docs/Project_Documentation.pdf` describing the current batch restaurant analytics scope and observed data issues.

### 4. Bronze Layer Complete (25 / 25 Tables)
- All 25 raw datasets ingested into `data/bronze/<table>/ingestion_date=2026-12-01/<table>.csv`.
- Also created `src/spark_jobs/bronze_ingestion/ingest_bronze.py` as a Python reference script.

### 5. Silver Layer Complete in Talend (25 / 25 Tables)
- Built and ran Talend jobs (`tFileInputDelimited -> tMap -> tFileOutputDelimited`) for all 25 tables into `data/silver/<table>/<table>.csv`.
- All 25 Silver output files are present. A current row-count audit found 1,100,784 Silver rows versus 1,100,800 raw manifest rows because `menu_item_ingredients` consolidates 16 repeated `(item_id, inventory_item_id)` keys. Verified all 692 unique-key quantity totals against the source; no source quantity is missing.

### 6. Silver Data Quality Checks Implemented
- Implemented checks for primary keys, duplicate IDs, financial totals, schema agreement, and selected foreign-key integrity in `src/quality_tests/dq_checks.py`.
- Duplicate `(item_id, inventory_item_id)` pairs in `menu_item_ingredients` were investigated and handled using the agreed rule.
- Rerun the checks as a final quality pass; the ingredient row-count difference is expected aggregation under the existing composite-key rule, not missing data.

### 7. Gold Branch Sales Complete in Talend
- Fixed `tMap_1` to pass through `row1.order_datetime` as a Date. Its prior `TalendDate.formatDate("HH", ...)` expression assigned a String to the Date-typed field, discarded the timestamp, and caused the compile error.
- Kept date/hour formatting downstream in `tMap_3`, using its actual connected input `row3.order_datetime`.
- Reran `Gold_Branch_Sales` successfully (Exit code 0). The regenerated output has 39,312 branch/date/hour rows across all 24 hours; `order_count` sums to 100,000, matching the distinct Silver order count; total sales are 157,350,665.46.
- Set the aggregated `order_count` output to type `Long` through the final map and CSV output.

### 8. Gold Order Lifecycle Complete in Talend
- Built and ran `Gold_Order_Lifecycle` successfully (Exit code 0).
- Enabled CSV quote handling on the status-history input so quoted timestamps parse correctly; order input quote handling was already enabled.
- Output: `data/gold/order_lifecycle/order_lifecycle.csv` with order lifecycle timestamps and acceptance, preparation, driver-wait, delivery, and total fulfillment durations.

### 9. Gold Replenishment & Nearest-First Allocation
- Confirmed `data/gold/replenishment_fulfillment/replenishment_fulfillment.csv` contains 12,000 request-item rows, including allocated and unfulfilled quantities and fulfillment rate.
- Built and ran `Gold_Nearest_First_Allocation` successfully (Exit code 0).
- Enabled CSV quote handling on its four Silver inputs, corrected the branch sort type to alphabetical while keeping `distance_km` numeric ascending, and set the aggregate count output to `Long`.
- Output: `data/gold/nearest_first_allocation/nearest_first_summary.csv` with one row for each of the 5 branches. The branch counts total 12,000 request items; nearest-first rates range from 98.28% to 98.85%.

### 10. Gold Procurement & Supplier Performance
- Built and ran `Gold_Procurement_Supplier_Performance` in Talend successfully (Exit code 0 on 2026-12-10).
- Output: `data/gold/procurement_supplier_performance/supplier_performance.csv` with 619 parsed rows and 11 columns, covering supplier, item, purchase-order status, ordered/received quantity and cost, expected lead days, and purchase-order line count.
- The output file is semicolon-delimited with no blank records. Aggregate validation was completed against Silver purchase-order source data on 2026-12-11; all 619 groups match.

---

## Current Data Audit Notes (2026-12-11)
- Reviewed and moved the two supplied warehouse SQL fragments to `src/sql/ddl/drafts/`. `datawarehouse_edited.sql` defines the first dimensions; `datawarehouse_edited_2.sql` continues with menu item and sales fact objects. They complement each other; neither is a better standalone candidate. Together they form a MySQL sales-only draft, consistent with the selected MySQL DWH target.
- The warehouse draft still needs source alignment: Silver business IDs are strings; the order-item source key is `order_item_id` (not `order_line_number`); branches have no `region`; customers expose `created_at` rather than `registration_date`. Confirm the intended `created_at` semantics and DWH grain before choosing mappings. Broader planned subjects also need coverage.
- Updated project planning materials to use MySQL. Initial DDL and source mappings are now documented under `src/sql/ddl/`; runtime validation is pending.
- Removed the byte-identical duplicate `replenishment_request_items.csv` from `data/bronze/replenishment_requests/`; the canonical copy remains under `data/bronze/replenishment_request_items/`.
- Confirmed the 16-row ingredient count difference comes from duplicate composite keys in the raw source; summed quantities for all 692 unique keys match Silver exactly.
- Verified regenerated branch sales output has 39,312 branch/date/hour rows, all 24 hours, 100,000 total orders, and 157,350,665.46 total sales after correcting the upstream Date mapping.
- Fixed and regenerated supplier performance in Talend: `tMap_1` now calculates lead time with `ChronoUnit.DAYS.between` on the `order_date` and `expected_delivery_date` calendar dates; `tMap_2` rounds the average to 2 decimal places with `HALF_UP`.
- Reconciled the regenerated supplier output against all 7,473 Silver purchase-order item rows: all joins succeeded; all 619 supplier/item/status groups are present exactly once; ordered/received quantities, line counts, ordered/received costs, and 2-decimal calendar-day lead-time averages all match the source (0 aggregate differences). Totals: 1,930,517 ordered units; 1,483,131 received units; 254,028,466.21 ordered cost; 194,913,425.74 received cost.
- Retained the pre-rerun Gold output at `data/gold/procurement_supplier_performance/supplier_performance.csv.codex-backup-pre-localdate-20261211` and the earlier backup `supplier_performance.csv.codex-backup-20261211`.
- `src/spark_jobs/bronze_ingestion/ingest_bronze.py` writes Snappy Parquet, while the current Bronze snapshots inspected on disk are CSV. Reconcile the reference script with the delivered Bronze format.
- Added reproducible inventory Gold generation at `src/spark_jobs/silver_to_gold/generate_inventory_metrics.py`; output generation and source reconciliation completed (details below).
- Reran `src/quality_tests/dq_checks.py` across all 25 Silver tables; all manifest schemas, primary keys, order-item arithmetic, and 12 selected foreign-key checks passed. Reworked the checker to use Python's standard library because the configured venv is unavailable and the active Python does not have pandas installed.
- Reviewed all Gold CSV outputs. Counts and row shapes matched expected grains. The 4,406 blank lifecycle-stage values correspond to Cancelled orders (4,406 of 100,000); they have no completed delivery-stage timestamps or durations.

### 11. Gold Inventory Consumption & Current Stock Status
- Added `src/spark_jobs/silver_to_gold/generate_inventory_metrics.py` to aggregate negative `Consumption` transactions into `data/gold/inventory_consumption_monthly/inventory_consumption_monthly.csv` by branch, inventory item, and calendar month.
- The output has 1,224 branch/item/month rows from 35,049 consumption events across 50,000 branch-inventory transactions. Consumed quantity reconciles to 211,789.00 units: 137,533.05 KG, 63,760.22 PCS, and 10,495.73 L.
- Generated `data/gold/inventory_stock_status/inventory_stock_status.csv` for the 100 branch/item rows in the shared snapshot at `2026-10-31 23:59:00`: 93 above reorder level, 7 at/below reorder level, and 0 at zero stock. No negative on-hand quantities were found.
- The source provides only one branch-inventory snapshot and no explicit branch stockout event type. Therefore the output reports observed current stock status and zero-stock count; it does not claim historical stockout events or duration.

### 12. Initial MySQL Warehouse Design
- Recommended atomic facts around the source event/line identifiers: `order_item_id` for sales lines, one `order_id` for lifecycle, one ID per status event, request header/item, allocation, shipment header/item, purchase-order header/line, inventory transaction/movement, and timestamped inventory snapshot.
- Documented why these grains prevent fact-to-fact fanout and how all 25 source tables map to dimensions, facts, or bridges in `src/sql/ddl/README.md`.
- Created `src/sql/ddl/01_star_schema.sql` with shared branch, warehouse, customer, menu, inventory, supplier, officer, date, and time dimensions; atomic facts for sales, lifecycle/status, replenishment, allocation, shipments, procurement, inventory; plus menu prices and reference bridges.
- Profiled dimension source columns: the proposed required fields are populated in Silver. Confirmed source business IDs are strings, `created_at` is the customer field as supplied, branch rows contain no `region`, and order-line sales amounts can use transaction-time unit price/discount/line total.
- Confirmed allocation grain behavior: 42,604 allocation rows sum to 847,106.77 units, matching allocated quantity in the 12,000-row replenishment Gold output.
- Executed `src/sql/ddl/01_star_schema.sql` in MySQL Workbench against the local MySQL 8.0.46 instance on 2026-12-11. Action Output showed database creation, `USE restaurant_dwh`, and all 27 table-creation statements completed without errors. Refreshed Workbench Schemas and confirmed all 27 tables are present in `restaurant_dwh`.

---

## Next Up (Omar — Solo Owner)
- [x] Fix and verify branch sales hour parsing and output grain.
- [x] Validate supplier performance aggregation values against purchase-order source data (619 groups; 0 differences).
- [x] Build inventory consumption and current stock-status metrics. Historical stockout events/duration are not derivable from the available single inventory snapshot and transaction types.
- [x] Rerun Silver data-quality checks and review Gold outputs.
- [x] Recommend and document atomic fact grains and source-to-dimension mappings in `src/sql/ddl/README.md`.
- [x] Create the initial MySQL 8 schema draft at `src/sql/ddl/01_star_schema.sql`, covering all project subject areas.
- [x] Connect to local MySQL Workbench and execute the initial DDL; all 27 table statements completed without reported errors.
- [x] Refresh Workbench Schemas and confirm all 27 tables are present in `restaurant_dwh`.
- [x] Implement a simple Python CSV loader for dimensions, bridges, and atomic facts, with source-key upserts and row-count/Gold checks in `src/sql/loaders/load_to_mysql.py`.
- [x] Run the loader against `restaurant_dwh`; all row-count and Gold reconciliation checks passed.
- [x] Align the 10 sales data mart view definitions and the Streamlit sales dashboard with the current DWH schema.
- [ ] Apply the views in MySQL, configure Streamlit secrets, and smoke-test the dashboard.
- [ ] Build the remaining DWH subject-area dashboards, then validate and package them.
- [x] Push the current project changes to GitHub on `feature/lakehouse-etl` (commit `348b2f4`).
- [ ] Open a PR to `main` after the DWH views and dashboard are validated and the remaining BI work is complete.

### 13. MySQL Loader Implementation
- Added `src/sql/loaders/load_to_mysql.py` with direct CSV-to-table mappings, clear per-subject load functions, 500-row batches, and `ON DUPLICATE KEY UPDATE` for repeatable runs. The password is requested with a hidden prompt and is not saved by the script.
- Loads atomic Gold `order_lifecycle` and `replenishment_fulfillment` outputs into their matching fact grains. Other aggregate Gold outputs are used for reconciliation, avoiding duplicate summary facts in the star schema.
- Added `src/sql/loaders/README.md` and `requirements.txt` with setup and run instructions.
- The loader completed in MySQL and printed `Load and reconciliation completed successfully.` Row counts matched for all checked dimensions, bridges, and facts. It loaded 249,691 sales lines, 100,000 lifecycle rows, 486,782 status events, 12,000 replenishment headers and 12,000 replenishment items, 42,604 allocations, 10,667 shipments and shipment items, 3,000 purchase orders, 7,473 purchase-order lines, 50,000 branch inventory transactions, 42,946 warehouse movements, 100 branch snapshots, and 80 warehouse snapshots.
- Live reconciliations passed: sales net total 157,350,665.46 across 100,000 orders; inventory consumption 35,049 events / 211,789.00 units; nearest-first counts and matches across all 5 branches; inventory snapshot 100 rows / 13,364.00 units / 7 at-or-below-reorder / 0 zero stock; purchase-order totals 1,930,517 ordered units, 1,483,131 received units, 254,028,466.21 ordered cost, and 194,913,425.74 received cost.

### 14. Sales Data Marts and Dashboard Alignment
- Moved the root `datamart.sql` into `src/sql/views/01_sales_data_marts.sql` and updated its database, fact, dimension, date, time, and customer-key references to match `restaurant_dwh`.
- Moved the root `app.py` into `src/bi/app.py`; aligned chart fields with the view outputs, moved Streamlit page configuration before other Streamlit calls, and removed the embedded password in favor of environment variables or Streamlit secrets.
- Added BI dependencies, setup instructions, a secrets example, and a Git ignore rule for the real local Streamlit secrets file.
- Python syntax compilation passed and stale schema names were checked. The sales views have not yet been executed in MySQL, and the dashboard has not yet been run. Rotate the old password before using/sharing the dashboard.
- Uploaded the complete `data/` directory (85 files, 209.71 MiB) to the public GitHub repo on `feature/lakehouse-etl` in commit `0340b4e`; the user explicitly approved public visibility.
