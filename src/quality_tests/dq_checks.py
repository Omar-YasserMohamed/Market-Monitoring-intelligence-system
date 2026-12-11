import os
import pandas as pd

# ── Paths ──────────────────────────────────────────────────────────────
# Go 2 folders up from src/quality_tests/dq_checks.py to reach project root
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR     = os.path.join(PROJECT_ROOT, "data")
SILVER_DIR   = os.path.join(DATA_DIR, "silver")
MANIFEST     = os.path.join(DATA_DIR, "sample_manifest.csv")

# ── Primary Keys for all 25 tables ─────────────────────────────────────
# Some tables have 1 primary key column; bridge/inventory tables have 2 or 3.
PRIMARY_KEYS = {
    "branches":                      ["branch_id"],
    "warehouses":                    ["warehouse_id"],
    "branch_warehouse_distances":    ["branch_id", "warehouse_id"],
    "food_menu":                     ["item_id"],
    "menu_prices":                   ["item_id", "branch_id", "valid_from"],
    "customers":                     ["customer_id"],
    "inventory_items":               ["inventory_item_id"],
    "menu_item_ingredients":         ["item_id", "inventory_item_id"],
    "suppliers":                     ["supplier_id"],
    "procurement_officers":          ["officer_id"],
    "orders":                        ["order_id"],
    "order_items":                   ["order_item_id"],
    "order_status_history":          ["status_event_id"],
    "branch_inventory":              ["branch_id", "inventory_item_id"],
    "branch_inventory_transactions": ["transaction_id"],
    "replenishment_requests":        ["request_id"],
    "replenishment_request_items":   ["request_item_id"],
    "replenishment_status_history":  ["status_event_id"],
    "warehouse_inventory":           ["warehouse_id", "inventory_item_id"],
    "warehouse_allocations":         ["allocation_id"],
    "inventory_movements":           ["movement_id"],
    "shipments":                     ["shipment_id"],
    "shipment_items":                ["shipment_item_id"],
    "purchase_orders":               ["purchase_order_id"],
    "purchase_order_items":          ["po_item_id"],
}

print("=" * 65)
print("  SILVER DATA QUALITY CHECKS — STARTING")
print("=" * 65)

manifest_df = pd.read_csv(MANIFEST)

# We'll keep all tables in a dict so we can run FK checks at the end
silver_tables = {}
issues_found  = []

# ── Check 1 & 2: Schema, Null PKs, and Duplicate PKs ───────────────────
print("\n[1] Checking Schema, Null PKs, and Duplicate PKs (25 tables)...")
print(f"  {'Table':<32} {'Rows':>8}  {'Schema':<8} {'Null PK':>7} {'Dup PK':>7}")
print(f"  {'-'*32} {'-'*8}  {'-'*8} {'-'*7} {'-'*7}")

for _, row in manifest_df.iterrows():
    table_name    = row["file_name"].replace(".csv", "")
    expected_cols = [c.strip() for c in row["columns"].split(",")]
    silver_path   = os.path.join(SILVER_DIR, table_name, f"{table_name}.csv")

    if not os.path.exists(silver_path):
        print(f"  {table_name:<32}  MISSING FILE!")
        issues_found.append(f"{table_name}: file missing in Silver")
        continue

    df = pd.read_csv(silver_path, low_memory=False)
    silver_tables[table_name] = df

    # Check column names match manifest
    actual_cols = list(df.columns)
    schema_ok   = (actual_cols == expected_cols)
    schema_str  = "OK" if schema_ok else "MISMATCH"
    if not schema_ok:
        issues_found.append(
            f"{table_name}: column mismatch -> got {actual_cols}, expected {expected_cols}"
        )

    # Check Primary Key nulls and duplicates (only if PK columns exist)
    pk_cols = PRIMARY_KEYS[table_name]
    if all(col in df.columns for col in pk_cols):
        null_pks = int(df[pk_cols].isnull().any(axis=1).sum())
        dup_pks  = int(df.duplicated(subset=pk_cols).sum())
    else:
        null_pks = -1
        dup_pks  = -1
        issues_found.append(f"{table_name}: PK column(s) {pk_cols} not found in file")

    if null_pks > 0:
        issues_found.append(f"{table_name}: {null_pks} null primary keys")
    if dup_pks > 0:
        issues_found.append(f"{table_name}: {dup_pks} duplicate primary keys")

    print(f"  {table_name:<32} {len(df):>8}  {schema_str:<8} {null_pks:>7} {dup_pks:>7}")

