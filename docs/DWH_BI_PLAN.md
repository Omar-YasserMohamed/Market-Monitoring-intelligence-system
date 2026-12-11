# DWH/BI Work Plan (Solo Owner)

**Owner:** Omar  
**Warehouse:** Local MySQL 8.0.46 service (`MySQL80`)  
**Current branch:** `feature/lakehouse-etl`

## Available project inputs

- Silver quality checks: `src/quality_tests/dq_checks.py`
- Gold inventory generator: `src/spark_jobs/silver_to_gold/generate_inventory_metrics.py`
- Gold extracts: `data/gold/`
- DWH grain/source mapping: `src/sql/ddl/README.md`
- Initial MySQL schema: `src/sql/ddl/01_star_schema.sql`
- Sales views: `src/sql/views/01_sales_data_marts.sql`
- Streamlit sales dashboard: `src/bi/app.py`
- Task and progress trackers: `TASKS.md`, `PROGRESS.md`

The `data/` directory is excluded from Git except `data/seed/`, so the local CSVs remain available only in this workspace unless copied to shared storage.

## Remaining DWH/BI sequence

1. The initial schema and idempotent loader are complete; the loader's row counts and Gold reconciliations passed.
2. Run `src/sql/views/01_sales_data_marts.sql` on `restaurant_dwh` and validate the ten sales views.
3. Configure local Streamlit secrets, install `src/bi/requirements.txt`, and run `streamlit run src/bi/app.py`.
4. Build the remaining order-delivery, inventory/replenishment, and procurement dashboards; reconcile them to Gold.
5. Commit and push the completed project changes; open a PR to `main` when ready.

Historical stockout counts/durations remain unavailable because branch inventory has only one snapshot and no explicit stockout event.
