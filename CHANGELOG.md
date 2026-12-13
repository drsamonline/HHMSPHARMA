# Changelog (`CHANGELOG.md`)

## `[Unreleased]` — 2026-12-13 (a real PDF, and the sibling decision written down)

### Implemented
- **A sales invoice as a real PDF, offline.** `server/invoice_md.py` renders the invoice the server already stores — `print_payload` from `GET /api/v1/pharmacy/sales/{booktype}/{voucherno}` — as markdown, and `tools/print_invoice.py` lays it out with [print-kit](https://github.com/drsamonline/Print-kit) and typst. This repository had **no PDF at all**: every print path was the browser, which is right for a Windows clinic and wrong for a bill that has to be archived or re-printed identically years later.
  - **No number is recomputed.** Every figure on the page is the one in the database, including the server's own `amount_in_words`. A renderer that recalculates a total is a second implementation of the GST rules, and the two disagree in front of a customer.
  - A4 by default, because that is what `reports_ui.py`'s own HTML print path formats for and it keeps a two-item bill on one page; A5 took two.
  - `--md` prints the markdown, `--typ` the intermediate, `--check` says whether print-kit and typst are present. Exit 2 for bad input, 3 for a missing binary, with a sentence in both cases.

### Documented
- **`docs/DECISION-SIBLING.md`** — this repository is a **sibling** of `HMS`, not a fork to absorb and not a repo to archive, with the four axes that decide it (Tkinter desktop client vs browser, raw `sqlite3` with schema-level audit triggers vs SQLAlchemy + 53 Alembic revisions, the pharmacy ledger, and two release pipelines).

### Fixed
- **Underscores were printing on the bill.** print-kit's emphasis is `*…*`; `_…_` is literal there, so the amount in words came out as `_Rupees … only_` with the underscores on the page. Caught by extracting the text from a rendered PDF rather than by reading the markdown.

### Tests
- `tests/test_print_invoice_md.py` — 9 tests. The invoice is **created through the API**, so the test checks the renderer against the stored figures rather than against a fixture somebody typed: title and company block, every item line, the stored total, the server's amount in words, a pipe in a customer name not breaking the table, an empty payload raising rather than printing a blank bill, and the PDF case (real render, `%PDF`, one page, no underscore on the page, the item name in the extracted text).

## `[1.0.0-slice9]` — 2026-12-12 (Slice 9: offline licence keys, machine binding and two security fixes)

### Implemented
- **Offline licence keys.** A key is `HHMS1.<base64url payload>.<base64url signature>`, signed with ECDSA P-256 over a JSON payload of licensee, machine code, tier, seats and an optional expiry. `shared/licence.py` verifies it against a public key built into the software, so a key cannot be edited and cannot be moved to another machine. Nothing contacts a server: there is no activation endpoint to reach and no account.
- **Machine binding.** The activation code is a 20-character hash (five groups of four) of the Windows `MachineGuid` and the volume serial number of the system drive, falling back to host name and network node id off Windows. The code is shown in the app so the customer can read it out; the customer never types it into the key, the server checks it.
- **Trial clock.** A fresh installation runs 30 days of full use from its first start. After that the server answers writes with `402` and a readable message while reads, prints, reports and backups keep working, so a clinic is never locked out of its own records.
- **Activation window.** **Admin → Licence…** shows the state, this computer's activation code with a Copy button, and a field for the key. Only a System Administrator can activate; everyone else can read the status. A reminder appears at login and then every ten minutes while the copy is unlicensed.
- **Routes.** `GET /api/v1/licence/status` and `POST /api/v1/licence/activate`, the second audited as `LICENCE_ACTIVATED` with licensee, tier and expiry.

### Security
- **Wrong-password throttle.** Five failed logins for one username from one computer inside fifteen minutes and that pair gets `429` with the wait time, audited as `LOGIN_THROTTLED`. The counter is in memory, so a server restart does not lock a clinic out.
- **Response headers.** Every response now carries `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and `Cache-Control: no-store`.

### Tests
- `tests/test_slice9_licensing.py` adds 14 tests (58 in the suite, counting the Windows-only GUI smoke test): machine-code stability and grouping, a key issued for this machine, a key for another machine refused, an edited payload failing the signature, an expired key refused, malformed keys refused, the trial clock at day 0 / 29 / 30 / 90, status before and after activation, a key surviving a server restart, a bad key rejected with a reason, an expired trial blocking writes and still allowing activation, status requiring a login, the security headers, and the login throttle.

### Fixed
- **First-run wizard could not complete.** `client/ui_app.py` called `datetime.strptime` in `setup_form_problem()` without importing `datetime`, so the last check in the wizard raised `NameError` on a valid form and setup could never finish. The import is added and `tests/test_slice0_server_and_client.py` now calls the validator with a valid form and with a `yyyy-mm-dd` date, so the fault cannot come back unnoticed.

### Docs
- New `LICENSING.md`; `README.md` rewritten around the evaluation, activation and support; `SECURITY.md` gains the licence and throttle sections; `LICENSES.md` records `cryptography`.

## `[1.0.0-slice8c]` — 2026-12-09 (Fix: first-run setup rejected a short password with a raw error)

### Fixed
- **First-run setup:** the wizard sent the admin password unchecked, so the server answered `422` and the client showed the raw validation list (`[{'type': 'string_too_short', ...}]`). The wizard now checks the form before sending: hospital and pharmacy name length, admin username length, the two passwords matching, the password rule (8+ characters with an uppercase letter, a lowercase letter and a digit), and both fiscal dates as `dd/MM/yyyy` with the start before the end. A problem shows a short warning and nothing is sent.
- **Readable server errors:** `client/api_client.py` formats a validation-error list into plain lines (`Admin Password: String should have at least 8 characters`) for every call, so the same server answer is readable in all dialogs.
- The wizard gains a hint under the buttons with the password rule and is 50 px taller to hold it.

## `[1.0.0-slice8b]` — 2026-12-09 (Slice 8B: linked refund voucher and review fixes)

### Implemented
- **Linked refund voucher:** `save_sales_return()` now books the refund as a real voucher in `accounts_voucher` through the new `_post_refund_voucher()` — type `PAYMENT` for a `CASH` refund and `JOURNAL` for a `CREDIT` refund. Its two lines post to `voucher_transactions` with that type and `book_type='JV'`: debit `SALES RETURN`, credit the party ledger. `sales_return.cashvoucher_no` stores the link, existing databases gain the column through an additive migration, and `get_sales_return()` returns a `voucher` block (number, type, date, narration, amount). Earlier builds posted the same two ledger rows with `trans_type='SALES RETURN'` and no voucher document; those rows are still cleaned up on edit and delete.
- **Voucher lifecycle:** editing a return drops the old refund voucher before re-posting, and deleting a return drops the voucher and its reversal (if any), so the books never keep an orphan. `_drop_refund_voucher()` handles both.
- **Client:** the sales-return register shows a **REFUND_VCH** column (`PAYMENT #12`), the loaded-return hint names the posted voucher, and the credit note prints a `Refund Voucher:` line. On load, the grid now refreshes sold / returned / returnable from the live invoice instead of showing the returned quantity for all three.
- **Review fixes:** the HMS patient bill report joins credit notes to their invoice on `salesacc_code` as well as book type and number, so two sales accounts cannot mix returns. Stock re-credit and stock reversal in `save_sales_return()` / `delete_sales_return()` are now scoped to the return's own `salesacc_code`, and an edit deletes the stock rows of the old header.
- `tests/test_slice8_sales_returns.py` checks the `PAYMENT` voucher of a cash refund (balanced 448.00, `SALES RETURN` vs `CASH`), the `JOURNAL` voucher of a credit refund, and that deleting the return removes its voucher.

## `[1.0.0-slice8a]` — 2026-12-09 (Slice 8A: Credit-note print and returns in the patient bill report)

### Implemented
- **Credit-note print layout:** `get_sales_return()` now returns a `print_payload` (company block, header, lines, amount in words). The new `client/sales_ui.py::format_credit_note()` renders the credit note: shop block with GSTIN and drug licences, `SR/<voucherno>`, date, refund mode, the original invoice, patient, reason, the per-line GST split, taxable / CGST / SGST / IGST, credit total in figures and words, and a receiver signature line. The **Patient Sales Returns / Credit Notes** tab gains **Print Credit Note**, which reloads the saved return and writes a `SalesReturn` print audit row.
- **Print header fix:** `format_invoice_receipt()` and `format_credit_note()` read the shop name and address from `company_info.companyname` / `company_info.address`. Before this they used key names that `company_info` does not have, so the header always printed the fallback name and a blank address.
- **Returns in the HMS patient bill report:** `list_patient_pharmacy_bills()` now adds the credit notes linked to the case's bills as negative lines with `doc_type='RETURN'`, next to the `SALE` lines, and sorts the two by document date. `total_qty` and `total_amount` are now net of returns, and the response adds `returned_qty` and `returned_amount`. The **Patient Pharmacy Medicine Bills** dialog shows a **DOC_TYPE** column and prints the net totals plus the credit-note subtotal.
- `tests/test_slice8_sales_returns.py` now also checks the credit-note print payload (company block, amount in words, line total) and the bill report (one `SALE` line plus one negative `RETURN` line, net zero, `returned_amount` 448.00).

## `[1.0.0-slice8]` — 2026-12-09 (Slice 8: Patient Sales Returns / Credit Notes)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 6 / Section 2.4 (Pharmacy Dispensary — patient returns and credit notes):**
  - **Return documents (`sales_return` + `sales_return_dt`):** a patient return carries the original invoice (`against_booktype`, `against_voucherno`), the patient, refund mode (`CASH`/`CREDIT`), reason, the GST split and a per-batch line list. Returns are numbered per company and sales account, and an edit re-posts the same number.
  - **Returnable guard:** `GET /api/v1/pharmacy/sales-returns/returnable/{booktype}/{voucherno}` reports sold, already returned and returnable quantity per line; a return above that figure is rejected, so the same medicine cannot be returned twice for one bill.
  - **Stock re-credit:** each return line posts a positive `stock` row (`modes='SALES RETURN'`, `booktype='SR'`) and recalculates the batch balance and the item closing quantity.
  - **Reversal accounting:** every return posts two `voucher_transactions` rows (`trans_type='SALES RETURN'`, `book_type='SR'`) — a debit to the `SALES RETURN` ledger and a credit to the patient/cash ledger — so the trial balance, day book and P&L net the sale out.
  - **Invoice freeze:** a sales invoice with a linked return can no longer be edited or deleted, so the return can never point at a changed bill.
  - **Endpoints:** `GET/POST /api/v1/pharmacy/sales-returns`, `GET/DELETE /api/v1/pharmacy/sales-returns/{voucherno}` and the returnable lookup, all under `pharm_returns` RBAC with CRUD flags and append-only `SalesReturn` audit rows (`CREATE`, `UPDATE`, `DELETE`).
  - **Client:** the **Pharmacy Returns & Credit Notes** window gains a **Patient Sales Returns / Credit Notes** tab — invoice book and number, **Load Invoice**, a line grid with sold/returned/returnable, double-click to set the return quantity, refund mode, reason, **Save Sales Return**, **Delete Return**, **Load Return** and a saved-returns register.
  - New `tests/test_slice8_sales_returns.py` covers the returnable figures, fiscal-date rejection, the GST split on a full return, the stock re-credit, the `SALES RETURN` debit, over-return refusal, the invoice edit/delete freeze, audit rows, edit in place, delete restoring stock, and RBAC (Cashier reads but cannot write, Receptionist denied).
  - **Still open:** no credit-note print layout, and the HMS patient pharmacy bill report does not show returns yet. Both are listed in `SALES_RETURNS_STATE.md`.

## `[1.0.0]` — 2026-12-09 (V1 finalisation)

### Finalised
- **Full suite green:** `python -m pytest tests -q` from `releases/hms_pharmacy` → **41 passed**, 1 pre-existing `StarletteDeprecationWarning`, in 9m19s. All twelve slice smoke suites (slice0 – slice7a) are in that run.
- **Binaries rebuilt:** `dist/hms-pharmacy-server.exe` and `dist/hms-pharmacy-client.exe` rebuilt from the current tree with both PyInstaller specs. The packaged server serves `GET /api/v1/setup/status` (`200`) and `POST /api/v1/handshake` (`compatible: true`); the packaged client runs with `GUI_TEST_MODE=1` and exits `0`.
- **Decision note:** new `ACCOUNTS_PERIOD_OPENING_DECISION.md` records the accepted period-opening convention — a period opens with the ledger master opening plus pre-period journal movement, and the two parts stay visible as `opening` and `prior_movement` (client column **B/F Movement**). One convention per deployment: master opening or opening journal, not both.
- **V2 backlog:** new `V2_BACKLOG.md` ranks the deferred work. Patient sales returns / credit notes are item 1; statutory GST returns, native print layouts, payroll statutory forms, inventory reversals, FIFO valuation and the out-of-anchor modules follow.
- **Patient sales returns stay deferred to V2.** V1 sales is complete on the anchor loop (patient and retail invoices with FIFO batch deduction, GST split and balanced double entry), and a return flow is a new feature, not a fix. `server/purchase_db.py` is the design reference for it.
- **Not verified:** interactive use of the dialogs in a real desktop session. The evidence is the API test suite plus headless and packaged smoke runs.

## `[1.0.0-slice7a]` — 2026-12-02 (Slice 7A: Accounting follow-ups)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 6 / Section 2.6 (Pharmacy Accounting — voucher reversal):**
  - **Reversal vouchers:** `POST /api/v1/hms/accounts/vouchers/{vno}/reverse?vtype=` posts a contra voucher of the same type with debit and credit swapped on every line, keeps the original untouched in the register and marks it with `reversed_by`; the contra voucher stores `reverses_vno` and narrates `Reversal of <TYPE> #<n>` plus an optional reason. Reversal needs both the `add` and `edit` permissions, is rejected for a voucher that is already reversed, and writes `AccountsVoucher`/`UPDATE` (old and new header) plus `AccountsVoucher`/`CREATE` (the contra voucher) audit rows.
  - **Reversal integrity:** a reversed voucher cannot be edited or deleted (`400` with the reversing voucher number), and deleting the contra voucher clears the original's `reversed_by` so a mistaken reversal can itself be undone and the voucher corrected. Existing Slice 7 databases gain `reversed_by` and `reverses_vno` through an idempotent additive migration.
  - **Client:** the **Vouchers** tab gains a **Reverse** action (confirmation plus optional reason, defaults to today's date) and a **Reversed By** column; the **Ledger Balances** tab now shows the period's **B/F Movement** (`prior_movement`) beside the opening balance, so the brought-forward component of a mid-year opening is visible instead of only implicit.
  - `tests/test_slice7_accounts.py::test_voucher_reversal` covers swapped lines, `reversed_by`/`reverses_vno` linkage, netting the books to zero, double reversal, the edit/delete freeze, freeing the original by deleting the contra voucher, the `can_edit` gate and audit rows.

## `[1.0.0-slice7]` — 2026-12-02 (Slice 7: Accounting — Vouchers & Financial Books)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 6 / Section 2.6 (Pharmacy Accounting — `pharm_accounts`, voucher entry, ledgers and financial books):**
  - **Manual vouchers (`accounts_voucher` + shared `voucher_transactions`):** `JOURNAL`, `PAYMENT`, `RECEIPT` and `CONTRA` vouchers with `dd/MM/yyyy` date validation, at least two lines, exactly one debit or credit per line, ledger existence check, non-negative amounts and balanced debit = credit. Headers live in `accounts_voucher`; the lines post into the shared journal (`book_type='JV'`, `trans_type=<vtype>`), so sales, purchases and returns already recorded there flow into the same books.
  - **Voucher numbers:** manual vouchers are numbered in `accounts_voucher` and scoped by `trans_type`, so a manual `JOURNAL` 1 coexists safely with a `SALES` 1 in `voucher_transactions`; every new query on that table keeps the `trans_type` filter.
  - **Deletion:** deleting a voucher removes both its header and its journal lines, so the books and the voucher register never diverge; delete is audited with the removed values.
  - **Ledger books:** `ledger-balances` returns the signed opening balance from `ledger.openingbal`/`drcr` per accounting group side, the period debit/credit and the signed closing balance with Dr/Cr; `ledger-statement/{acc_code}` returns the running statement with a per-row balance and closing total; `group_totals()` aggregates by accounting group and side.
  - **Period opening balances:** when a `From` date is given, both the ledger balance screen and `acct_trial_balance` open with the ledger's brought-forward balance **plus every movement posted before that date** (exposed as `prior_movement`), so a mid-year period statement no longer reports only the in-period movement against a stale opening. `ledger-statement` returns the same signed `opening` and rolls the running balance and closing total from it.
  - **Endpoints:** `GET /api/v1/hms/accounts/ledgers`, `GET/POST /api/v1/hms/accounts/vouchers`, `GET/DELETE /api/v1/hms/accounts/vouchers/{vno}?vtype=`, `GET /api/v1/hms/accounts/ledger-balances` and `GET /api/v1/hms/accounts/ledger-statement/{acc_code}`, all under `pharm_accounts` RBAC (read for `R`, writes for `RW` plus the user's CRUD flags) with append-only `AccountsVoucher` audit rows.
  - **Reports:** new **Accounts** group with `acct_trial_balance` (opening, debit, credit, signed closing and Dr/Cr per ledger), `acct_day_book` (every journal line by date), `acct_cash_bank_book` (receipts/payments on `CASH IN HAND` and `BANK ACCOUNTS`), `acct_profit_loss` (income minus expense by group with profit total) and `acct_balance_sheet` (asset minus liability by group with difference). All read `voucher_transactions` joined to `ledger` and `accounting_groups`.
  - **Pure-UI `AccountsDialog`:** **Voucher Entry** (date, type, narration, ledger/debit/credit line grid, live balanced/unbalanced indicator, save, load and delete), **Vouchers** (date range/type filter, open, delete) and **Ledger Balances** (opening/debit/credit/closing per ledger plus a **Ledger Statement** view), with a **Reports** button so the Pharmacy/GST registers stay reachable; zero client-side SQLite. The **Pharmacy -> Pharmacy Accounting, Ledger & GST Reports** menu now opens this window instead of the report viewer.
  - **Edit in place:** posting to `/api/v1/hms/accounts/vouchers` with a `vno` re-posts that voucher (header and its own `trans_type` lines) instead of appending a new one, keeps the voucher number, requires the `edit` permission, and logs `AccountsVoucher`/`UPDATE` with the old and new values. **Open / Edit** loads a voucher into the entry tab and **Save Voucher** updates it; **New Voucher** starts a fresh one.
  - **Ledger drill-down:** double-clicking a **Trial Balance**, **Day Book** or **Cash / Bank Book** row in the report viewer opens the same **Ledger Statement** window with the report's date range, and the trial-balance rows keep `acc_code` so the lookup needs no name matching.
  - New `tests/test_slice7_accounts.py` covers balanced vouchers, unbalanced/single-line/negative/unknown-ledger/bad-date/bad-type rejection, in-place edit (same `vno`, re-posted lines, `can_edit` gate), delete (journal rows removed), voucher numbering across types, period opening balances, trial balance (including its `acc_code` drill-down key), day book, cash/bank book, P&L, balance sheet, RBAC, audit rows and client purity.
  - **Fix:** `acct_profit_loss` filtered accounting groups on `acc_type` (values `Trading`, `P&L`, `Balance Sheet`) instead of the group `side` (`Income`, `Expense`), which hid every income and expense group; it now uses the side.

## `[1.0.0-slice6d]` — 2026-12-01 (Slice 6D: Hospital Internal Inventory)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 5 (Internal Inventory — `inventory.pbl/m_intmaster.srm`, `m_in.srm`, `m_issue.srm`, `m_intstock.srm`, `m_stkleg.srm`):**
  - **Sites (`int_site`):** stores and departments with location and active flag; a site with transactions cannot be deleted (deactivate instead).
  - **Item master (`int_item`):** hospital consumables with item group, unit, reorder level and active flag; items with movements cannot be deleted.
  - **Inward (`int_txn` type `INWARD`):** multi-line store receipts with date, supplier/party, remark and per-line qty/rate; posts a moving-average stock rate and a signed ledger entry, numbered per voucher type.
  - **Issue / consumption (`int_txn` type `ISSUE`):** transfers stock from a store to a department with insufficient-stock guard and the same voucher numbering, keeping both sites' balances and the ledger in step.
  - **Stock (`int_stock`):** per item/site quantity and rate with a stock-value summary and item totals across all sites.
  - **Endpoints:** `/api/v1/hms/inventory/{sites,items,inward,issue,transactions,stock}` under `hms_inventory` RBAC (Store / Inventory Manager writes, Nurse writes, Accountant reads), CRUD flags and append-only audit rows (`InvSite`, `InvItem`, `InvInward`, `InvIssue`).
  - **Reports:** `inv_stock_summary` (sitewise quantity/value), `inv_stock_ledger` (signed movements), `inv_issue_register` (department consumption) and `inv_reorder_status` (items at/below reorder level with shortfall) in the new **Inventory** report group; the Department filter maps to the site name.
  - **Pure-UI `InventoryDialog`:** Items & Sites, Inward, Issue / Consumption and Stock tabs wired to the `hms_inventory` menu with zero client-side SQLite.
  - New `tests/test_slice6d_inventory.py` covers masters/validation, inward and issue stock movement, insufficient stock, reports, delete guards, RBAC and audit.

## `[1.0.0-slice6c]` — 2026-12-01 (Slice 6C: Hospital Staff Payroll)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 9 (Payroll — `payroll.pbl/m_employee.srm`, `m_daily_muster.srm`, `m_salary.srm`, `m_sales_report.srm`):**
  - **Designations (`designation`):** designation master with a default basic pay; a designation assigned to employees cannot be deleted.
  - **Employee master (`employee`):** code, name, designation, department, joining/birth dates, contact, bank account, PF/ESI numbers, basic/HRA/other allowance, PF %/ESI %/professional tax/other deduction and active flag, with `dd/MM/yyyy` date validation.
  - **Monthly muster (`payroll_attendance`):** per-employee present days, paid leave, absent days and remark for a `MM/YYYY` month; defaults to the full month, validates that present + paid leave cannot exceed the month's days, and stores one row per employee/month.
  - **Salary run (`payroll_salary`):** deterministic month generation that pro-rates basic, HRA and allowance by paid days, computes PF on basic and ESI on gross at the employee's percentages, adds professional tax and other deductions, and regenerates (replaces) an existing month instead of duplicating it; individual rows can be deleted. Employees with generated salary cannot be deleted (deactivate instead).
  - **Payslip:** `GET /api/v1/hms/payroll/payslip/{id}` returns salary, employee and company header; `PayrollDialog` renders an A4 print/PDF payslip in the browser.
  - **Endpoints:** `designations`, `employees`, `attendance`, `salary`, `salary/generate` and `payslip` under `/api/v1/hms/payroll/` with `hms_payroll` RBAC (Administrator only by default), CRUD flags, and append-only audit rows (`PayrollDesignation`, `PayrollEmployee`, `PayrollAttendance`, `PayrollSalary`).
  - **Reports:** `payroll_salary_register`, `payroll_departmentwise` and `payroll_pf_summary` added to the report engine under the new **Payroll** group, filtered by the report date range treated as whole salary months plus optional department.
  - **Pure-UI `PayrollDialog`:** Employees, Designations, Attendance (Muster) and Salary Run tabs wired to the `hms_payroll` menu with zero client-side SQLite.
  - New `tests/test_slice6c_payroll.py` covers generation maths, regeneration, delete guards, RBAC, reports and audit.

## `[1.0.0-slice6b]` — 2026-12-01 (Slice 6B: Report Hardening)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 2.5 Reports & Registers — expiry, audit trail, export and print:**
  - **Legacy expiry formats (`server/report_db.py`):** `normalize_expiry()` accepts `dd/MM/yyyy`, `MM/YYYY`, `MM-YYYY`, `YYYY-MM` and `YYYY-MM-DD`; the Pharmacy Stock Expiry report now normalizes, filters and sorts batches of mixed legacy formats (month-only expiries are treated as the first of the month) instead of silently dropping them.
  - **Report audit trail (`server/report_routes.py`):** every report run appends a `Report` / `RUN` audit row and every CSV export appends a `Report` / `EXPORT` row to the append-only `audit.db`, recording the report key, filters and row count.
  - **Server-rendered CSV:** new `GET /api/v1/reports/{report_name}/export` returns the same register as UTF-8-BOM CSV (headings, rows, TOTAL row) under the report's own `hms_reports` / `pharm_accounts` read permission; the client no longer formats exports locally, so an export can never bypass the audit trail.
  - **Newline-safe filters:** report query strings are URL-encoded, so doctor names containing spaces or punctuation are sent correctly.
  - **Client (`client/reports_ui.py`):** **Export CSV** saves the audited server CSV, and the new **Print / Preview** button renders the current report (hospital/pharmacy header, filters, rows, TOTAL, print timestamp) to a local HTML file and opens it in the default browser for printing or PDF saving.
  - 5 new tests in `tests/test_slice6b_report_hardening.py` cover expiry formats, mixed-format filtering, audit rows for RUN/EXPORT, CSV content, export RBAC and the print layout escaping.

## `[1.0.0-slice6a]` — 2026-12-01 (Slice 6A: Hospital & Pharmacy Reports)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 2.5 Reports & Registers (Hospital OPD/IPD + Pharmacy accounting):**
  - **Report engine (`server/report_db.py`):** `ReportDatabase` exposes 18 read-only, date-filtered register definitions with shared column metadata (`text`, `int`, `number`, `money`), row data and computed totals.
  - **OPD reports:** Case Register, Cash Register, Chargewise Cash Register, Departmentwise Cash Register, Doctorwise Cash Register and Deposit Register.
  - **IPD reports:** Case Register, Bill / Cash Register, Chargewise Cash Register, Doctorwise Cash Register, Deposit Register and Insurance Payable & Received.
  - **Pharmacy reports:** Sales Register, Itemwise Sales, Purchase Register, Stock Summary, Stock Expiry and GST Summary (sales vs purchase CGST/SGST).
  - **Date filtering:** `dd/MM/yyyy` input is normalized to `YYYYMMDD` in SQL, so registers never suffer lexicographic range errors; invalid dates return HTTP 400.
  - **Endpoints:** `GET /api/v1/reports/catalog` (permission-filtered catalog) and `GET /api/v1/reports/{report_name}?date_from=&date_to=&doctor=&department=` with `hms_reports` / `pharm_accounts` read-only RBAC, HTTP 404 for unknown reports and HTTP 403 for denied modules.
  - **Pure-UI `ReportsDialog`:** Grouped OPD/IPD/Pharmacy report tree, date and doctor/department filters, dynamic Treeview columns with numeric right alignment, totals row and UTF-8 CSV export. Both `hms_reports` and `pharm_accounts` menus open the viewer, with report groups hidden based on session permissions.
  - Reports are strictly read-only and perform no writes or audit-log mutations.

## `[1.0.0-slice5b]` — 2026-11-30 (Slice 5B: Hospital Cash Memos, Deposits & Insurance)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 6 (Hospital Billing — `w_opd_cashmemo.srw`, `w_indoor_cashmemo.srw`):**
  - **OPD Cash Memo (`indoor_cashmemo` case_type='OPD', `opdcashmemodetail`):** Patient lookup by OPD case, charge lines sourced from `opdcharge`, quantity/rate entry, less-other and deposit adjustments, net total, mode/remark, update/delete. Latest visit's `caseregister.casememono` is updated.
  - **IPD Cash Memo (`cashmemoindoormaster`, `cashmemoindoordetail`):** Patient lookup by IPD No, charge lines from `chargesmaster` with stay-type rate fallback from `chargeentry`, deposit adjustment, insurance payable/self-pay split, insurance received tracking, update/delete guard after settlement, and `indoorreg.cashmemono` update.
  - **Deposits & Returns (`opd_deposit`, `indoor_deposit`):** OPD/IPD deposit receipts and refunds with per-case available balance = deposits − returns − amounts applied on cash memos; refunds cannot exceed the balance; receipt sequence, mode and receipt register.
  - **Insurance / TPA (`ipdinsurance`):** IPD insurer enrollment with policy, credit limit, validity, card and TPA, plus insurance receivables and cumulative settlement against the insurance payable with over-receipt blocking.
  - **Pure-UI `HospitalBillingDialog`:** OPD Memo, IPD Bill, Deposits & Returns and Insurance/TPA tabs wired to `hms_cash`; no client-side SQLite.
  - Append-only `audit.db` logging for all cash memo, deposit and insurance create/update/delete/settlement operations under `hms_cash` RBAC.

## `[1.0.0-slice5a]` — 2026-11-30 (Slice 5A: Pharmacy Purchasing)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 7 / Module 8 (Pharmacy Procurement — `purchaseorder.pbl/w_purchase_order_entry.srw`, `perfect.PBL/w_purchase.srw`):**
  - **Purchase Orders (`purchaseordermaster`, `purchaseorderdt`):** Create/update/delete supplier POs with multi-line items, ordered quantity, purchase rate, CGST/SGST, due date, party PO reference and computed taxable/VAT totals. Orders with received GRN lines cannot be deleted or reduced below received quantity.
  - **PO Due Register:** Reports ordered vs received quantity per PO line, computed from `purchasedt.pono` receipts.
  - **Purchase / GRN Entry (`purchase`, `purchasedt`):** Multi-line goods receipt with batch number, expiry, quantity, free scheme quantity, purchase rate, discount, MRP, CGST/SGST/IGST, supplier bill number/date and optional PO linkage.
  - **Stock Update:** Each GRN line posts a positive ledger row to `stock` (`modes='PURCHASE'`), recalculates `balance.lastqty`/`item_master.closingqty`, inserts `batchmaster`, and refreshes item purchase rate/MRP and batch expiry/location metadata.
  - **Accounting:** Every purchase posts balanced `voucher_transactions` rows (purchase account debit / supplier credit) and follows the fiscal-year date guard.
  - **Purchase Edit & Delete:** Editing or deleting a GRN reverses the previous stock and accounting rows atomically before re-posting; purchases with linked returns cannot be deleted.
  - **Purchase Returns / Debit Notes (`returnhd`, `returndt`):** Batch-level supplier returns with tax computation, stock availability guard, negative `stock` movements (`modes='PURCHASE RETURN'`) and balanced debit-note accounting; edits/deletes restore stock.
  - **Pure-UI `PharmacyPurchaseDialog`:** Purchase Order, GRN Entry, Purchase Register, Purchase Returns and PO Due Register tabs wired into `pharm_purchase`/`pharm_returns` menus, with RBAC-driven write buttons and zero client-side SQLite.
  - Full append-only `audit.db` logging for PO, purchase and purchase-return save/delete.

## `[1.0.0-slice4]` — 2026-11-30 (Slice 4: Pharmacy Batch Stock, Dispensary & GST Sales)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 6 (Pharmacy Stock & Batch Management — `w_opening_stock_entry.srw`, `w_batch_stock.srw`):**
  - **Stock Ledger (`stock`, `balance`, `batchmaster`):** Opening-stock entry with fiscal-year date validation, `OPENING STOCK` duplicate guard per item+batch, negative-quantity block, batch expiry (`dd/MM/yyyy`) validation, and audited `ADJUST` mode.
  - **Batch Balance (`itembal` port):** `recalculate_item_balance()` recomputes `balance.lastqty` from the `stock` ledger, upserts expiry/sale-rate/purchase-rate/MRP/location metadata, and rolls the per-item total into `item_master.closingqty`.
  - **Batch Lookup (`GET /api/v1/pharmacy/batches`):** FIFO listing joined with item metadata, `only_available` and `expiring_before` filters, and purchase-rate redaction for the `Pharmacy Cashier` role.
- **Section 1.1 Module 7 & Section 2.4 (Pharmacy Dispensary, GST / Non-GST Patient Billing — `w_sales_forpatient.srw`, `w_patient_bill_report.srw`):**
  - **HMS → Pharmacy Dispense Lookup (`GET /api/v1/pharmacy/dispense/lookup-patient`):** Resolves OPD prescriptions and IPD medicine indents into billable lines with patient demographics, FIFO batch selection, available quantity, and warnings for unmapped medicines.
  - **Sales Invoices (`sales`, `salesdt`):** `PATIENT_GST`, `PATIENT_NONGST`, and `RETAIL_GST` formats with MRP-discount (`cdper`) handling, inclusive/exclusive GST back-calculation split into CGST/SGST/IGST, scheme quantity (`materials='Y'`) stock deduction, invoice numbering per `booktype`/company/sales-account, round-off per `pharm_settings.roundoff`, and INR amount-in-words print payload.
  - **Insufficient Stock Guard:** Batch-level availability is enforced before any ledger write (`Insufficient batch stock`).
  - **Atomic Stock Deduction & Accounting (`voucher_transactions`):** Each invoice posts balanced party/sales double-entry rows and negative `SALES` stock movements, then recalculates affected batch balances.
  - **Invoice Edit & Delete:** `cashmemono`-style voucher edits restore prior stock before re-posting; deletion reverses stock and accounting cleanly.
  - **Patient Pharmacy Bill Report (`GET /api/v1/hms/patient-pharmacy-bills`):** Read-only OPD/IPD bill lookup for HMS roles (`hms_case`, `hms_cash`, `hms_prescription`, `hms_nursing`, `hms_ipd`, `hms_reports`, `pharm_dispense`).
  - **Pure-UI Pharmacy Dialogs:** `PharmacyStockDialog` (`pharm_stock`), `PharmacyDispensaryDialog` (`pharm_dispense`), and `PatientPharmacyBillDialog` wired into `MainShellWindow`, with purchase-rate redaction and no client-side SQLite.
  - Full append-only `audit.db` logging for opening stock, invoice save/delete.

## `[1.0.0-slice3]` — 2026-11-27 (Slice 3: Clinical OPD/IPD & Diagnostics)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 4 (Clinical OPD, Nursing, IPD Care, OT, Discharge & Certificates):**
  - **HMS Medicine Master & Conflicts (`medicinemaster`, `medicinegenericconflict`, `medicinereaction` / `w_medicine_master.srw`):** Maintains HMS clinical formulary (`mcode`, `medicine`, `generic`, `type`, `unit`, `quantity`), generic conflict pairs, and reaction links.
  - **OPD Consultation & Prescription (`complain`, `diagnosys`, `treatment`, `investigationofprescription`, `prescription`, `prescriptionnotes` / `w_prescription_entry.srw`):** Records chief complaints, diagnoses, prescribed medicines, investigations, and clinical notes; checks `opd_reaction`, `medicinegenericconflict`, and `medicinereaction`; flips `caseregister.attend = 'Y'`.
  - **Nursing Observation, IPD Schedule & Pharmacy Indent (`ipd_parameter`, `observation_master`, `observation_detail`, `ipd_schedule`, `medicine_indent_ipd` / `w_observation_entry.srw`, `w_ipd_schedule_entry.srw`, `w_indoor_medicine_indent.srw`):** Manages nursing parameters, vitals observations, scheduled medication/care tasks, and cross-module IPD medicine indents reading Pharmacy `item_master`.
  - **IPD Daily Charges & Diagnosis (`treatmentipd`, `ipd_diagnosis` / `w_treatmentipd_entry.srw`, `w_ipd_diagnosis_entry.srw`):** Records daily IPD treatment charges (`cashmemono > 0` edit/delete guard) and IPD clinical diagnoses.
  - **OT Schedule & Operation Entry (`otschedule`, `operationreg` / `w_ot_schedule.srw`, `w_operation_reg.srw`):** Schedules OT slots and records operations with strict 3-operation maximum per `indoorno` (`Already three entry found at this IPD no`).
  - **Discharge Summary & Medical Certificates (`discharge_*`, `certi` / `w_discharge_summary.srw`, `w_indoor_tabwise.srw`, Leave/Illness/Refer/Thanks/MLC/Fitness/Follow-up certificates):** Records clinical discharge summary, closes active `room_transfer` row, releases bed (`ward_room.flag = 0`), updates `indoorreg` (`disflag`), and issues/audits medical certificates.
  - **Pure-UI Clinical & Diagnostic Dialogs:** `PrescriptionDialog` (`hms_prescription`), `NursingDialog` (`hms_nursing`), `IpdCareDialog` (`hms_ipd`), `OperationDialog` (`hms_operation`), `DischargeCertDialog` (`hms_discharge`), `LabDialog` (`hms_lab`), `RadiologyDialog` (`hms_radiology`) wired into `MainShellWindow`.
- **Section 1.1 Module 5 (Pathology Lab & Radiology Diagnostics):**
  - **Pathology Lab (`testmaster`, `labentry`, `labdetail`, `lab_report_results` / `w_lab_entry.srw`, `w_lab_patient.srw`, `w_lab_status.srw` + specialty panel reports):** Manages lab test catalog, patient lab registrations (`cashmemono > 0` edit/delete guard), structured panel/parameter results, and completion status (`done`).
  - **Radiology X-Ray & Sonography (`xray_region_master`, `xraymaster`, `xraydetail` / `w_xrayentry.srw`, `w_sonoentry.srw`):** Manages radiology regions/rates and patient X-Ray/Sonography entries (`cashmemono > 0` edit/delete guard) plus print audit logging (`/api/v1/hms/audit-print`).

## `[1.0.0-slice2]` — 2026-11-27 (Slice 2: Patient Registration & Front Desk)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 4 (Patient & Clinical Core — Front Desk):**
  - **Appointments (`appointment` / `w_appointment.srw`):** Appointment scheduling validated against `doctorschedule` time slots (`Invalid appoint date or time`), `New`/`Old` case type lookup.
  - **OPD Registration (`caseregister`, `casecounter` / `w_opd_simple_reg.srw`):** Auto-generated `caseno2` (`opd/year`), `visitno`, daily `tokenno`, `casememono`, `consdoctor.days` validity expiry guard on `Old` cases (`Validity expired for old case,Please Renew Case`), fee auto-calculation (`casefee`/`casefee_old`/`casefee_emergency` minus `less`), and search (`w_case_search`).
  - **Primary Investigation (`parameter_master`, `parameter_list`, `opd_parameter`, `opd_reaction` / `w_opd_new.srw`):** Records patient vitals/parameters & drug allergies/reactions and flips `caseregister.nflag = 'Y'`.
  - **IPD Registration (`indoorreg`, `room_transfer`, `ward_room` / `w_indoor_reg.srw`):** Auto-generated `ipdno2` (`ind/year`), room occupancy locking (`ward_room.flag = 1`), initial admission `room_transfer` row (`type='A'`), `cashmemono > 0` edit/delete guard, and room release on delete/discharge.
  - **Room Transfer (`w_transfer_entry.srw`):** Closes active `room_transfer`, frees previous bed (`flag=0`), occupies new bed (`flag=1`), updates `indoorreg` (`disflag=1`), blocks discharged/billed patients.
  - **OPD Token Call & Display (`tokentemp2` / `w_token_list_call.srw`, `w_token_list.srw`):** Marks `attend='C'` and updates live per-doctor display board.
  - **Admin Front-Desk Utilities (`w_case_counter.srw`, `w_wardroom_alter.srw`):** `System Administrator`-only (`admin_settings`) case counter adjustment & room status override.
  - **Pure-UI `FrontDeskDialog`** (`hms_case`) wired into `MainShellWindow`.

## `[1.0.0-slice1]` — 2026-11-27 (Slice 1: Organization, Fiscal Year, System Settings & HMS + Pharmacy Master Catalogs)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 2 (Organization / Company / Fiscal Year Setup):**
  - Expanded `company_info` with merged HMS (`companymaster`) and Pharmacy (`compmast`) fields (`address2`, `fax`, `website`, `reg_no`, `drname`, `dr_speciality`, `pathologist`, `gstin`, `licno1..4`, `vattype`, excise/tax registrations) and GSTIN pattern validation.
  - Added `hms_settings` (`dateeditabel`, `type`, `medical_store`, `medical_database`, `casepaper_print`, RGB channels) and `pharm_settings` (`billformat`, `stockadd`, `stockdeduc`, `billprinton`, `challansize`, `roundoff`, `printcopy`, `reminder`).
  - Added `fiscal_years` tracking and Year-End Rollover (`POST /api/v1/settings/year-end`) carrying forward item closing quantities and ledger closing balances into a new fiscal period.
  - Pure-UI `OrganizationAndSettingsDialog` (`admin_settings`).
- **Section 1.1 Modules 4 & 7 (HMS & Pharmacy Master Catalogs):**
  - **HMS Masters (`hms_master`):** Stay Type (`room_master`), Room/Bed (`ward_room`), Department (`department_master`), Doctor (`consdoctor`), Doctor Schedule (`doctorschedule`), Freeship (`freeship`), OPD Charge (`opdcharge` with delete guard on codes 1 & 2), OT (`otmaster`), Refer Doctor (`refer`), IPD Charge Head (`chargehead` with delete guard on `no <= 4`), IPD Charge Subhead (`chargesmaster`), IPD Staywise Charges (`chargeentry` with `Generate`), Package (`package_master`, `package_dt`, `package_stay`), City (`city_master`), Occupation (`occupation_master`), Insurance Company (`inscompany`), TPA (`tpa_master`), and IPD Charge Time (`timemaster`).
  - **Pharmacy Masters (`pharm_master`):** Unit (`unit_mas`), Item Group (`itemgroup` with allocated-item delete guard), MFG (`chapterhead`), Generic (`generic`), Location (`location`), Distributor (`distributor`), MFG-Distributor (`mfg_distributor`), Doctor/Salesman (`salesmanmaster`), Standard Accounting Groups (`accounting_groups`), Ledger Groups (`subgroup`), Ledger (`ledger` with GSTIN validation, `SUNDRY DEBTORS`/`CREDITORS` taxtype & state defaults, Dr/Cr opening balance check, `SALES ACCOUNT` suffix check, and `flag='S'` system account delete guard), Item Master (`item_master` with 3-dec quantities, 2-dec prices, duplicate block, and `Pharmacy Cashier` `purch_rate` redaction), Freeship Heads (`routmaster`), Narrations (`narration`), and Bill Terms (`billterm`).
  - Pure-UI `HmsMastersDialog` and `PharmacyMastersDialog` wired into `MainShellWindow`.
  - Full append-only `audit.db` logging across all Slice 1 mutations.

## `[1.0.0-slice0]` — 2026-11-25 (Slice 0: Core Server, Auth, RBAC, Audit, Backup & Client Shell)

### Implemented (Mapped to `COMBINED_FUNCTIONAL_SPEC.md`)
- **Section 1.1 Module 1 (Authentication & User/RBAC Management):**
  - Server-local SQLite WAL database (`hms_pharmacy.db`) with `users`, `user_crud_permissions`, `window_access`, `active_sessions`, `company_info`, `system_config`, `backup_history`.
  - First-run setup wizard (`POST /api/v1/setup/initialize` + CLI `--init-only` + GUI wizard) generating a per-install 256-bit `jwt_secret` and forcing initial `System Administrator` creation (zero hardcoded credentials).
  - Password policy enforcement (minimum 8 chars, upper+lower+digit) and `scrypt` salted password hashing.
  - All 10 RBAC roles (`System Administrator`, `Doctor`, `Nurse`, `Receptionist`, `Lab Technician`, `Radiologist / Imaging Technician`, `Pharmacist`, `Pharmacy Cashier`, `Store / Inventory Manager`, `Accountant / Billing Officer`) and `window_access` + `user_crud_permissions` overrides.
  - Client `w_login` dialog (`sle_1`, `sle_2`, `OK`, `CANCEL`, Enter-to-Tab) and unified `w_main` shell with RBAC-filtered HMS + Pharmacy + Admin menus (`GUI_TEST_MODE=1` verified).
- **Section 1.1 Module 3 & Section 2.6 (Audit Log & Backup Verification):**
  - Separate append-only `audit.db` in WAL mode with `BEFORE UPDATE` / `BEFORE DELETE` triggers blocking modifications and `500 MB` rotation/archival.
  - Automated daily + on-demand backup service (`sqlite3.Connection.backup()`) writing to a separate `backup_dir`, performing temp-DB restore, `PRAGMA integrity_check`, row-count comparison, and SHA-256 verification.
- **Section 5 (LAN Architecture & Packaging):**
  - Version handshake endpoint (`POST /api/v1/handshake`), pure-stdlib LAN UDP/mDNS discovery + manual IP:port fallback, and fail-closed client (zero local SQLite fallback).
  - Standalone `hms-pharmacy-server.exe` and `hms-pharmacy-client.exe` packaged via PyInstaller.

### Deferred to Subsequent Phase 1 Slices
- **Slice 1:** Organization/Company Edit, Fiscal Year Rollover, and HMS + Pharmacy Master Catalogs (`Stay`, `Room`, `Department`, `Doctor`, `Charges`, `Package`, `Item Master`, `Generic`, `Distributor`, `Ledger`).
- **Slice 2–6:** Appointments, OPD/IPD Registration, Prescription, Nursing/Indent, OT, Discharge, Lab, Radiology, Pharmacy Dispensary Billing, Purchase Orders, Accounting, Internal Inventory, Payroll, and Label/Print Layouts.

### Open Items (Tracked in `phase0/OPEN_QUESTIONS.md`)
- Confirmation of `[Scope beyond anchor]` Pharmacy modules (`gst_report.pbl`, `salesorder.pbl`, `returnhd`/`returndt`, full accounting books, `inquiry.pbl`/`letters.pbl`/`servicecall.pbl`).
- Final sign-off on `[Unverified]` role granularity defaults in `phase0/RBAC_MATRIX.md`.
