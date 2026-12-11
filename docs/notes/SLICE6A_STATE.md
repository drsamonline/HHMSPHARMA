# Slice 6A Working State — Reports & Registers

> **Status:** COMPLETE (2026-12-01)
> **Branch:** `feature/slice-4-pharmacy-sales`
> **Tag:** `v1.0.0-slice6a`
> **Previous:** `v1.0.0-slice5b` (commit `c9d408a`)

## Delivered
- `server/report_db.py` — `ReportDatabase` with 18 read-only report definitions:
  OPD case/cash/chargewise/departmentwise/doctorwise/deposit; IPD case/bill/chargewise/doctorwise/deposit/insurance;
  Pharmacy sales/itemwise/purchase/stock summary/expiry/GST. Date filters normalize `dd/MM/yyyy` to `YYYYMMDD` in SQL.
- `server/report_routes.py` — `GET /api/v1/reports/catalog` (permission-filtered) and
  `GET /api/v1/reports/{report_name}` with read-only `hms_reports` / `pharm_accounts` RBAC,
  404 for unknown reports, 400 for invalid dates.
- `server/app.py` — `ServerState.report_db` and reports router registration.
- `client/reports_ui.py` — grouped `ReportsDialog`, date/doctor/department filters, dynamic columns,
  right-aligned numerics, totals row and CSV export; no local database access.
- `client/api_client.py` — `report_catalog()` and `run_report(...)`.
- `client/ui_app.py` — `hms_reports` and `pharm_accounts` both open `ReportsDialog`
  (`pharm_accounts` opens the Pharmacy group).
- `tests/test_slice6a_reports.py` — OPD/IPD/pharmacy register totals, GST/stock checks,
  RBAC (Nurse vs Pharmacist), invalid report/date, catalog filtering and client purity.
- Docs updated: `CHANGELOG.md`, `TECH_DOCS.md`, `ADMIN_MANUAL.md` (§10 Reports & Registers),
  `upgrade_and_rollback.ps1` default tag.
- Rebuilt `dist/hms-pharmacy-server.exe` and `dist/hms-pharmacy-client.exe`;
  archive created at `archives/v1.0.0-slice6a/`.

## Verification
- `pytest tests/test_slice6a_reports.py -q` → 4 passed.
- `pytest tests -q` → 24 passed.
- `PYTHONPATH=. GUI_TEST_MODE=1 python client/run_client.py` → exit 0.
- `client.reports_ui`/`client.ui_app` import without loading `sqlite3`.

## Follow-ups
- `pharm_expiry` assumes legacy expiry format `dd/MM/yyyy`; adjust if `MM/YYYY` data is found.
- Reports are read-only and un-audited by design.
- Payroll and hospital internal inventory reports remain for later Slice 6 sub-slices.