# ── Check 3: Financial Math on order_items ─────────────────────────────
print("\n[2] Checking Financial Totals on order_items...")
oi = silver_tables["order_items"]

bad_qty      = int((oi["quantity"] <= 0).sum())
bad_price    = int((oi["unit_price"] < 0).sum())
bad_discount = int((oi["discount_amount"] < 0).sum())

expected_total = (oi["quantity"] * oi["unit_price"] - oi["discount_amount"]).round(2)
actual_total   = oi["line_total"].round(2)
bad_math       = int((expected_total != actual_total).sum())

print(f"  quantity <= 0              : {bad_qty}")
print(f"  unit_price < 0             : {bad_price}")
print(f"  discount_amount < 0        : {bad_discount}")
print(f"  line_total math mismatches : {bad_math}")

if bad_qty + bad_price + bad_discount + bad_math > 0:
    issues_found.append(
        f"order_items financial check failed (qty={bad_qty}, price={bad_price}, disc={bad_discount}, math={bad_math})"
    )

# ── Check 4: Foreign Key Integrity ─────────────────────────────────────
print("\n[3] Checking Foreign Key Integrity...")

fk_checks = [
    ("orders",                 "branch_id",         "branches",               "branch_id"),
    ("orders",                 "customer_id",       "customers",              "customer_id"),
    ("order_items",            "order_id",          "orders",                 "order_id"),
    ("order_items",            "item_id",           "food_menu",              "item_id"),
    ("order_status_history",   "order_id",          "orders",                 "order_id"),
    ("replenishment_requests", "branch_id",         "branches",               "branch_id"),
    ("warehouse_allocations",  "warehouse_id",      "warehouses",             "warehouse_id"),
    ("shipments",              "request_id",        "replenishment_requests", "request_id"),
    ("purchase_orders",        "warehouse_id",      "warehouses",             "warehouse_id"),
    ("purchase_orders",        "supplier_id",       "suppliers",              "supplier_id"),
    ("purchase_order_items",   "purchase_order_id", "purchase_orders",        "purchase_order_id"),
    ("inventory_movements",    "warehouse_id",      "warehouses",             "warehouse_id"),
]

for child_tbl, child_col, parent_tbl, parent_col in fk_checks:
    child_df  = silver_tables[child_tbl]
    parent_df = silver_tables[parent_tbl]

    if child_col not in child_df.columns or parent_col not in parent_df.columns:
        print(f"  SKIP  {child_tbl}.{child_col} -> {parent_tbl}.{parent_col} (missing column)")
        issues_found.append(f"FK check skipped: {child_tbl}.{child_col} -> {parent_tbl}.{parent_col}")
        continue

    orphan_count = int((~child_df[child_col].isin(parent_df[parent_col])).sum())
    status = "OK" if orphan_count == 0 else f"FAIL ({orphan_count} orphans)"
    print(f"  {child_tbl + '.' + child_col:<40} -> {parent_tbl + '.' + parent_col:<28} : {status}")
    if orphan_count > 0:
        issues_found.append(f"FK {child_tbl}.{child_col} -> {parent_tbl}.{parent_col}: {orphan_count} orphan rows")

# ── Summary ────────────────────────────────────────────────────────────
print("\n" + "=" * 65)
print("  DATA QUALITY SUMMARY")
print("=" * 65)
if len(issues_found) == 0:
    print("  ALL CHECKS PASSED! Silver layer is 100% clean and ready for Gold.")
else:
    print(f"  FOUND {len(issues_found)} ISSUE(S):")
    for idx, issue in enumerate(issues_found, 1):
        print(f"  {idx}. {issue}")
print("=" * 65)
