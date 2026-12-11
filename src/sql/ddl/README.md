# MySQL DWH grain and source mapping

## Grain recommendation

Keep each fact at the lowest useful event/line grain in its source. Never join independent one-to-many tables into a single fact load: doing so multiplies measures such as sales, shipment quantities, and allocations.

| Fact | One row represents | Source and key | Why this grain |
|---|---|---|---|
| `fact_sales_order_item` | One menu item line in an order | Silver `order_items.order_item_id` | Retains item, quantity, actual charged unit price, discount, and line total; order headers join once per line. |
| `fact_order_lifecycle` | One order | Gold `order_lifecycle.order_id`, enriched from Silver `orders` | Lifecycle stages belong to an order; prevents status history or item lines from multiplying duration/order counts. |
| `fact_order_status_event` | One status event | Silver `order_status_history.status_event_id` | Preserves multiple timestamped transitions for an order. |
| `fact_replenishment_request` | One request header | Silver `replenishment_requests.request_id` | Correct request count/status grain independent of item and status-event count. |
| `fact_replenishment_request_item` | One requested inventory item | Gold `replenishment_fulfillment.request_item_id` | Keeps requested, allocated, unfulfilled quantities and rate together without allocation fanout. |
| `fact_warehouse_allocation` | One allocation contribution | Silver `warehouse_allocations.allocation_id` | Preserves each warehouse, sequence, time, and allocated amount. |
| `fact_shipment` | One shipment header | Silver `shipments.shipment_id` | Measures dispatch/receipt timing once per shipment. |
| `fact_shipment_item` | One item line in a shipment | Silver `shipment_items.shipment_item_id` | Preserves shipped and received quantities without duplicating the shipment header measures. |
| `fact_purchase_order` | One purchase order header | Silver `purchase_orders.purchase_order_id` | Correct PO count and order/expected-delivery dates. |
| `fact_purchase_order_line` | One purchased inventory-item line | Silver `purchase_order_items.po_item_id` | Correct grain for ordered/received units and extended costs. |
| `fact_branch_inventory_transaction` | One branch stock transaction | Silver `branch_inventory_transactions.transaction_id` | Keeps the signed stock change and event type at event grain. |
| `fact_warehouse_inventory_movement` | One warehouse stock movement | Silver `inventory_movements.movement_id` | Keeps each signed warehouse movement distinct. |
| `fact_branch_inventory_snapshot` | One branch/item at one snapshot time | Silver `branch_inventory` composite key + `last_updated_at` | Snapshot quantities are semi-additive over time; the timestamp is part of the grain. |
| `fact_warehouse_inventory_snapshot` | One warehouse/item at one snapshot time | Silver `warehouse_inventory` composite key + `last_updated_at` | Preserves on-hand, reserved, and available balances per snapshot. |
| `fact_replenishment_status_event` | One request status event | Silver `replenishment_status_history.status_event_id` | Preserves repeated request transitions and their times. |

The raw branch inventory snapshot contains 100 rows at `2026-10-31 23:59:00`; it has no historical snapshots or explicit stockout event type. The stock-status Gold output can report the observed snapshot and reorder risk, but the project cannot claim historical stockout counts/duration from this input alone.

## Conformed dimensions and mapping rules

Dimension surrogate keys are `BIGINT UNSIGNED AUTO_INCREMENT`. Keep source/business IDs as `VARCHAR`; values such as `BR001`, `C000001`, `MENU0001`, `ORD0000001`, and `OL000000101` are identifiers, not numbers. Dimensions use Type 1 because the supplied data is a current-state extract with no effective-dated attribute history. Add Type 2 history only if historical dimension versions become available and a business requirement calls for it.

