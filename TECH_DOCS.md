# Technical Architecture & Operations Documentation (`TECH_DOCS.md`)

> **Version:** `1.0.0-slice8b`

## 1. Architecture Overview
- **Server PC (`server/`):** Python 3.11 + FastAPI + Uvicorn listening on LAN TCP port (`8765`), owning two local-disk SQLite WAL databases:
  - `live_db/hms_pharmacy.db`: Operational tables (Slice 0 core, Slice 1 org/settings/masters, Slice 2 front-desk tables, plus Slice 3 clinical & diagnostics tables `medicinemaster`, `medicinegenericconflict`, `medicinereaction`, `complain`, `diagnosys`, `treatment`, `investigationofprescription`, `prescription`, `prescriptionnotes`, `ipd_parameter`, `observation_master`, `observation_detail`, `ipd_schedule`, `medicine_indent_ipd`, `treatmentipd`, `ipd_diagnosis`, `otschedule`, `operationreg`, `discharge_*`, `certi`, `testmaster`, `labentry`, `labdetail`, `lab_report_results`, `xray_region_master`, `xraymaster`, `xraydetail`, plus Slice 4 pharmacy stock & sales tables `stock`, `balance`, `batchmaster`, `sales`, `salesdt`, `voucher_transactions`, Slice 5A procurement tables `purchaseordermaster`, `purchaseorderdt`, `purchase`, `purchasedt`, `returnhd`, `returndt`, and Slice 5B hospital billing tables `indoor_cashmemo`, `opdcashmemodetail`, `cashmemoindoormaster`, `cashmemoindoordetail`, `opd_deposit`, `indoor_deposit`, `ipdinsurance`, Slice 6C payroll tables `designation`, `employee`, `payroll_attendance`, `payroll_salary`, and Slice 6D internal-inventory tables `int_site`, `int_item`, `int_stock`, `int_txn`, Slice 7 accounting tables `accounts_voucher`, and Slice 8 sales-return tables `sales_return` / `sales_return_dt`, where `sales_return.cashvoucher_no` links the refund voucher in `accounts_voucher`).
  - `live_db/audit.db`: Separate append-only audit log (`audit_log`) with `BEFORE UPDATE` and `BEFORE DELETE` SQLite triggers (`RAISE(ABORT, ...)`), zero cascading delete paths.
- **LAN Client (`client/`):** Python 3.11 + Tkinter pure UI client communicating strictly over LAN HTTP (`httpx`). Contains zero `sqlite3` imports.

