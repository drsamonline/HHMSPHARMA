"""Pure HTTP Tkinter dialogs for Slice 4: Pharmacy Opening Stock, Dispensary, GST/Non-GST Sales & Patient Bills."""

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from client.api_client import ApiError, HmsPharmacyApiClient


def _today_ddmmyyyy() -> str:
    return date.today().strftime("%d/%m/%Y")


def _show_print_preview(parent: tk.Widget, title: str, content: str) -> None:
    win = tk.Toplevel(parent)
    win.title(title)
    win.geometry("760x560")
    txt = tk.Text(win, wrap=tk.NONE, font=("Consolas", 10))
    txt.insert("1.0", content)
    txt.configure(state=tk.DISABLED)
    txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
    ttk.Button(win, text="Close", command=win.destroy).pack(pady=(0, 10))


def format_invoice_receipt(inv: Dict[str, Any]) -> str:
    """Format invoice print payload matching d_sales_multivat_print layout."""
    pp = inv.get("print_payload") or {}
    comp = pp.get("company") or {}
    hd = pp.get("header") or inv.get("header") or {}
    items = pp.get("items") or inv.get("items") or []
    words = pp.get("amount_in_words") or ""
    shop = comp.get("pharmacy_name") or comp.get("companyname") or "Hospital Medical Store"
    addr = comp.get("address1") or comp.get("address") or ""

    lines = [
        f"{shop}  |  GSTIN: {comp.get('gstin', '')}",
        f"{addr} {comp.get('city', '')}  DL: {comp.get('licno1', '')} {comp.get('licno2', '')}",
        "=" * 78,
        f"Bill No: {hd.get('booktype', '')}/{hd.get('voucherno', '')}   Date: {hd.get('date', '')}   Mode: {hd.get('mode', '')}   Format: {hd.get('invoice_format', '')}",
        f"Patient/Party: {hd.get('name', '')}   Type: {hd.get('deliveryat', '')}   Case/IPD: {hd.get('truckno', '')}",
        f"Doctor/Salesman: {hd.get('salesman', '')}   GSTIN: {hd.get('tinno', '')}",
        "-" * 78,
        f"{'Item':24} {'Batch':10} {'Exp':10} {'Qty':7} {'MRP':7} {'CGST':6} {'SGST':6} {'Total':8}",
        "-" * 78,
    ]
    for it in items:
        lines.append(
            f"{str(it.get('item', ''))[:24]:24} "
            f"{str(it.get('batchno', ''))[:10]:10} "
            f"{str(it.get('expdt', ''))[:10]:10} "
            f"{float(it.get('qty', 0)):7.3f} "
            f"{float(it.get('mrp', 0)):7.2f} "
            f"{float(it.get('vat', 0)):6.2f} "
            f"{float(it.get('advat', 0)):6.2f} "
            f"{float(it.get('totalamount', 0)):8.2f}"
        )
    lines.extend(
        [
            "-" * 78,
            f"Subtotal: {float(hd.get('subtotal', 0)):.2f}  |  CGST: {float(hd.get('vat', 0)):.2f}  SGST: {float(hd.get('advat', 0)):.2f}  IGST: {float(hd.get('amountcst', 0)):.2f}",
            f"Discount: {float(hd.get('discount', 0)):.2f}  |  Roundoff: {float(hd.get('roundoff', 0)):.2f}  |  NET TOTAL: INR {float(hd.get('total', 0)):.2f}",
            f"Amount in Words: {words}",
            "=" * 78,
        ]
    )
    return "\n".join(lines)


