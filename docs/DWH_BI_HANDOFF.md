# DWH/BI Handoff

**Handoff branch:** `feature/lakehouse-etl`  
**Architecture:** 2-person batch lakehouse and PostgreSQL/BI

## Lakehouse work available on this branch

- Bronze ingestion code: `src/spark_jobs/bronze_ingestion/`
- Silver data-quality checks: `src/quality_tests/dq_checks.py`
- Architecture and ownership plan: `docs/PROJECT_PLAN_2_PERSONS.md`
- Current project checklist and run notes: `TASKS.md` and `PROGRESS.md`
- Talend-generated Bronze-to-Silver and Gold outputs are in the local `data/` tree.

## Gold outputs currently generated

- `data/gold/branch_sales_hourly/`
- `data/gold/order_lifecycle/`
- `data/gold/replenishment_fulfillment/`
- `data/gold/nearest_first_allocation/`
- `data/gold/procurement_supplier_performance/`

Supplier performance was regenerated and reconciled against all 7,473 purchase-order item rows: 619 groups, zero aggregate differences. The lead-time average uses calendar days and two decimal places.

## Data transfer requirement

The repository `.gitignore` excludes `data/` except `data/seed/`. Therefore the Git branch contains the ETL code and project notes, but does not carry the local Bronze, Silver, or Gold data files. The teammate needs those files through the team's agreed shared storage or workspace before loading them into PostgreSQL. The DWH/BI teammate should not assume the datasets are present after cloning this branch.

## DWH/BI work to continue

1. Create PostgreSQL dimensions and facts under `src/sql/ddl/`.
2. Build an idempotent loader under `src/sql/loaders/` for the Silver/Gold data.
3. Add analytical views under `src/sql/views/`.
4. Build dashboards for branch sales, order lifecycle, inventory/replenishment, and procurement/suppliers.
5. Coordinate data access with Omar, then open a pull request from `feature/dwh-bi` to `main`.

## Remaining lakehouse work

Inventory consumption and stockout Gold metrics remain open, followed by a full Silver data-quality run and Gold-output review. Track any follow-up in `TASKS.md` and `PROGRESS.md`.
