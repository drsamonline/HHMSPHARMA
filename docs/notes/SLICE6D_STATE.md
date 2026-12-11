# Slice 6D Working State — Hospital Internal Inventory

> **Status:** COMPLETE (2026-12-01)
> **Branch:** `feature/slice-4-pharmacy-sales`
> **Tag:** `v1.0.0-slice6d`
> **Previous:** `v1.0.0-slice6c` (commit `c997ae6`)

## Scope
`hms_inventory` existed only as a menu/permission entry. This slice adds the hospital
store module (sites, item master, inward, issue/consumption, stock) and the four
inventory reports that depend on it. Pharmacy stock remains a separate module.

## Delivered
- `server/inventory_db.py` — `InventoryDatabase` with `int_site`, `int_item`,
  `int_stock` and `int_txn`. Inward receipts post a moving-average rate; issues
  transfer store → department with an insufficient-stock guard; every movement is a
  signed ledger row with per-type voucher numbering. Master deletes are refused once
  movements exist.
- `server/inventory_routes.py` — `/api/v1/hms/inventory/{sites,items,inward,issue,
  transactions,stock}` under `hms_inventory` RBAC, CRUD flags and audit rows
  (`InvSite`, `InvItem`, `InvInward`, `InvIssue`).
- `server/app.py` — `ServerState.inventory_db` and inventory router registration.
- `server/report_db.py` — new **Inventory** group: `inv_stock_summary`,
  `inv_stock_ledger`, `inv_issue_register`, `inv_reorder_status`. Department filter
  maps to the site name; issue quantities display as issued (positive).
- `client/inventory_ui.py` — `InventoryDialog` with Items & Sites, Inward,
  Issue / Consumption and Stock tabs; no `sqlite3`.
- `client/api_client.py` — inventory site/item/inward/issue/transaction/stock calls.
  `client/ui_app.py` — `hms_inventory` opens `InventoryDialog`.
  `client/reports_ui.py` — report tree now includes the Inventory group.
- `tests/test_slice6d_inventory.py` — masters/validation, inward + issue stock
  movement, insufficient stock, all four reports, delete guards, RBAC and audit.
- Docs updated: `CHANGELOG.md`, `TECH_DOCS.md` (version `1.0.0-slice6d`, API rows,
  inventory tables), `ADMIN_MANUAL.md` (§12 Hospital Internal Inventory),
  `upgrade_and_rollback.ps1` default tag.
- Rebuilt `dist/hms-pharmacy-server.exe` and `dist/hms-pharmacy-client.exe`;
  archive created at `archives/v1.0.0-slice6d/`.

## Verification
- `pytest tests/test_slice6d_inventory.py -q` → 3 passed.
- `pytest tests -q` → 35 passed, 1 pre-existing `StarletteDeprecationWarning`.
- `PYTHONPATH=. GUI_TEST_MODE=1 python client/run_client.py` → exit 0.

## Follow-ups
- No opening-stock entry, transfer-between-stores-only voucher, breakage/missing,
  production/conversion, or year-end valuation closing screens from `inventory.pbl`.
- Inward/issue vouchers are create-only (no edit/delete reversal like the pharmacy
  purchase module); corrections require a reversing entry.
- Stock valuation uses a moving-average rate, not the legacy FIFO/site-wise valuation
  report.
- Not verified: interactive use of `InventoryDialog` in a real desktop session (API
  tests plus the headless client smoke only).