def format_credit_note(ret: Dict[str, Any]) -> str:
    """Format the credit-note print layout for a patient sales return."""
    pp = ret.get("print_payload") or {}
    comp = pp.get("company") or {}
    hd = pp.get("header") or ret.get("header") or {}
    items = pp.get("items") or ret.get("items") or []
    words = pp.get("amount_in_words") or ""
    shop = comp.get("pharmacy_name") or comp.get("companyname") or "Hospital Medical Store"
    addr = comp.get("address1") or comp.get("address") or ""
    vch = ret.get("voucher") or {}
    voucher_text = f"{vch.get('vtype', '')} #{vch.get('vno', '')}" if vch else "not linked"

    lines = [
        f"{shop}  |  GSTIN: {comp.get('gstin', '')}",
        f"{addr} {comp.get('city', '')}  DL: {comp.get('licno1', '')} {comp.get('licno2', '')}",
        "=" * 78,
        "CREDIT NOTE / PATIENT SALES RETURN",
        f"Credit Note No: SR/{hd.get('voucherno', '')}   Date: {hd.get('date', '')}   Refund Mode: {hd.get('mode', '')}",
        f"Refund Voucher: {voucher_text}",
        f"Against Invoice: {hd.get('against_booktype', '')}/{hd.get('against_voucherno', '')}   Patient: {hd.get('name', '')}",
        f"Reason: {hd.get('reason', '')}",
        "-" * 78,
        f"{'Item':24} {'Batch':10} {'Exp':10} {'Qty':7} {'MRP':7} {'CGST':6} {'SGST':6} {'Total':8}",
        "-" * 78,
    ]
    for it in items:
        lines.append(
            f"{str(it.get('item', ''))[:24]:24} "
            f"{str(it.get('batchno', ''))[:10]:10} "
            f"{str(it.get('expdt', ''))[:10]:10} "
            f"{float(it.get('qty', 0)):7.3f} "
            f"{float(it.get('mrp', 0)):7.2f} "
            f"{float(it.get('vat', 0)):6.2f} "
            f"{float(it.get('advat', 0)):6.2f} "
            f"{float(it.get('totalamount', 0)):8.2f}"
        )
    lines.extend(
        [
            "-" * 78,
            f"Taxable: {float(hd.get('subtotal', 0)):.2f}  |  CGST: {float(hd.get('vat', 0)):.2f}  SGST: {float(hd.get('advat', 0)):.2f}  IGST: {float(hd.get('amountcst', 0)):.2f}",
            f"Discount: {float(hd.get('discount', 0)):.2f}  |  Roundoff: {float(hd.get('roundoff', 0)):.2f}  |  CREDIT TOTAL: INR {float(hd.get('total', 0)):.2f}",
            f"Amount in Words: {words}",
            "=" * 78,
            "Patient / Receiver Signature: ____________________",
        ]
    )
    return "\n".join(lines)


class PatientPharmacyBillDialog(tk.Toplevel):
    """Clone of w_patient_bill_report.srw (Integration #2: read-only patient medicine bill report)."""

    def __init__(self, parent: tk.Widget, api: HmsPharmacyApiClient) -> None:
        super().__init__(parent)
        self.api = api
        self.title("Patient Pharmacy Medicine Bills (w_patient_bill_report)")
        self.geometry("920x520")
        self.transient(parent)

        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        ttk.Label(top, text="Patient Type:").pack(side=tk.LEFT)
        self.type_var = tk.StringVar(value="ALL")
        ttk.Combobox(top, textvariable=self.type_var, values=["ALL", "OPD", "IPD"], state="readonly", width=8).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(top, text="Case / IPD No:").pack(side=tk.LEFT)
        self.case_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.case_var, width=20).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Button(top, text="Search Bills", command=self._search).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Print Summary", command=self._print).pack(side=tk.LEFT, padx=4)

        cols = ("doc_type", "date", "voucherno", "booktype", "name", "item", "qty", "batchno", "expdt", "rate", "totalamount")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        widths = {"doc_type": 70, "date": 85, "voucherno": 70, "booktype": 55, "name": 140, "item": 170, "qty": 75, "batchno": 90, "expdt": 85, "rate": 75, "totalamount": 85}
        for c in cols:
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=widths[c])
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        self.summary_var = tk.StringVar(value="Enter Case/IPD No and click Search Bills.")
        ttk.Label(self, textvariable=self.summary_var, font=("Arial", 10, "bold")).pack(anchor=tk.W, padx=10, pady=(0, 10))
        self._last_result: Optional[Dict[str, Any]] = None

    def _search(self) -> None:
        cn = self.case_var.get().strip()
        if not cn:
            messagebox.showwarning("Input Required", "Please enter Case / IPD No.", parent=self)
            return
        try:
            res = self.api.list_patient_pharmacy_bills(case_no=cn, patient_type=self.type_var.get())
            self._last_result = res
            for r in self.tree.get_children():
                self.tree.delete(r)
            for row in res.get("lines", []):
                self.tree.insert(
                    "",
                    tk.END,
                    values=(
                        row.get("doc_type", "SALE"),
                        row["date"],
                        row["voucherno"],
                        row["booktype"],
                        row["patient_name"],
                        row["item"],
                        f"{row['qty']:.3f}",
                        row["batchno"],
                        row["expdt"],
                        f"{row['rate']:.2f}",
                        f"{row['totalamount']:.2f}",
                    ),
                )
            ret_note = ""
            if res.get("returned_amount"):
                ret_note = f" | Returns: {res['returned_amount']:.2f}"
            self.summary_var.set(
                f"Case {cn} ({res['patient_type']}) — Net Qty: {res['total_qty']:.3f} | Net Amount: INR {res['total_amount']:.2f}{ret_note}"
            )
        except ApiError as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _print(self) -> None:
        if not self._last_result:
            return
        res = self._last_result
        body = [f"PATIENT PHARMACY ISSUE REPORT ({res['patient_type']} - {res['case_no']})", "=" * 72]
        for row in res.get("lines", []):
            body.append(
                f"{row['date']}  {row.get('doc_type', 'SALE')[:6]:6}  {row['booktype']}/{row['voucherno']}"
                f"  {row['item'][:24]:24}  Qty:{row['qty']:.3f}  Batch:{row['batchno']}  Amt:{row['totalamount']:.2f}"
            )
        body.append("-" * 72)
        body.append(f"Net Qty: {res['total_qty']:.3f}   Net Amount: INR {res['total_amount']:.2f}")
        if res.get("returned_amount"):
            body.append(f"(Credit notes included: Qty {res['returned_qty']:.3f}, Amount {res['returned_amount']:.2f})")
        try:
            self.api.audit_print("PatientPharmacyBillReport", res["case_no"], f"total={res['total_amount']:.2f}")
        except ApiError:
            pass
        _show_print_preview(self, "Patient Pharmacy Bills Print", "\n".join(body))


