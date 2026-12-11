# Slice 7 Working State — Accounting (Vouchers & Financial Books)

> **V1 finalisation notes:** `ACCOUNTS_PERIOD_OPENING_DECISION.md` records the
> accepted period-opening convention. `V2_BACKLOG.md` lists the work V1 leaves out.

> **Status:** COMPLETE (2026-12-02)
> **Branch:** `feature/slice-4-pharmacy-sales`
> **Tag:** `v1.0.0-slice7a`
> **Previous:** `v1.0.0-slice6d` (commit `863995e`)

## Scope
`pharm_accounts` ("Pharmacy Accounting, Ledger & GST Reports") opened only the
read-only report viewer. There was no way to pass a manual journal voucher and no
trial balance / day book / cash book / P&L / balance sheet, even though sales,
purchases and returns already post double entries into `voucher_transactions`.

## Delivered
- `server/accounts_db.py` — `AccountsDatabase`:
  - `accounts_voucher` header table (vno, vtype, date, narration, amount, uid, entry_time, reversed_by, reverses_vno).
  - `save_voucher()` validates `dd/MM/yyyy` date, voucher type in
    `JOURNAL / PAYMENT / RECEIPT / CONTRA`, ≥2 lines, exactly one side per line,
    ledger existence, non-zero and balanced debit/credit; writes the header and posts
    the lines into the shared `voucher_transactions` journal (`book_type='JV'`,
    `trans_type=<vtype>`, `under=<ledger group>`).
  - `delete_voucher()` removes header + journal lines; `list_vouchers()`,
    `get_voucher()`; `list_ledgers()` with accounting group side/type.
  - `ledger_balances()` (opening signed by Dr/Cr + period debit/credit + closing),
    `trial_balance()`, `ledger_statement()`, `group_totals()`.
- `server/accounts_routes.py` — `/api/v1/hms/accounts/{ledgers,vouchers,
  vouchers/{vno},ledger-balances,ledger-statement/{acc_code}}` under `pharm_accounts`
  RBAC with CRUD flags and `AccountsVoucher` audit rows.
- `server/app.py` — `AccountsDatabase` import, `ServerState.accounts_db`,
  `build_accounts_router` registration.
- `server/report_db.py` — five new catalog entries in an **Accounts** group
  (`pharm_accounts`, read): `acct_trial_balance`, `acct_day_book`,
  `acct_cash_bank_book`, `acct_profit_loss`, `acct_balance_sheet`, with their
  builders (`_account_entries()` helper reads `voucher_transactions` joined to
  `ledger` + `accounting_groups`).
- `client/api_client.py` — `list_account_ledgers()`, `list_vouchers()`,
  `get_voucher()`, `save_voucher()`, `delete_voucher()`, `ledger_balances()`,
  `ledger_statement()`.
- `client/accounts_ui.py` — `AccountsDialog` with **Voucher Entry** (date, type,
  narration, ledger/debit/credit line grid, balanced indicator, save/load/delete),
  **Vouchers** (date range/type filter, open, delete) and **Ledger Balances**
  (opening/debit/credit/closing plus a ledger statement view), and a **Reports**
  button opening `ReportsDialog(default_group="Pharmacy")`; no `sqlite3`.
- `client/reports_ui.py` — `"Accounts"` added to the group order in `_load_catalog`.
- `client/ui_app.py` — `pharm_accounts` opens `AccountsDialog`; import wired.
- `tests/test_slice7_accounts.py` — balanced voucher save/read, unbalanced,
  single-line, negative, unknown-ledger, bad date and bad type rejection, delete
  (journal rows removed), numbering across types, trial balance, day book,
  cash/bank book, P&L, balance sheet, RBAC (Pharmacist read-only, Accountant RW,
  unauth 401), audit rows and client purity.
- **Bug fix:** `acct_profit_loss` filtered on `acc_type` (`Trading`/`P&L`/
  `Balance Sheet`) instead of the group `side` (`Income`/`Expense`), which hid every
  income and expense group; it now filters on the side.
- Docs updated: `CHANGELOG.md` (Slice 7), `TECH_DOCS.md` (version `1.0.0-slice7`,
  API rows, `accounts_voucher` table), `ADMIN_MANUAL.md` (§13 Accounting, §10
  opening-reports note), `upgrade_and_rollback.ps1` default tag.
