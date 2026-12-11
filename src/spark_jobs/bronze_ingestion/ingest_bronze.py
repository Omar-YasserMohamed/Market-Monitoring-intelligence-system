import os
import pandas as pd
from datetime import datetime, date

# ── Paths ──────────────────────────────────────────────────────────────
# Go 3 folders up from this file to reach the project root
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

DATA_DIR     = os.path.join(PROJECT_ROOT, "data")          # where the CSVs are
BRONZE_DIR   = os.path.join(DATA_DIR, "bronze")            # where we will save bronze output
MANIFEST     = os.path.join(DATA_DIR, "sample_manifest.csv")  # the file that lists all 25 tables

TODAY        = date.today().isoformat()      # "2026-12-01"  → used as folder name
INGESTED_AT  = datetime.now().isoformat()    # "2026-12-01T00:10:00" → stored inside the file

# ── Step 1: Read the manifest ──────────────────────────────────────────
# The manifest tells us: which files exist and how many rows each should have
manifest_df = pd.read_csv(MANIFEST)

print("=" * 55)
print("  BRONZE INGESTION — STARTING")
print(f"  Partition date : {TODAY}")
print("=" * 55)

# We'll collect results to show a summary at the end
results = []

# ── Step 2: Loop over every table in the manifest ─────────────────────
for i, row in manifest_df.iterrows():

    file_name     = row["file_name"]           # e.g. "orders.csv"
    expected_rows = int(row["row_count"])       # e.g. 100000
    table_name    = file_name.replace(".csv", "")  # e.g. "orders"

    csv_path = os.path.join(DATA_DIR, file_name)

    print(f"  Processing: {file_name} ...", end="  ")

    # ── Step 3: Read the CSV ─────────────────────────────────────────
    df = pd.read_csv(csv_path, low_memory=False)

    actual_rows = len(df)

    # ── Step 4: Add metadata columns ─────────────────────────────────
    # These two columns are NOT in the original CSV.
    # We add them so we always know: when was this loaded? from which file?
    df["_ingested_at"] = INGESTED_AT
    df["_source_file"] = file_name

    # ── Step 5: Save as Parquet ───────────────────────────────────────
    # Folder structure: data/bronze/orders/ingestion_date=2026-12-01/
    output_folder = os.path.join(BRONZE_DIR, table_name, f"ingestion_date={TODAY}")
    output_file   = os.path.join(output_folder, f"{table_name}.parquet")

    os.makedirs(output_folder, exist_ok=True)   # create folders if they don't exist
    df.to_parquet(output_file, index=False, compression="snappy")

    # ── Step 6: Validate row count ────────────────────────────────────
    if actual_rows == expected_rows:
        status = "OK"
    else:
        status = f"MISMATCH  (got {actual_rows}, expected {expected_rows})"

    print(status)
    results.append((table_name, actual_rows, expected_rows, status))

# ── Step 7: Print summary ─────────────────────────────────────────────
print()
print("=" * 55)
print("  SUMMARY")
print("=" * 55)
print(f"  {'Table':<40} {'Rows':>8}   Check")
print(f"  {'-'*40} {'-'*8}   -----")
for table_name, actual, expected, status in results:
    print(f"  {table_name:<40} {actual:>8}   {status}")

ok_count   = sum(1 for _, _, _, s in results if s == "OK")
fail_count = len(results) - ok_count

print()
print(f"  Tables OK      : {ok_count}")
print(f"  Tables failed  : {fail_count}")
print(f"  Bronze saved to: {BRONZE_DIR}")
print("=" * 55)