class PharmacyStockDialog(tk.Toplevel):
    """Clone of w_opening_stock_entry.srw & Batch Stock / Expiry Lookup."""

    def __init__(self, parent: tk.Widget, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.api = api
        self.perms = session_data.get("permissions", {})
        self.title("Pharmacy Stock, Opening Stock & Batch Expiry (w_opening_stock_entry)")
        self.geometry("1000x580")
        self.transient(parent)

        frm = ttk.LabelFrame(self, text="Opening Stock / Stock Adjustment Entry", padding=10)
        frm.pack(fill=tk.X, padx=10, pady=8)

        self.item_var = tk.StringVar()
        self.batch_var = tk.StringVar(value="B-001")
        self.exp_var = tk.StringVar(value="31/12/2027")
        self.date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.qty_var = tk.StringVar(value="10.000")
        self.mrp_var = tk.StringVar(value="100.00")
        self.salert_var = tk.StringVar(value="100.00")
        self.purrt_var = tk.StringVar(value="70.00")
        self.adj_var = tk.BooleanVar(value=False)

        self.item_combo = ttk.Combobox(frm, textvariable=self.item_var, width=28)
        fields = [
            ("Item:", self.item_combo, 0),
            ("Batch No:", ttk.Entry(frm, textvariable=self.batch_var, width=14), 2),
            ("Exp (dd/MM/yyyy):", ttk.Entry(frm, textvariable=self.exp_var, width=12), 4),
            ("Date:", ttk.Entry(frm, textvariable=self.date_var, width=12), 6),
        ]
        for lbl, wdg, col in fields:
            ttk.Label(frm, text=lbl).grid(row=0, column=col, sticky=tk.W, padx=4, pady=3)
            wdg.grid(row=0, column=col + 1, sticky=tk.W, padx=4, pady=3)

        fields2 = [
            ("Qty:", ttk.Entry(frm, textvariable=self.qty_var, width=10), 0),
            ("MRP:", ttk.Entry(frm, textvariable=self.mrp_var, width=10), 2),
            ("Sale Rate:", ttk.Entry(frm, textvariable=self.salert_var, width=10), 4),
            ("Pur Rate:", ttk.Entry(frm, textvariable=self.purrt_var, width=10), 6),
        ]
        for lbl, wdg, col in fields2:
            ttk.Label(frm, text=lbl).grid(row=1, column=col, sticky=tk.W, padx=4, pady=3)
            wdg.grid(row=1, column=col + 1, sticky=tk.W, padx=4, pady=3)

        ttk.Checkbutton(frm, text="Allow Adjustment", variable=self.adj_var).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=4)
        if self.perms.get("pharm_stock", "X") == "RW":
            ttk.Button(frm, text="Save Stock Entry", command=self._save_stock).grid(row=2, column=2, columnspan=2, sticky=tk.W, pady=4)

        flt = ttk.Frame(self, padding=(10, 4))
        flt.pack(fill=tk.X)
        self.avail_only = tk.BooleanVar(value=False)
        self.exp_filter = tk.StringVar()
        ttk.Checkbutton(flt, text="Available Only (>0)", variable=self.avail_only, command=self._refresh).pack(side=tk.LEFT)
        ttk.Label(flt, text="Expiring Before (dd/MM/yyyy):").pack(side=tk.LEFT, padx=(16, 4))
        ttk.Entry(flt, textvariable=self.exp_filter, width=14).pack(side=tk.LEFT)
        ttk.Button(flt, text="Refresh Batches", command=self._refresh).pack(side=tk.LEFT, padx=8)

        cols = ("itemcode", "item_name", "batchno", "expdt", "lastqty", "mrp", "salert", "purrt", "location")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        for c, w in [("itemcode", 65), ("item_name", 210), ("batchno", 100), ("expdt", 95), ("lastqty", 90), ("mrp", 80), ("salert", 80), ("purrt", 80), ("location", 90)]:
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))
        self._load_items()
        self._refresh()

    def _load_items(self) -> None:
        try:
            items = self.api.list_pharm_master("items")
            self.item_combo["values"] = [i["item_name"] for i in items]
        except ApiError:
            pass

    def _refresh(self) -> None:
        try:
            rows = self.api.list_pharmacy_batches(
                only_available=self.avail_only.get(),
                expiring_before=self.exp_filter.get().strip(),
            )
            for r in self.tree.get_children():
                self.tree.delete(r)
            for row in rows:
                pr = "REDACTED" if row.get("purrt") is None else f"{float(row['purrt']):.2f}"
                self.tree.insert(
                    "",
                    tk.END,
                    values=(
                        row["itemcode"],
                        row["item_name"],
                        row["batchno"],
                        row["expdt"],
                        f"{float(row['lastqty']):.3f}",
                        f"{float(row['mrp']):.2f}",
                        f"{float(row['salert']):.2f}",
                        pr,
                        row["location"],
                    ),
                )
        except ApiError as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _save_stock(self) -> None:
        try:
            res = self.api.add_opening_stock(
                {
                    "item_name": self.item_var.get().strip(),
                    "batchno": self.batch_var.get().strip(),
                    "expdt": self.exp_var.get().strip(),
                    "date": self.date_var.get().strip(),
                    "qty": float(self.qty_var.get() or 0),
                    "mrp": float(self.mrp_var.get() or 0),
                    "salert": float(self.salert_var.get() or 0),
                    "purrt": float(self.purrt_var.get() or 0),
                    "allow_adjust": self.adj_var.get(),
                }
            )
            messagebox.showinfo("Saved", f"Updated {res['item_name']} batch {res['batchno']} qty={res['lastqty']:.3f}", parent=self)
            self._refresh()
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Stock Error", str(exc), parent=self)


