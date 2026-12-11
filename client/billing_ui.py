"""Pure HTTP Tkinter dialogs for Slice 5B: Hospital OPD/IPD Cash Memos, Deposits & Insurance."""

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict

from client.api_client import ApiError, HmsPharmacyApiClient


def _today_ddmmyyyy() -> str:
    return date.today().strftime("%d/%m/%Y")


def _f(val: Any, default: float = 0.0) -> float:
    try:
        return float(str(val).strip() or default)
    except (TypeError, ValueError):
        return default


class HospitalBillingDialog(tk.Toplevel):
    """Clone of w_opd_cashmemo, w_indoor_cashmemo, w_opd_diposit, w_indoor_diposit, w_insurance_*."""

    def __init__(self, parent: tk.Widget, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.api = api
        self.perms = session_data.get("permissions", {})
        self.title("HMS Cash Memo, Deposits & Insurance")
        self.geometry("1160x720")
        self.transient(parent)

        self.opd_charge_map: Dict[str, Dict[str, Any]] = {}
        self.ipd_charge_map: Dict[str, Dict[str, Any]] = {}
        self.insurer_map: Dict[str, Dict[str, Any]] = {}
        self.opd_lines: list[Dict[str, Any]] = []
        self.ipd_lines: list[Dict[str, Any]] = []
        self.opd_context: Dict[str, Any] = {}
        self.ipd_context: Dict[str, Any] = {}
        self._load_masters()

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.tab_opd = ttk.Frame(self.nb, padding=8)
        self.tab_ipd = ttk.Frame(self.nb, padding=8)
        self.tab_deposits = ttk.Frame(self.nb, padding=8)
        self.tab_insurance = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.tab_opd, text="OPD Cash Memo")
        self.nb.add(self.tab_ipd, text="IPD Cash Memo")
        self.nb.add(self.tab_deposits, text="Deposits & Returns")
        self.nb.add(self.tab_insurance, text="Insurance / TPA")
        self._build_opd()
        self._build_ipd()
        self._build_deposits()
        self._build_insurance()

    # ------------------------------------------------------------------
    def _load_masters(self) -> None:
        try:
            for row in self.api.list_hms_master("opdcharge"):
                self.opd_charge_map[row["charges"]] = row
        except ApiError:
            pass
        try:
            for row in self.api.list_hms_master("chargesmaster"):
                self.ipd_charge_map[row["charges"]] = row
        except ApiError:
            pass
        try:
            for row in self.api.list_hms_master("inscompany"):
                self.insurer_map[row["name"]] = row
        except ApiError:
            pass

    # ------------------------------------------------------------------
    # OPD cash memo
    # ------------------------------------------------------------------
    def _build_opd(self) -> None:
        frm = ttk.LabelFrame(self.tab_opd, text="OPD Cash Memo (w_opd_cashmemo)", padding=8)
        frm.pack(fill=tk.X)
        self.opd_no_var = tk.StringVar()
        self.opd_case_var = tk.StringVar()
        self.opd_date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.opd_mode_var = tk.StringVar(value="CASH")
        self.opd_lessother_var = tk.StringVar(value="0")
        self.opd_lessdeposit_var = tk.StringVar(value="0")
        r1 = ttk.Frame(frm)
        r1.pack(fill=tk.X)
        ttk.Label(r1, text="Memo No (blank=new):").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.opd_no_var, width=8).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(r1, text="OPD Case No:").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.opd_case_var, width=14).pack(side=tk.LEFT, padx=(4, 4))
        ttk.Button(r1, text="Load Patient", command=self._opd_load_patient).pack(side=tk.LEFT, padx=4)
        ttk.Label(r1, text="Date:").pack(side=tk.LEFT, padx=(12, 2))
        ttk.Entry(r1, textvariable=self.opd_date_var, width=11).pack(side=tk.LEFT)
        ttk.Label(r1, text="Mode:").pack(side=tk.LEFT, padx=(12, 2))
        ttk.Combobox(r1, textvariable=self.opd_mode_var, values=["CASH", "CARD", "UPI", "CREDIT"], width=8, state="readonly").pack(side=tk.LEFT)
        self.opd_patient_var = tk.StringVar(value="No patient loaded")
        ttk.Label(frm, textvariable=self.opd_patient_var, font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(6, 0))

        add = ttk.Frame(frm)
        add.pack(fill=tk.X, pady=(6, 0))
        self.opd_charge_var = tk.StringVar()
        self.opd_qty_var = tk.StringVar(value="1")
        self.opd_rate_var = tk.StringVar(value="0")
        for lbl, var, width in [("Charge:", self.opd_charge_var, 24), ("Qty:", self.opd_qty_var, 7), ("Rate:", self.opd_rate_var, 8)]:
            ttk.Label(add, text=lbl).pack(side=tk.LEFT, padx=(3, 2))
            if lbl == "Charge:":
                ttk.Combobox(add, textvariable=var, values=list(self.opd_charge_map.keys()), width=width).pack(side=tk.LEFT, padx=(0, 6))
            else:
                ttk.Entry(add, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(add, text="Add Charge", command=self._opd_add_line).pack(side=tk.LEFT, padx=4)

        self.opd_tree = ttk.Treeview(self.tab_opd, columns=("charge", "qty", "rate", "amount"), show="headings", height=8)
        for c, w in [("charge", 340), ("qty", 90), ("rate", 100), ("amount", 120)]:
            self.opd_tree.heading(c, text=c.upper())
            self.opd_tree.column(c, width=w)
        self.opd_tree.pack(fill=tk.BOTH, expand=True, pady=6)

        btns = ttk.Frame(self.tab_opd)
        btns.pack(fill=tk.X)
        ttk.Label(btns, text="Less Other:").pack(side=tk.LEFT)
        ttk.Entry(btns, textvariable=self.opd_lessother_var, width=8).pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(btns, text="Less Deposit:").pack(side=tk.LEFT)
        ttk.Entry(btns, textvariable=self.opd_lessdeposit_var, width=8).pack(side=tk.LEFT, padx=(2, 10))
        if self.perms.get("hms_cash", "X") == "RW":
            ttk.Button(btns, text="Save OPD Memo", command=self._opd_save).pack(side=tk.LEFT, padx=4)
            ttk.Button(btns, text="Delete Memo", command=self._opd_delete).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Load Memo", command=self._opd_load_memo).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Remove Row", command=self._opd_remove).pack(side=tk.LEFT, padx=4)
        self.opd_total_var = tk.StringVar(value="Subtotal: 0.00   Net: 0.00")
        ttk.Label(btns, textvariable=self.opd_total_var, font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=6)
        self.opd_lessother_var.trace_add("write", lambda *_: self._opd_totals())
        self.opd_lessdeposit_var.trace_add("write", lambda *_: self._opd_totals())

    def _opd_load_patient(self) -> None:
        case = self.opd_case_var.get().strip()
        if not case:
            messagebox.showwarning("Case Required", "Enter OPD Case No.", parent=self)
            return
        try:
            self.opd_context = self.api.billing_patient_context("OPD", case)
        except ApiError as exc:
            messagebox.showerror("Patient Error", str(exc), parent=self)
            return
        c = self.opd_context
        self.opd_patient_var.set(
            f"{c['name']} | {c.get('department', '')} | Dr. {c.get('doctor_name', '')} | Deposit balance {c.get('deposit_balance', 0):.2f}"
        )
        self.opd_date_var.set(c.get("date", _today_ddmmyyyy()))

    def _opd_add_line(self) -> None:
        name = self.opd_charge_var.get().strip()
        master = self.opd_charge_map.get(name)
        if not master:
            messagebox.showwarning("Charge Required", "Select a valid OPD charge.", parent=self)
            return
        qty = _f(self.opd_qty_var.get())
        rate = _f(self.opd_rate_var.get(), _f(master.get("rate")))
        if qty <= 0:
            messagebox.showwarning("Invalid Qty", "Quantity must be positive.", parent=self)
            return
        if any(r["charge"] == master["code"] for r in self.opd_lines):
            messagebox.showwarning("Duplicate Charge", "Combine quantity for the same charge.", parent=self)
            return
        row = {"charge": int(master["code"]), "charge_name": master["charges"], "qty": qty, "rate": rate, "amount": round(qty * rate, 2)}
        self.opd_lines.append(row)
        self.opd_tree.insert("", tk.END, values=(row["charge_name"], f"{qty:.2f}", f"{rate:.2f}", f"{row['amount']:.2f}"))
        self._opd_totals()

    def _opd_totals(self) -> None:
        subtotal = round(sum(r["amount"] for r in self.opd_lines), 2)
        net = round(subtotal - _f(self.opd_lessother_var.get()) - _f(self.opd_lessdeposit_var.get()), 2)
        self.opd_total_var.set(f"Subtotal: {subtotal:.2f}   Net: {net:.2f}")

    def _opd_save(self) -> None:
        if not self.opd_lines:
            messagebox.showwarning("Rows Required", "Add at least one charge row.", parent=self)
            return
        payload = {
            "cashmemono": int(self.opd_no_var.get() or 0),
            "date": self.opd_date_var.get().strip(),
            "opd_caseno": self.opd_case_var.get().strip(),
            "mode": self.opd_mode_var.get(),
            "lessother": _f(self.opd_lessother_var.get()),
            "lessdeposit": _f(self.opd_lessdeposit_var.get()),
            "items": self.opd_lines,
        }
        try:
            res = self.api.save_opd_cash_memo(payload)
            self.opd_no_var.set(str(res["header"]["cashmemono"]))
            messagebox.showinfo("Saved", f"OPD cash memo {res['header']['cashmemono']} saved. Net {res['header']['total']:.2f}", parent=self)
        except ApiError as exc:
            messagebox.showerror("OPD Memo Error", str(exc), parent=self)

    def _opd_load_memo(self) -> None:
        no = self.opd_no_var.get().strip()
        if not no:
            messagebox.showwarning("Memo Required", "Enter a cash memo number.", parent=self)
            return
        try:
            res = self.api.get_opd_cash_memo(int(no))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return
        hd = res["header"]
        self.opd_case_var.set(hd["opd_caseno"])
        self.opd_date_var.set(hd["date"])
        self.opd_mode_var.set(hd.get("mode", "CASH"))
        self.opd_lessother_var.set(f"{_f(hd['lessother']):.2f}")
        self.opd_lessdeposit_var.set(f"{_f(hd['lessdeposit']):.2f}")
        self.opd_patient_var.set(f"{hd['patient_name']} | {hd.get('department_name', '')} | Net {_f(hd['total']):.2f}")
        self.opd_lines = []
        self.opd_tree.delete(*self.opd_tree.get_children())
        for it in res["items"]:
            row = {"charge": int(it["charge"]), "charge_name": it["charge_name"], "qty": _f(it["qty"]), "rate": _f(it["rate"]), "amount": _f(it["amount"])}
            self.opd_lines.append(row)
            self.opd_tree.insert("", tk.END, values=(row["charge_name"], f"{row['qty']:.2f}", f"{row['rate']:.2f}", f"{row['amount']:.2f}"))
        self._opd_totals()

    def _opd_delete(self) -> None:
        no = self.opd_no_var.get().strip()
        if not no or not messagebox.askyesno("Delete Memo", f"Delete OPD cash memo {no}?", parent=self):
            return
        try:
            self.api.delete_opd_cash_memo(int(no))
            self.opd_no_var.set("")
            self.opd_lines = []
            self.opd_tree.delete(*self.opd_tree.get_children())
            self._opd_totals()
        except ApiError as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)

    def _opd_remove(self) -> None:
        sel = self.opd_tree.selection()
        if sel:
            idx = self.opd_tree.index(sel[0])
            self.opd_tree.delete(sel[0])
            if 0 <= idx < len(self.opd_lines):
                self.opd_lines.pop(idx)
            self._opd_totals()

    # ------------------------------------------------------------------
    # IPD cash memo
    # ------------------------------------------------------------------
    def _build_ipd(self) -> None:
        frm = ttk.LabelFrame(self.tab_ipd, text="IPD Cash Memo (w_indoor_cashmemo)", padding=8)
        frm.pack(fill=tk.X)
        self.ipd_no_var = tk.StringVar()
        self.ipd_case_var = tk.StringVar()
        self.ipd_date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.ipd_mode_var = tk.StringVar(value="CASH")
        self.ipd_lessother_var = tk.StringVar(value="0")
        self.ipd_lessdeposit_var = tk.StringVar(value="0")
        self.ipd_insupaid_var = tk.StringVar(value="0")
        r1 = ttk.Frame(frm)
        r1.pack(fill=tk.X)
        ttk.Label(r1, text="Bill No (blank=new):").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.ipd_no_var, width=8).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(r1, text="IPD No:").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.ipd_case_var, width=14).pack(side=tk.LEFT, padx=(4, 4))
        ttk.Button(r1, text="Load Patient", command=self._ipd_load_patient).pack(side=tk.LEFT, padx=4)
        ttk.Label(r1, text="Date:").pack(side=tk.LEFT, padx=(12, 2))
        ttk.Entry(r1, textvariable=self.ipd_date_var, width=11).pack(side=tk.LEFT)
        ttk.Label(r1, text="Mode:").pack(side=tk.LEFT, padx=(12, 2))
        ttk.Combobox(r1, textvariable=self.ipd_mode_var, values=["CASH", "CARD", "UPI", "CREDIT", "INSURANCE"], width=10, state="readonly").pack(side=tk.LEFT)
        self.ipd_patient_var = tk.StringVar(value="No IPD patient loaded")
        ttk.Label(frm, textvariable=self.ipd_patient_var, font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(6, 0))

        add = ttk.Frame(frm)
        add.pack(fill=tk.X, pady=(6, 0))
        self.ipd_charge_var = tk.StringVar()
        self.ipd_qty_var = tk.StringVar(value="1")
        self.ipd_rate_var = tk.StringVar(value="0")
        for lbl, var, width in [("Charge:", self.ipd_charge_var, 26), ("Qty:", self.ipd_qty_var, 7), ("Rate:", self.ipd_rate_var, 8)]:
            ttk.Label(add, text=lbl).pack(side=tk.LEFT, padx=(3, 2))
            if lbl == "Charge:":
                ttk.Combobox(add, textvariable=var, values=list(self.ipd_charge_map.keys()), width=width).pack(side=tk.LEFT, padx=(0, 6))
            else:
                ttk.Entry(add, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(add, text="Add Charge", command=self._ipd_add_line).pack(side=tk.LEFT, padx=4)

        self.ipd_tree = ttk.Treeview(self.tab_ipd, columns=("charge", "qty", "rate", "amount"), show="headings", height=8)
        for c, w in [("charge", 340), ("qty", 90), ("rate", 100), ("amount", 120)]:
            self.ipd_tree.heading(c, text=c.upper())
            self.ipd_tree.column(c, width=w)
        self.ipd_tree.pack(fill=tk.BOTH, expand=True, pady=6)

        btns = ttk.Frame(self.tab_ipd)
        btns.pack(fill=tk.X)
        for lbl, var, width in [("Less Other:", self.ipd_lessother_var, 8), ("Less Deposit:", self.ipd_lessdeposit_var, 8), ("Insurance Payable:", self.ipd_insupaid_var, 10)]:
            ttk.Label(btns, text=lbl).pack(side=tk.LEFT)
            ttk.Entry(btns, textvariable=var, width=width).pack(side=tk.LEFT, padx=(2, 10))
        if self.perms.get("hms_cash", "X") == "RW":
            ttk.Button(btns, text="Save IPD Bill", command=self._ipd_save).pack(side=tk.LEFT, padx=4)
            ttk.Button(btns, text="Delete Bill", command=self._ipd_delete).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Load Bill", command=self._ipd_load_memo).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Remove Row", command=self._ipd_remove).pack(side=tk.LEFT, padx=4)
        self.ipd_total_var = tk.StringVar(value="Subtotal: 0.00   Net: 0.00")
        ttk.Label(btns, textvariable=self.ipd_total_var, font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=6)
        for var in (self.ipd_lessother_var, self.ipd_lessdeposit_var):
            var.trace_add("write", lambda *_: self._ipd_totals())

    def _ipd_load_patient(self) -> None:
        case = self.ipd_case_var.get().strip()
        if not case:
            messagebox.showwarning("IPD Required", "Enter IPD No.", parent=self)
            return
        try:
            self.ipd_context = self.api.billing_patient_context("IPD", case)
        except ApiError as exc:
            messagebox.showerror("Patient Error", str(exc), parent=self)
            return
        c = self.ipd_context
        ins = c.get("insurance") or {}
        ins_txt = f" | Insurance: {ins.get('company_name', '')} ({ins.get('policyno', '')})" if ins else " | No insurance"
        self.ipd_patient_var.set(
            f"{c['name']} | {c.get('stay_name', '')} {c.get('room', '')} | Deposit {c.get('deposit_balance', 0):.2f}{ins_txt}"
        )
        self.ipd_date_var.set(_today_ddmmyyyy())
        if ins:
            self.ipd_insupaid_var.set("0")

    def _ipd_add_line(self) -> None:
        name = self.ipd_charge_var.get().strip()
        master = self.ipd_charge_map.get(name)
        if not master:
            messagebox.showwarning("Charge Required", "Select a valid IPD charge.", parent=self)
            return
        qty = _f(self.ipd_qty_var.get())
        rate = _f(self.ipd_rate_var.get())
        if qty <= 0:
            messagebox.showwarning("Invalid Qty", "Quantity must be positive.", parent=self)
            return
        row = {"charge": int(master["code"]), "charge_name": master["charges"], "qty": qty, "rate": rate, "amount": round(qty * rate, 2)}
        self.ipd_lines.append(row)
        self.ipd_tree.insert("", tk.END, values=(row["charge_name"], f"{qty:.2f}", f"{rate:.2f}", f"{row['amount']:.2f}"))
        self._ipd_totals()

    def _ipd_totals(self) -> None:
        subtotal = round(sum(r["amount"] for r in self.ipd_lines), 2)
        net = round(subtotal - _f(self.ipd_lessother_var.get()) - _f(self.ipd_lessdeposit_var.get()), 2)
        self.ipd_total_var.set(f"Subtotal: {subtotal:.2f}   Net: {net:.2f}")

    def _ipd_save(self) -> None:
        if not self.ipd_lines:
            messagebox.showwarning("Rows Required", "Add at least one IPD charge row.", parent=self)
            return
        ins = self.ipd_context.get("insurance") or {}
        payload = {
            "cashmemono": int(self.ipd_no_var.get() or 0),
            "date": self.ipd_date_var.get().strip(),
            "indoorcaseno": self.ipd_case_var.get().strip(),
            "mode": self.ipd_mode_var.get(),
            "lessother": _f(self.ipd_lessother_var.get()),
            "lessdeposit": _f(self.ipd_lessdeposit_var.get()),
            "inscompany": ins.get("company_name", ""),
            "insupaid": _f(self.ipd_insupaid_var.get()),
            "items": self.ipd_lines,
        }
        try:
            res = self.api.save_ipd_cash_memo(payload)
            self.ipd_no_var.set(str(res["header"]["cashmemono"]))
            messagebox.showinfo(
                "Saved",
                f"IPD bill {res['header']['cashmemono']} saved. Net {res['header']['total']:.2f}, self-pay {res['header']['selfpaid']:.2f}",
                parent=self,
            )
        except ApiError as exc:
            messagebox.showerror("IPD Bill Error", str(exc), parent=self)

    def _ipd_load_memo(self) -> None:
        no = self.ipd_no_var.get().strip()
        if not no:
            messagebox.showwarning("Bill Required", "Enter an IPD bill number.", parent=self)
            return
        try:
            res = self.api.get_ipd_cash_memo(int(no))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return
        hd = res["header"]
        self.ipd_case_var.set(hd["indoorcaseno"])
        self.ipd_date_var.set(hd["date"])
        self.ipd_mode_var.set(hd.get("mode", "CASH"))
        self.ipd_lessother_var.set(f"{_f(hd['lessother']):.2f}")
        self.ipd_lessdeposit_var.set(f"{_f(hd['lessdeposit']):.2f}")
        self.ipd_insupaid_var.set(f"{_f(hd['insupaid']):.2f}")
        self.ipd_patient_var.set(f"{hd['patientnm']} | Net {_f(hd['total']):.2f} | Insurance {hd.get('inscompany', '') or 'None'}")
        self.ipd_lines = []
        self.ipd_tree.delete(*self.ipd_tree.get_children())
        for it in res["items"]:
            row = {"charge": int(it["subhead"]), "charge_name": it.get("charge_name", ""), "qty": _f(it["qty"]), "rate": _f(it["rate"]), "amount": _f(it["amount"])}
            self.ipd_lines.append(row)
            self.ipd_tree.insert("", tk.END, values=(row["charge_name"], f"{row['qty']:.2f}", f"{row['rate']:.2f}", f"{row['amount']:.2f}"))
        self._ipd_totals()

    def _ipd_delete(self) -> None:
        no = self.ipd_no_var.get().strip()
        if not no or not messagebox.askyesno("Delete Bill", f"Delete IPD bill {no}?", parent=self):
            return
        try:
            self.api.delete_ipd_cash_memo(int(no))
            self.ipd_no_var.set("")
            self.ipd_lines = []
            self.ipd_tree.delete(*self.ipd_tree.get_children())
            self._ipd_totals()
        except ApiError as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)

    def _ipd_remove(self) -> None:
        sel = self.ipd_tree.selection()
        if sel:
            idx = self.ipd_tree.index(sel[0])
            self.ipd_tree.delete(sel[0])
            if 0 <= idx < len(self.ipd_lines):
                self.ipd_lines.pop(idx)
            self._ipd_totals()

    # ------------------------------------------------------------------
    # Deposits
    # ------------------------------------------------------------------
    def _build_deposits(self) -> None:
        frm = ttk.LabelFrame(self.tab_deposits, text="OPD / IPD Deposits and Returns", padding=8)
        frm.pack(fill=tk.X)
        self.dep_type_patient_var = tk.StringVar(value="OPD")
        self.dep_case_var = tk.StringVar()
        self.dep_rtype_var = tk.StringVar(value="Deposit")
        self.dep_amount_var = tk.StringVar(value="0")
        self.dep_date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.dep_mode_var = tk.StringVar(value="CASH")
        self.dep_remark_var = tk.StringVar()
        r1 = ttk.Frame(frm)
        r1.pack(fill=tk.X)
        ttk.Label(r1, text="Patient Type:").pack(side=tk.LEFT)
        ttk.Combobox(r1, textvariable=self.dep_type_patient_var, values=["OPD", "IPD"], width=6, state="readonly").pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(r1, text="Case / IPD No:").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.dep_case_var, width=14).pack(side=tk.LEFT, padx=(2, 4))
        ttk.Button(r1, text="Load", command=self._dep_load).pack(side=tk.LEFT, padx=4)
        ttk.Label(r1, text="Type:").pack(side=tk.LEFT, padx=(12, 2))
        ttk.Combobox(r1, textvariable=self.dep_rtype_var, values=["Deposit", "Return"], width=8, state="readonly").pack(side=tk.LEFT)
        r2 = ttk.Frame(frm)
        r2.pack(fill=tk.X, pady=(6, 0))
        for lbl, var, width in [("Amount:", self.dep_amount_var, 10), ("Date:", self.dep_date_var, 11), ("Mode:", self.dep_mode_var, 8), ("Remark:", self.dep_remark_var, 30)]:
            ttk.Label(r2, text=lbl).pack(side=tk.LEFT, padx=(3, 2))
            if lbl == "Mode:":
                ttk.Combobox(r2, textvariable=var, values=["CASH", "CARD", "UPI", "CHEQUE"], width=width, state="readonly").pack(side=tk.LEFT, padx=(0, 10))
            else:
                ttk.Entry(r2, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 10))
        self.dep_balance_var = tk.StringVar(value="Balance: -")
        ttk.Label(frm, textvariable=self.dep_balance_var, font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(6, 0))

        btns = ttk.Frame(self.tab_deposits)
        btns.pack(fill=tk.X, pady=4)
        if self.perms.get("hms_cash", "X") == "RW":
            ttk.Button(btns, text="Save Receipt", command=self._dep_save).pack(side=tk.LEFT, padx=4)
            ttk.Button(btns, text="Delete Selected", command=self._dep_delete).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Refresh", command=self._dep_refresh).pack(side=tk.LEFT, padx=4)

        self.dep_tree = ttk.Treeview(
            self.tab_deposits,
            columns=("receipt", "date", "type", "name", "amount", "mode", "remark"),
            show="headings",
        )
        for c, w in [("receipt", 80), ("date", 95), ("type", 80), ("name", 240), ("amount", 100), ("mode", 90), ("remark", 250)]:
            self.dep_tree.heading(c, text=c.upper())
            self.dep_tree.column(c, width=w)
        self.dep_tree.pack(fill=tk.BOTH, expand=True, pady=6)

    def _dep_load(self) -> None:
        case = self.dep_case_var.get().strip()
        pt = self.dep_type_patient_var.get()
        if not case:
            messagebox.showwarning("Case Required", "Enter case / IPD number.", parent=self)
            return
        try:
            ctx = self.api.billing_patient_context(pt, case)
            bal = self.api.deposit_balance(pt, case)
        except ApiError as exc:
            messagebox.showerror("Deposit Error", str(exc), parent=self)
            return
        self.dep_balance_var.set(f"{ctx['name']} | Available deposit balance: {bal['balance']:.2f}")
        self._dep_refresh()

    def _dep_refresh(self) -> None:
        self.dep_tree.delete(*self.dep_tree.get_children())
        case = self.dep_case_var.get().strip()
        if not case:
            return
        try:
            rows = self.api.list_deposits(self.dep_type_patient_var.get(), case)
        except ApiError as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        for r in rows:
            self.dep_tree.insert(
                "",
                tk.END,
                iid=str(r["no"]),
                values=(r["receiptno"], r["date"], r["type"], r["name"], f"{_f(r['amount']):.2f}", r["mode"], r["remark"]),
            )

    def _dep_save(self) -> None:
        try:
            res = self.api.save_deposit(
                self.dep_type_patient_var.get(),
                {
                    "date": self.dep_date_var.get().strip(),
                    "indoorcaseno": self.dep_case_var.get().strip(),
                    "type": self.dep_rtype_var.get(),
                    "amount": _f(self.dep_amount_var.get()),
                    "mode": self.dep_mode_var.get(),
                    "remark": self.dep_remark_var.get().strip(),
                },
            )
            messagebox.showinfo("Saved", f"Receipt {res['receiptno']} ({res['type']}) for {_f(res['amount']):.2f} saved.", parent=self)
            self.dep_amount_var.set("0")
            self._dep_load()
        except ApiError as exc:
            messagebox.showerror("Deposit Error", str(exc), parent=self)

    def _dep_delete(self) -> None:
        sel = self.dep_tree.selection()
        if not sel:
            return
        if not messagebox.askyesno("Delete Receipt", "Delete selected deposit receipt?", parent=self):
            return
        try:
            self.api.delete_deposit(self.dep_type_patient_var.get(), int(sel[0]))
            self._dep_load()
        except ApiError as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)

    # ------------------------------------------------------------------
    # Insurance
    # ------------------------------------------------------------------
    def _build_insurance(self) -> None:
        frm = ttk.LabelFrame(self.tab_insurance, text="IPD Insurance / TPA Enrollment & Settlement", padding=8)
        frm.pack(fill=tk.X)
        self.ins_ipd_var = tk.StringVar()
        self.ins_company_var = tk.StringVar()
        self.ins_policy_var = tk.StringVar()
        self.ins_credit_var = tk.StringVar(value="0")
        self.ins_from_var = tk.StringVar(value=_today_ddmmyyyy())
        self.ins_to_var = tk.StringVar(value=_today_ddmmyyyy())
        self.ins_card_var = tk.StringVar()
        r1 = ttk.Frame(frm)
        r1.pack(fill=tk.X)
        ttk.Label(r1, text="IPD No:").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.ins_ipd_var, width=14).pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(r1, text="Insurance Company:").pack(side=tk.LEFT)
        ttk.Combobox(r1, textvariable=self.ins_company_var, values=list(self.insurer_map.keys()), width=28).pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(r1, text="Policy No:").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.ins_policy_var, width=18).pack(side=tk.LEFT, padx=(2, 10))
        r2 = ttk.Frame(frm)
        r2.pack(fill=tk.X, pady=(6, 0))
        for lbl, var, width in [("Credit Limit:", self.ins_credit_var, 12), ("Valid From:", self.ins_from_var, 11), ("Valid To:", self.ins_to_var, 11), ("Card No:", self.ins_card_var, 18)]:
            ttk.Label(r2, text=lbl).pack(side=tk.LEFT, padx=(3, 2))
            ttk.Entry(r2, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 10))
        btns = ttk.Frame(frm)
        btns.pack(fill=tk.X, pady=(6, 0))
        if self.perms.get("hms_cash", "X") == "RW":
            ttk.Button(btns, text="Save Insurance", command=self._ins_save).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Load IPD Insurance", command=self._ins_load).pack(side=tk.LEFT, padx=4)
        self.ins_status_var = tk.StringVar(value="")
        ttk.Label(frm, textvariable=self.ins_status_var, font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(6, 0))

        recv = ttk.LabelFrame(self.tab_insurance, text="Insurance Receivables / Settlement", padding=8)
        recv.pack(fill=tk.BOTH, expand=True, pady=8)
        self.recv_tree = ttk.Treeview(
            recv,
            columns=("bill", "date", "patient", "ipd", "company", "total", "insupaid", "received", "outstanding"),
            show="headings",
            height=8,
        )
        for c, w in [
            ("bill", 65), ("date", 90), ("patient", 160), ("ipd", 100), ("company", 150),
            ("total", 85), ("insupaid", 90), ("received", 85), ("outstanding", 90),
        ]:
            self.recv_tree.heading(c, text=c.upper())
            self.recv_tree.column(c, width=w)
        self.recv_tree.pack(fill=tk.BOTH, expand=True)
        self.settle_amount_var = tk.StringVar(value="0")
        self.settle_date_var = tk.StringVar(value=_today_ddmmyyyy())
        srow = ttk.Frame(recv)
        srow.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(srow, text="Received Amount:").pack(side=tk.LEFT)
        ttk.Entry(srow, textvariable=self.settle_amount_var, width=10).pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(srow, text="Received Date:").pack(side=tk.LEFT)
        ttk.Entry(srow, textvariable=self.settle_date_var, width=11).pack(side=tk.LEFT, padx=(2, 10))
        if self.perms.get("hms_cash", "X") == "RW":
            ttk.Button(srow, text="Receive Insurance", command=self._ins_settle).pack(side=tk.LEFT, padx=4)
        ttk.Button(srow, text="Refresh Receivables", command=self._ins_refresh).pack(side=tk.LEFT, padx=4)

    def _ins_save(self) -> None:
        company = self.insurer_map.get(self.ins_company_var.get().strip())
        if not company:
            messagebox.showwarning("Insurance Required", "Select an insurance company.", parent=self)
            return
        try:
            res = self.api.save_ipd_insurance(
                {
                    "ipdno": self.ins_ipd_var.get().strip(),
                    "inscomp_code": company["code"],
                    "policyno": self.ins_policy_var.get().strip(),
                    "creditlimit": _f(self.ins_credit_var.get()),
                    "validfrom": self.ins_from_var.get().strip(),
                    "validto": self.ins_to_var.get().strip(),
                    "cardno": self.ins_card_var.get().strip(),
                }
            )
            self.ins_status_var.set(f"Saved: {res['company_name']} / {res['policyno']} for IPD {res['ipdno']}")
            self._ins_refresh()
        except ApiError as exc:
            messagebox.showerror("Insurance Error", str(exc), parent=self)

    def _ins_load(self) -> None:
        ipd = self.ins_ipd_var.get().strip()
        if not ipd:
            messagebox.showwarning("IPD Required", "Enter IPD No.", parent=self)
            return
        try:
            rows = self.api.list_ipd_insurance(ipd)
        except ApiError as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return
        if not rows:
            self.ins_status_var.set(f"No insurance enrolled for IPD {ipd}")
            return
        r = rows[0]
        self.ins_company_var.set(r["company_name"])
        self.ins_policy_var.set(r.get("policyno", ""))
        self.ins_credit_var.set(f"{_f(r.get('creditlimit')):.2f}")
        self.ins_from_var.set(r.get("validfrom", ""))
        self.ins_to_var.set(r.get("validto", ""))
        self.ins_card_var.set(r.get("cardno", ""))
        self.ins_status_var.set(f"Loaded: {r['company_name']} / {r.get('policyno', '')}")

    def _ins_refresh(self) -> None:
        try:
            rows = self.api.list_insurance_receivables()
        except ApiError as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self.recv_tree.delete(*self.recv_tree.get_children())
        for r in rows:
            self.recv_tree.insert(
                "",
                tk.END,
                iid=str(r["cashmemono"]),
                values=(
                    r["cashmemono"],
                    r["date"],
                    r["patientnm"],
                    r["indoorcaseno"],
                    r.get("inscompany", ""),
                    f"{_f(r['total']):.2f}",
                    f"{_f(r['insupaid']):.2f}",
                    f"{_f(r['recinsu_amt']):.2f}",
                    f"{_f(r['outstanding']):.2f}",
                ),
            )

    def _ins_settle(self) -> None:
        sel = self.recv_tree.selection()
        if not sel:
            messagebox.showwarning("Select Bill", "Select an IPD bill in the receivables list.", parent=self)
            return
        try:
            res = self.api.settle_insurance(
                {
                    "cashmemono": int(sel[0]),
                    "amount": _f(self.settle_amount_var.get()),
                    "recinsu_date": self.settle_date_var.get().strip(),
                }
            )
            messagebox.showinfo("Received", f"Insurance received updated to {_f(res['header']['recinsu_amt']):.2f}.", parent=self)
            self._ins_refresh()
        except ApiError as exc:
            messagebox.showerror("Settlement Error", str(exc), parent=self)
