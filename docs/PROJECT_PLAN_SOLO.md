# Project Plan (Solo Batch Architecture)
**Project:** Restaurant Chain Monitoring & Analytics Platform  
**Owner:** Omar  
**Architecture:** Batch lakehouse (`Bronze -> Silver -> Gold`) + MySQL warehouse + BI

## 1. Architecture

```text
25 source CSVs
  -> Bronze raw snapshots
  -> Silver cleaned CSV tables (Talend)
  -> Gold business metrics (Talend and Python batch jobs)
  -> MySQL 8 star schema
  -> SQL data marts and BI dashboards
```

All project work is owned and sequenced by one person. Kafka, streaming, MinIO, Docker, and Airflow are outside the current scope unless deliberately reintroduced later.

## 2. Work phases

### Phase A: Lakehouse and quality

- Preserve the 25 input CSV datasets in Bronze.
- Clean and type all tables into Silver; enforce keys, schema, financial arithmetic, and selected relationships.
- Generate Gold outputs for branch sales, order lifecycle, replenishment, nearest-first allocation, supplier performance, and inventory consumption/current stock status.
- Review row counts, grain, and reconciliations before loading to the warehouse.

### Phase B: MySQL warehouse

- Start with `src/sql/ddl/01_star_schema.sql` and its grain/mapping rationale in `src/sql/ddl/README.md`.
- Execute and validate the DDL on the local MySQL 8 service.
- Build an idempotent loader from Silver/Gold CSV into MySQL dimensions and atomic facts.
- Build analytical views for the planned business questions.

### Phase C: BI and delivery

- Create dashboard pages for branch sales, order/delivery performance, inventory/replenishment, and procurement/suppliers.
- Reconcile dashboard measures to the Gold outputs.
- Finish the Bronze format/reference-script reconciliation, update progress, commit/push, and open a PR to `main`.

## 3. Warehouse modeling outline

- **Dimensions:** branch, warehouse, customer, food menu, inventory item, supplier, procurement officer, date, and time.
- **Atomic facts:** order-item sales; order lifecycle and status events; replenishment request headers/items/status events; allocations; shipment headers/items; purchase-order headers/lines; branch transactions/snapshots; warehouse movements/snapshots; menu prices.
- **Bridges:** branch-to-warehouse distance and menu-item ingredient recipe.
- Source business IDs remain text. Use source fact identifiers as unique idempotency keys. The supplied extract has no dimension history, so the initial dimensions use Type 1.
- Full grains, joins, measure definitions, and source mappings are documented in `src/sql/ddl/README.md`.

## 4. Source data scope

The 25 source tables span organization/reference data, sales and order lifecycle, inventory, replenishment and allocation, shipments, and procurement. Their names and columns are listed in `data/sample_manifest.csv`.

## 5. Current status

Bronze, Silver, core Gold outputs, inventory metrics, and Silver quality checks are complete. The DWH has an initial MySQL schema draft. Remaining work is local MySQL execution/validation, the loader, views, dashboards, and final repository delivery.
