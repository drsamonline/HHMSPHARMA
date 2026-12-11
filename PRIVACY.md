# Privacy & Local Data Handling (`PRIVACY.md`)

- **Version:** 1.0
- **Effective:** 2026-12-11
- **Creator / Licensor:** Dr. Sohil Momin (`sohilmomin2000@gmail.com`)
- **Applies to:** `HHMSPHARMA` (`hms-pharmacy-server.exe`, `hms-pharmacy-client.exe`, and repository source)

---

## 1. What Leaves Your Network

**Nothing.** `HHMSPHARMA` has no cloud backend, no external API integrations, no telemetry, no analytics, and no SMS/email gateway.
- All communication stays inside your local area network (LAN) over HTTP between `client/` and `server/` (default TCP port `8765`), plus optional LAN server discovery over UDP multicast (`224.0.0.251:5354`, see `shared/lan_discovery.py`).
- The Licensor never receives, collects, hosts, or accesses any operational, clinical, financial, or staff data entered into the software.

## 2. What Is Stored on Your Server PC

When running `hms-pharmacy-server.exe` (with `--data-dir`, defaulting to `./server_data`), the Server PC stores all operational data locally on its NTFS drive:

1. **`live_db/hms_pharmacy.db` (SQLite WAL):**
   - **Organization & Config:** hospital/pharmacy names, drug licence/GST metadata, fiscal year dates, system configuration.
   - **Users & Sessions:** usernames, salted `scrypt` password hashes, role assignments, CRUD flags, and active session tokens.
   - **Patient & Clinical Records:** appointments, OPD/IPD registrations, patient names, ages, genders, phone numbers, addresses, primary investigations, diagnoses, prescriptions, conflict/reaction checks, nursing vitals/indents, OT schedules/operations, discharge summaries, medical certificates, pathology lab results, and radiology entries.
   - **Pharmacy & Hospital Billing:** stock batches, dispensing invoices, patient sales returns/credit notes, purchase orders, GRNs, purchase returns, OPD/IPD cash memos, deposits/refunds, insurance/TPA enrollments, and double-entry accounting vouchers/ledgers.
   - **Staff Payroll & Internal Inventory:** employee master records (including bank/PF/ESI numbers), monthly attendance, salary registers, and internal department stock movements.
2. **`live_db/audit.db` (Append-Only SQLite WAL):**
   - Records `LOGIN`, `FAILED_LOGIN`, `LOGOUT`, `PRINT`, `BACKUP_VERIFY`, and create/update/delete audit snapshots (username, role, timestamp, record ID, client IP).
   - `UPDATE` and `DELETE` statements on `audit_log` are blocked by SQLite triggers. When `audit.db` reaches `500 MB`, it is rotated to `backups/audit_archive/`.
3. **`config.json`:** bind host/port, local database/backup paths, and a unique 256-bit `jwt_secret` generated per installation.
4. **`backups/db_backups/`:** automated and on-demand verified SQLite backup copies of `hms_pharmacy.db` and `audit.db`.

## 3. What Is Stored on Client PCs

Client workstations (`hms-pharmacy-client.exe`) contain **no SQLite database** (`sqlite3` is excluded in `hms-pharmacy-client.spec`) and fail closed if the Server PC is unreachable.
- Client PCs store only a small marker file (`~/.hms_pharmacy_notice_shown`) recording that the first-launch notice was displayed, plus temporary HTML print-preview files in the OS temp directory when a user triggers browser printing.

## 4. Data Fiduciary & Indian Statutory Context

- **Role of the Deploying Facility:** Under the Digital Personal Data Protection Act, 2023 (DPDP Act) and the Information Technology (Reasonable Security Practices and Procedures and Sensitive Personal Data or Information) Rules, 2011 (SPDI Rules), the hospital or pharmacy deploying `HHMSPHARMA` on its own Server PC is the **Data Fiduciary** responsible for patient consent notices, lawful basis, retention periods, access governance, physical/OS disk encryption, and breach reporting.
- **Role-Based Access:** The software enforces 10 distinct staff roles (`shared/roles.py`), per-user Add/Edit/Delete flags, and cashier purchase-rate redaction, and logs read/print/write activity in `audit.db`.
- **Erasure & Append-Only Audit Caveat:** Individual operational records can be updated or deleted by authorized users subject to referential guards (e.g. invoices with linked returns are frozen), whereas `audit.db` is intentionally append-only for financial and clinical traceability. Deploying facilities should review retention and erasure workflows with qualified Indian legal counsel before clinical production go-live.

## 5. Contact

For privacy or licensing questions regarding the software distribution: `sohilmomin2000@gmail.com`.