- Rebuilt `dist/hms-pharmacy-server.exe` and `dist/hms-pharmacy-client.exe`;
  `archives/v1.0.0-slice7/` kept as the original slice snapshot;
  `archives/v1.0.0-slice7a/` is the follow-up snapshot (tag `v1.0.0-slice7a`).

### Follow-ups completed after the slice commit
- **Period opening split:** `ledger_balances()` and `acct_trial_balance` now open a
  dated period with the ledger's brought-forward balance plus all movements posted
  before `date_from` (new `prior_movement` field); `ledger_opening()` feeds
  `ledger-statement`, which returns the signed `opening` and rolls the running
  balance from it.
- **Voucher edit in place:** `save_voucher()` accepts a `vno`, validates exactly as
  for creation, re-posts only that voucher's own `trans_type` lines and keeps the
  number; the route switches to the `edit` permission and audits `UPDATE` with old
  and new values. The client shows **Open / Edit** and saves over the loaded voucher.
- **Ledger drill-down:** the statement window moved to `client/ledger_ui.py` and is
  opened by double-clicking a Trial Balance, Day Book or Cash / Bank Book row in the
  report viewer (trial-balance rows keep `acc_code`).
- **B/F movement column:** the **Ledger Balances** tab shows `prior_movement` as
  **B/F Movement** next to the opening, so a mid-year opening can be read as
  brought-forward balance + pre-period postings.
- **Reversal vouchers:** `POST /api/v1/hms/accounts/vouchers/{vno}/reverse?vtype=`
  posts a contra voucher of the same type with debit and credit swapped, narrates it
  `Reversal of <TYPE> #<n>` with an optional reason, and links both sides
  (`reversed_by` on the original, `reverses_vno` on the contra). Reversal needs both
  `add` and `edit`, re-reversal is rejected, and a reversed voucher cannot be edited
  or deleted. Deleting the contra voucher clears `reversed_by`, which makes the
  original editable again. Both columns are added to existing databases by the
  idempotent `PRAGMA table_info` migration. The client adds a **Reverse** action and
  a **Reversed By** column to the Vouchers tab.

## Verification
- `pytest tests/test_slice7_accounts.py -q` → 6 passed (adds
  `test_voucher_reversal`, which also covers the `can_edit` gate).
- `pytest tests -q` → 40 passed, 1 pre-existing `StarletteDeprecationWarning`.
- `PYTHONPATH=. GUI_TEST_MODE=1 python client/run_client.py` → exit 0.
- Packaged `hms-pharmacy-server.exe --data-dir <tmp> --port 8877` served
  `/api/v1/setup/status` 200 and created `accounts_voucher`; packaged
  `hms-pharmacy-client.exe` with `GUI_TEST_MODE=1` → exit 0.
- Not verified: interactive use of `AccountsDialog` in a real desktop session
  (API tests plus headless/packaged smoke only).

## Notes / risks
- Voucher numbers share `voucher_transactions` with sales/purchase vouchers but are
  scoped by `trans_type`, so a manual JOURNAL 1 and a SALES 1 coexist safely. Any
  new query on `voucher_transactions` must keep filtering by `trans_type` for
  manual vouchers.
- Period openings mix the configured `ledger.openingbal` with pre-period journal
  movements; a ledger whose opening balance was already posted through the journal
  would be counted twice, so pick one convention per deployment.
- Voucher edit re-posts the lines under the submitted `vtype`; changing the type of
  an existing voucher moves it between numbered registers.
- A reversal is itself an ordinary voucher, so it can be reversed in turn. That is
  allowed on purpose (it cancels a mistaken contra) but chains of reversals must be
  read from the `reversed_by` / `reverses_vno` links, not from voucher numbers.
- Deleting a reversal frees the original for editing; both actions are audited, but
  the audit trail — not the voucher table — is the record of the deleted contra.
- `trial_balance` totals sum debit/credit only; closing is signed per account and
  intentionally not totalled.
- Ledger queries do not filter the `ledger.company` column; a multi-company ledger
  table would need company scoping in the accounts books.
- Parked follow-ups from earlier slices remain in `V2_BACKLOG.md` (statutory payroll
  forms, inventory edit/delete reversals, opening stock, FIFO valuation, native
  printing), together with the deferred patient sales returns/credit notes.
