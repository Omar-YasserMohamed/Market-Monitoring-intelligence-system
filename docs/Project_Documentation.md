# Restaurant Chain Monitoring & Analytics Platform

**Project documentation**  
**Architecture:** Batch medallion lakehouse and analytics warehouse  
**Status date:** 11 December 2026  
**Owner:** Omar (solo project)

## 1. Executive summary

This project builds an analytics platform for a multi-branch restaurant chain. It prepares operational CSV data for analysis through Bronze, Silver, and Gold data layers, with a planned MySQL warehouse and BI dashboards. The current implementation is centered on batch processing. The project scope covers sales, order fulfillment, replenishment, warehouse allocation, inventory, procurement, and supplier performance.

The lakehouse currently contains 25 source tables, partitioned Bronze snapshots, 25 Silver CSV tables, and seven Gold outputs. Talend Open Studio is used for the delivered Silver and Gold transformations; a Python batch job generates the inventory Gold metrics. A Python reference script is present for Bronze ingestion, and a Python data-quality script checks Silver data.

## 2. Business context and goals

Managers need to compare branches and warehouses, understand order and delivery delays, see how well replenishment requests are fulfilled, and assess supplier costs and delivery performance. The platform is intended to support questions such as:

- Which branches generate the most revenue and orders, and when are peak ordering periods?
- Where do order lifecycle delays occur: acceptance, preparation, driver waiting, or delivery?
- Which items are consumed fastest, and where do stockouts occur?
- How much of each branch request is fulfilled, and how well does nearest-first allocation perform?
- What quantities and costs are purchased, and how do suppliers compare on price and lead time?

The current phase prioritizes reproducible batch outputs and clear data quality checks. Streaming, Kafka, MinIO, Airflow, and dashboards described in earlier materials are not part of the current delivered batch scope.

## 3. Current architecture

```mermaid
flowchart LR
  A[25 source CSV tables] --> B[Bronze snapshots\nCSV, date partitioned]
  B --> C[Silver tables\ncleaned and typed CSV]
  C --> D[Gold metrics\nTalend jobs]
  D -. planned .-> E[MySQL star schema]
  E -. planned .-> F[BI dashboards]
```

The data flows from local source CSVs into date-partitioned Bronze snapshots, then into cleaned Silver tables and business-focused Gold outputs. MySQL loading and BI dashboards are planned downstream components; they are not represented as completed deliverables in the current repository state.

## 4. Data scope

The source manifest lists 25 datasets and 1,100,800 expected rows in total. The datasets cover:

| Subject area | Tables |
|---|---|
| Organization and reference | branches, warehouses, branch_warehouse_distances, customers, food_menu, menu_prices, inventory_items, suppliers, procurement_officers |
| Sales and order lifecycle | orders, order_items, order_status_history |
| Inventory | branch_inventory, branch_inventory_transactions, warehouse_inventory, inventory_movements |
| Replenishment and allocation | replenishment_requests, replenishment_request_items, replenishment_status_history, warehouse_allocations |
| Procurement and shipments | purchase_orders, purchase_order_items, shipments, shipment_items |
| Recipe mapping | menu_item_ingredients |

The files use CSV schemas recorded in `data/sample_manifest.csv`. Raw source tables range from small reference tables to large event tables. The source data includes 100,000 orders, 249,691 order lines, 486,782 order status events, and 50,519 replenishment status events.

## 5. Data layers and implementation

### Bronze — source preservation

Bronze snapshots are organized by table and ingestion-date partition under `data/bronze/`. Current snapshots use the partition date `2026-12-01`. The repository also contains `src/spark_jobs/bronze_ingestion/ingest_bronze.py` as a Python reference implementation. That script writes Snappy Parquet, while the current on-disk Bronze snapshots are CSV; treat the script and current Talend outputs as different implementation paths until they are reconciled.

### Silver — cleaned operational tables

Silver outputs are stored as CSV under `data/silver/<table>/<table>.csv`. The project progress notes describe schema enforcement, type conversion, timestamp parsing, string trimming, boolean standardization, and key checks across the 25 tables. The current files contain 1,100,784 rows, which is 16 fewer than the manifest total because `menu_item_ingredients` consolidates repeated `(item_id, inventory_item_id)` keys. All 692 unique-key quantity totals match the source data; no source quantity is missing.

### Gold — analytical outputs

