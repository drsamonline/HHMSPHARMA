# HHMSPHARMA

<!-- visual:start -->
<p align="center">
  <img src="assets/readme/card.svg" alt="HHMSPHARMA — Combined Offline LAN Hospital Management + Pharmacy Management System" width="100%">
</p>
<!-- visual:end -->

**Offline LAN Hospital Management & Pharmacy Billing System for Windows clinics, nursing homes, and medical stores.**

[![Build and Release](https://github.com/drsamonline/HHMSPHARMA/actions/workflows/release.yml/badge.svg)](https://github.com/drsamonline/HHMSPHARMA/actions/workflows/release.yml)
[![Latest Release](https://img.shields.io/github/v/release/drsamonline/HHMSPHARMA?label=release&color=1b6ca8)](https://github.com/drsamonline/HHMSPHARMA/releases/latest)
![Version](docs/assets/badge-version.svg)
![Tests](docs/assets/badge-tests.svg)
![Python](docs/assets/badge-python.svg)
![Database](docs/assets/badge-arch.svg)
![Platform](docs/assets/badge-platform.svg)
![License](docs/assets/badge-license.svg)

One Server PC runs FastAPI + SQLite WAL (`hms-pharmacy-server.exe`) on your local NTFS drive while clinic, reception, lab, nursing, pharmacy, and accounts desks connect over LAN using a pure-UI desktop client (`hms-pharmacy-client.exe`) that holds zero local databases.

[**Landing Page**](https://drsamonline.github.io/HHMSPHARMA/) · [**Download Latest Release (.exe / .zip)**](https://github.com/drsamonline/HHMSPHARMA/releases/latest) · [**Admin Manual**](ADMIN_MANUAL.md) · [**Technical Docs**](TECH_DOCS.md) · [**Changelog**](CHANGELOG.md)

> **Clinical & Statutory Notice:** `HHMSPHARMA` is a clinical administration, dispensing, and accounting record system. It does not diagnose, prescribe, or replace qualified medical, pharmacy, or Chartered Accountant judgement. See [DISCLAIMER.md](DISCLAIMER.md).

---

## Screenshots

### Unified RBAC Workspace & Front Desk
| Unified HMS + Pharmacy Workspace | OPD Registration & Front Desk |
| :---: | :---: |
| ![Unified RBAC Workspace](docs/assets/app-workspace.png) | ![OPD Registration & Front Desk](docs/assets/app-frontdesk.png) |

### Pharmacy Dispensary & Double-Entry Accounts
| Pharmacy Dispensary & GST Billing | Pharmacy Accounting & Ledger Balances |
| :---: | :---: |
| ![Pharmacy Dispensary & GST Billing](docs/assets/app-pharmacy.png) | ![Pharmacy Accounting & Ledger Balances](docs/assets/app-accounts.png) |

---

## What It Covers

| Area | Implemented Capabilities | Key Modules |
| :--- | :--- | :--- |
| **Front Desk & Bed Management** | Appointments with doctor schedule validation, OPD registration (`New`/`Old`/`Emergency`, auto case numbers, token call & live display), Primary Investigation, IPD admission with room lock, room transfers | `server/frontdesk_db.py`, `client/frontdesk_ui.py` |
| **Clinical, Nursing, OT & Diagnostics** | OPD consultation & prescriptions with medicine generic-conflict/allergy alerts, nursing vitals & IPD medicine indents, IPD daily treatments & diagnoses, OT scheduling (up to 3 ops/admission), discharge summaries & certificates, Pathology Lab & Radiology | `server/clinical_db.py`, `client/clinical_ui.py` |
| **Pharmacy Stock, Sales & Returns** | Opening stock & adjustments, FIFO batch balances (`purrt` hidden from Cashiers), `PATIENT_GST` / `PATIENT_NONGST` / `RETAIL_GST` invoices pulled from OPD Rx or IPD indents, patient sales returns / credit notes with over-return guard, invoice freeze & linked `PAYMENT`/`JOURNAL` refund vouchers | `server/sales_db.py`, `client/sales_ui.py`, `client/purchase_ui.py` |
| **Purchasing & Supplier Returns** | Purchase Orders & PO Due Register, GRN purchase entry with scheme qty, batch creation & GST math, Purchase Returns / Debit Notes | `server/purchase_db.py`, `client/purchase_ui.py` |
| **Hospital Billing & Insurance/TPA** | OPD cash memos, IPD bills with deposit & insurance/TPA split, OPD/IPD deposits & refund receipts, insurance receivables & cumulative settlement | `server/billing_db.py`, `client/billing_ui.py` |
| **Accounting, Reports & Payroll** | Balanced `JOURNAL` / `PAYMENT` / `RECEIPT` / `CONTRA` vouchers with one-click contra reversal, Ledger Balances with `B/F Movement`, Trial Balance, Day Book, Cash/Bank Book, P&L, Balance Sheet, CSV export & A4 HTML print, Staff Payroll (designations, employees, muster, salary run, payslips) & Internal Store Inventory | `server/accounts_db.py`, `server/report_db.py`, `server/payroll_db.py`, `server/inventory_db.py` |
| **Security, Backups & Audit** | First-run setup wizard (zero hardcoded credentials), salted `scrypt` passwords, HS256 JWT (30m idle timeout, 25 concurrent LAN sessions), 10 RBAC roles + per-user CRUD flags, daily + on-demand SQLite online backup & restore SHA-256 verification, append-only `audit.db` (triggers block `UPDATE`/`DELETE`, rotates at `500 MB`) | `server/security.py`, `server/backup_service.py`, `server/audit_db.py` |

---

## Architecture & Verified Numbers

```
  [Client PC 1..25: hms-pharmacy-client.exe]  ──┐
  [Client PC N:     Tkinter UI, zero sqlite3] ──┼── LAN HTTP :8765 + UDP mDNS :5354 ──► [Server PC: hms-pharmacy-server.exe]
                                                                                             ├── live_db/hms_pharmacy.db (SQLite WAL)
                                                                                             ├── live_db/audit.db (append-only WAL)
                                                                                             └── backups/db_backups/ (SHA-256 verified)
```

- **Codebase:** 61 Python files across `server/`, `client/`, `shared/`, and `tests/` (`26,972` lines of Python)
- **Automated Tests:** `43` passing tests across 13 slice suites (`tests/test_slice0` through `tests/test_slice8`)
- **Runtime Licence Posture:** Zero GPL/AGPL runtime dependencies ([LICENSES.md](LICENSES.md))
- **LAN Concurrency:** Designed for up to `25` active concurrent workstations (`50` max configurable ceiling in `config.json`)
- **Network Footprint:** 100% offline LAN — zero cloud calls, zero external telemetry, zero SMS/SMTP dependencies

---

## Quick Start

### Option A — Windows Executables (Recommended for Clinics & Pharmacies)

Download **`HHMSPHARMA-<tag>-win64.zip`** (or individual `hms-pharmacy-server.exe` and `hms-pharmacy-client.exe`) from the [**Latest GitHub Release**](https://github.com/drsamonline/HHMSPHARMA/releases/latest).

1. **On the Server PC** (local NTFS drive only):
   ```powershell
   .\hms-pharmacy-server.exe --data-dir C:\HMS_Pharmacy_Data --host 0.0.0.0 --port 8765
   ```
2. **On each Workstation PC** (no Python or database driver needed):
   - Run `hms-pharmacy-client.exe` (discovers the server automatically via UDP `224.0.0.251:5354`, or enter `http://<SERVER_LAN_IP>:8765`).
   - Complete the **First-Run Setup Wizard** to set your hospital name, pharmacy name, fiscal year (`dd/MM/yyyy`), and System Administrator password.

See [ADMIN_MANUAL.md](ADMIN_MANUAL.md) for firewall ports, user RBAC setup, backups, and operations.

### Option B — Run or Build From Source

Requires Python `3.11` and [`uv`](https://docs.astral.sh/uv/):

```powershell
# Install locked dependencies
uv sync --locked

# Run all 43 automated tests across 13 slices
uv run pytest tests -q

# Start server and client from source
uv run python -m server.run_server --data-dir .\server_data --host 127.0.0.1 --port 8765
uv run python -m client.run_client --server http://127.0.0.1:8765

# Build standalone Windows executables
uv run pyinstaller --noconfirm hms-pharmacy-server.spec
uv run pyinstaller --noconfirm hms-pharmacy-client.spec
```

Every commit pushed to `main` automatically runs `pytest tests -q`, builds `hms-pharmacy-server.exe` and `hms-pharmacy-client.exe`, smoke-tests both executables, and publishes a new GitHub Release via [`.github/workflows/release.yml`](.github/workflows/release.yml).

---

## Documentation & Legal

| Document | Purpose |
| :--- | :--- |
| [ADMIN_MANUAL.md](ADMIN_MANUAL.md) | Server/client install, concurrency limits, backups, and module operations |
| [TECH_DOCS.md](TECH_DOCS.md) | Architecture, full REST API contract table, upgrade & rollback steps |
| [CHANGELOG.md](CHANGELOG.md) | Version history from Slice 0 through `1.0.0-slice8c` |
| [V2_BACKLOG.md](V2_BACKLOG.md) | Deferred V2 roadmap and accepted V1 scope boundaries |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development environment, tests, and PR rules |
| [LICENSE](LICENSE) | Proprietary EULA (`LicenseRef-Proprietary`) by Dr. Sohil Momin |
| [PRIVACY.md](PRIVACY.md) | Local-only storage inventory and Indian DPDP Act / SPDI Rules context |
| [SECURITY.md](SECURITY.md) | Auth, RBAC, audit triggers, hardening, and vulnerability reporting |
| [DISCLAIMER.md](DISCLAIMER.md) | Clinical decision-support and statutory GST/accounting disclaimer |
| [TERMS.md](TERMS.md) | Terms of Use for evaluation and licensed clinic deployments |
| [NOTICE](NOTICE) & [LICENSES.md](LICENSES.md) | Third-party dependency notices and zero-GPL/AGPL audit |
| [docs/notes/](docs/notes/) | Historical slice completion notes (Slices 6A–8) |