# Data warehouse SQL drafts

`datawarehouse_edited.sql` and `datawarehouse_edited_2.sql` are consecutive parts of one proposed warehouse script. They are not competing versions. Together they define a small sales star schema with date, time, branch, customer, and menu item dimensions plus a sales fact.

MySQL 8 is the selected warehouse platform for this project, so the dialect is appropriate. Keep these files as drafts until they are aligned with the delivered Silver data and the agreed DWH scope:

- Preserve the source business identifiers as text (`BR001`, `C000001`, `MENU0001`, `ORD0000001`) rather than integer keys. Add separate generated warehouse surrogate keys if desired.
- Align `fact_sales` grain to source order items (`order_item_id`); the source has no `order_line_number` column.
- Map customer registration date from `created_at` only after confirming that is the intended business meaning.
- Remove or define `dim_branch.region`; it is absent from `branches.csv`.
- Confirm the target MySQL server version and review MySQL-specific DDL/DML behavior, constraints, indexes, and idempotent rerun behavior.
- Expand the model to the project scope, which includes order lifecycle, inventory, replenishment, warehouse allocation, shipment, and procurement data, as appropriate to the agreed DWH design.
- Review fact measures and relationships against the Silver/Gold schemas, then implement and validate the MySQL DDL.

The two source files are retained unchanged here for reference. Their MySQL dialect fits the selected platform, but they are not yet source-aligned or validated as the project's complete warehouse schema.