class PharmacyDispensaryDialog(tk.Toplevel):
    """Unified Sales & Patient Dispensary UI (w_sales_forpatient, w_sales_forpatient_gst, w_sales_gst, w_sales_multivat)."""

    def __init__(self, parent: tk.Widget, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.api = api
        self.perms = session_data.get("permissions", {})
        self.can_write = self.perms.get("pharm_dispense", "X") == "RW"
        self.title("Pharmacy Dispensary & GST/Non-GST Billing")
        self.geometry("1120x680")
        self.transient(parent)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.tab_entry = ttk.Frame(self.nb, padding=8)
        self.tab_list = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.tab_entry, text="Sales & Dispensary Entry")
        self.nb.add(self.tab_list, text="Saved Sales Invoices")

        self.cart: List[Dict[str, Any]] = []
        self.items_by_name: Dict[str, Dict[str, Any]] = {}
        self.editing_voucherno: Optional[int] = None
        self.last_saved_invoice: Optional[Dict[str, Any]] = None

        self._build_entry_tab()
        self._build_list_tab()
        self._load_catalog()
        self._refresh_invoices()

    def _build_entry_tab(self) -> None:
        hd = ttk.LabelFrame(self.tab_entry, text="Invoice Header & Hospital Patient Lookup", padding=8)
        hd.pack(fill=tk.X)

        self.fmt_var = tk.StringVar(value="PATIENT_GST")
        self.book_var = tk.StringVar(value="TI")
        self.date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.mode_var = tk.StringVar(value="CASH")
        self.ptype_var = tk.StringVar(value="OPD")
        self.case_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.doc_var = tk.StringVar()
        self.gstin_var = tk.StringVar()
        self.disc_var = tk.StringVar(value="0.00")
        self.warn_var = tk.StringVar(value="")

        ttk.Label(hd, text="Format:").grid(row=0, column=0, sticky=tk.W, padx=3)
        ttk.Combobox(hd, textvariable=self.fmt_var, values=["PATIENT_GST", "PATIENT_NONGST", "RETAIL_GST", "MULTIVAT"], state="readonly", width=16).grid(row=0, column=1, padx=3, pady=2)
        ttk.Label(hd, text="Book:").grid(row=0, column=2, sticky=tk.W, padx=3)
        ttk.Entry(hd, textvariable=self.book_var, width=6).grid(row=0, column=3, padx=3, pady=2)
        ttk.Label(hd, text="Date:").grid(row=0, column=4, sticky=tk.W, padx=3)
        ttk.Entry(hd, textvariable=self.date_var, width=12).grid(row=0, column=5, padx=3, pady=2)
        ttk.Label(hd, text="Mode:").grid(row=0, column=6, sticky=tk.W, padx=3)
        ttk.Combobox(hd, textvariable=self.mode_var, values=["CASH", "CREDIT"], state="readonly", width=9).grid(row=0, column=7, padx=3, pady=2)

        ttk.Label(hd, text="Patient Type:").grid(row=1, column=0, sticky=tk.W, padx=3)
        ttk.Combobox(hd, textvariable=self.ptype_var, values=["OPD", "IPD", "RETAIL"], state="readonly", width=10).grid(row=1, column=1, padx=3, pady=2)
        ttk.Label(hd, text="Case / IPD No:").grid(row=1, column=2, sticky=tk.W, padx=3)
        ttk.Entry(hd, textvariable=self.case_var, width=14).grid(row=1, column=3, padx=3, pady=2)
        ttk.Button(hd, text="Load Rx / Indent", command=self._load_patient_order).grid(row=1, column=4, columnspan=2, padx=4, pady=2, sticky=tk.W)
        ttk.Button(hd, text="Patient Bills (w_patient_bill_report)", command=lambda: PatientPharmacyBillDialog(self, self.api)).grid(row=1, column=6, columnspan=2, padx=4, pady=2, sticky=tk.W)

        ttk.Label(hd, text="Name:").grid(row=2, column=0, sticky=tk.W, padx=3)
        ttk.Entry(hd, textvariable=self.name_var, width=26).grid(row=2, column=1, columnspan=2, sticky=tk.W, padx=3, pady=2)
        ttk.Label(hd, text="Doctor / Salesman:").grid(row=2, column=3, sticky=tk.W, padx=3)
        ttk.Entry(hd, textvariable=self.doc_var, width=20).grid(row=2, column=4, columnspan=2, sticky=tk.W, padx=3, pady=2)
        ttk.Label(hd, text="Party GSTIN:").grid(row=2, column=6, sticky=tk.W, padx=3)
        ttk.Entry(hd, textvariable=self.gstin_var, width=16).grid(row=2, column=7, padx=3, pady=2)

        ttk.Label(hd, textvariable=self.warn_var, foreground="#b45309").grid(row=3, column=0, columnspan=8, sticky=tk.W, padx=3)

        ln = ttk.LabelFrame(self.tab_entry, text="Add Medicine Line (Auto-FIFO Batch & GST Calculation)", padding=8)
        ln.pack(fill=tk.X, pady=6)
        self.line_item_var = tk.StringVar()
        self.line_batch_var = tk.StringVar()
        self.line_qty_var = tk.StringVar(value="1.000")
        self.line_sch_var = tk.StringVar(value="0.000")
        self.line_mrp_var = tk.StringVar(value="0.00")
        self.line_disc_var = tk.StringVar(value="0.00")

        self.line_item_cb = ttk.Combobox(ln, textvariable=self.line_item_var, width=26)
        self.line_item_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_item_selected())
        ttk.Label(ln, text="Item:").grid(row=0, column=0, sticky=tk.W)
        self.line_item_cb.grid(row=0, column=1, padx=4)

        self.line_batch_cb = ttk.Combobox(ln, textvariable=self.line_batch_var, width=24)
        ttk.Label(ln, text="Batch:").grid(row=0, column=2, sticky=tk.W)
        self.line_batch_cb.grid(row=0, column=3, padx=4)

        ttk.Label(ln, text="Qty:").grid(row=0, column=4, sticky=tk.W)
        ttk.Entry(ln, textvariable=self.line_qty_var, width=8).grid(row=0, column=5, padx=3)
        ttk.Label(ln, text="Free:").grid(row=0, column=6, sticky=tk.W)
        ttk.Entry(ln, textvariable=self.line_sch_var, width=7).grid(row=0, column=7, padx=3)
        ttk.Label(ln, text="MRP:").grid(row=0, column=8, sticky=tk.W)
        ttk.Entry(ln, textvariable=self.line_mrp_var, width=8).grid(row=0, column=9, padx=3)
        ttk.Label(ln, text="Disc%:").grid(row=0, column=10, sticky=tk.W)
        ttk.Entry(ln, textvariable=self.line_disc_var, width=7).grid(row=0, column=11, padx=3)
        ttk.Button(ln, text="Add Line", command=self._add_line).grid(row=0, column=12, padx=6)
        ttk.Button(ln, text="Remove Selected", command=self._remove_line).grid(row=0, column=13, padx=2)

        cols = ("item", "batchno", "expdt", "qty", "scheme", "mrp", "cdper", "cgst", "sgst", "igst", "total")
        self.cart_tree = ttk.Treeview(self.tab_entry, columns=cols, show="headings", height=9)
        for c, w in [("item", 200), ("batchno", 95), ("expdt", 85), ("qty", 70), ("scheme", 65), ("mrp", 75), ("cdper", 60), ("cgst", 60), ("sgst", 60), ("igst", 60), ("total", 85)]:
            self.cart_tree.heading(c, text=c.upper())
            self.cart_tree.column(c, width=w)
        self.cart_tree.pack(fill=tk.BOTH, expand=True, pady=4)

        bot = ttk.Frame(self.tab_entry, padding=4)
        bot.pack(fill=tk.X)
        ttk.Label(bot, text="Bill Disc:").pack(side=tk.LEFT)
        ttk.Entry(bot, textvariable=self.disc_var, width=9).pack(side=tk.LEFT, padx=(4, 14))
        self.total_lbl = tk.StringVar(value="Items: 0")
        ttk.Label(bot, textvariable=self.total_lbl, font=("Arial", 10, "bold")).pack(side=tk.LEFT)

        if self.can_write:
            ttk.Button(bot, text="Save Invoice", command=self._save_invoice).pack(side=tk.RIGHT, padx=4)
        ttk.Button(bot, text="Print Preview", command=self._print_current).pack(side=tk.RIGHT, padx=4)
        ttk.Button(bot, text="New / Clear", command=self._clear_form).pack(side=tk.RIGHT, padx=4)

    def _build_list_tab(self) -> None:
        top = ttk.Frame(self.tab_list)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(top, text="Refresh Invoices", command=self._refresh_invoices).pack(side=tk.LEFT, padx=3)
        ttk.Button(top, text="Print Selected", command=self._print_selected).pack(side=tk.LEFT, padx=3)
        if self.can_write:
            ttk.Button(top, text="Delete Selected", command=self._delete_selected).pack(side=tk.LEFT, padx=3)

        cols = ("voucherno", "booktype", "invoice_format", "date", "mode", "deliveryat", "truckno", "name", "subtotal", "tax", "roundoff", "total")
        self.inv_tree = ttk.Treeview(self.tab_list, columns=cols, show="headings")
        for c, w in [("voucherno", 70), ("booktype", 55), ("invoice_format", 115), ("date", 85), ("mode", 60), ("deliveryat", 70), ("truckno", 85), ("name", 170), ("subtotal", 80), ("tax", 75), ("roundoff", 65), ("total", 85)]:
            self.inv_tree.heading(c, text=c.upper())
            self.inv_tree.column(c, width=w)
        self.inv_tree.pack(fill=tk.BOTH, expand=True)

    def _load_catalog(self) -> None:
        try:
            items = self.api.list_pharm_master("items")
            self.items_by_name = {i["item_name"]: i for i in items}
            self.line_item_cb["values"] = sorted(self.items_by_name.keys())
        except ApiError:
            pass

    def _on_item_selected(self) -> None:
        itm = self.items_by_name.get(self.line_item_var.get().strip())
        if not itm:
            return
        self.line_mrp_var.set(f"{float(itm.get('mrp', 0)):.2f}")
        try:
            batches = self.api.list_pharmacy_batches(itemcode=itm["no"], only_available=True)
            vals = [f"{b['batchno']} | Exp:{b['expdt']} | Qty:{b['lastqty']:.3f}" for b in batches]
            self.line_batch_cb["values"] = vals
            if vals:
                self.line_batch_var.set(vals[0])
                if float(batches[0].get("mrp") or 0) > 0:
                    self.line_mrp_var.set(f"{float(batches[0]['mrp']):.2f}")
            else:
                self.line_batch_var.set("")
        except ApiError:
            pass

    def _load_patient_order(self) -> None:
        pt = self.ptype_var.get().strip()
        cn = self.case_var.get().strip()
        if pt not in ("OPD", "IPD") or not cn:
            messagebox.showwarning("Lookup", "Select OPD or IPD and enter Case/IPD No.", parent=self)
            return
        try:
            res = self.api.lookup_patient_dispense_order(patient_type=pt, case_no=cn, order_date="")
            self.name_var.set(res.get("name", ""))
            self.doc_var.set(res.get("salesman", ""))
            warns = res.get("warnings") or []
            self.warn_var.set(("Missing in Item Master: " + "; ".join(warns)) if warns else f"Loaded {len(res.get('items', []))} item(s) for {pt} {cn}.")
            self.cart = []
            for it in res.get("items", []):
                self.cart.append(
                    {
                        "itemcode": it["itemcode"],
                        "item": it["item"],
                        "batchno": it.get("batchno", ""),
                        "expdt": it.get("expdt", ""),
                        "qty": float(it.get("qty", 1.0)),
                        "schemeqty": 0.0,
                        "mrp": float(it.get("mrp", 0.0)),
                        "cdper": 0.0,
                        "vatrt": float(it.get("vatrt", 0.0)),
                        "advatrt": float(it.get("advatrt", 0.0)),
                        "cstrt": float(it.get("cstrt", 0.0)),
                    }
                )
            self._render_cart()
        except ApiError as exc:
            messagebox.showerror("Lookup Failed", str(exc), parent=self)

    def _add_line(self) -> None:
        itm = self.items_by_name.get(self.line_item_var.get().strip())
        if not itm:
            messagebox.showwarning("Item Required", "Select a valid item from the catalog.", parent=self)
            return
        batch_text = self.line_batch_var.get().strip()
        batchno = batch_text.split("|")[0].strip() if "|" in batch_text else batch_text
        try:
            qty = float(self.line_qty_var.get() or 0)
            sch = float(self.line_sch_var.get() or 0)
            mrp = float(self.line_mrp_var.get() or 0)
            disc = float(self.line_disc_var.get() or 0)
        except ValueError:
            messagebox.showwarning("Invalid Number", "Check Qty / MRP / Discount numbers.", parent=self)
            return
        self.cart.append(
            {
                "itemcode": itm["no"],
                "item": itm["item_name"],
                "batchno": batchno,
                "expdt": "",
                "qty": qty,
                "schemeqty": sch,
                "mrp": mrp,
                "cdper": disc,
                "vatrt": float(itm.get("taxrate", 0)),
                "advatrt": float(itm.get("advatrt", 0)),
                "cstrt": float(itm.get("igst", 0)),
            }
        )
        self._render_cart()

    def _remove_line(self) -> None:
        sel = self.cart_tree.selection()
        if not sel:
            return
        idx = self.cart_tree.index(sel[0])
        if 0 <= idx < len(self.cart):
            self.cart.pop(idx)
            self._render_cart()

    def _render_cart(self) -> None:
        for r in self.cart_tree.get_children():
            self.cart_tree.delete(r)
        est = 0.0
        for row in self.cart:
            line_amt = round(float(row["qty"]) * float(row["mrp"]) * (1.0 - float(row["cdper"]) / 100.0), 2)
            est += line_amt
            self.cart_tree.insert(
                "",
                tk.END,
                values=(
                    row["item"],
                    row.get("batchno", ""),
                    row.get("expdt", ""),
                    f"{row['qty']:.3f}",
                    f"{row.get('schemeqty', 0):.3f}",
                    f"{row['mrp']:.2f}",
                    f"{row['cdper']:.2f}",
                    f"{row.get('vatrt', 0):.2f}",
                    f"{row.get('advatrt', 0):.2f}",
                    f"{row.get('cstrt', 0):.2f}",
                    f"{line_amt:.2f}",
                ),
            )
        self.total_lbl.set(f"Items: {len(self.cart)} | Est. Gross: INR {est:.2f}")

    def _save_invoice(self) -> None:
        if not self.cart:
            messagebox.showwarning("Empty Bill", "Add at least one medicine row.", parent=self)
            return
        try:
            saved = self.api.save_sales_invoice(
                {
                    "voucherno": self.editing_voucherno or 0,
                    "booktype": self.book_var.get().strip() or ("NG" if self.fmt_var.get() == "PATIENT_NONGST" else "TI"),
                    "invoice_format": self.fmt_var.get(),
                    "date": self.date_var.get().strip(),
                    "mode": self.mode_var.get(),
                    "deliveryat": self.ptype_var.get(),
                    "truckno": self.case_var.get().strip(),
                    "name": self.name_var.get().strip(),
                    "salesman": self.doc_var.get().strip(),
                    "tinno": self.gstin_var.get().strip(),
                    "discount": float(self.disc_var.get() or 0),
                    "items": self.cart,
                }
            )
            self.last_saved_invoice = saved
            hd = saved["header"]
            messagebox.showinfo("Invoice Saved", f"Saved {hd['booktype']}/{hd['voucherno']} — Net: INR {hd['total']:.2f}", parent=self)
            self._refresh_invoices()
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Save Failed", str(exc), parent=self)

    def _print_current(self) -> None:
        if not self.last_saved_invoice:
            messagebox.showinfo("Print", "Save an invoice first or print from Saved Sales Invoices.", parent=self)
            return
        hd = self.last_saved_invoice["header"]
        try:
            self.api.audit_print("PharmacySales", f"{hd['booktype']}:{hd['voucherno']}", f"total={hd['total']:.2f}")
        except ApiError:
            pass
        _show_print_preview(self, f"Invoice {hd['booktype']}/{hd['voucherno']}", format_invoice_receipt(self.last_saved_invoice))

    def _clear_form(self) -> None:
        self.editing_voucherno = None
        self.last_saved_invoice = None
        self.cart.clear()
        self.case_var.set("")
        self.name_var.set("")
        self.doc_var.set("")
        self.gstin_var.set("")
        self.warn_var.set("")
        self.disc_var.set("0.00")
        self._render_cart()

    def _refresh_invoices(self) -> None:
        try:
            rows = self.api.list_sales_invoices()
            for r in self.inv_tree.get_children():
                self.inv_tree.delete(r)
            for s in rows:
                tax = float(s.get("vat", 0)) + float(s.get("advat", 0)) + float(s.get("amountcst", 0))
                self.inv_tree.insert(
                    "",
                    tk.END,
                    values=(
                        s["voucherno"],
                        s["booktype"],
                        s.get("invoice_format", ""),
                        s["date"],
                        s["mode"],
                        s["deliveryat"],
                        s["truckno"],
                        s["name"],
                        f"{s['subtotal']:.2f}",
                        f"{tax:.2f}",
                        f"{s['roundoff']:.2f}",
                        f"{s['total']:.2f}",
                    ),
                )
        except ApiError as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _print_selected(self) -> None:
        sel = self.inv_tree.selection()
        if not sel:
            return
        vals = self.inv_tree.item(sel[0], "values")
        vno, bt = int(vals[0]), str(vals[1])
        try:
            inv = self.api.get_sales_invoice(booktype=bt, voucherno=vno)
            self.api.audit_print("PharmacySales", f"{bt}:{vno}", f"total={inv['header']['total']:.2f}")
            _show_print_preview(self, f"Invoice {bt}/{vno}", format_invoice_receipt(inv))
        except ApiError as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _delete_selected(self) -> None:
        sel = self.inv_tree.selection()
        if not sel:
            return
        vals = self.inv_tree.item(sel[0], "values")
        vno, bt = int(vals[0]), str(vals[1])
        if not messagebox.askyesno("Confirm Delete", f"Delete invoice {bt}/{vno} and restore stock?", parent=self):
            return
        try:
            self.api.delete_sales_invoice(booktype=bt, voucherno=vno)
            self._refresh_invoices()
        except ApiError as exc:
            messagebox.showerror("Delete Failed", str(exc), parent=self)