## 2. API Contracts (Slice 0 – Slice 8B)
| Endpoint | Method | Auth | Purpose |
| :--- | :---: | :--- | :--- |
| `/api/v1/handshake` | `POST` | Public | Client sends `{"client_version"}`; server returns `min_supported`, `server_version`, `compatible`, `server_time_local`. |
| `/api/v1/setup/status` | `GET` | Public | Reports whether first-run admin setup is complete. |
| `/api/v1/setup/initialize` | `POST` | Public (uninitialized only) | Initializes `system_config`, `company_info`, and `System Administrator` account. |
| `/api/v1/auth/login` | `POST` | Public | Validates password, checks concurrency cap, issues HS256 JWT, logs `LOGIN`/`FAILED_LOGIN`. |
| `/api/v1/auth/logout` | `POST` | Bearer JWT | Revokes active session and logs `LOGOUT`. |
| `/api/v1/auth/me` | `GET` | Bearer JWT | Returns current user, role, CRUD flags, and effective menu permissions. |
| `/api/v1/users` | `GET`/`POST` | Admin | Lists or creates users with password policy & role defaults. |
| `/api/v1/users/{uid}` | `PUT` | Admin | Updates role, active state, password, CRUD flags, or `window_access` overrides. |
| `/api/v1/audit` | `GET` | Admin | Read-only audit log query (`limit`, `offset`). |
| `/api/v1/admin/backup` | `POST` | Admin | Triggers immediate backup + temp-DB restore + integrity/row-count/SHA-256 verification. |
| `/api/v1/admin/backups` | `GET` | Admin | Lists recorded backup verification runs. |
| `/api/v1/settings/company` | `GET`/`PUT` | `admin_settings` | Reads/updates merged HMS+Pharmacy company profile & lists fiscal years. |
| `/api/v1/settings/year-end` | `POST` | `admin_settings` | Runs fiscal year rollover preserving masters & carrying forward balances. |
| `/api/v1/settings/system` | `GET` | `admin_settings` | Returns HMS (`hms_settings`) and Pharmacy (`pharm_settings`) config. |
| `/api/v1/settings/hms`, `/api/v1/settings/pharmacy` | `PUT` | `admin_settings` | Updates HMS or Pharmacy runtime settings. |
| `/api/v1/hms/masters/{entity}` | `GET`/`POST`/`DELETE` | `hms_master` | CRUD for Stay Type, Room, Dept, Doctor, Schedule, Charges, Staywise, Package, City, Occupation, Insurance, TPA, TimeMaster. |
| `/api/v1/pharmacy/masters/{entity}` | `GET`/`POST`/`DELETE` | `pharm_master` | CRUD for Item Master (Cashier `purch_rate` redacted), Generic, Unit, Group, MFG, Location, Distributor, Salesman, Ledger, Subgroup, Freeship, Narration, BillTerms. |
| `/api/v1/hms/case-counter`, `/api/v1/hms/room-status/{room}` | `GET`/`PUT` | `admin_settings` | Admin-only OPD/IPD case counter and ward room occupancy status override. |
| `/api/v1/hms/appointments`, `/api/v1/hms/opd-cases`, `/api/v1/hms/opd-investigation` | `GET`/`POST`/`DELETE` | `hms_case` | Appointments (schedule-checked), OPD registration (validity & fee rules), Primary Investigation. |
| `/api/v1/hms/ipd-cases`, `/api/v1/hms/room-transfers`, `/api/v1/hms/tokens*` | `GET`/`POST`/`DELETE` | `hms_case` | IPD admission + bed lock, Room transfer, OPD Token Call & live Display. |
| `/api/v1/hms/medicines`, `/api/v1/hms/medicine-conflicts`, `/api/v1/hms/medicine-reactions`, `/api/v1/hms/prescription*` | `GET`/`POST` | `hms_prescription` | HMS medicine catalog, conflict/allergy checking, OPD consultation & prescription save (`attend='Y'`). |
| `/api/v1/hms/nursing/*` | `GET`/`POST`/`DELETE` | `hms_nursing` | Nursing parameters, vitals observations, IPD care schedules, Pharmacy `item_master` lookup, and IPD medicine indents. |
| `/api/v1/hms/ipd/treatments`, `/api/v1/hms/ipd/diagnoses` | `GET`/`POST`/`DELETE` | `hms_ipd` | IPD daily treatment charges (`cashmemono > 0` guard) and IPD clinical diagnoses. |
| `/api/v1/hms/ot/schedules`, `/api/v1/hms/ot/operations` | `GET`/`POST` | `hms_operation` | OT scheduling and operation registration (max 3 operations per `indoorno`). |
| `/api/v1/hms/discharge`, `/api/v1/hms/certificates` | `GET`/`POST` | `hms_discharge` | IPD discharge summary (closes room transfer & releases bed) and medical certificates. |
| `/api/v1/hms/lab/*` | `GET`/`POST`/`DELETE` | `hms_lab` | Pathology test master, patient lab entry (`cashmemono > 0` guard), panel report results & completion. |
| `/api/v1/hms/radiology/*` | `GET`/`POST`/`DELETE` | `hms_radiology` | X-Ray & Sonography region master and imaging entries (`cashmemono > 0` guard). |
| `/api/v1/hms/audit-print` | `POST` | Authenticated | Logs client-triggered clinical/diagnostic `PRINT` events into `audit.db`. |
| `/api/v1/pharmacy/batches` | `GET` | `pharm_stock` / `pharm_dispense` | FIFO batch balances with item metadata; `Pharmacy Cashier` gets `purrt` redaction. |
| `/api/v1/pharmacy/opening-stock` | `POST` | `pharm_stock` | Opening-stock/adjustment entry with fiscal-date, expiry, duplicate and negative-quantity guards. |
| `/api/v1/pharmacy/dispense/lookup-patient` | `GET` | `pharm_dispense` | Builds billable lines from OPD prescriptions or IPD medicine indents. |
| `/api/v1/pharmacy/sales` | `GET`/`POST` | `pharm_dispense` | Lists invoices or saves GST/non-GST patient/retail invoices with stock deduction and accounting posting. |
| `/api/v1/pharmacy/sales/{booktype}/{voucherno}` | `GET`/`DELETE` | `pharm_dispense` | Reads an invoice or deletes it while restoring stock and reversing accounting rows. |
| `/api/v1/hms/patient-pharmacy-bills` | `GET` | HMS roles / `pharm_dispense` | Read-only OPD/IPD patient pharmacy bill report (`w_patient_bill_report`). Credit notes linked to the case's bills appear as negative `RETURN` lines; totals are net. |
| `/api/v1/pharmacy/sales-returns` | `GET`/`POST` | `pharm_returns` | Lists or saves patient sales returns / credit notes: stock re-credit (`modes='SALES RETURN'`), `SALES RETURN` debit against the party credit, the returnable-quantity guard, and a linked refund voucher (`PAYMENT` for cash, `JOURNAL` for credit) in `accounts_voucher`. Logs `SalesReturn`/`CREATE`/`UPDATE`. |
| `/api/v1/pharmacy/sales-returns/{voucherno}` | `GET`/`DELETE` | `pharm_returns` | Reads one return with its lines and linked refund voucher, or deletes it and reverses the stock, ledger rows and refund voucher. Logs `SalesReturn`/`DELETE`. |
| `/api/v1/pharmacy/sales-returns/returnable/{booktype}/{voucherno}` | `GET` | `pharm_returns` | Invoice lines with `sold_qty`, `returned_qty` and `returnable_qty` for the return screen. |
| `/api/v1/pharmacy/purchase-orders` | `GET`/`POST` | `pharm_purchase` | Lists or saves supplier purchase orders with computed line and tax totals. |
| `/api/v1/pharmacy/purchase-orders/{ono}` | `GET`/`DELETE` | `pharm_purchase` | Reads or deletes an unreceived purchase order. |
| `/api/v1/pharmacy/purchase-orders/due` | `GET` | `pharm_purchase` | PO due register (ordered minus received quantity per line). |
| `/api/v1/pharmacy/purchases` | `GET`/`POST` | `pharm_purchase` | Lists or saves GRN purchases with stock, batch and accounting posting. |
| `/api/v1/pharmacy/purchases/{booktype}/{voucherno}` | `GET`/`DELETE` | `pharm_purchase` | Reads or deletes a purchase, reversing stock and accounting. |
| `/api/v1/pharmacy/purchase-returns` | `GET`/`POST` | `pharm_returns` | Lists or saves purchase returns/debit notes with stock reversal. |
| `/api/v1/pharmacy/purchase-returns/{voucherno}` | `GET`/`DELETE` | `pharm_returns` | Reads or deletes a purchase return, restoring stock. |
| `/api/v1/hms/billing/patient-context` | `GET` | `hms_cash` | OPD/IPD patient demographics, doctor, deposit balance and insurance context. |
| `/api/v1/hms/billing/opd-cash-memos` | `GET`/`POST` | `hms_cash` | Lists or saves OPD cash memos with charge lines and deposit adjustment. |
| `/api/v1/hms/billing/opd-cash-memos/{cashmemono}` | `GET`/`DELETE` | `hms_cash` | Reads or deletes an OPD cash memo. |
| `/api/v1/hms/billing/ipd-cash-memos` | `GET`/`POST` | `hms_cash` | Lists or saves IPD bills with deposit and insurance split. |
| `/api/v1/hms/billing/ipd-cash-memos/{cashmemono}` | `GET`/`DELETE` | `hms_cash` | Reads or deletes an IPD bill (blocked after insurance received). |
| `/api/v1/hms/billing/deposits/{patient_type}` | `GET`/`POST` | `hms_cash` | Lists or saves OPD/IPD deposit or refund receipts. |
| `/api/v1/hms/billing/deposit-balance` | `GET` | `hms_cash` | Available deposit balance after returns and cash-memo adjustments. |
| `/api/v1/hms/billing/deposits/{patient_type}/{no}` | `DELETE` | `hms_cash` | Deletes a deposit receipt. |
| `/api/v1/hms/billing/ipd-insurance/{ipdno}` | `GET` | `hms_cash` | Lists IPD insurance/TPA enrollments. |
| `/api/v1/hms/billing/ipd-insurance` | `POST` | `hms_cash` | Creates or updates IPD insurance/TPA enrollment. |
| `/api/v1/hms/billing/insurance-receivables` | `GET` | `hms_cash` | Lists IPD bills with insurance payable and outstanding. |
| `/api/v1/hms/billing/insurance-settle` | `POST` | `hms_cash` | Records cumulative insurance received against an IPD bill. |
| `/api/v1/reports/catalog` | `GET` | Authenticated | Returns the report catalog filtered to reports the user may read (`hms_reports` / `pharm_accounts` / `hms_payroll`). |
| `/api/v1/reports/{report_name}` | `GET` | `hms_reports` / `pharm_accounts` (read-only) | Runs an OPD/IPD/pharmacy register with `date_from`, `date_to`, `doctor`, `department`; 404 unknown report, 400 invalid date, 403 denied module. Each run appends a `Report`/`RUN` audit row with filters and row count. |
| `/api/v1/reports/{report_name}/export` | `GET` | `hms_reports` / `pharm_accounts` / `hms_payroll` (read-only) | Returns the same register as `text/csv` (UTF-8 BOM, headings, rows, TOTAL row) with `Content-Disposition: attachment`. Appends a `Report`/`EXPORT` audit row; same 404/400/403 rules as the report run. |
| `/api/v1/hms/payroll/designations` | `GET`/`POST` | `hms_payroll` | Lists or saves designations (name + default basic); `DELETE /{no}` blocked while employees use it. |
| `/api/v1/hms/payroll/employees` | `GET`/`POST` | `hms_payroll` | Employee master with salary structure, PF/ESI percentages, bank and statutory numbers; `DELETE /{empno}` blocked once salary exists for the employee. |
| `/api/v1/hms/payroll/attendance` | `GET`/`POST` | `hms_payroll` | Monthly muster for `MM/YYYY`; returns every active employee with totals and validates present + paid leave against the month length. |
| `/api/v1/hms/payroll/salary` | `GET` | `hms_payroll` | Lists generated salary rows by `month` (MM/YYYY), `department` or `empno`. |
| `/api/v1/hms/payroll/salary/generate` | `POST` | `hms_payroll` (add) | Generates or regenerates a month's salary register and logs `PayrollSalary`/`GENERATE`. |
| `/api/v1/hms/payroll/salary/{id}` | `DELETE` | `hms_payroll` (delete) | Deletes one salary row and logs the old values. |
| `/api/v1/hms/payroll/payslip/{id}` | `GET` | `hms_payroll` | Returns salary, employee and company header for payslip printing; logs `PAYSLIP`. |
| `/api/v1/hms/inventory/sites` | `GET`/`POST` | `hms_inventory` | Lists or saves stores/departments; `DELETE /{sitecode}` blocked once the site has transactions. |
| `/api/v1/hms/inventory/items` | `GET`/`POST` | `hms_inventory` | Hospital store item master (group, unit, reorder level, active); `DELETE /{itemcode}` blocked once the item has movements. |
| `/api/v1/hms/inventory/inward` | `POST` | `hms_inventory` (add) | Posts a multi-line store receipt, updates per-site stock with a moving-average rate and logs `InvInward`/`CREATE`. |
| `/api/v1/hms/inventory/issue` | `POST` | `hms_inventory` (add) | Issues stock from a store to a department with an insufficient-stock guard; logs `InvIssue`/`CREATE`. |
| `/api/v1/hms/inventory/transactions` | `GET` | `hms_inventory` | Lists ledger rows by `txn_type`, date range, site or item. |
| `/api/v1/hms/inventory/stock` | `GET` | `hms_inventory` | Returns sitewise stock rows (qty, rate, value) and item totals across sites. |
| `/api/v1/hms/accounts/ledgers` | `GET` | `pharm_accounts` | Lists ledgers with accounting group side/type for voucher entry and balances. |
| `/api/v1/hms/accounts/vouchers` | `GET`/`POST` | `pharm_accounts` (write: `RW` + CRUD flag) | Lists vouchers by date range/type, or saves a balanced `JOURNAL`/`PAYMENT`/`RECEIPT`/`CONTRA` voucher into `accounts_voucher` + `voucher_transactions` (`book_type='JV'`); logs `AccountsVoucher`/`CREATE`. With a `vno` in the body it re-posts that voucher in place (same number, own `trans_type` lines replaced), needs the `edit` permission and logs `AccountsVoucher`/`UPDATE`. |
| `/api/v1/hms/accounts/vouchers/{vno}?vtype=` | `GET`/`DELETE` | `pharm_accounts` | Reads one voucher with its lines (`reversed_by`, `reverses_vno`), or deletes header and journal lines; a reversed voucher is refused, and deleting a contra voucher clears the original's `reversed_by`. Logs `AccountsVoucher`/`DELETE`. |
| `/api/v1/hms/accounts/vouchers/{vno}/reverse?vtype=` | `POST` | `pharm_accounts` (add **and** edit) | Posts a contra voucher with debit/credit swapped (`reverses_vno`, narration `Reversal of <TYPE> #<n>`) and marks the original `reversed_by`; optional body `{date, narration}`. Rejects an already-reversed voucher; logs `AccountsVoucher`/`UPDATE` and `/CREATE`. |
| `/api/v1/hms/accounts/ledger-balances` | `GET` | `pharm_accounts` | Signed opening (brought-forward plus `prior_movement` before `date_from`), the `prior_movement` itself, period debit/credit and signed closing with Dr/Cr for every ledger. |
| `/api/v1/hms/accounts/ledger-statement/{acc_code}` | `GET` | `pharm_accounts` | Running statement rows with per-row balance, the signed `opening` as at `date_from`, ledger header and closing total. |

## 3. Upgrade & Rollback Procedure (R15)
- **Upgrade:** Run `.\upgrade_and_rollback.ps1 -Action Upgrade -BackupDir <dir>` which performs a verified SQLite backup of `live_db/` before replacing executables/code and runs schema migrations idempotently (`CREATE TABLE IF NOT EXISTS` / versioned additive DDL).
- **Rollback to Previous Tag:** Stop `hms-pharmacy-server.exe`, check out the previous annotated Git tag (`git checkout v1.0.0-sliceX`), restore the pre-upgrade `hms_pharmacy.db` and `audit.db` snapshot from `<BackupDir>` if schema changed, and restart the server.
