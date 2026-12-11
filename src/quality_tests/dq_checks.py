import csv
import os
from decimal import Decimal, ROUND_HALF_UP

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SILVER_DIR = os.path.join(PROJECT_ROOT, "data", "silver")
MANIFEST = os.path.join(PROJECT_ROOT, "data", "sample_manifest.csv")

PRIMARY_KEYS = {
    "branches": ["branch_id"], "warehouses": ["warehouse_id"],
    "branch_warehouse_distances": ["branch_id", "warehouse_id"],
    "food_menu": ["item_id"], "menu_prices": ["item_id", "branch_id", "valid_from"],
    "customers": ["customer_id"], "inventory_items": ["inventory_item_id"],
    "menu_item_ingredients": ["item_id", "inventory_item_id"],
    "suppliers": ["supplier_id"], "procurement_officers": ["officer_id"],
    "orders": ["order_id"], "order_items": ["order_item_id"],
    "order_status_history": ["status_event_id"],
    "branch_inventory": ["branch_id", "inventory_item_id"],
    "branch_inventory_transactions": ["transaction_id"],
    "replenishment_requests": ["request_id"],
    "replenishment_request_items": ["request_item_id"],
    "replenishment_status_history": ["status_event_id"],
    "warehouse_inventory": ["warehouse_id", "inventory_item_id"],
    "warehouse_allocations": ["allocation_id"], "inventory_movements": ["movement_id"],
    "shipments": ["shipment_id"], "shipment_items": ["shipment_item_id"],
    "purchase_orders": ["purchase_order_id"], "purchase_order_items": ["po_item_id"],
}
FK_CHECKS = [
    ("orders", "branch_id", "branches", "branch_id"),
    ("orders", "customer_id", "customers", "customer_id"),
    ("order_items", "order_id", "orders", "order_id"),
    ("order_items", "item_id", "food_menu", "item_id"),
    ("order_status_history", "order_id", "orders", "order_id"),
    ("replenishment_requests", "branch_id", "branches", "branch_id"),
    ("warehouse_allocations", "warehouse_id", "warehouses", "warehouse_id"),
    ("shipments", "request_id", "replenishment_requests", "request_id"),
    ("purchase_orders", "warehouse_id", "warehouses", "warehouse_id"),
    ("purchase_orders", "supplier_id", "suppliers", "supplier_id"),
    ("purchase_order_items", "purchase_order_id", "purchase_orders", "purchase_order_id"),
    ("inventory_movements", "warehouse_id", "warehouses", "warehouse_id"),
]
CENT = Decimal("0.01")
issues = []
manifest_rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8-sig", newline="")))
tables = {}
all_keys = {}

print("SILVER DATA QUALITY CHECKS")
print("Table                            Rows    Schema  Null PK  Dup PK")
for manifest_row in manifest_rows:
    file_name = manifest_row["file_name"]
    table = file_name[:-4] if file_name.endswith(".csv") else file_name
    path = os.path.join(SILVER_DIR, table, table + ".csv")
    if not os.path.exists(path):
        print("{:<32} MISSING FILE".format(table))
        issues.append("{}: file missing in Silver".format(table))
        continue
    expected = [column.strip() for column in manifest_row["columns"].split(",")]
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        actual = reader.fieldnames or []
        schema_ok = actual == expected
        if not schema_ok:
            issues.append("{}: column mismatch: got {}, expected {}".format(table, actual, expected))
        keys = set()
        nulls = duplicates = rows = 0
        pk = PRIMARY_KEYS[table]
        if not all(column in actual for column in pk):
            issues.append("{}: primary key column(s) {} missing".format(table, pk))
        else:
            for row in reader:
                rows += 1
                values = tuple((row.get(column) or "").strip() for column in pk)
                if any(value == "" for value in values):
                    nulls += 1
                elif values in keys:
                    duplicates += 1
                else:
                    keys.add(values)
        all_keys[table] = keys
        if nulls:
            issues.append("{}: {} null primary keys".format(table, nulls))
        if duplicates:
            issues.append("{}: {} duplicate primary keys".format(table, duplicates))
        print("{:<32} {:>8}  {:<7} {:>8} {:>8}".format(table, rows, "OK" if schema_ok else "FAIL", nulls, duplicates))

print("\nORDER ITEM FINANCIAL CHECKS")
path = os.path.join(SILVER_DIR, "order_items", "order_items.csv")
bad_qty = bad_price = bad_discount = bad_math = 0
with open(path, encoding="utf-8-sig", newline="") as stream:
    for row in csv.DictReader(stream):
        quantity = Decimal(row["quantity"]); price = Decimal(row["unit_price"]); discount = Decimal(row["discount_amount"])
        total = Decimal(row["line_total"])
        bad_qty += quantity <= 0
        bad_price += price < 0
        bad_discount += discount < 0
        calculated = (quantity * price - discount).quantize(CENT, rounding=ROUND_HALF_UP)
        bad_math += calculated != total.quantize(CENT, rounding=ROUND_HALF_UP)
print("quantity <= 0: {} | unit_price < 0: {} | discount < 0: {} | total mismatches: {}".format(bad_qty, bad_price, bad_discount, bad_math))
if bad_qty + bad_price + bad_discount + bad_math:
    issues.append("order_items financial check failed: qty={}, price={}, discount={}, math={}".format(bad_qty, bad_price, bad_discount, bad_math))

print("\nFOREIGN KEY CHECKS")
for child, child_col, parent, parent_col in FK_CHECKS:
    path = os.path.join(SILVER_DIR, child, child + ".csv")
    parent_keys = all_keys.get(parent, set())
    parent_index = next((i for i, col in enumerate(PRIMARY_KEYS[parent]) if col == parent_col), None)
    if parent_index is None or not os.path.exists(path):
        issues.append("FK check unavailable: {}.{} -> {}.{}".format(child, child_col, parent, parent_col))
        continue
    valid = {key[parent_index] for key in parent_keys}
    orphans = 0
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if child_col not in (reader.fieldnames or []):
            issues.append("FK child column missing: {}.{}".format(child, child_col)); continue
        for row in reader:
            value = (row.get(child_col) or "").strip()
            if not value or value not in valid:
                orphans += 1
    print("{:<32} {} -> {}: {}".format(child + "." + child_col, parent, parent_col, "OK" if not orphans else "{} orphans".format(orphans)))
    if orphans:
        issues.append("FK {}.{} -> {}.{}: {} orphan rows".format(child, child_col, parent, parent_col, orphans))

print("\nSUMMARY")
if issues:
    print("{} issue(s)".format(len(issues)))
    for number, issue in enumerate(issues, 1):
        print("{}. {}".format(number, issue))
    raise SystemExit(1)
print("ALL CHECKS PASSED")
