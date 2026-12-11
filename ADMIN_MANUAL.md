# Administrator Manual (`ADMIN_MANUAL.md`)

> **Version:** `1.0.0-slice0`  
> **Architecture:** Offline LAN Client/Server (Server PC holds SQLite WAL databases; Client PCs run pure UI executables).

---

## 1. Server PC Installation & First-Run Setup
1. Place `hms-pharmacy-server.exe` on the designated **Server PC** local NTFS drive (never on a network share or mapped drive).
2. Run initial setup (or launch `hms-pharmacy-client.exe` from any LAN PC and complete the First-Run Setup Wizard):
   ```powershell
   .\hms-pharmacy-server.exe --data-dir C:\HMS_Pharmacy_Data --host 0.0.0.0 --port 8765
   ```
3. On first startup, `config.json` is created in `--data-dir` with a unique cryptographic 256-bit `jwt_secret`. No default administrator password is ever shipped.
4. Set the **System Administrator** username and strong password (minimum 8 characters, at least 1 uppercase, 1 lowercase, 1 digit), Hospital Name, Pharmacy Name, and Financial Year (`dd/MM/yyyy`).

## 2. Client PC Installation & LAN Discovery
1. Copy `hms-pharmacy-client.exe` to each workstation PC (no Python, Node, ODBC driver, or local database installation required).
2. On launch, the client broadcasts a LAN discovery probe on UDP port `5354` (`224.0.0.251`).
3. If UDP broadcast is blocked by firewall, enter `http://<SERVER_LAN_IP>:8765` manually.
4. The client performs a **Version Handshake** (`POST /api/v1/handshake`). If the server is unreachable or the client version is below `min_supported`, the client displays an error and stops without creating any local database.

## 3. Concurrency Limit (SQLite WAL)
- SQLite WAL supports concurrent reads across LAN clients while serializing writes on the Server PC.
- **Documented Maximum Safe Concurrent-User Limit:** **`25` active concurrent sessions** (enforced by `system_config.max_concurrent_users`; configurable up to `50` in `config.json`, matching the original ASA 9 per-seat license ceiling). Do not exceed this limit.

## 4. Password Policy & Session Timeout
- Passwords must be at least **8 characters** with uppercase, lowercase, and numeric characters, hashed with salted `scrypt`.
- Idle sessions expire after **`30` minutes** (`session_timeout_minutes`, configurable 5–480 minutes).

## 5. User Creation & Permissions
- Log in as **System Administrator** -> **Admin -> User & Permission Management**.
- Assign one of the 10 roles (`System Administrator`, `Doctor`, `Nurse`, `Receptionist`, `Lab Technician`, `Radiologist / Imaging Technician`, `Pharmacist`, `Pharmacy Cashier`, `Store / Inventory Manager`, `Accountant / Billing Officer`) and per-user `Allow Add` / `Allow Edit` / `Allow Delete` flags.

