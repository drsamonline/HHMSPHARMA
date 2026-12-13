# HHMSPHARMA

<!-- visual:start -->
<p align="center">
  <img src="assets/readme/card.svg" alt="HHMSPHARMA: Combined Offline LAN Hospital Management + Pharmacy Management System" width="100%">
</p>
<!-- visual:end -->

**Offline LAN hospital management and pharmacy billing for Windows clinics, nursing homes and medical stores.**

[![Build and Release](https://github.com/drsamonline/HHMSPHARMA/actions/workflows/release.yml/badge.svg)](https://github.com/drsamonline/HHMSPHARMA/actions/workflows/release.yml)
[![Latest Release](https://img.shields.io/github/v/release/drsamonline/HHMSPHARMA?label=release&color=1b6ca8)](https://github.com/drsamonline/HHMSPHARMA/releases/latest)
![Version](docs/assets/badge-version.svg)
![Tests](docs/assets/badge-tests.svg)
![Python](docs/assets/badge-python.svg)
![Database](docs/assets/badge-arch.svg)
![Platform](docs/assets/badge-platform.svg)
![License](docs/assets/badge-license.svg)

One server PC runs FastAPI and SQLite in WAL mode (`hms-pharmacy-server.exe`) on a
local NTFS drive. The clinic, reception, lab, nursing, pharmacy and accounts desks
connect to it over the LAN with a desktop client (`hms-pharmacy-client.exe`) that
keeps no database of its own.

[**Landing page**](https://drsamonline.github.io/HHMSPHARMA/) · [**Download**](https://github.com/drsamonline/HHMSPHARMA/releases/latest) · [**Admin manual**](ADMIN_MANUAL.md) · [**Technical docs**](TECH_DOCS.md) · [**Licensing**](LICENSING.md) · [**Changelog**](CHANGELOG.md)

**A sales invoice as a PDF, with no browser:**
`python3 tools/print_invoice.py invoice.json -o invoice.pdf` — print-kit and typst, A4, every
figure as stored. See `docs/DECISION-SIBLING.md` for why this repository stays a sibling of
`HMS` rather than being absorbed into it.

> **Clinical and statutory notice.** HHMSPHARMA is clinical administration,
> dispensing and accounting software. It does not diagnose, prescribe or replace
> the judgement of a qualified physician, pharmacist or Chartered Accountant. See
> [DISCLAIMER.md](DISCLAIMER.md).

---

## Screenshots

### Unified RBAC workspace and front desk
| Unified HMS + Pharmacy workspace | OPD registration and front desk |
| :---: | :---: |
| ![Unified RBAC Workspace](docs/assets/app-workspace.png) | ![OPD Registration & Front Desk](docs/assets/app-frontdesk.png) |

### Pharmacy dispensary and double-entry accounts
| Pharmacy dispensary and GST billing | Pharmacy accounting and ledger balances |
| :---: | :---: |
| ![Pharmacy Dispensary & GST Billing](docs/assets/app-pharmacy.png) | ![Pharmacy Accounting & Ledger Balances](docs/assets/app-accounts.png) |

---

## What it covers

| Area | What is implemented | Where |
| :--- | :--- | :--- |
| **Front desk and beds** | Appointments with doctor schedule validation, OPD registration (`New`/`Old`/`Emergency`, auto case numbers, token call and live display), primary investigation, IPD admission with room lock, room transfers | `server/frontdesk_db.py`, `client/frontdesk_ui.py` |
| **Clinical, nursing, OT, diagnostics** | OPD consultation and prescriptions with generic-conflict and allergy alerts, nursing vitals and IPD medicine indents, IPD daily treatments and diagnoses, OT scheduling (up to 3 operations per admission), discharge summaries and certificates, pathology and radiology | `server/clinical_db.py`, `client/clinical_ui.py` |
| **Pharmacy stock, sales, returns** | Opening stock and adjustments, FIFO batch balances (one margin column stays hidden from cashiers), `PATIENT_GST` / `PATIENT_NONGST` / `RETAIL_GST` invoices pulled from the OPD prescription or IPD indent, patient sales returns and credit notes with an over-return guard, invoice freeze with linked `PAYMENT` / `JOURNAL` refund vouchers | `server/sales_db.py`, `client/sales_ui.py`, `client/purchase_ui.py` |
| **Purchasing and supplier returns** | Purchase orders and the PO due register, GRN purchase entry with scheme quantity, batch creation and GST arithmetic, purchase returns and debit notes | `server/purchase_db.py`, `client/purchase_ui.py` |
| **Hospital billing, insurance, TPA** | OPD cash memos, IPD bills with deposit and insurance/TPA split, OPD and IPD deposits with refund receipts, insurance receivables and cumulative settlement | `server/billing_db.py`, `client/billing_ui.py` |
| **Accounts, reports, payroll** | Balanced `JOURNAL` / `PAYMENT` / `RECEIPT` / `CONTRA` vouchers with one-click contra reversal, ledger balances with `B/F Movement`, trial balance, day book, cash and bank book, P&L, balance sheet, CSV export and A4 HTML print, staff payroll (designations, employees, muster, salary run, payslips) and internal store inventory | `server/accounts_db.py`, `server/report_db.py`, `server/payroll_db.py`, `server/inventory_db.py` |
| **Security, backup, audit, licence** | First-run setup wizard with no hardcoded credentials, salted `scrypt` passwords, HS256 JWT with a 30-minute idle timeout and 25 concurrent LAN sessions, 10 RBAC roles plus per-user CRUD flags, wrong-password throttle, daily and on-demand SQLite online backup with SHA-256 verification, append-only `audit.db` whose triggers block `UPDATE` and `DELETE` and which rotates at `500 MB`, and offline licence keys bound to one machine | `server/security.py`, `server/licence_store.py`, `server/backup_service.py`, `server/audit_db.py` |

---

## Architecture and verified numbers

```
  [Client PC 1..25: hms-pharmacy-client.exe]  ──┐
  [Client PC N:     Tkinter UI, zero sqlite3] ──┼── LAN HTTP :8765 + UDP mDNS :5354 ──► [Server PC: hms-pharmacy-server.exe]
                                                                                             ├── live_db/hms_pharmacy.db (SQLite WAL)
                                                                                             ├── live_db/audit.db (append-only WAL)
                                                                                             ├── licence.json (activation, trial clock)
                                                                                             └── backups/db_backups/ (SHA-256 verified)
```

- **Codebase:** 61 Python files across `server/`, `client/`, `shared/` and `tests/` (about 26,900 lines)
- **Automated tests:** 58 passing tests across 14 suites (`tests/test_slice0` through `tests/test_slice9`)
- **Runtime licence posture:** zero GPL or AGPL runtime dependencies ([LICENSES.md](LICENSES.md))
- **LAN concurrency:** designed for up to 25 active workstations, with a 50-workstation ceiling in `config.json`
- **Network footprint:** 100% offline LAN — no cloud calls, no telemetry, no SMS or SMTP dependency

---

## Quick start

### Option A — Windows executables (recommended for clinics and pharmacies)

Download `HHMSPHARMA-<tag>-win64.zip`, or the two executables on their own, from the
[latest release](https://github.com/drsamonline/HHMSPHARMA/releases/latest).

1. **On the server PC** (local NTFS drive only):

   ```powershell
   .\hms-pharmacy-server.exe --data-dir C:\HMS_Pharmacy_Data --host 0.0.0.0 --port 8765
   ```

2. **On each workstation** (no Python, no database driver):

   - Run `hms-pharmacy-client.exe`. It finds the server over UDP `224.0.0.251:5354`, or you can type `http://<SERVER_LAN_IP>:8765`.
   - Finish the first-run setup wizard: hospital name, pharmacy name, fiscal year (`dd/MM/yyyy`) and the System Administrator password.

3. **Activate the licence** when you have a key: log in as System Administrator, open **Admin → Licence…**, copy the activation code, send it to Dr. Momin, paste the key back. Until then the copy runs a 30-day evaluation. Details in [LICENSING.md](LICENSING.md).

Firewall ports, RBAC setup, backups and day-to-day operations are in [ADMIN_MANUAL.md](ADMIN_MANUAL.md).

### Option B — Run or build from source

Needs Python `3.11` and [`uv`](https://docs.astral.sh/uv/).

```powershell
# Install locked dependencies
uv sync --locked

# Run the whole suite (58 tests across 14 slices)
uv run pytest tests -q

# Start server and client from source
uv run python -m server.run_server --data-dir .\server_data --host 127.0.0.1 --port 8765
uv run python -m client.run_client --server http://127.0.0.1:8765

# Build the standalone Windows executables
uv run pyinstaller --noconfirm hms-pharmacy-server.spec
uv run pyinstaller --noconfirm hms-pharmacy-client.spec
```

Every commit to `main` runs `pytest tests -q`, builds both executables, smoke-tests
them and publishes a release, through
[`.github/workflows/release.yml`](.github/workflows/release.yml).

---

## Licensing

HHMSPHARMA is licensed software. A new installation runs a 30-day evaluation with
every module enabled; after that the server becomes read-only until a key is
entered, and your records stay readable and printable throughout.

A key is one line of text, signed, bound to one machine and checked offline — no
activation server, no account, no phone home. [LICENSING.md](LICENSING.md) covers
the evaluation, the activation code, re-issuing a key for a new server PC and what
to send when you want one.

---

## Documentation

| Document | Purpose |
| :--- | :--- |
| [ADMIN_MANUAL.md](ADMIN_MANUAL.md) | Server and client install, concurrency limits, backups, module operations |
| [LICENSING.md](LICENSING.md) | Evaluation, activation, machine binding, re-issue |
| [TECH_DOCS.md](TECH_DOCS.md) | Architecture, the REST API contract table, upgrade and rollback steps |
| [CHANGELOG.md](CHANGELOG.md) | Version history from Slice 0 through `1.0.0-slice9` |
| [V2_BACKLOG.md](V2_BACKLOG.md) | Deferred V2 roadmap and accepted V1 scope boundaries |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development environment, tests, PR rules |
| [PRIVACY.md](PRIVACY.md) | Local-only storage inventory, Indian DPDP Act and SPDI Rules context |
| [SECURITY.md](SECURITY.md) | Auth, RBAC, audit triggers, licence checks, hardening, reporting |
| [DISCLAIMER.md](DISCLAIMER.md) | Clinical decision-support and statutory GST/accounting disclaimer |
| [TERMS.md](TERMS.md) | Terms of use for evaluation and licensed deployments |
| [LICENSE](LICENSE) | Proprietary EULA (`LicenseRef-Proprietary`) |
| [NOTICE](NOTICE) · [LICENSES.md](LICENSES.md) | Third-party notices and the zero-GPL/AGPL audit |
| [docs/notes/](docs/notes/) | Historical slice completion notes |

---

## Support

Free to evaluate, and the documentation stays open. If the software earned its
keep in your clinic, or you want to fund the next module:

| | |
| :--- | :--- |
| UPI (India) | `drsohilboi@ybl` — payee Dr. Sohil Momin, any amount |
| GitHub Sponsors | [github.com/sponsors/drsamonline](https://github.com/sponsors/drsamonline) |
| Ko-fi | [ko-fi.com/matneo](https://ko-fi.com/matneo) |
| PayPal | [paypal.me/drsohilmomin](https://paypal.me/drsohilmomin?locale.x=en_GB&country.x=IN) |
| Books | [Amazon author store](https://www.amazon.com/stores/author/B08ZT331LY/allbooks) |
| Licence key | [sohilmomin2000@gmail.com](mailto:sohilmomin2000@gmail.com) — send the activation code from **Admin → Licence…** |
| Everything else | [drsamonline.github.io](https://drsamonline.github.io/) |

Support funds development. It is separate from licensing: a licence key is issued
per hospital and per machine, and no sponsor tier unlocks modules.
