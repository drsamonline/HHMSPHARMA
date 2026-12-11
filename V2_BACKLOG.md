# V2 Backlog — Deferred and Parked Work

> **Status:** Open backlog for V2 — written 2026-12-09
> **V1 basis:** `1.0.0-slice7a`
> **Rule:** An item is here only because V1 was signed off without it. Nothing here
> is started.

## 1. Why these are here

V1 covers the anchor loop end to end: masters and settings, front desk, clinical,
lab and radiology, pharmacy stock and sales, purchasing and purchase returns,
hospital billing, reports, payroll, internal inventory and accounting books.
The items below either need a new workflow, a statutory format, or hardware and
printing work that V1 did not take on.

## 2. Highest value first

| # | Item | Why it matters | Current state | Starting point |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Patient sales returns / credit notes** | A patient cannot return medicine. Stock and the debtor ledger cannot be corrected except by deleting the invoice. | **Done in Slice 8 / 8A / 8B, not yet signed off.** Return entry, returnable guard, stock re-credit, `SALES RETURN` posting, linked `PAYMENT`/`JOURNAL` refund voucher, credit-note print layout and returns shown in the patient bill report are in place. See `docs/notes/SALES_RETURNS_STATE.md`. | `server/sales_db.py` (`save_sales_return`, `get_invoice_returnable_lines`), modelled on `server/purchase_db.py`. |
| 2 | **Statutory GST returns** (GSTR-1, GSTR-2A, GSTR-3B, VAT 201A/B/C) | A GST pharmacy must file monthly. V1 gives a GST summary report only. | `gst_summary` report gives sales vs purchase CGST/SGST totals in a date range. | `server/report_db.py` — add filing-shape builders on the same tables (`sales`, `salesdt`, `purchasedt`). Needs an approved output format first. |
| 3 | **Native print layouts** (invoice, cash memo, label, barcode) | V1 prints through the browser (HTML to the default printer). Exact PowerBuilder layouts, `pblab100.ini` label sizes and the `Free 3 of 9 Extended` barcode font are not reproduced. | Client writes an HTML file and opens it. | `client/reports_ui.py` print path plus the documented field order in `PHARMACY_FUNCTIONAL_SPEC.md`. |
| 4 | **Payroll statutory forms** (PF / ESI challan and return formats) | Payroll runs and payslips exist; the filing forms do not. | `payroll_pf_summary` report only. | `server/payroll_db.py` and the `Payroll` report group. |
| 5 | **Internal inventory edit/delete reversals** | An inward or issue entry cannot be corrected after posting; only new entries can offset it. | `int_txn` rows are post-only; delete is not implemented for posted rows. | Copy the reversal shape used by `save_purchase` and `save_sales_invoice`. |
| 6 | **FIFO valuation and stock ageing** | Stock value is moving-average per site and MRP-based per batch. No FIFO cost of goods sold, no ageing buckets. | Batch balances and moving-average site rate exist. | `server/stock_db.py` (`recalculate_item_balance`) and `server/report_db.py`. |
| 7 | **Sales orders, estimates, quotations, delivery challans** (`salesorder.pbl`, `estimate`, `dcmain`/`dcdetail`) | Out of the V1 anchor. Purchase orders exist; sales orders do not. | Not implemented. | Mirror `purchaseordermaster`/`purchaseorderdt`. |
| 8 | **Manufacturing / repackaging** (`process`, `production`, `bomheader`/`bomdetail`) | Out of the V1 anchor. | Not implemented. | New module; needs its own spec pass. |
| 9 | **Inquiry, letters and service call** (`inquiry.pbl`, `letters.pbl`, `servicecall.pbl`) | Out of the V1 anchor. | Not implemented. | Low value for a hospital pharmacy; keep last. |
| 10 | **Multi-company ledger scoping** | Accounts queries ignore `ledger.company`, so two companies in one database would mix their books. | Single-company in practice. | `server/accounts_db.py` queries; add a company filter on every ledger read. |
| 11 | **Closing entries at year end** (P&L to capital, opening balances for the new year) | Year-end carries item quantities and ledger closing balances, but does not post closing entries. | Master-opening carry only. See `ACCOUNTS_PERIOD_OPENING_DECISION.md`. | `POST /api/v1/settings/year-end` in `server/settings_db.py`. |
| 12 | **SMS and email notices** | The original used an external HTTP gateway and SMTP. V1 has neither, by design (offline rule). | Not implemented. | Only if a local gateway or serial GSM modem is approved. |

## 3. Not backlog — accepted V1 limits

These are known and accepted, not scheduled:

- The desktop UI is checked headless (`GUI_TEST_MODE=1`) and by API tests. Full
  interactive walk-throughs on a desktop session are still a manual step.
- Reports export CSV, not `.xlsx`.
- Printing is browser-based, not native.
- One database per installation, LAN only, no cloud sync.

## 4. How to take an item from here

1. Write a short state note in the shape of `docs/notes/SLICE7_STATE.md`: scope, delivered
   files, tests, risks.
2. Add the API rows to `TECH_DOCS.md` and a `CHANGELOG.md` entry.
3. Add a slice smoke test in `tests/` and run it with
   `python -m pytest tests -q` from `releases/hms_pharmacy`.
4. Rebuild both executables and archive the snapshot under `archives/`.
