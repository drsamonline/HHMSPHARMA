# Decision: HHMSPHARMA is a sibling of HMS, not a fork to absorb and not a repo to archive

**Recorded 2026-12-13 by the integration plan (P2-14). Owner: DR SOHIL MOMIN.**
**Status: decided — sibling. Re-open only with an ADR.**

## The question

`HHMSPHARMA` and `HMS` both describe themselves as a hospital management system for Indian
homeopathic hospitals, both are Python + FastAPI + SQLite, and `TECH_DOCS.md` in this
repository names "HMS" throughout — 105 times. That resemblance invites one of three calls:
archive this one as superseded, absorb it into `HMS` as a module, or keep both. This page
records which, and why, so the question is not re-litigated every time somebody notices the
overlap.

## The decision

**Sibling.** Not archived, not absorbed. The two share a domain model and nothing else that
matters at the code level, and the parts that differ are the parts that would have to be
rewritten.

## Why not "absorb"

| Axis | HHMSPHARMA (this repository) | HMS | What absorbing costs |
|---|---|---|---|
| **Client** | Python 3.11 + **Tkinter**, a desktop executable (`client/run_client.py`, `client/ui_app.py:14`). It holds **no database** — `client/ui_app.py:742` asserts `sqlite3` is never imported | **Browser**, 43 JavaScript files under `frontend/` | One of the two clients gets thrown away and rewritten. The Tkinter client is what makes this product deployable as two `.exe` files on a clinic PC with no browser and no IT staff |
| **Persistence** | **Raw `sqlite3`**, two databases (`live_db/` + `live_db/audit.db`) in WAL mode, with `BEFORE UPDATE` / `BEFORE DELETE` triggers that `RAISE(ABORT, …)` (`server/audit_db.py:36,42`) — the audit log is append-only in the schema, not in the application | **SQLAlchemy + Alembic**, 53 migration revisions | Two migration regimes, two notions of schema version. Absorbing means porting 53 revisions' worth of assumptions onto DDL that is `CREATE TABLE IF NOT EXISTS` by design |
| **Domain** | Pharmacy as a first-class half: `stock`, `balance`, `batchmaster`, `sales`, `salesdt`, `sales_return`, batch/expiry, GST/VAT per line (`server/sales_db.py`) | Hospital billing and invoices, no batch stock or expiry ledger | The pharmacy half is not a module in HMS. It would be a subsystem, and a pharmacy's stock ledger is the kind of code that has to be right the first time |
| **Release shape** | Windows `.exe` pair + `upgrade_and_rollback.ps1` with a verified backup before every upgrade; versioned `1.0.0-slice8b` | Web app, `VERSION` 0.0.3 | Absorbing would mean carrying two release pipelines for one codebase until the port finished, with two sets of customers on different schemas |

The one thing the two genuinely share is the **domain model** — patients, OPD/IPD cases,
prescriptions, invoices, a licence. Sharing a model is not sharing an implementation, and a
merge that starts from "same entities" ends with a rewrite of both sides.

## Why not "archive"

The pharmacy half is live and has no equivalent anywhere in the fleet: batch and expiry
tracking, stock against purchase, GST per line, sales returns. Archiving it would delete the
only implementation of that, and the fleet would have to rebuild it inside HMS later — the
same work, done blind, without the tests.

## What the sibling relationship means in practice

- **No code is copied between the two.** A fix in one is not a fix in the other; that is the
  price of the decision, and it is cheaper than the alternative.
- **The licence model is shared deliberately** — both verify a machine-bound licence, and
  both take their signing key from `drsamonline/keygen` (one key per product, per that
  repository's rule).
- **`print-kit` is shared, because it is a kit and not a model.** This repository had no PDF
  at all — every print path is the browser (`reports_ui.py` writes local HTML and opens it;
  the payslip is A4 HTML). `server/invoice_md.py` + `tools/print_invoice.py` now render a
  saved invoice to a real PDF through print-kit, and that is the first PDF this repository has
  ever produced.
- **A shared component is fine; a shared codebase is not.** The test for adding something here
  from `HMS` is whether it can arrive as a kit with no knowledge of either schema.

## If this is ever revisited

The trigger would be a *product* decision — one product to sell, one support conversation —
not a code observation. At that point the migration is HMS → this repository's pharmacy
model, not the reverse, because the pharmacy ledger is the harder half to rebuild.
