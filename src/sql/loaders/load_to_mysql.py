"""Load the project's Silver and Gold CSV files into restaurant_dwh."""

import csv
import getpass
import os
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import mysql.connector


PROJECT = Path(__file__).resolve().parents[3]
SILVER = PROJECT / "data" / "silver"
GOLD = PROJECT / "data" / "gold"
BATCH_SIZE = 500


def read_csv(path, delimiter=","):
    """Read a CSV file and return its rows as dictionaries."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, delimiter=delimiter))


def clean(value):
    """Turn empty CSV cells into SQL NULL values."""
    if value is None or value.strip() == "":
        return None
    return value.strip()


def as_datetime(value):
    value = clean(value)
    if value is None:
        return None
    return datetime.fromisoformat(value)


def as_date(value):
    value = clean(value)
    if value is None:
        return None
    return date.fromisoformat(value[:10])


def date_key(value):
    if value is None:
        return None
    return int(value.strftime("%Y%m%d"))


def time_key(value):
    if value is None:
        return None
    return int(value.strftime("%H%M%S"))


def as_bool(value):
    return 1 if clean(value).lower() in ("true", "1", "yes") else 0


def sql_rows(connection, table, columns, rows):
    """Insert rows in small batches and update matching source keys."""
    if not rows:
        return 0

    names = ", ".join(columns)
    marks = ", ".join(["%s"] * len(columns))
    updates = ", ".join(f"{name}=VALUES({name})" for name in columns[1:])
    statement = (
        f"INSERT INTO {table} ({names}) VALUES ({marks}) "
        f"ON DUPLICATE KEY UPDATE {updates}"
    )

    cursor = connection.cursor()
    count = 0
    batch = []
    for row in rows:
        batch.append(tuple(row))
        if len(batch) == BATCH_SIZE:
            cursor.executemany(statement, batch)
            count += len(batch)
            batch = []
    if batch:
        cursor.executemany(statement, batch)
        count += len(batch)
    connection.commit()
    cursor.close()
    print(f"{table}: loaded {count} rows")
    return count


def lookup(connection, table, source_column, key_column):
    cursor = connection.cursor()
    cursor.execute(f"SELECT {source_column}, {key_column} FROM {table}")
    values = {str(source): key for source, key in cursor.fetchall()}
    cursor.close()
    return values


def write_dates_and_times(connection):
    """Create date/time dimension rows for every timestamp used by the facts."""
    date_values = set()
    time_values = set()
    timestamp_files = {
        "orders": ["order_datetime"],
        "order_status_history": ["status_datetime"],
        "replenishment_requests": ["request_created_at"],
        "replenishment_status_history": ["status_datetime"],
        "warehouse_allocations": ["allocation_datetime"],
        "shipments": ["dispatched_at", "received_at"],
        "branch_inventory_transactions": ["transaction_datetime"],
        "inventory_movements": ["movement_datetime"],
        "branch_inventory": ["last_updated_at"],
        "warehouse_inventory": ["last_updated_at"],
    }

    for table, columns in timestamp_files.items():
        for row in read_csv(SILVER / table / f"{table}.csv"):
            for column in columns:
                value = as_datetime(row[column])
                if value:
                    date_values.add(value.date())
                    time_values.add(value.time().replace(microsecond=0))

    for row in read_csv(SILVER / "purchase_orders" / "purchase_orders.csv"):
        for column in ("order_date", "expected_delivery_date"):
            value = as_date(row[column])
            if value:
                date_values.add(value)

    # Add Gold timestamps too, including any values not present in the Silver scan.
    lifecycle_path = GOLD / "order_lifecycle" / "order_lifecycle.csv"
    for row in read_csv(lifecycle_path):
        for column in ("placed_at", "accepted_at", "ready_at", "picked_up_at", "delivered_at"):
            value = as_datetime(row[column])
            if value:
                date_values.add(value.date())
                time_values.add(value.time().replace(microsecond=0))

    date_rows = []
    for value in sorted(date_values):
        date_rows.append((
            date_key(value), value, value.day, value.strftime("%A"),
            value.isoweekday(), int(value.strftime("%V")), value.month,
            value.strftime("%B"), (value.month - 1) // 3 + 1, value.year,
            int(value.weekday() >= 5),
        ))
    sql_rows(connection, "dim_date", [
        "date_key", "full_date", "day_of_month", "day_name", "day_of_week",
        "week_of_year", "month_number", "month_name", "quarter_number",
        "calendar_year", "is_weekend",
    ], date_rows)

    time_rows = []
    for value in sorted(time_values):
        hour = value.hour
        if hour < 12:
            period = "Morning"
        elif hour < 17:
            period = "Afternoon"
        elif hour < 21:
            period = "Evening"
        else:
            period = "Night"
        time_rows.append((time_key(value), value, hour, value.minute, value.second, period))
    sql_rows(connection, "dim_time", [
        "time_key", "full_time", "hour_number", "minute_number", "second_number", "day_period",
    ], time_rows)


def load_dimensions(connection):
    sources = [
        ("branches", "dim_branch", ["branch_id", "branch_name", "city", "address", "is_active"]),
        ("warehouses", "dim_warehouse", ["warehouse_id", "warehouse_name", "city", "address", "is_active"]),
        ("customers", "dim_customer", ["customer_id", "customer_name", "city", "created_at"]),
        ("food_menu", "dim_food_menu", ["item_id", "item_name", "category", "cuisine"]),
        ("inventory_items", "dim_inventory_item", ["inventory_item_id", "item_name", "item_category", "unit"]),
        ("suppliers", "dim_supplier", ["supplier_id", "supplier_name", "city"]),
    ]

    for source, target, columns in sources:
        rows = []
        for row in read_csv(SILVER / source / f"{source}.csv"):
            values = [clean(row[column]) for column in columns]
            if "is_active" in columns:
                values[-1] = as_bool(row["is_active"])
            if "created_at" in columns:
                values[-1] = as_datetime(row["created_at"])
            rows.append(values)
        sql_rows(connection, target, columns, rows)

    warehouse_keys = lookup(connection, "dim_warehouse", "warehouse_id", "warehouse_key")
    officers = []
    for row in read_csv(SILVER / "procurement_officers" / "procurement_officers.csv"):
        officers.append((clean(row["officer_id"]), clean(row["officer_name"]), warehouse_keys[row["warehouse_id"]]))
    sql_rows(connection, "dim_procurement_officer", ["officer_id", "officer_name", "warehouse_key"], officers)

    return {
        "branch": lookup(connection, "dim_branch", "branch_id", "branch_key"),
        "warehouse": warehouse_keys,
        "customer": lookup(connection, "dim_customer", "customer_id", "customer_key"),
        "food": lookup(connection, "dim_food_menu", "item_id", "food_item_key"),
        "inventory": lookup(connection, "dim_inventory_item", "inventory_item_id", "inventory_item_key"),
        "supplier": lookup(connection, "dim_supplier", "supplier_id", "supplier_key"),
        "officer": lookup(connection, "dim_procurement_officer", "officer_id", "officer_key"),
    }


def load_reference_tables(connection, keys):
    rows = []
    for row in read_csv(SILVER / "branch_warehouse_distances" / "branch_warehouse_distances.csv"):
        rows.append((keys["branch"][row["branch_id"]], keys["warehouse"][row["warehouse_id"]], row["distance_km"]))
    sql_rows(connection, "bridge_branch_warehouse_distance", ["branch_key", "warehouse_key", "distance_km"], rows)

    rows = []
    for row in read_csv(SILVER / "menu_item_ingredients" / "menu_item_ingredients.csv"):
        rows.append((keys["food"][row["item_id"]], keys["inventory"][row["inventory_item_id"]], row["quantity_required"], clean(row["unit"])))
    sql_rows(connection, "bridge_menu_item_ingredient", ["food_item_key", "inventory_item_key", "quantity_required", "unit"], rows)

    rows = []
    for row in read_csv(SILVER / "menu_prices" / "menu_prices.csv"):
        rows.append((keys["branch"][row["branch_id"]], keys["food"][row["item_id"]], as_date(row["valid_from"]), as_date(row["valid_to"]), row["selling_price"]))
    sql_rows(connection, "fact_menu_price", ["branch_key", "food_item_key", "valid_from", "valid_to", "selling_price"], rows)


def load_sales_and_orders(connection, keys):
    order_rows = read_csv(SILVER / "orders" / "orders.csv")
    orders = {row["order_id"]: row for row in order_rows}

    rows = []
    for row in read_csv(SILVER / "order_items" / "order_items.csv"):
        order = orders[row["order_id"]]
        ordered_at = as_datetime(order["order_datetime"])
        quantity = Decimal(row["quantity"])
        price = Decimal(row["unit_price"])
        discount = Decimal(row["discount_amount"])
        rows.append((
            clean(row["order_item_id"]), clean(row["order_id"]), keys["branch"][order["branch_id"]],
            keys["customer"].get(order["customer_id"]), keys["food"][row["item_id"]],
            date_key(ordered_at.date()), time_key(ordered_at.time()), clean(order["order_channel"]),
            clean(order["payment_method"]), row["quantity"], row["unit_price"],
            str(quantity * price), row["discount_amount"], row["line_total"], 1,
        ))
    sql_rows(connection, "fact_sales_order_item", [
        "order_item_id", "order_id", "branch_key", "customer_key", "food_item_key",
        "order_date_key", "order_time_key", "order_channel", "payment_method", "quantity",
        "unit_price", "gross_sales_amount", "discount_amount", "net_sales_amount", "line_count",
    ], rows)

    rows = []
    for row in read_csv(GOLD / "order_lifecycle" / "order_lifecycle.csv"):
        placed = as_datetime(row["placed_at"])
        order = orders[row["order_id"]]
        times = [as_datetime(row[column]) for column in ("accepted_at", "ready_at", "picked_up_at", "delivered_at")]
        rows.append((
            clean(row["order_id"]), keys["branch"][row["branch_id"]], keys["customer"].get(order["customer_id"]),
            date_key(placed.date()), time_key(placed.time()), clean(row["order_status"]), placed,
            *times, clean(row["acceptance_minutes"]), clean(row["prep_minutes"]),
            clean(row["driver_wait_minutes"]), clean(row["delivery_minutes"]),
            clean(row["total_fulfillment_minutes"]), 1,
        ))
    sql_rows(connection, "fact_order_lifecycle", [
        "order_id", "branch_key", "customer_key", "placed_date_key", "placed_time_key", "order_status",
        "placed_at", "accepted_at", "ready_at", "picked_up_at", "delivered_at", "acceptance_minutes",
        "prep_minutes", "driver_wait_minutes", "delivery_minutes", "total_fulfillment_minutes", "order_count",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "order_status_history" / "order_status_history.csv"):
        event_at = as_datetime(row["status_datetime"])
        rows.append((clean(row["status_event_id"]), clean(row["order_id"]), keys["branch"][orders[row["order_id"]]["branch_id"]],
                     date_key(event_at.date()), time_key(event_at.time()), clean(row["status"]), clean(row["notes"]), 1))
    sql_rows(connection, "fact_order_status_event", [
        "status_event_id", "order_id", "branch_key", "event_date_key", "event_time_key", "status", "notes", "event_count",
    ], rows)


def load_replenishment(connection, keys):
    requests = {row["request_id"]: row for row in read_csv(SILVER / "replenishment_requests" / "replenishment_requests.csv")}
    request_items = {row["request_item_id"]: row for row in read_csv(SILVER / "replenishment_request_items" / "replenishment_request_items.csv")}

    rows = []
    for row in requests.values():
        created = as_datetime(row["request_created_at"])
        rows.append((clean(row["request_id"]), keys["branch"][row["branch_id"]], date_key(created.date()),
                     time_key(created.time()), created, clean(row["request_status"]), 1))
    sql_rows(connection, "fact_replenishment_request", [
        "request_id", "branch_key", "request_date_key", "request_time_key", "request_created_at", "request_status", "request_count",
    ], rows)

    rows = []
    for row in read_csv(GOLD / "replenishment_fulfillment" / "replenishment_fulfillment.csv"):
        request = requests[row["request_id"]]
        created = as_datetime(request["request_created_at"])
        rows.append((clean(row["request_item_id"]), clean(row["request_id"]), keys["branch"][row["branch_id"]],
                     keys["inventory"][row["inventory_item_id"]], date_key(created.date()), time_key(created.time()),
                     clean(row["request_status"]), clean(row["requested_qty"]), clean(row["allocated_qty"]),
                     clean(row["unfulfilled_qty"]), clean(row["fulfillment_rate_pct"]), 1))
    sql_rows(connection, "fact_replenishment_request_item", [
        "request_item_id", "request_id", "branch_key", "inventory_item_key", "request_date_key", "request_time_key",
        "request_status", "requested_qty", "allocated_qty", "unfulfilled_qty", "fulfillment_rate_pct", "request_item_count",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "warehouse_allocations" / "warehouse_allocations.csv"):
        item = request_items[row["request_item_id"]]
        request = requests[item["request_id"]]
        allocated_at = as_datetime(row["allocation_datetime"])
        rows.append((clean(row["allocation_id"]), clean(row["request_item_id"]), clean(item["request_id"]),
                     keys["branch"][request["branch_id"]], keys["warehouse"][row["warehouse_id"]],
                     keys["inventory"][item["inventory_item_id"]], date_key(allocated_at.date()),
                     time_key(allocated_at.time()), row["allocation_sequence"], row["allocated_qty"], 1))
    sql_rows(connection, "fact_warehouse_allocation", [
        "allocation_id", "request_item_id", "request_id", "branch_key", "warehouse_key", "inventory_item_key",
        "allocation_date_key", "allocation_time_key", "allocation_sequence", "allocated_qty", "allocation_count",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "replenishment_status_history" / "replenishment_status_history.csv"):
        event_at = as_datetime(row["status_datetime"])
        request = requests[row["request_id"]]
        rows.append((clean(row["status_event_id"]), clean(row["request_id"]), keys["branch"][request["branch_id"]],
                     date_key(event_at.date()), time_key(event_at.time()), clean(row["status"]), 1))
    sql_rows(connection, "fact_replenishment_status_event", [
        "status_event_id", "request_id", "branch_key", "event_date_key", "event_time_key", "status", "event_count",
    ], rows)


def load_shipments(connection, keys):
    requests = {row["request_id"]: row for row in read_csv(SILVER / "replenishment_requests" / "replenishment_requests.csv")}
    request_items = {row["request_item_id"]: row for row in read_csv(SILVER / "replenishment_request_items" / "replenishment_request_items.csv")}
    shipments = read_csv(SILVER / "shipments" / "shipments.csv")
    shipment_by_id = {row["shipment_id"]: row for row in shipments}

    rows = []
    for row in shipments:
        dispatch = as_datetime(row["dispatched_at"])
        received = as_datetime(row["received_at"])
        duration = (received - dispatch).total_seconds() / 60 if dispatch and received else None
        request = requests[row["request_id"]]
        rows.append((clean(row["shipment_id"]), clean(row["request_id"]), keys["branch"][request["branch_id"]],
                     date_key(dispatch.date()) if dispatch else None, date_key(received.date()) if received else None,
                     dispatch, received, clean(row["shipment_status"]), clean(row["collection_point"]), duration, 1))
    sql_rows(connection, "fact_shipment", [
        "shipment_id", "request_id", "branch_key", "dispatched_date_key", "received_date_key", "dispatched_at",
        "received_at", "shipment_status", "collection_point", "shipment_duration_minutes", "shipment_count",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "shipment_items" / "shipment_items.csv"):
        shipment = shipment_by_id[row["shipment_id"]]
        request = requests[shipment["request_id"]]
        item = request_items[row["request_item_id"]]
        rows.append((clean(row["shipment_item_id"]), clean(row["shipment_id"]), clean(row["request_item_id"]),
                     keys["branch"][request["branch_id"]], keys["inventory"][item["inventory_item_id"]],
                     row["shipped_qty"], row["received_qty"], 1))
    sql_rows(connection, "fact_shipment_item", [
        "shipment_item_id", "shipment_id", "request_item_id", "branch_key", "inventory_item_key",
        "shipped_qty", "received_qty", "shipment_item_count",
    ], rows)


def load_purchase_orders(connection, keys):
    headers = read_csv(SILVER / "purchase_orders" / "purchase_orders.csv")
    header_by_id = {row["purchase_order_id"]: row for row in headers}
    rows = []
    for row in headers:
        expected = as_date(row["expected_delivery_date"])
        order_date = as_date(row["order_date"])
        rows.append((clean(row["purchase_order_id"]), keys["warehouse"][row["warehouse_id"]],
                     keys["supplier"][row["supplier_id"]], keys["officer"][row["officer_id"]],
                     date_key(order_date), date_key(expected), order_date, expected, clean(row["po_status"]), 1))
    sql_rows(connection, "fact_purchase_order", [
        "purchase_order_id", "warehouse_key", "supplier_key", "officer_key", "order_date_key",
        "expected_delivery_date_key", "order_date", "expected_delivery_date", "po_status", "purchase_order_count",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "purchase_order_items" / "purchase_order_items.csv"):
        header = header_by_id[row["purchase_order_id"]]
        order_date = as_date(header["order_date"])
        expected = as_date(header["expected_delivery_date"])
        unit_cost = Decimal(row["unit_cost"])
        ordered_cost = (Decimal(row["ordered_qty"]) * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        received_cost = (Decimal(row["received_qty"]) * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        rows.append((clean(row["po_item_id"]), clean(row["purchase_order_id"]), keys["warehouse"][header["warehouse_id"]],
                     keys["supplier"][header["supplier_id"]], keys["officer"][header["officer_id"]],
                     keys["inventory"][row["inventory_item_id"]], date_key(order_date), date_key(expected),
                     clean(header["po_status"]), row["ordered_qty"], row["received_qty"], row["unit_cost"],
                     str(ordered_cost), str(received_cost), 1))
    sql_rows(connection, "fact_purchase_order_line", [
        "po_item_id", "purchase_order_id", "warehouse_key", "supplier_key", "officer_key", "inventory_item_key",
        "order_date_key", "expected_delivery_date_key", "po_status", "ordered_qty", "received_qty", "unit_cost",
        "ordered_cost", "received_cost", "line_count",
    ], rows)


def load_inventory(connection, keys):
    rows = []
    for row in read_csv(SILVER / "branch_inventory_transactions" / "branch_inventory_transactions.csv"):
        when = as_datetime(row["transaction_datetime"])
        rows.append((clean(row["transaction_id"]), keys["branch"][row["branch_id"]],
                     keys["inventory"][row["inventory_item_id"]], date_key(when.date()), time_key(when.time()),
                     clean(row["transaction_type"]), row["quantity_change"], clean(row["reference_id"]), 1))
    sql_rows(connection, "fact_branch_inventory_transaction", [
        "transaction_id", "branch_key", "inventory_item_key", "transaction_date_key", "transaction_time_key",
        "transaction_type", "quantity_change", "reference_id", "transaction_count",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "inventory_movements" / "inventory_movements.csv"):
        when = as_datetime(row["movement_datetime"])
        rows.append((clean(row["movement_id"]), keys["warehouse"][row["warehouse_id"]],
                     keys["inventory"][row["inventory_item_id"]], date_key(when.date()), time_key(when.time()),
                     clean(row["movement_type"]), row["quantity_change"], clean(row["reference_id"]), 1))
    sql_rows(connection, "fact_warehouse_inventory_movement", [
        "movement_id", "warehouse_key", "inventory_item_key", "movement_date_key", "movement_time_key",
        "movement_type", "quantity_change", "reference_id", "movement_count",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "branch_inventory" / "branch_inventory.csv"):
        when = as_datetime(row["last_updated_at"])
        rows.append((keys["branch"][row["branch_id"]], keys["inventory"][row["inventory_item_id"]],
                     date_key(when.date()), when, row["quantity_on_hand"], row["reorder_level"]))
    sql_rows(connection, "fact_branch_inventory_snapshot", [
        "branch_key", "inventory_item_key", "snapshot_date_key", "snapshot_at", "quantity_on_hand", "reorder_level",
    ], rows)

    rows = []
    for row in read_csv(SILVER / "warehouse_inventory" / "warehouse_inventory.csv"):
        when = as_datetime(row["last_updated_at"])
        rows.append((keys["warehouse"][row["warehouse_id"]], keys["inventory"][row["inventory_item_id"]],
                     date_key(when.date()), when, row["quantity_on_hand"], row["reserved_quantity"], row["available_quantity"]))
    sql_rows(connection, "fact_warehouse_inventory_snapshot", [
        "warehouse_key", "inventory_item_key", "snapshot_date_key", "snapshot_at", "quantity_on_hand",
        "reserved_quantity", "available_quantity",
    ], rows)


def check_count(connection, table, expected):
    cursor = connection.cursor()
    cursor.execute(f"SELECT COUNT(*) FROM {table}")
    actual = cursor.fetchone()[0]
    cursor.close()
    result = "PASS" if actual == expected else "FAIL"
    print(f"{result}: {table} has {actual} rows (source has {expected})")
    if actual != expected:
        raise ValueError(f"Row count mismatch for {table}: expected {expected}, got {actual}")


def verify_load(connection):
    """Check fact row counts and compare key totals with the source/Gold CSVs."""
    simple_checks = [
        ("dim_branch", "branches"),
        ("dim_warehouse", "warehouses"),
        ("dim_customer", "customers"),
        ("dim_food_menu", "food_menu"),
        ("dim_inventory_item", "inventory_items"),
        ("dim_supplier", "suppliers"),
        ("dim_procurement_officer", "procurement_officers"),
        ("bridge_branch_warehouse_distance", "branch_warehouse_distances"),
        ("bridge_menu_item_ingredient", "menu_item_ingredients"),
        ("fact_menu_price", "menu_prices"),
    ]
    for table, source in simple_checks:
        path = SILVER / source / f"{source}.csv"
        check_count(connection, table, len(read_csv(path)))

    checks = [
        ("fact_sales_order_item", "order_items"),
        ("fact_order_lifecycle", "Gold/order_lifecycle"),
        ("fact_order_status_event", "order_status_history"),
        ("fact_replenishment_request", "replenishment_requests"),
        ("fact_replenishment_request_item", "Gold/replenishment_fulfillment"),
        ("fact_warehouse_allocation", "warehouse_allocations"),
        ("fact_shipment", "shipments"),
        ("fact_shipment_item", "shipment_items"),
        ("fact_purchase_order", "purchase_orders"),
        ("fact_purchase_order_line", "purchase_order_items"),
        ("fact_branch_inventory_transaction", "branch_inventory_transactions"),
        ("fact_warehouse_inventory_movement", "inventory_movements"),
        ("fact_branch_inventory_snapshot", "branch_inventory"),
        ("fact_warehouse_inventory_snapshot", "warehouse_inventory"),
        ("fact_replenishment_status_event", "replenishment_status_history"),
    ]
    for table, source in checks:
        if source.startswith("Gold/"):
            path = GOLD / source.split("/", 1)[1] / (source.split("/", 1)[1] + ".csv")
        else:
            path = SILVER / source / f"{source}.csv"
        check_count(connection, table, len(read_csv(path)))

    cursor = connection.cursor()
    cursor.execute("SELECT COUNT(*), SUM(quantity), SUM(net_sales_amount) FROM fact_sales_order_item")
    sales_lines, quantities, sales = cursor.fetchone()
    sales_gold = read_csv(GOLD / "branch_sales_hourly" / "branch_sales_hourly.csv")
    order_items = read_csv(SILVER / "order_items" / "order_items.csv")
    expected_sales = sum(Decimal(row["total_sales"]) for row in sales_gold)
    expected_quantity = sum(Decimal(row["quantity"]) for row in order_items)
    expected_orders = sum(int(row["order_count"]) for row in sales_gold)
    if (Decimal(str(sales)) != expected_sales or Decimal(str(quantities)) != expected_quantity
            or expected_orders != len({row["order_id"] for row in read_csv(SILVER / "orders" / "orders.csv")})):
        raise ValueError("Sales totals did not match branch_sales_hourly Gold")
    print(f"PASS: sales lines={sales_lines}, quantity={quantities}, net sales={sales}; Gold sales={expected_sales}, orders={expected_orders}")

    cursor.execute("SELECT COUNT(*), SUM(ABS(quantity_change)) FROM fact_branch_inventory_transaction WHERE transaction_type='Consumption' AND quantity_change < 0")
    event_count, consumed = cursor.fetchone()
    inventory_gold = read_csv(GOLD / "inventory_consumption_monthly" / "inventory_consumption_monthly.csv")
    gold_count = sum(int(row["consumption_transaction_count"]) for row in inventory_gold)
    gold_consumed = sum(Decimal(row["consumed_quantity"]) for row in inventory_gold)
    if event_count != gold_count or Decimal(str(consumed)) != gold_consumed:
        raise ValueError("Inventory consumption did not match monthly Gold metrics")
    print(f"PASS: consumption events={event_count}, quantity={consumed}; Gold events={gold_count}, quantity={gold_consumed}")

    cursor.execute("""
        SELECT b.branch_id, COUNT(DISTINCT a.request_item_id),
               COUNT(DISTINCT CASE WHEN a.allocation_sequence = 1 AND d.distance_km = (
                   SELECT MIN(d2.distance_km)
                   FROM bridge_branch_warehouse_distance d2
                   WHERE d2.branch_key = a.branch_key
               ) THEN a.request_item_id END)
        FROM fact_warehouse_allocation a
        JOIN dim_branch b ON b.branch_key = a.branch_key
        JOIN bridge_branch_warehouse_distance d
          ON d.branch_key = a.branch_key AND d.warehouse_key = a.warehouse_key
        GROUP BY b.branch_id
    """)
    actual_nearest = {branch: (allocated, matches) for branch, allocated, matches in cursor.fetchall()}
    expected_nearest = {}
    for row in read_csv(GOLD / "nearest_first_allocation" / "nearest_first_summary.csv"):
        expected_nearest[row["branch_id"]] = (int(row["allocated_request_items"]), int(row["nearest_first_matches"]))
    if actual_nearest != expected_nearest:
        raise ValueError("Nearest-first allocation totals did not match nearest_first_summary Gold")
    print(f"PASS: nearest-first item counts and matches agree by branch for {len(expected_nearest)} branches")

    cursor.execute("""
        SELECT COUNT(*), SUM(quantity_on_hand),
               SUM(quantity_on_hand <= reorder_level), SUM(quantity_on_hand = 0)
        FROM fact_branch_inventory_snapshot
    """)
    snapshot_count, stock_total, low_stock_count, zero_stock_count = cursor.fetchone()
    stock_gold = read_csv(GOLD / "inventory_stock_status" / "inventory_stock_status.csv")
    gold_stock_total = sum(Decimal(row["quantity_on_hand"]) for row in stock_gold)
    gold_low_stock = sum(row["stock_status"] != "ABOVE_REORDER_LEVEL" for row in stock_gold)
    gold_zero_stock = sum(Decimal(row["quantity_on_hand"]) == 0 for row in stock_gold)
    if (snapshot_count != len(stock_gold) or Decimal(str(stock_total)) != gold_stock_total
            or low_stock_count != gold_low_stock or zero_stock_count != gold_zero_stock):
        raise ValueError("Branch inventory status did not match inventory_stock_status Gold")
    print(f"PASS: inventory snapshot rows={snapshot_count}, quantity={stock_total}, low={low_stock_count}, zero={zero_stock_count}")

    cursor.execute("SELECT COUNT(*), SUM(ordered_qty), SUM(received_qty), SUM(ordered_cost), SUM(received_cost) FROM fact_purchase_order_line")
    line_count, ordered_qty, received_qty, ordered_cost, received_cost = cursor.fetchone()
    supplier_gold = read_csv(GOLD / "procurement_supplier_performance" / "supplier_performance.csv", delimiter=";")
    gold_ordered = sum(Decimal(row["total_ordered_cost"]) for row in supplier_gold)
    gold_received = sum(Decimal(row["total_received_cost"]) for row in supplier_gold)
    gold_lines = sum(int(row["purchase_order_line_count"]) for row in supplier_gold)
    gold_ordered_qty = sum(Decimal(row["total_ordered_qty"]) for row in supplier_gold)
    gold_received_qty = sum(Decimal(row["total_received_qty"]) for row in supplier_gold)
    if (line_count != gold_lines or Decimal(str(ordered_qty)) != gold_ordered_qty
            or Decimal(str(received_qty)) != gold_received_qty
            or Decimal(str(ordered_cost)) != gold_ordered or Decimal(str(received_cost)) != gold_received):
        raise ValueError("Purchase-order quantities, costs, or line counts did not match supplier Gold metrics")
    print(f"PASS: PO lines={line_count}, ordered qty={ordered_qty}, received qty={received_qty}, ordered cost={ordered_cost}, received cost={received_cost}")
    cursor.close()


def main():
    password = getpass.getpass("MySQL password (input stays hidden): ")
    connection = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=password,
        database=os.getenv("MYSQL_DATABASE", "restaurant_dwh"),
        autocommit=False,
    )

    try:
        write_dates_and_times(connection)
        keys = load_dimensions(connection)
        load_reference_tables(connection, keys)
        load_sales_and_orders(connection, keys)
        load_replenishment(connection, keys)
        load_shipments(connection, keys)
        load_purchase_orders(connection, keys)
        load_inventory(connection, keys)
        verify_load(connection)
        print("Load and reconciliation completed successfully.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
