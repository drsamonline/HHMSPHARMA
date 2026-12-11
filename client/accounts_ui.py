"""Tk UI for Slice 7: Accounting — voucher entry, vouchers and ledger balances.

Pure HTTP client: no local database access, all books come from the server.
"""

import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Dict, List, Optional

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError
from client.ledger_ui import LedgerStatementWindow
from client.reports_ui import ReportsDialog

VOUCHER_TYPES = ("JOURNAL", "PAYMENT", "RECEIPT", "CONTRA")


def _amount(text: str, label: str) -> float:
    text = (text or "").strip()
    if not text:
        return 0.0
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(f"{label} must be a number") from exc
    if value < 0:
        raise ValueError(f"{label} cannot be negative")
    return round(value, 2)


class AccountsDialog(tk.Toplevel):
    """Manual journal vouchers plus trial-balance style books."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(parent)
        self.title("Pharmacy Accounting - Vouchers & Financial Books")
        self.geometry("1180x740")
        self.api = api
        self.session = session or {}
        self.ledgers: List[Dict[str, Any]] = []
        self.vouchers: List[Dict[str, Any]] = []
        self.lines: List[Dict[str, Any]] = []
        self.current_vno = 0
        self.current_vtype = "JOURNAL"

        company = self.session.get("company") or {}
        self.default_from = company.get("fromdate", "")
        self.default_to = company.get("todate", "")

        top = ttk.Frame(self, padding=6)
        top.pack(fill=tk.X)
        ttk.Button(top, text="Reports", command=self._open_reports).pack(side=tk.LEFT, padx=2)
        ttk.Label(
            top,
            text="Books include pharmacy sales, purchases, returns and manual vouchers.",
        ).pack(side=tk.LEFT, padx=10)

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
        self.tab_entry = ttk.Frame(nb, padding=6)
        self.tab_vouchers = ttk.Frame(nb, padding=6)
        self.tab_balances = ttk.Frame(nb, padding=6)
        nb.add(self.tab_entry, text="Voucher Entry")
        nb.add(self.tab_vouchers, text="Vouchers")
        nb.add(self.tab_balances, text="Ledger Balances")

        self._build_entry()
        self._build_vouchers()
        self._build_balances()
        self._load_ledgers()
        self._load_vouchers()

    # ------------------------------------------------------------------
    def _fail(self, exc: Exception) -> None:
        messagebox.showerror("Accounting", str(exc), parent=self)

    def _open_reports(self) -> None:
        ReportsDialog(self, self.api, self.session, default_group="Pharmacy")

    def _load_ledgers(self) -> None:
        try:
            self.ledgers = self.api.list_account_ledgers()
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        values = [f"{l['acc_code']} - {l['name']}" for l in self.ledgers]
        self.line_ledger_combo["values"] = values
        if values:
            self.line_ledger_combo.set(values[0])

    def _ledger_for(self, combo: ttk.Combobox) -> Optional[Dict[str, Any]]:
        text = combo.get().strip()
        if not text:
            return None
        code = text.split(" - ", 1)[0]
        return next((l for l in self.ledgers if str(l["acc_code"]) == code), None)

    # ------------------------------------------------------------------
    # Voucher Entry
    # ------------------------------------------------------------------
    def _build_entry(self) -> None:
        head = ttk.Frame(self.tab_entry)
        head.pack(fill=tk.X, pady=(0, 6))
        self.entry_date = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.entry_type = tk.StringVar(value="JOURNAL")
        self.entry_narration = tk.StringVar()
        ttk.Label(head, text="Date:").pack(side=tk.LEFT)
        ttk.Entry(head, textvariable=self.entry_date, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(head, text="Type:").pack(side=tk.LEFT)
        ttk.Combobox(head, textvariable=self.entry_type, values=VOUCHER_TYPES, width=11, state="readonly").pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(head, text="Narration:").pack(side=tk.LEFT)
        ttk.Entry(head, textvariable=self.entry_narration, width=52).pack(side=tk.LEFT, padx=(3, 0))

        line = ttk.Frame(self.tab_entry)
        line.pack(fill=tk.X, pady=(0, 6))
        self.line_ledger_combo = ttk.Combobox(line, width=38, state="readonly")
        self.line_ledger_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.line_debit = tk.StringVar(value="")
        self.line_credit = tk.StringVar(value="")
        ttk.Label(line, text="Debit:").pack(side=tk.LEFT)
        ttk.Entry(line, textvariable=self.line_debit, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(line, text="Credit:").pack(side=tk.LEFT)
        ttk.Entry(line, textvariable=self.line_credit, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Button(line, text="Add Line", command=self._add_line).pack(side=tk.LEFT, padx=2)
        ttk.Button(line, text="Remove Line", command=self._remove_line).pack(side=tk.LEFT, padx=2)

        self.line_tree = ttk.Treeview(
            self.tab_entry, columns=("account", "group", "debit", "credit"), show="headings", height=14
        )
        for col, label, width, anchor in [
            ("account", "Ledger Account", 330, tk.W),
            ("group", "Group", 210, tk.W),
            ("debit", "Debit", 120, tk.E),
            ("credit", "Credit", 120, tk.E),
        ]:
            self.line_tree.heading(col, text=label)
            self.line_tree.column(col, width=width, anchor=anchor)
        self.line_tree.pack(fill=tk.BOTH, expand=True)

        self.entry_status = tk.StringVar(value="Add at least two lines; total debit must equal total credit.")
        ttk.Label(self.tab_entry, textvariable=self.entry_status).pack(anchor=tk.W, pady=(4, 0))

        bottom = ttk.Frame(self.tab_entry)
        bottom.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(bottom, text="Save Voucher", command=self._save_voucher).pack(side=tk.LEFT, padx=2)
        ttk.Button(bottom, text="New Voucher", command=self._new_voucher).pack(side=tk.LEFT, padx=2)
        ttk.Button(bottom, text="Delete Loaded Voucher", command=self._delete_loaded).pack(side=tk.LEFT, padx=2)

    def _add_line(self) -> None:
        ledger = self._ledger_for(self.line_ledger_combo)
        if ledger is None:
            messagebox.showinfo("Accounting", "Select a ledger account.", parent=self)
            return
        try:
            debit = _amount(self.line_debit.get(), "Debit")
            credit = _amount(self.line_credit.get(), "Credit")
        except ValueError as exc:
            self._fail(exc)
            return
        if (debit > 0) == (credit > 0):
            messagebox.showinfo("Accounting", "Enter either a debit or a credit amount on the line.", parent=self)
            return
        self.lines.append(
            {
                "acc_code": ledger["acc_code"],
                "account": ledger["name"],
                "group": ledger.get("group_name", ""),
                "debit": debit,
                "credit": credit,
            }
        )
        self.line_debit.set("")
        self.line_credit.set("")
        self._refresh_lines()

    def _remove_line(self) -> None:
        sel = self.line_tree.selection()
        if not sel:
            return
        index = self.line_tree.index(sel[0])
        if 0 <= index < len(self.lines):
            self.lines.pop(index)
        self._refresh_lines()

    def _refresh_lines(self) -> None:
        self.line_tree.delete(*self.line_tree.get_children())
        for row in self.lines:
            self.line_tree.insert(
                "",
                tk.END,
                values=(row["account"], row["group"], f"{row['debit']:.2f}" if row["debit"] else "", f"{row['credit']:.2f}" if row["credit"] else ""),
            )
        debit_total = round(sum(r["debit"] for r in self.lines), 2)
        credit_total = round(sum(r["credit"] for r in self.lines), 2)
        difference = round(debit_total - credit_total, 2)
        state = "balanced" if self.lines and difference == 0 else "unbalanced"
        self.entry_status.set(
            f"{len(self.lines)} line(s) | Debit={debit_total:.2f} Credit={credit_total:.2f} "
            f"Difference={difference:.2f} ({state})"
        )

    def _new_voucher(self) -> None:
        self.current_vno = 0
        self.lines = []
        self.entry_date.set(datetime.now().strftime("%d/%m/%Y"))
        self.entry_type.set("JOURNAL")
        self.entry_narration.set("")
        self._refresh_lines()

    def _save_voucher(self) -> None:
        if len(self.lines) < 2:
            messagebox.showinfo("Accounting", "A voucher needs at least two lines.", parent=self)
            return
        payload = {
            "vno": self.current_vno or None,
            "date": self.entry_date.get().strip(),
            "vtype": self.entry_type.get(),
            "narration": self.entry_narration.get().strip(),
            "lines": [
                {"acc_code": r["acc_code"], "debit": r["debit"], "credit": r["credit"]}
                for r in self.lines
            ],
        }
        try:
            saved = self.api.save_voucher(payload)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        action = "updated" if saved.get("updated") else "saved"
        self._new_voucher()
        self._load_vouchers()
        self._load_balances()
        self.entry_status.set(
            f"Voucher {saved['vtype']} #{saved['vno']} {action} (Amount={float(saved['amount']):.2f})."
        )

    def _delete_loaded(self) -> None:
        if not self.current_vno:
            messagebox.showinfo("Accounting", "Load a voucher from the Vouchers tab first.", parent=self)
            return
        if not messagebox.askyesno("Accounting", f"Delete voucher {self.current_vtype} #{self.current_vno}?", parent=self):
            return
        try:
            self.api.delete_voucher(self.current_vno, self.current_vtype)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._new_voucher()
        self._load_vouchers()
        self._load_balances()

    # ------------------------------------------------------------------
    # Vouchers
    # ------------------------------------------------------------------
    def _build_vouchers(self) -> None:
        top = ttk.Frame(self.tab_vouchers)
        top.pack(fill=tk.X, pady=(0, 6))
        self.filter_from = tk.StringVar(value=self.default_from)
        self.filter_to = tk.StringVar(value=self.default_to)
        self.filter_type = tk.StringVar(value="ALL")
        ttk.Label(top, text="From:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.filter_from, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(top, text="To:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.filter_to, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(top, text="Type:").pack(side=tk.LEFT)
        ttk.Combobox(
            top, textvariable=self.filter_type, values=("ALL",) + VOUCHER_TYPES, width=11, state="readonly"
        ).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Button(top, text="Load", command=self._load_vouchers).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Open / Edit", command=self._open_selected).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Reverse", command=self._reverse_selected).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Delete", command=self._delete_selected).pack(side=tk.LEFT, padx=2)

        self.voucher_tree = ttk.Treeview(
            self.tab_vouchers,
            columns=("vno", "vtype", "date", "narration", "amount", "reversed"),
            show="headings",
            height=20,
        )
        for col, label, width, anchor in [
            ("vno", "No", 60, tk.W),
            ("vtype", "Type", 100, tk.W),
            ("date", "Date", 100, tk.W),
            ("narration", "Narration", 460, tk.W),
            ("amount", "Amount", 120, tk.E),
            ("reversed", "Reversed By", 100, tk.W),
        ]:
            self.voucher_tree.heading(col, text=label)
            self.voucher_tree.column(col, width=width, anchor=anchor)
        self.voucher_tree.pack(fill=tk.BOTH, expand=True)
        self.voucher_tree.bind("<Double-1>", lambda _e: self._open_selected())
        self.voucher_status = tk.StringVar(value="Click Load.")
        ttk.Label(self.tab_vouchers, textvariable=self.voucher_status).pack(anchor=tk.W, pady=(4, 0))

    def _load_vouchers(self) -> None:
        vtype = "" if self.filter_type.get() == "ALL" else self.filter_type.get()
        try:
            self.vouchers = self.api.list_vouchers(
                date_from=self.filter_from.get().strip(),
                date_to=self.filter_to.get().strip(),
                vtype=vtype,
            )
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.voucher_tree.delete(*self.voucher_tree.get_children())
        for v in self.vouchers:
            self.voucher_tree.insert(
                "",
                tk.END,
                iid=f"{v['vtype']}:{v['vno']}",
                values=(
                    v["vno"],
                    v["vtype"],
                    v["date"],
                    v["narration"],
                    f"{float(v['amount']):.2f}",
                    v.get("reversed_by") or "",
                ),
            )
        total = sum(float(v["amount"]) for v in self.vouchers)
        self.voucher_status.set(f"{len(self.vouchers)} voucher(s) | Total={total:.2f}")

    def _selected_voucher(self) -> Optional[Dict[str, Any]]:
        sel = self.voucher_tree.selection()
        if not sel:
            return None
        vtype, vno = sel[0].rsplit(":", 1)
        return next(
            (v for v in self.vouchers if v["vtype"] == vtype and str(v["vno"]) == vno),
            None,
        )

    def _open_selected(self) -> None:
        voucher = self._selected_voucher()
        if voucher is None:
            messagebox.showinfo("Accounting", "Select a voucher first.", parent=self)
            return
        try:
            detail = self.api.get_voucher(int(voucher["vno"]), voucher["vtype"])
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.current_vno = int(detail["vno"])
        self.current_vtype = detail["vtype"]
        self.entry_date.set(detail["date"])
        self.entry_type.set(detail["vtype"])
        self.entry_narration.set(detail["narration"])
        self.lines = [
            {
                "acc_code": line["acc_code"],
                "account": line.get("account") or f"{line['acc_code']}",
                "group": line.get("under") or "",
                "debit": round(float(line["debit"] or 0.0), 2),
                "credit": round(float(line["credit"] or 0.0), 2),
            }
            for line in detail.get("lines", [])
        ]
        self._refresh_lines()
        self.entry_status.set(
            f"Loaded {detail['vtype']} #{detail['vno']}. Save Voucher updates it in place; "
            "New Voucher starts a fresh one."
        )

    def _reverse_selected(self) -> None:
        voucher = self._selected_voucher()
        if voucher is None:
            messagebox.showinfo("Accounting", "Select a voucher first.", parent=self)
            return
        already = int(voucher.get("reversed_by") or 0)
        if already:
            messagebox.showinfo(
                "Accounting", f"Already reversed by {voucher['vtype']} #{already}.", parent=self
            )
            return
        reason = simpledialog.askstring(
            "Reverse Voucher",
            f"Reason for reversing {voucher['vtype']} #{voucher['vno']} (optional):",
            parent=self,
        )
        if reason is None:
            return
        if not messagebox.askyesno(
            "Accounting",
            f"Post a contra voucher reversing {voucher['vtype']} #{voucher['vno']} "
            f"for {float(voucher['amount']):.2f}?",
            parent=self,
        ):
            return
        try:
            res = self.api.reverse_voucher(
                int(voucher["vno"]), voucher["vtype"], narration=reason.strip()
            )
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._load_vouchers()
        self._load_balances()
        self.voucher_status.set(
            f"{voucher['vtype']} #{voucher['vno']} reversed by {res['vtype']} "
            f"#{res['vno']} (Amount={float(res['amount']):.2f})."
        )

    def _delete_selected(self) -> None:
        voucher = self._selected_voucher()
        if voucher is None:
            messagebox.showinfo("Accounting", "Select a voucher first.", parent=self)
            return
        if not messagebox.askyesno(
            "Accounting", f"Delete voucher {voucher['vtype']} #{voucher['vno']}?", parent=self
        ):
            return
        try:
            self.api.delete_voucher(int(voucher["vno"]), voucher["vtype"])
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        if self.current_vno == int(voucher["vno"]) and self.current_vtype == voucher["vtype"]:
            self._new_voucher()
        self._load_vouchers()
        self._load_balances()

    # ------------------------------------------------------------------
    # Ledger balances
    # ------------------------------------------------------------------
    def _build_balances(self) -> None:
        top = ttk.Frame(self.tab_balances)
        top.pack(fill=tk.X, pady=(0, 6))
        self.bal_from = tk.StringVar(value=self.default_from)
        self.bal_to = tk.StringVar(value=self.default_to)
        ttk.Label(top, text="From:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.bal_from, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(top, text="To:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.bal_to, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Button(top, text="Load Balances", command=self._load_balances).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Ledger Statement", command=self._show_statement).pack(side=tk.LEFT, padx=2)

        self.balance_tree = ttk.Treeview(
            self.tab_balances,
            columns=("code", "account", "group", "opening", "prior", "debit", "credit", "closing", "drcr"),
            show="headings",
            height=20,
        )
        for col, label, width, anchor in [
            ("code", "Code", 60, tk.W),
            ("account", "Account", 250, tk.W),
            ("group", "Group", 180, tk.W),
            ("opening", "Opening", 105, tk.E),
            ("prior", "B/F Movement", 110, tk.E),
            ("debit", "Debit", 105, tk.E),
            ("credit", "Credit", 105, tk.E),
            ("closing", "Closing", 105, tk.E),
            ("drcr", "Dr/Cr", 55, tk.W),
        ]:
            self.balance_tree.heading(col, text=label)
            self.balance_tree.column(col, width=width, anchor=anchor)
        self.balance_tree.pack(fill=tk.BOTH, expand=True)
        self.balance_tree.bind("<Double-1>", lambda _e: self._show_statement())
        self.balance_status = tk.StringVar(value="Click Load Balances.")
        ttk.Label(self.tab_balances, textvariable=self.balance_status).pack(anchor=tk.W, pady=(4, 0))

    def _load_balances(self) -> None:
        try:
            rows = self.api.ledger_balances(
                date_from=self.bal_from.get().strip(),
                date_to=self.bal_to.get().strip(),
            )
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.balance_tree.delete(*self.balance_tree.get_children())
        for r in rows:
            self.balance_tree.insert(
                "",
                tk.END,
                iid=str(r["acc_code"]),
                values=(
                    r["acc_code"],
                    r["name"],
                    r["group_name"],
                    f"{float(r['opening']):.2f}",
                    f"{float(r.get('prior_movement') or 0.0):.2f}",
                    f"{float(r['debit']):.2f}",
                    f"{float(r['credit']):.2f}",
                    f"{float(r['closing']):.2f}",
                    r["closing_drcr"],
                ),
            )
        debit_total = sum(float(r["debit"]) for r in rows)
        credit_total = sum(float(r["credit"]) for r in rows)
        self.balance_status.set(
            f"{len(rows)} ledger(s) | Debit={debit_total:.2f} Credit={credit_total:.2f} "
            "| Opening includes B/F movement posted before the period start"
        )

    def _show_statement(self) -> None:
        sel = self.balance_tree.selection()
        if not sel:
            messagebox.showinfo("Accounting", "Select a ledger first.", parent=self)
            return
        LedgerStatementWindow(
            self,
            self.api,
            int(sel[0]),
            date_from=self.bal_from.get().strip(),
            date_to=self.bal_to.get().strip(),
        )