| Dimension / relation | Silver source and mapping | Used by |
|---|---|---|
| `dim_branch` | `branches`: `branch_id`, name, city, address, active flag. No `region` field exists. | Sales, order lifecycle/events, replenishment, allocation, shipment, branch inventory. |
| `dim_warehouse` | `warehouses`: `warehouse_id`, name, city, address, active flag. | Allocation, PO, warehouse movement/snapshot, officer. |
| `dim_customer` | `customers`: keep `customer_id`; map `created_at` as the source creation timestamp. Do not relabel it registration date without a business definition. | Sales and order lifecycle. |
| `dim_food_menu` | `food_menu`: `item_id`, item name, category, cuisine. | Sales, menu price, recipe bridge. |
| `dim_inventory_item` | `inventory_items`: `inventory_item_id`, item name/category/unit. Keep units for interpreting quantity measures. | Replenishment, allocation, shipment lines, procurement, inventory. |
| `dim_supplier` | `suppliers`: `supplier_id`, supplier name, city. | Purchase orders and lines. |
| `dim_procurement_officer` | `procurement_officers`: `officer_id`, name; resolve source `warehouse_id` to `dim_warehouse.warehouse_key`. | Purchase orders and lines. |
| `dim_date` / `dim_time` | Generate from source timestamps; integer keys `YYYYMMDD` and `HHMMSS`. Use separate role-playing keys for placed, event, dispatch, receipt, order, and expected delivery dates. | All time-stamped facts. |
| `bridge_branch_warehouse_distance` | `branch_warehouse_distances`: resolve branch and warehouse business IDs; keep distance in km. | Allocation efficiency. |
| `bridge_menu_item_ingredient` | Consolidated Silver `menu_item_ingredients`: resolve food and inventory business IDs; retain `quantity_required` and unit. | Recipe/estimated ingredient use; do not treat as observed consumption. |
| `fact_menu_price` | Silver `menu_prices`: resolve `item_id` and `branch_id`; grain is branch, menu item, `valid_from`; preserve `valid_to` and price. | Price history/list-price analysis. |

## Measures and source-of-truth choices

- Sales: use `order_items.quantity`, `unit_price`, `discount_amount`, and `line_total`. Gross is `quantity * unit_price`; net is source `line_total` (reconcile to gross less discount). Do not substitute time-valid `menu_prices.selling_price` for the actual transaction unit price.
- Order attributes: `orders` provides branch/customer/channel/payment/current status and order timestamp. `order_status_history` is a separate event fact. Gold lifecycle provides one row per order; cancelled-order downstream timestamps and durations remain `NULL`.
- Replenishment: load request headers and status events from their Silver tables. Use Gold `replenishment_fulfillment` for the request-item-level allocated/unfulfilled measures; do not sum the separate allocation fact to obtain the same item totals in a joined query.
- Purchase orders: use Silver header and line tables. At line grain, derive ordered cost as `ordered_qty * unit_cost` and received cost as `received_qty * unit_cost`; compare grouped results with Gold supplier performance.
- Inventory: load event facts from branch transactions and warehouse movements. Build monthly consumption from negative branch transactions of type `Consumption`. Snapshot balances are semi-additive across time. Treat Gold monthly consumption and stock status as validation/BI outputs, not additional atomic facts.
- Gold `branch_sales_hourly`, `nearest_first_summary`, and `supplier_performance` are aggregates. Use them for reconciliation or data marts, not as substitutes for the atomic sales, allocation, and PO-line facts.

## Load order and implementation status

1. Populate `dim_date` and `dim_time`; load branch, warehouse, customer, food, inventory, supplier, and officer dimensions using source business IDs for lookups.
2. Load bridges and menu prices after their dimensions.
3. Load order and PO headers before corresponding line/event facts; create a source-key-to-surrogate-key lookup for each dimension.
4. Load atomic facts with unique source IDs and explicit date/time roles. Use transactions and upserts for repeatable batch runs.
5. Compare fact row counts and additive measures with Silver sources and the relevant Gold aggregates.

`01_star_schema.sql` was executed in MySQL Workbench against local MySQL 8.0.46 on 2026-12-11. Action Output showed successful database creation and all 27 table-creation statements with no reported errors. Refresh the Workbench schema list and verify the table count and constraints before beginning data loads.