| Output | Current rows | Purpose / grain indicated by output |
|---|---:|---|
| `branch_sales_hourly/branch_sales_hourly.csv` | 39,312 | Branch/date/hour sales summary across all 24 hours |
| `order_lifecycle/order_lifecycle.csv` | 100,000 | Order-level lifecycle timestamps and stage durations |
| `replenishment_fulfillment/replenishment_fulfillment.csv` | 12,000 | Request-item quantities, unfulfilled quantity, and fulfillment rate |
| `nearest_first_allocation/nearest_first_summary.csv` | 5 | Branch-level nearest-first allocation summary |
| `procurement_supplier_performance/supplier_performance.csv` | 619 | Supplier, item, and purchase-order-status performance rows |
| `inventory_consumption_monthly/inventory_consumption_monthly.csv` | 1,224 | Branch/item/month consumption from transaction events |
| `inventory_stock_status/inventory_stock_status.csv` | 100 | Current branch/item stock and reorder status at 2026-10-31 23:59 |

Gold outputs are stored under `data/gold/`. Counts above are a snapshot of the files inspected on 11 December 2026; they are not guarantees about future runs.

## 6. Procurement supplier performance job

The Talend job `Gold_Procurement_Supplier_Performance` reads procurement-related inputs, combines and aggregates them, maps the final output fields, and writes a semicolon-delimited CSV. Its output includes supplier identity and city, inventory item, purchase-order status, ordered and received quantities and costs, expected lead days, and purchase-order line count.

The job was run successfully in Talend on 10 December 2026 (exit code 0). The generated file contains 619 parsed records, 11 columns, and no blank records. The output path is `data/gold/procurement_supplier_performance/supplier_performance.csv`.

## 7. Data quality and verification

`src/quality_tests/dq_checks.py` checks Silver schema agreement with the manifest, null and duplicate primary keys, order-line quantity and financial arithmetic, and selected foreign-key relationships. It was rerun on 11 December 2026; all 25 schemas/keys, financial checks, and 12 selected foreign-key checks passed. Gold CSV row shapes and output totals were also reviewed.

Current state checks identified:

1. **Ingredient row count is consolidated:** the source has 708 rows but only 692 unique composite keys. The Silver output sums `quantity_required` per key, and the grouped totals match all source rows.
2. **Bronze duplicate removed:** the byte-identical extra `replenishment_request_items.csv` copy was removed from the `replenishment_requests` partition; the canonical table-partitioned file was preserved.
3. **Branch sales timestamp mapping fixed:** `tMap_1` now passes through the Date-typed `order_datetime`; `tMap_3` derives `order_date` and `order_hour` from its connected input. The regenerated output has 39,312 rows, all 24 hours, and 100,000 total orders.
4. **Bronze implementation mismatch:** the reference ingestion script writes Parquet, while the current Bronze snapshot files are CSV.
5. **Inventory metrics added:** monthly consumption aggregates reconcile to all 35,049 consumption transactions (211,789.00 total units); the shared branch stock snapshot has 7 items at/below reorder level and 0 at zero stock. Historical stockout duration is unavailable from the single snapshot.

The remaining observations are recorded as follow-up items rather than silently described as resolved.

## 8. Delivery status and next steps

### Completed or present

- 25 source tables and a row-count/schema manifest.
- Bronze and Silver layer snapshots.
- Silver quality-check script.
- Gold outputs for branch sales, order lifecycle, replenishment fulfillment, nearest-first allocation, and procurement supplier performance.
- Gold outputs for monthly inventory consumption and current branch inventory status.
- Talend supplier performance job run successfully with its output saved to the project Gold folder.

### Remaining work

- Reconcile Bronze storage format and the reference ingestion script.
- Execute and validate the initial schema on the running local MySQL 8.0.46 instance; the MySQL Workbench login is waiting for manual password entry.
- Build the MySQL loader and analytical views.
- Build and document BI dashboards and an execution/orchestration approach if these remain in scope.
- Update the project progress checklist and open a pull request when those deliverables are complete.

## 9. Repository map

```text
data/
  *.csv                         Source tables and sample manifest
  bronze/<table>/...            Date-partitioned raw snapshots
  silver/<table>/<table>.csv     Cleaned operational tables
  gold/<metric>/<output>.csv     Analytical outputs
docs/
  Business Understanding.pdf    Business scope and questions
  Project_Documentation.md      This editable project document
  Project_Documentation.pdf     PDF edition of this document
  PROJECT_PLAN_SOLO.md          Single-owner project plan
  DWH_BI_PLAN.md                MySQL DWH/BI implementation sequence
src/
  quality_tests/dq_checks.py    Silver data-quality checks
  spark_jobs/bronze_ingestion/  Python Bronze reference script
  spark_jobs/silver_to_gold/    Gold metrics, including inventory aggregates
  sql/ddl/01_star_schema.sql    Initial MySQL 8 warehouse schema
  sql/ddl/README.md             Recommended fact grains and source mappings
```

## 10. Source-of-truth notes

This document reflects the batch restaurant-chain project files and observed data as of 11 December 2026. Earlier architecture materials that refer to live market prices, Kafka streaming, MinIO, and a market-trading dashboard describe a superseded concept and should not be used as the current implementation description. Where the repository's progress notes differ from the on-disk data, the measured file state is called out explicitly above.
