# Slice 6C Working State — Hospital Staff Payroll

> **Status:** COMPLETE (2026-12-01)
> **Branch:** `feature/slice-4-pharmacy-sales`
> **Tag:** `v1.0.0-slice6c`
> **Previous:** `v1.0.0-slice6b` (commit `4cc826e`)

## Scope
The `hms_payroll` menu existed in `shared/roles.py` but had no module behind it, so
payroll reports could not be written. This slice builds the payroll module (masters,
monthly muster, salary generation, payslip) and the three payroll reports on top.

## Delivered
- `server/payroll_db.py` — `PayrollDatabase` with `designation`, `employee`,
  `payroll_attendance` and `payroll_salary` tables. Salary generation pro-rates
  basic/HRA/allowance by paid days, computes PF on basic and ESI on gross, adds
  professional tax/other deduction, and upserts per `(month, empno)` so a month can
  be regenerated. `month_key()` normalizes `MM/YYYY` and `YYYY-MM`.
- `server/payroll_routes.py` — `/api/v1/hms/payroll/{designations,employees,
  attendance,salary,salary/generate,payslip}` with `hms_payroll` RBAC, CRUD flags and
  audit rows (`PayrollDesignation`, `PayrollEmployee`, `PayrollAttendance`,
  `PayrollSalary`).
- `server/app.py` — `ServerState.payroll_db` and payroll router registration.
- `server/report_db.py` — new **Payroll** group: `payroll_salary_register`,
  `payroll_departmentwise`, `payroll_pf_summary`; the report date range is read as
  whole salary months and the Department filter applies.
- `client/payroll_ui.py` — `PayrollDialog` with Employees, Designations, Attendance
  (Muster) and Salary Run tabs plus browser payslip printing; no `sqlite3`.
- `client/api_client.py` — payroll CRUD, attendance, salary, generation and payslip
  calls. `client/ui_app.py` — `hms_payroll` opens `PayrollDialog`.
  `client/reports_ui.py` — report tree now includes the Payroll group.
- `tests/test_slice6c_payroll.py` — generation maths (full and half month), regeneration
  without duplicates, attendance/date validation, delete guards, RBAC, payslip payload
  and audit rows.
- Docs updated: `CHANGELOG.md`, `TECH_DOCS.md` (version `1.0.0-slice6c`, API rows,
  payroll tables), `ADMIN_MANUAL.md` (§11 Hospital Staff Payroll),
  `upgrade_and_rollback.ps1` default tag.
- Rebuilt `dist/hms-pharmacy-server.exe` and `dist/hms-pharmacy-client.exe`;
  archive created at `archives/v1.0.0-slice6c/`.

## Verification
- `pytest tests/test_slice6c_payroll.py -q` → 3 passed.
- `pytest tests -q` → 32 passed, 1 pre-existing `StarletteDeprecationWarning`.
- `PYTHONPATH=. GUI_TEST_MODE=1 python client/run_client.py` → exit 0.

## Follow-ups
- Payroll is VAT-free and single-currency; income-tax slabs, loans/advances, EDLI and
  PF Form 3A/6A/5/10 statutory outputs from `payroll.pbl` are not implemented.
- Attendance is a monthly muster only; the legacy daily muster grid is not reproduced.
- Hospital internal inventory (sites, inward/outward, issue/consumption, stock
  ledger) is still missing, so its reports remain unwritten.
- Not verified: interactive use of `PayrollDialog` in a real desktop session (only the
  headless client smoke and API-level tests).