## 6. Backup, Automated Restore Verification & Audit Log Rotation
- **Backup Path:** Stored in `<data-dir>\backups\db_backups\` — **strictly separate** from `<data-dir>\live_db\`.
- **Verification:** Daily (every 24h) and on-demand (`Admin -> Backup, Restore & Audit Log -> Run Backup & Verify Restore Now`), the server uses SQLite's online backup API, restores both `hms_pharmacy.db` and `audit.db` to a temporary directory, runs `PRAGMA integrity_check`, compares per-table row counts and SHA-256 checksums, and records the result in `audit.db` (`BACKUP_VERIFY`).
- **Audit Log Rotation:** `audit.db` is strictly append-only (`UPDATE`/`DELETE` blocked by SQLite triggers). When `audit.db` reaches **`500 MB`**, it is archived intact to `<data-dir>\backups\audit_archive\audit_archive_<timestamp>.db` and a fresh `audit.db` begins. Never delete archived audit files.

## 7. Pharmacy Stock & Patient Billing
1. **Opening Stock:** Log in as `Pharmacist` or `Store / Inventory Manager` -> **Pharmacy -> Pharmacy Stock & Batches**. Enter item, batch, expiry (`dd/MM/yyyy`), quantity, MRP and purchase rate. Only one `OPENING STOCK` entry is allowed per item + batch; use the adjustment mode for later corrections.
2. **Batch Stock:** The batch table lists FIFO balances with expiry and location. The `Pharmacy Cashier` role never sees purchase rates (`REDACTED`).
3. **Dispensing Sales:** **Pharmacy -> Pharmacy Dispensary & Sales** -> choose `OPD` or `IPD`, enter the case number and click **Load Order** to pull the prescription or nursing indent. Choose `PATIENT_GST`, `PATIENT_NONGST`, or `RETAIL_GST`, verify batch/quantity, then **Save Invoice**. The server blocks a sale when batch stock is insufficient.
4. **Stock & Accounting:** Saving an invoice deducts stock atomically, recalculates the item closing quantity, and posts balanced sales/party entries to `voucher_transactions`. Deleting an invoice restores the stock and reverses the accounting rows.
5. **Patient Bill Report:** HMS roles can open **HMS -> Patient Pharmacy Bills** and search by case number to review OPD/IPD pharmacy charges (read-only). The grid shows a **DOC TYPE** column; a credit note appears as a negative `RETURN` line and the totals are net of returns.
6. **Patient Sales Return / Credit Note:** **Pharmacy -> Pharmacy Purchase & Purchase Orders** -> **Patient Sales Returns / Credit Notes** tab. Enter the invoice book and number and click **Load Invoice**. The grid shows sold, already returned and returnable quantity. Double-click a line and set the return quantity, then click **Save Sales Return**. The server blocks a quantity above the returnable figure and freezes the invoice while a return is linked. Saving credits the stock back and posts a refund voucher: `PAYMENT` for a cash refund, `JOURNAL` for a credit refund.
7. **Printing a Credit Note:** Load a saved return and click **Print Credit Note**. The print view shows the shop details, credit-note number, original invoice, patient, reason, line GST split, total in figures and words, and the linked refund voucher. Deleting a return removes the stock, the ledger rows and the refund voucher.

## 8. Pharmacy Purchasing, Purchase Orders & Returns
1. **Purchase Order:** **Pharmacy -> Pharmacy Purchase & Purchase Orders** -> **Purchase Orders** tab. Select supplier, date and item rows; save. The **PO Due Register** tab shows ordered quantity, received quantity and balance due per line.
2. **Goods Receipt (Purchase):** Open the **Purchase (GRN) Entry** tab, select the supplier, enter the supplier bill number/date and PO number, then add each batch with batch number, expiry, quantity, scheme quantity, purchase rate, MRP and GST rates. **Save Purchase (GRN)** increases stock, creates/updates the batch, recalculates the item closing quantity and posts balanced accounting entries.
3. **Editing/Deleting a Purchase:** Loading an existing voucher and saving replaces its stock and accounting atomically. Deleting reverses stock; a purchase with linked returns cannot be deleted.
4. **Purchase Return / Debit Note:** Use the **Purchase Returns / Debit Notes** tab, select supplier and original purchase voucher, add batch quantities, then save. Stock is reduced, and over-returning past available batch quantity is blocked.
5. **Permissions:** `Pharmacist` and `Store / Inventory Manager` can purchase; purchase returns require `pharm_returns` write access. `Pharmacy Cashier` has no purchase access and read-only returns visibility.

## 9. Hospital Cash Memos, Deposits & Insurance
1. **OPD Cash Memo:** **HMS -> HMS Cash Memo, Deposits & Insurance** -> **OPD Cash Memo** tab. Enter the OPD Case No and click **Load Patient**, add charge rows (rates default from the OPD Charge master), enter any less-other or deposit adjustment, then save. Saving updates the latest visit's cash memo number.
2. **IPD Bill:** Open the **IPD Cash Memo** tab, enter the IPD No and click **Load Patient**. Add charge rows, enter deposit adjustment and insurance payable; the bill shows net total and patient self-pay. A bill with insurance already received cannot be deleted.
3. **Deposits & Returns:** Open the **Deposits & Returns** tab, choose OPD/IPD, enter the case number and click **Load**. Save **Deposit** receipts or **Return** refunds. Available balance is deposits minus refunds minus amounts already applied on cash memos; refunds above the balance are rejected.
4. **Insurance / TPA:** Open the **Insurance / TPA** tab to enroll an IPD patient with insurer, policy, credit limit, validity and card details. The receivables grid lists bills with insurance payable; select a bill, enter the received amount/date and click **Receive Insurance**. Cumulative receipts cannot exceed the insurance payable.
5. **Permissions:** Hospital billing uses the `hms_cash` module. `Receptionist` and `Accountant / Billing Officer` have read/write; `Nurse` and `Pharmacist` are denied; delete actions also require the user's delete permission.

## 10. Reports & Registers
1. **Opening Reports:** **HMS -> HMS Clinical & Billing Reports** opens OPD, IPD and (for permitted users) Pharmacy reports. Accountants open the viewer from the **Reports** button in **Pharmacy -> Pharmacy Accounting, Ledger & GST Reports** (see section 13). Only reports allowed by the signed-in user's `hms_reports` / `pharm_accounts` access are listed.
2. **Selecting and Filtering:** Choose a report from the left tree, set **From** / **To** dates (`dd/MM/yyyy`), optionally enter a **Doctor** or **Department**, then click **Refresh**. Clearing a date leaves that side unbounded. Invalid dates show an error and are not run.
3. **Reading the Grid:** Columns adapt to the selected report. Money and quantity columns are right-aligned; a **TOTAL** row is appended after the data and the row count plus any extra totals (for example deposit/refund splits) appear under the grid.
4. **Exporting:** Click **Export CSV** to save the current report, including headings and the totals row, as a UTF-8 CSV file suitable for Excel. The file is generated by the server from the same filters shown under the grid, so the saved figures always match the screen.
5. **Printing:** Click **Print / Preview** to open the current report in your default browser with the hospital/pharmacy name, filters, rows, TOTAL row and print timestamp. Use the browser's **Print** dialog to send it to a printer or to save a PDF; the page is formatted for A4 with the action button hidden when printed.
6. **Expiry Data:** The Pharmacy Stock Expiry report accepts legacy expiry values written as `dd/MM/yyyy`, `MM/YYYY`, `YYYY-MM` or `YYYY-MM-DD`. A month-only expiry is treated as the first day of that month, so migrated old data is filtered and sorted correctly.
7. **Audit Trail:** Opening a report and exporting it are both recorded in the audit log (`Report` module, actions `RUN` and `EXPORT`) with the report name, filters and row count. Administrators can review these entries from the audit viewer.
8. **Permissions & Safety:** Reports are strictly read-only, never modify data and require read access to `hms_reports` (hospital registers) or `pharm_accounts` (pharmacy registers). `Nurse`, `Doctor` and `Receptionist` default to hospital reports; `Pharmacist` and `Pharmacy Cashier` default to pharmacy reports.

## 11. Hospital Staff Payroll
1. **Opening Payroll:** **HMS -> Hospital Staff Payroll** opens the payroll window (requires `hms_payroll` write access; by default only the System Administrator). Use the four tabs: **Employees**, **Designations**, **Attendance (Muster)** and **Salary Run**.
2. **Designations:** Enter a designation name and an optional default basic pay, then **Save**. A designation that is assigned to an employee cannot be deleted until the employee is changed or removed.
3. **Employees:** Fill the employee form (code, name, designation, department, dates as `dd/MM/yyyy`, bank and PF/ESI numbers, basic/HRA/other allowance, PF %/ESI %, professional tax and other deduction), keep **Active** ticked and click **Save Employee**. Selecting an employee in the grid reloads the form; **New** clears it; **Delete** is refused once salary has been generated - clear **Active** instead.
4. **Attendance (Muster):** Enter the month as `MM/YYYY` and click **Load**. Every active employee appears with the month's total days and, until edited, full present days. Select a row, adjust Present / Paid Leave / Absent and the remark, then click **Save Days**. Present + paid leave cannot exceed the month's days.
5. **Salary Run:** Enter the month, choose the payment **Mode** (BANK/CASH/CHEQUE) and the **Paid On** date, then click **Generate Salary**. Basic, HRA and allowance are paid in proportion to paid days; PF is charged on basic, ESI on gross, plus professional tax and other deduction. Generating the same month again replaces that month's rows instead of duplicating them.
6. **Payslip:** Select a salary row and click **Print Payslip**. A payslip with the hospital header, earnings and deductions opens in the browser for printing or saving as PDF.
7. **Payroll Reports:** The report viewer now includes a **Payroll** group with **Salary Register**, **Departmentwise Salary Summary** and **PF / ESI / Professional Tax Summary**. The report date range is read as whole salary months (for example `01/04/2026` to `30/04/2026` selects `04/2026`), and the Department filter narrows all three reports.
8. **Audit:** Designation, employee, attendance, salary generation/deletion and payslip printing are all written to the append-only audit log (`PayrollDesignation`, `PayrollEmployee`, `PayrollAttendance`, `PayrollSalary`).

## 12. Hospital Internal Inventory
1. **Opening Inventory:** **HMS -> Hospital Internal Inventory** opens the store window (requires `hms_inventory`; Store / Inventory Manager and Nurse write, Accountant reads). Use the **Items & Sites**, **Inward**, **Issue / Consumption** and **Stock** tabs.
2. **Sites:** Create each store and department with a name, type (`STORE` or `DEPARTMENT`), location and **Active** flag. A site that already has movements cannot be deleted - clear **Active** instead.
3. **Items:** Enter the item name, group, unit and reorder level. Items with movements cannot be deleted; deactivate them instead. Reorder level drives the **Reorder / Short Stock Status** report.
4. **Inward:** Set the date (`dd/MM/yyyy`), supplier/party, remark and store, then pick an item, quantity and rate and click **Add Line** for each line. **Post Inward** saves the voucher (returned voucher number and total are shown) and updates stock at the moving-average rate.
5. **Issue / Consumption:** Choose the issue date, the store to issue from and the department to issue to (the two must differ), add lines and click **Post Issue**. Stock is reduced at the store and added at the department; issuing more than is available is refused with the available quantity.
6. **Stock:** Pick a site (or **All Sites**) and click **Load Stock** to see quantity, rate and stock value per item/site with a running total.
7. **Inventory Reports:** The report viewer includes an **Inventory** group with **Store Stock Summary**, **Store Stock Ledger** (signed movements), **Issue / Consumption Register** and **Reorder / Short Stock Status**. Date filters apply to the ledger and issue register; the Department filter matches the site name.
8. **Audit:** Site, item, inward and issue writes are recorded in the append-only audit log (`InvSite`, `InvItem`, `InvInward`, `InvIssue`).

## 13. Pharmacy Accounting, Vouchers & Financial Books
1. **Opening Accounting:** **Pharmacy -> Pharmacy Accounting, Ledger & GST Reports** opens the accounting window (requires `pharm_accounts`; `Accountant / Billing Officer` has read/write, `Pharmacist` and `Pharmacy Cashier` read only). Use the **Voucher Entry**, **Vouchers** and **Ledger Balances** tabs; the **Reports** button opens the report viewer for the Pharmacy and Accounts groups.
2. **Ledger Accounts:** Ledgers are created in **Pharmacy -> Pharmacy Master Catalogs -> Ledger Master** with a group, opening balance and Dr/Cr. The group's side (`Income`, `Expense`, `Asset`, `Liability`) decides which book the account appears in, so keep the group correct.
3. **Voucher Entry:** Set the date (`dd/MM/yyyy`), choose the voucher type (`JOURNAL`, `PAYMENT`, `RECEIPT` or `CONTRA`) and optionally a narration. Pick a ledger, enter **either** a debit or a credit amount on each line and click **Add Line**. The status line shows the debit total, credit total and difference; a voucher can only be saved when there are at least two lines and the difference is zero.
4. **Saving, Editing and Deleting:** With nothing loaded, **Save Voucher** creates a new voucher and posts it to the shared journal, so it appears immediately in the day book and books. When a voucher is loaded, **Save Voucher** updates that voucher in place (header and its own lines, same voucher number) instead of creating a second one; click **New Voucher** first to enter a fresh voucher. Editing requires the `edit` CRUD flag. **Delete Loaded Voucher** (or **Delete** in the Vouchers tab) removes the voucher and its journal lines. Once a voucher has been cited or printed, prefer **Reverse** over editing or deleting it. Vouchers are numbered per type, so `JOURNAL 1` and `RECEIPT 1` are separate.
5. **Vouchers Tab:** Filter by date range and type, click **Load**, then **Open / Edit** (or double-click) to load a voucher into the entry tab, **Reverse** to post a contra voucher, or **Delete** to remove it. The **Reversed By** column shows the contra voucher number once a voucher has been reversed.
6. **Reversing a Voucher:** Select the voucher, click **Reverse**, type an optional reason and confirm. The system posts a second voucher of the same type with every debit and credit swapped, dated today (edit it afterwards if the correction belongs to another date) and narrated `Reversal of <TYPE> #<n>`. The original stays in the register marked **Reversed By** the new number, and both vouchers net to zero in the books. A voucher can be reversed only once, and a reversed voucher cannot be edited or deleted; to change it, delete the contra voucher in the Vouchers tab (the original becomes editable again) and correct it. Reversal needs both the `add` and `edit` CRUD flags.
7. **Ledger Balances:** Set the date range and click **Load Balances** to see each ledger's signed opening, **B/F Movement** (everything posted before the `From` date), period debit and credit, signed closing and Dr/Cr. Select a ledger and click **Ledger Statement** (or double-click) to see its lines with a running balance and closing total.
8. **Financial Books:** The **Accounts** report group provides **Trial Balance** (opening/debit/credit/closing per ledger), **Day Book** (every journal line), **Cash / Bank Book** (receipts and payments on cash and bank groups), **Profit & Loss** (income minus expense by group with the profit total) and **Balance Sheet** (assets minus liabilities by group with the difference). These read the same journal that pharmacy sales, purchases and returns post to, so they always agree with the registers. Double-click a **Trial Balance**, **Day Book** or **Cash / Bank Book** row to open that ledger's statement for the same date range.
9. **Opening Balances in a Period Statement:** When a `From` date is given, a ledger statement and the trial balance open with the ledger's brought-forward balance **plus everything posted before that date**, then show only the in-period movements. The opening therefore matches the closing of the previous period; the Ledger Balances screen shows the pre-period movement separately.
10. **Audit:** Every voucher save, edit, reversal and delete is recorded in the append-only audit log (`AccountsVoucher`, actions `CREATE` / `UPDATE` / `DELETE`) with the voucher type, number and lines; a reversal logs the `UPDATE` on the original and the `CREATE` of the contra voucher.
