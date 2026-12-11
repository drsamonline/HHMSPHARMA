# Slice 6B Working State — Report Hardening

> **Status:** COMPLETE (2026-12-01)
> **Branch:** `feature/slice-4-pharmacy-sales`
> **Tag:** `v1.0.0-slice6b`
> **Previous:** `v1.0.0-slice6a` (commit `886e831`)

## Scope
Follow-ups carried over from Slice 6A: legacy expiry formats, auditing of report
runs/exports, and a printable report layout. Payroll and hospital internal
inventory reports are **not** in this slice (no payroll or internal-inventory
modules exist yet — see Follow-ups).

## Delivered
- `server/report_db.py` — `normalize_expiry()` accepts `dd/MM/yyyy`, `MM/YYYY`,
  `MM-YYYY`, `YYYY-MM` and `YYYY-MM-DD`; `_r_pharm_expiry` normalizes, filters and
  sorts in Python so mixed legacy expiry text is no longer dropped. `to_csv()`
  renders any report result as CSV (headings, rows, TOTAL row). Report results now
  echo the applied `filters`.
- `server/report_routes.py` — report runs append `Report`/`RUN` audit rows;
  new `GET /api/v1/reports/{report_name}/export` returns UTF-8-BOM CSV from the
  same permission-checked query and appends `Report`/`EXPORT`.
- `client/api_client.py` — `export_report()` downloads the audited CSV; report
  query strings are now URL-encoded via `urlencode`.
- `client/reports_ui.py` — **Export CSV** saves the server-rendered CSV (so exports
  cannot bypass the audit log); new **Print / Preview** renders an A4-friendly HTML
  page (hospital/pharmacy header, filters, rows, TOTAL, timestamp) and opens it in
  the default browser. Still zero `sqlite3` usage.
- `tests/test_slice6b_report_hardening.py` — expiry format normalization, mixed
  `MM/YYYY` batch filtering/sorting, RUN/EXPORT audit rows, CSV content, export
  RBAC/404/400/401 and print-layout escaping.
- Docs updated: `CHANGELOG.md`, `TECH_DOCS.md` (version `1.0.0-slice6b`, export API
  row), `ADMIN_MANUAL.md` (§10 printing, expiry data, audit trail),
  `upgrade_and_rollback.ps1` default tag.
- Rebuilt `dist/hms-pharmacy-server.exe` and `dist/hms-pharmacy-client.exe`;
  archive created at `archives/v1.0.0-slice6b/`.

## Verification
- `pytest tests/test_slice6b_report_hardening.py -q` → 5 passed.
- `pytest tests -q` → 29 passed, 1 pre-existing `StarletteDeprecationWarning`.
- `PYTHONPATH=. GUI_TEST_MODE=1 python client/run_client.py` → exit 0.

## Follow-ups
- Payroll (`hms_payroll` menu exists in `shared/roles.py` but no payroll module) and
  hospital internal inventory (store/site/indent/issue) still need whole modules
  before their reports can be written.
- Print output is HTML opened in the default browser; native Windows printing or a
  PDF template engine is still a later Slice 6 item.
- Not verified: interactive use of the new Print dialog in a real desktop session
  (only unit-tested layout generation plus the headless client smoke).
