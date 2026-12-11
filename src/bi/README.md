# Restaurant analytics dashboard

The Streamlit dashboard is `src/bi/app.py`. It reads the sales views created by `src/sql/views/01_sales_data_marts.sql` from the local MySQL database `restaurant_dwh`.

## Install and configure

From the project root in PowerShell:

```powershell
python -m pip install -r src/bi/requirements.txt
Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Edit `.streamlit/secrets.toml` and set your own local MySQL password. That file is ignored by Git. The app can also read `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE` from environment variables; environment variables take priority over Streamlit secrets.

## Create the views and start the dashboard

1. Run `src/sql/views/01_sales_data_marts.sql` against the local MySQL instance. It creates the sales data mart views in `restaurant_dwh`.
2. From the project root, start the dashboard:

```powershell
streamlit run src/bi/app.py
```

The dashboard currently shows chain-wide sales. Its view names and output columns match the DWH schema and the SQL file. It includes sales KPIs, monthly/daily trends, branch and menu performance, customer analysis, and sales by time of day.
