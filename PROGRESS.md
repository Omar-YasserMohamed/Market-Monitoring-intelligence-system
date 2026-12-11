# Project Progress Log
**Project:** Restaurant Chain Monitoring & Analytics Platform  
**Architecture:** 2-Person Batch Medallion Lakehouse (`Bronze -> Silver -> Gold`) + PostgreSQL DWH + BI  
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

### 3. Replanned for 2-Person Batch Architecture
- Cancelled Kafka/streaming scope.
- Created `docs/PROJECT_PLAN_2_PERSONS.md` and updated `GIT_WORKFLOW.md` & `TASKS.md` with clear 2-person ownership:
  - **Person 1 (Omar):** `Bronze -> Silver -> Gold` ETL + Data Quality (`feature/lakehouse-etl`).
  - **Person 2:** PostgreSQL Star Schema + Idempotent Loader + BI Dashboards (`feature/dwh-bi`).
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
- Removed the byte-identical duplicate `replenishment_request_items.csv` from `data/bronze/replenishment_requests/`; the canonical copy remains under `data/bronze/replenishment_request_items/`.
- Confirmed the 16-row ingredient count difference comes from duplicate composite keys in the raw source; summed quantities for all 692 unique keys match Silver exactly.
- Verified regenerated branch sales output has 39,312 branch/date/hour rows, all 24 hours, 100,000 total orders, and 157,350,665.46 total sales after correcting the upstream Date mapping.
- Fixed and regenerated supplier performance in Talend: `tMap_1` now calculates lead time with `ChronoUnit.DAYS.between` on the `order_date` and `expected_delivery_date` calendar dates; `tMap_2` rounds the average to 2 decimal places with `HALF_UP`.
- Reconciled the regenerated supplier output against all 7,473 Silver purchase-order item rows: all joins succeeded; all 619 supplier/item/status groups are present exactly once; ordered/received quantities, line counts, ordered/received costs, and 2-decimal calendar-day lead-time averages all match the source (0 aggregate differences). Totals: 1,930,517 ordered units; 1,483,131 received units; 254,028,466.21 ordered cost; 194,913,425.74 received cost.
- Retained the pre-rerun Gold output at `data/gold/procurement_supplier_performance/supplier_performance.csv.codex-backup-pre-localdate-20261211` and the earlier backup `supplier_performance.csv.codex-backup-20261211`.
- `src/spark_jobs/bronze_ingestion/ingest_bronze.py` writes Snappy Parquet, while the current Bronze snapshots inspected on disk are CSV. Reconcile the reference script with the delivered Bronze format.

---

## Next Up (Person 1 — Omar)
- [x] Fix and verify branch sales hour parsing and output grain.
- [x] Validate supplier performance aggregation values against purchase-order source data (619 groups; 0 differences).
- [ ] Build inventory consumption and stockout metrics.
- [ ] Rerun Silver data-quality checks and review Gold outputs.
- [ ] Commit & push `feature/lakehouse-etl` and hand off Gold/Silver to Person 2.
