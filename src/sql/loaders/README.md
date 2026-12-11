# Simple MySQL CSV loader

`load_to_mysql.py` loads the project's Silver tables and the Gold outputs that match atomic fact grains into the local `restaurant_dwh` database.

## Setup and run

From the project root in PowerShell:

```powershell
python -m pip install -r src/sql/loaders/requirements.txt
python src/sql/loaders/load_to_mysql.py
```

The script asks for the MySQL password using a hidden prompt. It does not save the password. Defaults are `127.0.0.1:3306`, user `root`, and database `restaurant_dwh`. Set `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, or `MYSQL_DATABASE` in the shell first if your connection uses different values.

## What it loads

- Conformed dimensions and the date/time dimensions.
- Branch/warehouse distances, menu ingredients, and menu prices.
- Atomic sales, order lifecycle/status, replenishment, allocation, shipment, purchase-order, and inventory facts.
- Gold `order_lifecycle` and `replenishment_fulfillment` outputs, which each have one row at a matching DWH fact grain.

Other Gold outputs are aggregated summaries. The current star schema has no duplicate aggregate fact tables for them, so the loader uses branch sales, monthly inventory consumption, and supplier performance Gold files to check the atomic facts instead of storing duplicate measures.

## Repeat runs and checks

Source business IDs and the schema's unique keys make each load an upsert. Re-running the loader updates matching rows and inserts new ones. Rows are committed one table at a time; if a load stops, fix the reported issue and rerun it.

After loading, the script checks source-to-warehouse row counts for dimensions, bridges, prices, and facts. It also compares net sales and order counts to `branch_sales_hourly`, consumption quantities and event counts to `inventory_consumption_monthly`, and purchase-order quantities/costs/line counts to `supplier_performance`.

The MySQL driver is the only added Python dependency and is listed in `requirements.txt`.
