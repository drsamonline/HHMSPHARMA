# Slice 8 Working State — Patient Sales Returns / Credit Notes

> **Status:** SLICE 8 + 8A + 8B COMPLETE, awaiting sign-off (2026-12-09)
> **Branch:** `feature/slice-4-pharmacy-sales`
> **Basis:** `1.0.0-slice7a` plus the V1 finalisation commit

## Scope
V1 shipped sales invoices with no way back. A patient could not return medicine,
stock could not be credited, and the debtor or cash ledger could only be corrected
by deleting the whole invoice. This slice adds the return path that
`V2_BACKLOG.md` item 1 asked for, modelled on the purchase-return shape.

## Delivered
- **`server/sales_db.py`:**
  - `sales_return` (voucherno, company, salesacc_code, date, acc_code, name, mode,
    taxtype, against_booktype, against_voucherno, subtotal, vat, advat, amountcst,
    discount, roundoff, total, totalqty, reason, invoice_format).
  - `sales_return_dt` (item, itemcode, batchno, expdt, qty, mrp, cdper, price_per,
    CGST/SGST/IGST rate and amount, taxable amount, line total).
  - `save_sales_return()` validates the `dd/MM/yyyy` date and the active fiscal
    year, requires a patient name, a batch and a positive quantity, and reuses
    `_compute_line()` so GST is split exactly as on the invoice. It deletes and
    re-posts its own rows when a `voucherno` is given, so an edit keeps the number.
  - **Stock re-credit:** every line posts a positive `stock` row with
    `modes='SALES RETURN'` and `booktype='SR'`, then recalculates the batch balance
    and the item closing quantity.
  - **Reversal accounting:** two `voucher_transactions` rows with
    `trans_type='SALES RETURN'`, `book_type='SR'` — debit `SALES RETURN` (ledger
    master) and credit the party ledger, so the trial balance nets the sale.
  - **Returnable guard:** `get_invoice_returnable_lines()` reports sold, already
    returned and returnable quantity per line, and `save_sales_return()` refuses a
    quantity above the returnable quantity for that invoice.
  - **Invoice freeze:** a sales invoice with a linked return can no longer be
    edited or deleted.
  - `list_sales_returns()`, `get_sales_return()`, `delete_sales_return()` (removes
    stock rows, ledger rows, header and lines, then recalculates the batches).
- **`server/sales_routes.py`:** `GET/POST /api/v1/pharmacy/sales-returns`,
  `GET/DELETE /api/v1/pharmacy/sales-returns/{voucherno}` and
  `GET /api/v1/pharmacy/sales-returns/returnable/{booktype}/{voucherno}`, all under
  `pharm_returns` RBAC with CRUD flags and `SalesReturn` audit rows.
- **`client/api_client.py`:** `list_sales_returns`, `get_sales_return`,
  `save_sales_return`, `delete_sales_return`, `invoice_returnable_lines`.
- **`client/purchase_ui.py`:** new **Patient Sales Returns / Credit Notes** tab in
  the returns window. Invoice book and number, **Load Invoice**, a line grid with
  sold / returned / returnable, double-click to set the return quantity, refund
  mode, reason, **Save Sales Return**, **Delete Return**, **Load Return**, and a
  saved-returns register with double-click load.
- **Slice 8A — credit-note print and bill report:**
  - `get_sales_return()` returns a `print_payload` (company block, header, lines,
    amount in words).
  - `client/sales_ui.py::format_credit_note()` prints the credit note: shop block,
    `SR/<voucherno>`, date, refund mode, original invoice, patient, reason, line GST
    split, taxable / CGST / SGST / IGST, credit total in figures and words, and a
    receiver signature line. The returns tab has a **Print Credit Note** button that
    reloads the saved return and writes a `SalesReturn` print audit row.
  - `format_invoice_receipt()` and `format_credit_note()` now read the shop name and
    address from `company_info.companyname` / `company_info.address`; before this
    the header always printed the fallback name and a blank address.
  - `list_patient_pharmacy_bills()` adds the credit notes linked to the case's bills
    as negative `RETURN` lines beside the `SALE` lines, sorted by document date.
    `total_qty` / `total_amount` are net, and the response adds `returned_qty` and
    `returned_amount`. The patient bill dialog shows a **DOC_TYPE** column and prints
    the net totals with the credit-note subtotal.
- **Slice 8B — linked refund voucher:**
  - `save_sales_return()` books the refund through `_post_refund_voucher()` as an
    `accounts_voucher` of type `PAYMENT` (cash refund) or `JOURNAL` (credit refund),
    with debit `SALES RETURN` and credit the party ledger, posted with that voucher
    type and `book_type='JV'`.
  - `sales_return.cashvoucher_no` stores the link (additive migration for older
    databases). `get_sales_return()` returns a `voucher` block.
  - Editing drops the old voucher before re-posting; deleting drops the voucher and
    its reversal. `_drop_refund_voucher()` does both.
  - Client: **REFUND_VCH** column in the register, the voucher number in the loaded
    hint, and a `Refund Voucher:` line on the credit note. Loading a return now
    refreshes sold / returned / returnable from the live invoice.
  - Review fixes: the bill-report join also matches `salesacc_code`, and stock rows
    in save/delete are scoped to the return's `salesacc_code`.
- **`tests/test_slice8_sales_returns.py`:** invoice returnable figures, fiscal-date
  rejection, full return with GST split, stock re-credit, `SALES RETURN` debit,
  over-return refusal, invoice edit/delete freeze, audit row, edit in place, delete
  restoring stock, RBAC (Cashier reads but cannot write, Receptionist denied), the
  credit-note print payload, and the bill report net of returns.

## Verification
- `python -m pytest tests/test_slice8_sales_returns.py -q` → 2 passed.
- Click-through against a live server: the dispensary dialog saved an invoice; the
  returns tab loaded the invoice, set a return quantity by double-click, saved the
  return and listed it in the register. Screenshots were checked.
- Full suite: see the `[1.0.0-slice8]` entry in `CHANGELOG.md`.

## Open items
- A retail (`RETAIL_GST`) invoice can be returned only when the caller supplies the
  patient name; the invoice party is used otherwise.
- The credit note prints to a text preview, like the invoice. A native printer
  layout is still V2 backlog item 3.
- The refund voucher posts to the party ledger stored on the invoice. There is no
  patient subledger, so every patient shares the control account (same as sales).
- A refund voucher deleted from the Accounts screen leaves the return without a
  voucher; the return still shows and prints, with `Refund Voucher: not linked`.
