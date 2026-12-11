"""Build branch inventory consumption and current stock risk Gold extracts."""

import csv
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SILVER = ROOT / "data" / "silver"
GOLD = ROOT / "data" / "gold"
CENT = Decimal("0.01")


def read_rows(table):
    path = SILVER / table / (table + ".csv")
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def decimal(value, field):
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError):
        raise ValueError("Invalid decimal in {}: {!r}".format(field, value))


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_consumption():
    items = {row["inventory_item_id"]: row for row in read_rows("inventory_items")}
    transactions = read_rows("branch_inventory_transactions")
    grouped = defaultdict(lambda: {"quantity": Decimal("0"), "events": 0})
    source_consumption = 0

    for row in transactions:
        if row["transaction_type"].strip().casefold() != "consumption":
            continue
        change = decimal(row["quantity_change"], "quantity_change")
        if change >= 0:
            raise ValueError("Consumption transaction must decrease stock: {}".format(row["transaction_id"]))
        date = datetime.strptime(row["transaction_datetime"][:10], "%Y-%m-%d")
        key = (row["branch_id"], row["inventory_item_id"], date.strftime("%Y-%m"))
        grouped[key]["quantity"] += -change
        grouped[key]["events"] += 1
        source_consumption += -change

    out = []
    for (branch, item_id, month), agg in sorted(grouped.items()):
        item = items[item_id]
        out.append({
            "branch_id": branch,
            "inventory_item_id": item_id,
            "item_name": item["item_name"],
            "item_category": item["item_category"],
            "unit": item["unit"],
            "consumption_month": month,
            "consumed_quantity": str(agg["quantity"].quantize(CENT, rounding=ROUND_HALF_UP)),
            "consumption_transaction_count": agg["events"],
        })

    output_total = sum((Decimal(row["consumed_quantity"]) for row in out), Decimal("0"))
    if output_total.quantize(CENT) != source_consumption.quantize(CENT):
        raise ValueError("Monthly Gold consumption does not reconcile to source Consumption transactions")

    columns = ["branch_id", "inventory_item_id", "item_name", "item_category", "unit",
               "consumption_month", "consumed_quantity", "consumption_transaction_count"]
    write_csv(GOLD / "inventory_consumption_monthly" / "inventory_consumption_monthly.csv", columns, out)
    return len(transactions), sum(row["events"] for row in grouped.values()), len(out), source_consumption


def build_stock_status():
    items = {row["inventory_item_id"]: row for row in read_rows("inventory_items")}
    inventory = read_rows("branch_inventory")
    out = []
    below = zero = 0

    for row in sorted(inventory, key=lambda r: (r["branch_id"], r["inventory_item_id"])):
        quantity = decimal(row["quantity_on_hand"], "quantity_on_hand")
        reorder = decimal(row["reorder_level"], "reorder_level")
        if quantity < 0:
            raise ValueError("Negative current stock at {} / {}".format(row["branch_id"], row["inventory_item_id"]))
        if quantity <= 0:
            status = "OUT_OF_STOCK"
            zero += 1
        elif quantity <= reorder:
            status = "AT_OR_BELOW_REORDER_LEVEL"
            below += 1
        else:
            status = "ABOVE_REORDER_LEVEL"
        item = items[row["inventory_item_id"]]
        out.append({
            "branch_id": row["branch_id"],
            "inventory_item_id": row["inventory_item_id"],
            "item_name": item["item_name"],
            "item_category": item["item_category"],
            "unit": item["unit"],
            "quantity_on_hand": str(quantity.quantize(CENT, rounding=ROUND_HALF_UP)),
            "reorder_level": str(reorder.quantize(CENT, rounding=ROUND_HALF_UP)),
            "stock_status": status,
            "snapshot_datetime": row["last_updated_at"],
        })

    columns = ["branch_id", "inventory_item_id", "item_name", "item_category", "unit",
               "quantity_on_hand", "reorder_level", "stock_status", "snapshot_datetime"]
    write_csv(GOLD / "inventory_stock_status" / "inventory_stock_status.csv", columns, out)
    return len(out), below, zero


if __name__ == "__main__":
    tx_rows, consumption_events, months, consumed = build_consumption()
    stock_rows, below_reorder, out_of_stock = build_stock_status()
    print("Inventory consumption transactions read: {}".format(tx_rows))
    print("Consumption events aggregated: {}".format(consumption_events))
    print("Branch/item/month rows written: {}".format(months))
    print("Consumed quantity reconciled: {}".format(consumed.quantize(CENT)))
    print("Current branch/item inventory rows written: {}".format(stock_rows))
    print("Current stock at/below reorder level: {}".format(below_reorder))
    print("Current zero-stock items: {}".format(out_of_stock))
