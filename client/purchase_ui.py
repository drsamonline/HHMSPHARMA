"""Pure HTTP Tkinter dialogs for Slice 5A: Pharmacy Purchase Orders, Purchases (GRN) & Purchase Returns."""

from datetime import date
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Dict, Optional

from client.api_client import ApiError, HmsPharmacyApiClient
from client.sales_ui import _show_print_preview, format_credit_note


def _today_ddmmyyyy() -> str:
    return date.today().strftime("%d/%m/%Y")


def _f(val: Any, default: float = 0.0) -> float:
    try:
        return float(str(val).strip() or default)
    except (TypeError, ValueError):
        return default


class PharmacyPurchaseDialog(tk.Toplevel):
    """Clone of purchaseorder.pbl/w_purchase_order_entry.srw + perfect.PBL/w_purchase.srw + purchase returns."""

    def __init__(self, parent: tk.Widget, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.api = api
        self.session = session_data
        self.perms = session_data.get("permissions", {})
        self.title("Pharmacy Purchase Orders, Purchases (GRN) & Returns")
        self.geometry("1180x720")
        self.transient(parent)

        self.item_map: Dict[str, Dict[str, Any]] = {}
        self.supplier_map: Dict[str, Dict[str, Any]] = {}
        self.po_lines: list[Dict[str, Any]] = []
        self.grn_lines: list[Dict[str, Any]] = []
        self.return_lines: list[Dict[str, Any]] = []
        self.sr_lines: list[Dict[str, Any]] = []
        self.sr_register: Dict[str, Dict[str, Any]] = {}
        self._load_masters()

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.tab_po = ttk.Frame(self.nb, padding=8)
        self.tab_grn = ttk.Frame(self.nb, padding=8)
        self.tab_register = ttk.Frame(self.nb, padding=8)
        self.tab_returns = ttk.Frame(self.nb, padding=8)
        self.tab_sales_returns = ttk.Frame(self.nb, padding=8)
        self.tab_due = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.tab_po, text="Purchase Orders")
        self.nb.add(self.tab_grn, text="Purchase (GRN) Entry")
        self.nb.add(self.tab_register, text="Purchase Register")
        self.nb.add(self.tab_returns, text="Purchase Returns / Debit Notes")
        self.nb.add(self.tab_sales_returns, text="Patient Sales Returns / Credit Notes")
        self.nb.add(self.tab_due, text="PO Due Register")

        self._build_po_tab()
        self._build_grn_tab()
        self._build_register_tab()
        self._build_returns_tab()
        self._build_sales_returns_tab()
        self._build_due_tab()
        self._refresh_all()

    # ------------------------------------------------------------------
    # Master data
    # ------------------------------------------------------------------
    def _load_masters(self) -> None:
        try:
            for item in self.api.list_pharm_master("items"):
                self.item_map[item["item_name"]] = item
        except ApiError:
            pass
        try:
            for led in self.api.list_pharm_master("ledgers"):
                self.supplier_map[led["name"]] = led
        except ApiError:
            self.supplier_map = {}

    @property
    def _supplier_names(self) -> list[str]:
        if self.supplier_map:
            return list(self.supplier_map.keys())
        return ["Shree Distributors"]

    def _supplier_code(self, name: str) -> int:
        return int((self.supplier_map.get(name) or {}).get("acc_code") or 0)

    # ------------------------------------------------------------------
    # Purchase Order tab
    # ------------------------------------------------------------------
    def _build_po_tab(self) -> None:
        frm = ttk.LabelFrame(self.tab_po, text="Purchase Order Entry (w_purchase_order_entry)", padding=8)
        frm.pack(fill=tk.X)
        self.po_ono_var = tk.StringVar()
        self.po_date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.po_supplier_var = tk.StringVar()
        self.po_partypono_var = tk.StringVar()
        self.po_remark_var = tk.StringVar()
        row = ttk.Frame(frm)
        row.pack(fill=tk.X)
        ttk.Label(row, text="PO No (blank=new):").pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.po_ono_var, width=8).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(row, text="Date:").pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.po_date_var, width=12).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(row, text="Supplier:").pack(side=tk.LEFT)
        ttk.Combobox(row, textvariable=self.po_supplier_var, values=self._supplier_names, width=28).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(row, text="Party PO No:").pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.po_partypono_var, width=16).pack(side=tk.LEFT, padx=(4, 12))
        row2 = ttk.Frame(frm)
        row2.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(row2, text="Remark:").pack(side=tk.LEFT)
        ttk.Entry(row2, textvariable=self.po_remark_var, width=60).pack(side=tk.LEFT, padx=4)

        add = ttk.LabelFrame(self.tab_po, text="Add Item", padding=6)
        add.pack(fill=tk.X, pady=6)
        self.po_item_var = tk.StringVar()
        self.po_qty_var = tk.StringVar(value="1")
        self.po_rate_var = tk.StringVar(value="0")
        self.po_cgst_var = tk.StringVar(value="6")
        self.po_sgst_var = tk.StringVar(value="6")
        self.po_duedate_var = tk.StringVar(value=_today_ddmmyyyy())
        for lbl, var, width in [
            ("Item:", self.po_item_var, 28),
            ("Qty:", self.po_qty_var, 8),
            ("Rate:", self.po_rate_var, 8),
            ("CGST%:", self.po_cgst_var, 6),
            ("SGST%:", self.po_sgst_var, 6),
            ("Due Date:", self.po_duedate_var, 11),
        ]:
            ttk.Label(add, text=lbl).pack(side=tk.LEFT, padx=(4, 2))
            if lbl == "Item:":
                ttk.Combobox(add, textvariable=var, values=list(self.item_map.keys()), width=width).pack(side=tk.LEFT, padx=(0, 8))
            else:
                ttk.Entry(add, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(add, text="Add Row", command=self._po_add_row).pack(side=tk.LEFT, padx=4)

        self.po_tree = ttk.Treeview(
            self.tab_po, columns=("item", "qty", "rate", "cgst", "sgst", "amount", "duedate"), show="headings", height=8
        )
        for c, w in [("item", 260), ("qty", 80), ("rate", 80), ("cgst", 70), ("sgst", 70), ("amount", 100), ("duedate", 100)]:
            self.po_tree.heading(c, text=c.upper())
            self.po_tree.column(c, width=w)
        self.po_tree.pack(fill=tk.BOTH, expand=True, pady=4)

        btns = ttk.Frame(self.tab_po)
        btns.pack(fill=tk.X)
        if self.perms.get("pharm_purchase", "X") == "RW":
            ttk.Button(btns, text="Save Purchase Order", command=self._po_save).pack(side=tk.LEFT, padx=4)
            ttk.Button(btns, text="Delete PO", command=self._po_delete).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Load PO", command=self._po_load).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Remove Row", command=lambda: self._remove_row(self.po_tree, self.po_lines)).pack(side=tk.LEFT, padx=4)
        self.po_total_var = tk.StringVar(value="PO Total: 0.00")
        ttk.Label(btns, textvariable=self.po_total_var, font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=8)

    def _po_add_row(self) -> None:
        name = self.po_item_var.get().strip()
        item = self.item_map.get(name)
        if not item:
            messagebox.showwarning("Item Required", "Select a valid item.", parent=self)
            return
        qty = _f(self.po_qty_var.get())
        rate = _f(self.po_rate_var.get(), _f(item.get("purch_rate")))
        if qty <= 0:
            messagebox.showwarning("Invalid Qty", "Order quantity must be positive.", parent=self)
            return
        cgst, sgst = _f(self.po_cgst_var.get()), _f(self.po_sgst_var.get())
        taxable = round(qty * rate, 2)
        amount = round(taxable * (1 + (cgst + sgst) / 100.0), 2)
        row = {
            "itemcode": int(item["no"]),
            "item": item["item_name"],
            "qty": qty,
            "rate": rate,
            "vatrt": cgst,
            "advatrt": sgst,
            "duedate": self.po_duedate_var.get().strip(),
            "amount": amount,
        }
        self.po_lines.append(row)
        self.po_tree.insert("", tk.END, values=(row["item"], f"{qty:.3f}", f"{rate:.2f}", f"{cgst:.2f}", f"{sgst:.2f}", f"{amount:.2f}", row["duedate"]))
        self._update_po_total()

    def _update_po_total(self) -> None:
        self.po_total_var.set(f"PO Total: {sum(r['amount'] for r in self.po_lines):.2f}")

    def _po_save(self) -> None:
        supplier = self.po_supplier_var.get().strip()
        if not supplier:
            messagebox.showwarning("Supplier Required", "Enter/select a supplier.", parent=self)
            return
        if not self.po_lines:
            messagebox.showwarning("Rows Required", "Add at least one item row.", parent=self)
            return
        payload = {
            "ono": int(self.po_ono_var.get() or 0),
            "date": self.po_date_var.get().strip(),
            "name": supplier,
            "accd_code": self._supplier_code(supplier),
            "partypono": self.po_partypono_var.get().strip(),
            "remark": self.po_remark_var.get().strip(),
            "items": self.po_lines,
        }
        try:
            res = self.api.save_purchase_order(payload)
            self.po_ono_var.set(str(res["header"]["ono"]))
            messagebox.showinfo("Saved", f"Purchase Order {res['header']['ono']} saved. Amount {res['header']['amount']:.2f}", parent=self)
            self._refresh_due()
        except ApiError as exc:
            messagebox.showerror("Purchase Order Error", str(exc), parent=self)

    def _po_load(self) -> None:
        ono = self.po_ono_var.get().strip()
        if not ono:
            messagebox.showwarning("PO No Required", "Enter a PO number to load.", parent=self)
            return
        try:
            res = self.api.get_purchase_order(int(ono))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return
        hd = res["header"]
        self.po_date_var.set(hd["date"])
        self.po_supplier_var.set(hd["name"])
        self.po_partypono_var.set(hd.get("partypono", ""))
        self.po_remark_var.set(hd.get("remark", ""))
        self.po_lines = []
        self.po_tree.delete(*self.po_tree.get_children())
        for it in res["items"]:
            row = {
                "itemcode": int(it["itemcode"]),
                "item": it["item_name"],
                "qty": _f(it["qty"]),
                "rate": _f(it["rate"]),
                "vatrt": _f(it["vatrt"]),
                "advatrt": _f(it["advatrt"]),
                "duedate": it.get("duedate", ""),
                "amount": _f(it["amount"]),
            }
            self.po_lines.append(row)
            self.po_tree.insert("", tk.END, values=(row["item"], f"{row['qty']:.3f}", f"{row['rate']:.2f}", f"{row['vatrt']:.2f}", f"{row['advatrt']:.2f}", f"{row['amount']:.2f}", row["duedate"]))
        self._update_po_total()

    def _po_delete(self) -> None:
        ono = self.po_ono_var.get().strip()
        if not ono:
            return
        if not messagebox.askyesno("Delete PO", f"Delete purchase order {ono}?", parent=self):
            return
        try:
            self.api.delete_purchase_order(int(ono))
            self.po_ono_var.set("")
            self.po_lines = []
            self.po_tree.delete(*self.po_tree.get_children())
            self._update_po_total()
            self._refresh_due()
        except ApiError as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)

    # ------------------------------------------------------------------
    # GRN Purchase tab
    # ------------------------------------------------------------------
    def _build_grn_tab(self) -> None:
        frm = ttk.LabelFrame(self.tab_grn, text="Purchase / Goods Receipt Entry (w_purchase)", padding=8)
        frm.pack(fill=tk.X)
        self.gr_voucher_var = tk.StringVar()
        self.gr_booktype_var = tk.StringVar(value="PI")
        self.gr_date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.gr_supplier_var = tk.StringVar()
        self.gr_billno_var = tk.StringVar()
        self.gr_billdate_var = tk.StringVar(value=_today_ddmmyyyy())
        self.gr_pono_var = tk.StringVar()
        self.gr_mode_var = tk.StringVar(value="CREDIT")
        r1 = ttk.Frame(frm)
        r1.pack(fill=tk.X)
        for lbl, var, width in [
            ("Voucher No (blank=new):", self.gr_voucher_var, 8),
            ("Book Type:", self.gr_booktype_var, 5),
            ("Date:", self.gr_date_var, 11),
            ("Supplier:", self.gr_supplier_var, 26),
            ("Mode:", self.gr_mode_var, 8),
        ]:
            ttk.Label(r1, text=lbl).pack(side=tk.LEFT, padx=(4, 2))
            if lbl == "Supplier:":
                ttk.Combobox(r1, textvariable=var, values=self._supplier_names, width=width).pack(side=tk.LEFT, padx=(0, 8))
            elif lbl == "Mode:":
                ttk.Combobox(r1, textvariable=var, values=["CREDIT", "CASH"], width=width, state="readonly").pack(side=tk.LEFT, padx=(0, 8))
            else:
                ttk.Entry(r1, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 8))
        r2 = ttk.Frame(frm)
        r2.pack(fill=tk.X, pady=(6, 0))
        for lbl, var, width in [
            ("Supplier Bill No:", self.gr_billno_var, 16),
            ("Bill Date:", self.gr_billdate_var, 11),
            ("PO No:", self.gr_pono_var, 8),
        ]:
            ttk.Label(r2, text=lbl).pack(side=tk.LEFT, padx=(4, 2))
            ttk.Entry(r2, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 12))

        add = ttk.LabelFrame(self.tab_grn, text="Add Batch Receipt", padding=6)
        add.pack(fill=tk.X, pady=6)
        self.gr_item_var = tk.StringVar()
        self.gr_batch_var = tk.StringVar(value="B-001")
        self.gr_exp_var = tk.StringVar(value="31/12/2027")
        self.gr_qty_var = tk.StringVar(value="1")
        self.gr_scheme_var = tk.StringVar(value="0")
        self.gr_rate_var = tk.StringVar(value="0")
        self.gr_mrp_var = tk.StringVar(value="0")
        self.gr_cgst_var = tk.StringVar(value="6")
        self.gr_sgst_var = tk.StringVar(value="6")
        specs = [
            ("Item:", self.gr_item_var, 24, "item"),
            ("Batch:", self.gr_batch_var, 10, None),
            ("Exp:", self.gr_exp_var, 10, None),
            ("Qty:", self.gr_qty_var, 7, None),
            ("Scheme:", self.gr_scheme_var, 6, None),
            ("Rate:", self.gr_rate_var, 7, None),
            ("MRP:", self.gr_mrp_var, 7, None),
            ("CGST%:", self.gr_cgst_var, 5, None),
            ("SGST%:", self.gr_sgst_var, 5, None),
        ]
        for lbl, var, width, kind in specs:
            ttk.Label(add, text=lbl).pack(side=tk.LEFT, padx=(3, 2))
            if kind == "item":
                ttk.Combobox(add, textvariable=var, values=list(self.item_map.keys()), width=width).pack(side=tk.LEFT, padx=(0, 6))
            else:
                ttk.Entry(add, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(add, text="Add Row", command=self._grn_add_row).pack(side=tk.LEFT, padx=4)

        self.grn_tree = ttk.Treeview(
            self.tab_grn,
            columns=("item", "batch", "exp", "qty", "scheme", "rate", "mrp", "total"),
            show="headings",
            height=8,
        )
        for c, w in [("item", 250), ("batch", 100), ("exp", 90), ("qty", 70), ("scheme", 70), ("rate", 70), ("mrp", 70), ("total", 100)]:
            self.grn_tree.heading(c, text=c.upper())
            self.grn_tree.column(c, width=w)
        self.grn_tree.pack(fill=tk.BOTH, expand=True, pady=4)

        btns = ttk.Frame(self.tab_grn)
        btns.pack(fill=tk.X)
        if self.perms.get("pharm_purchase", "X") == "RW":
            ttk.Button(btns, text="Save Purchase (GRN)", command=self._grn_save).pack(side=tk.LEFT, padx=4)
            ttk.Button(btns, text="Delete Purchase", command=self._grn_delete).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Load Purchase", command=self._grn_load).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Remove Row", command=lambda: self._remove_row(self.grn_tree, self.grn_lines)).pack(side=tk.LEFT, padx=4)
        self.grn_total_var = tk.StringVar(value="Invoice Total: 0.00")
        ttk.Label(btns, textvariable=self.grn_total_var, font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=8)

    def _grn_add_row(self) -> None:
        name = self.gr_item_var.get().strip()
        item = self.item_map.get(name)
        if not item:
            messagebox.showwarning("Item Required", "Select a valid item.", parent=self)
            return
        qty = _f(self.gr_qty_var.get())
        if qty <= 0:
            messagebox.showwarning("Invalid Qty", "Purchase quantity must be positive.", parent=self)
            return
        rate = _f(self.gr_rate_var.get(), _f(item.get("purch_rate")))
        scheme = _f(self.gr_scheme_var.get())
        cgst, sgst = _f(self.gr_cgst_var.get()), _f(self.gr_sgst_var.get())
        total = round(qty * rate * (1 + (cgst + sgst) / 100.0), 2)
        row = {
            "itemcode": int(item["no"]),
            "item": item["item_name"],
            "batchno": self.gr_batch_var.get().strip(),
            "expdt": self.gr_exp_var.get().strip(),
            "qty": qty,
            "schemeqty": scheme,
            "rate": rate,
            "mrp": _f(self.gr_mrp_var.get(), _f(item.get("mrp"))),
            "vatrt": cgst,
            "advatrt": sgst,
            "total": total,
        }
        self.grn_lines.append(row)
        self.grn_tree.insert("", tk.END, values=(row["item"], row["batchno"], row["expdt"], f"{qty:.3f}", f"{scheme:.3f}", f"{rate:.2f}", f"{row['mrp']:.2f}", f"{total:.2f}"))
        self._update_grn_total()

    def _update_grn_total(self) -> None:
        self.grn_total_var.set(f"Invoice Total: {sum(r['total'] for r in self.grn_lines):.2f}")

    def _grn_save(self) -> None:
        supplier = self.gr_supplier_var.get().strip()
        if not supplier:
            messagebox.showwarning("Supplier Required", "Enter/select a supplier.", parent=self)
            return
        if not self.grn_lines:
            messagebox.showwarning("Rows Required", "Add at least one batch row.", parent=self)
            return
        payload = {
            "voucherno": int(self.gr_voucher_var.get() or 0),
            "booktype": self.gr_booktype_var.get().strip() or "PI",
            "date": self.gr_date_var.get().strip(),
            "mode": self.gr_mode_var.get().strip(),
            "name": supplier,
            "acc_code": self._supplier_code(supplier),
            "purchacc_code": self._supplier_code(supplier),
            "billno": self.gr_billno_var.get().strip(),
            "billdate": self.gr_billdate_var.get().strip(),
            "pono": int(self.gr_pono_var.get() or 0),
            "items": self.grn_lines,
        }
        try:
            res = self.api.save_purchase(payload)
            hd = res["header"]
            self.gr_voucher_var.set(str(hd["voucherno"]))
            messagebox.showinfo("Saved", f"Purchase {hd['booktype']}/{hd['voucherno']} saved. Total {hd['total']:.2f}", parent=self)
            self._refresh_register()
            self._refresh_due()
        except ApiError as exc:
            messagebox.showerror("Purchase Error", str(exc), parent=self)

    def _grn_load(self) -> None:
        vou = self.gr_voucher_var.get().strip()
        if not vou:
            messagebox.showwarning("Voucher Required", "Enter a purchase voucher number.", parent=self)
            return
        try:
            res = self.api.get_purchase(self.gr_booktype_var.get().strip() or "PI", int(vou), self._supplier_code(self.gr_supplier_var.get().strip()))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return
        hd = res["header"]
        self.gr_date_var.set(hd["date"])
        self.gr_supplier_var.set(hd["name"])
        self.gr_billno_var.set(hd.get("billno", ""))
        self.gr_billdate_var.set(hd.get("billdate", ""))
        self.gr_pono_var.set(str(hd.get("pono") or ""))
        self.gr_mode_var.set(hd.get("mode", "CREDIT"))
        self.grn_lines = []
        self.grn_tree.delete(*self.grn_tree.get_children())
        for it in res["items"]:
            row = {
                "itemcode": int(it["itemcode"]),
                "item": it["item"],
                "batchno": it["batchno"],
                "expdt": it.get("expdt", ""),
                "qty": _f(it["qty"]),
                "schemeqty": _f(it["schemeqty"]),
                "rate": _f(it["rate"]),
                "mrp": _f(it["mrp"]),
                "vatrt": _f(it["vatrt"]),
                "advatrt": _f(it["advatrt"]),
                "total": _f(it["vat"]) + _f(it["advat"]) + _f(it["amount"]),
            }
            self.grn_lines.append(row)
            self.grn_tree.insert("", tk.END, values=(row["item"], row["batchno"], row["expdt"], f"{row['qty']:.3f}", f"{row['schemeqty']:.3f}", f"{row['rate']:.2f}", f"{row['mrp']:.2f}", f"{row['total']:.2f}"))
        self._update_grn_total()

    def _grn_delete(self) -> None:
        vou = self.gr_voucher_var.get().strip()
        if not vou:
            return
        if not messagebox.askyesno("Delete Purchase", f"Delete purchase {vou} and reverse its stock?", parent=self):
            return
        try:
            self.api.delete_purchase(self.gr_booktype_var.get().strip() or "PI", int(vou), self._supplier_code(self.gr_supplier_var.get().strip()))
            self.gr_voucher_var.set("")
            self.grn_lines = []
            self.grn_tree.delete(*self.grn_tree.get_children())
            self._update_grn_total()
            self._refresh_register()
            self._refresh_due()
        except ApiError as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)

    # ------------------------------------------------------------------
    # Purchase register
    # ------------------------------------------------------------------
    def _build_register_tab(self) -> None:
        top = ttk.Frame(self.tab_register)
        top.pack(fill=tk.X)
        self.reg_billno_var = tk.StringVar()
        ttk.Label(top, text="Supplier Bill No:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.reg_billno_var, width=18).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Refresh Register", command=self._refresh_register).pack(side=tk.LEFT, padx=6)
        self.reg_tree = ttk.Treeview(
            self.tab_register,
            columns=("date", "booktype", "voucherno", "name", "billno", "subtotal", "vat", "advat", "total"),
            show="headings",
        )
        for c, w in [("date", 90), ("booktype", 60), ("voucherno", 70), ("name", 230), ("billno", 110), ("subtotal", 90), ("vat", 80), ("advat", 80), ("total", 95)]:
            self.reg_tree.heading(c, text=c.upper())
            self.reg_tree.column(c, width=w)
        self.reg_tree.pack(fill=tk.BOTH, expand=True, pady=6)
        self.reg_tree.bind("<Double-1>", lambda _e: self._register_load_selected())
        ttk.Button(self.tab_register, text="Load Selected Purchase Into GRN Tab", command=self._register_load_selected).pack(anchor=tk.W)

    def _refresh_register(self) -> None:
        try:
            rows = self.api.list_purchases(billno=self.reg_billno_var.get().strip())
        except ApiError as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self.reg_tree.delete(*self.reg_tree.get_children())
        for r in rows:
            self.reg_tree.insert(
                "",
                tk.END,
                values=(
                    r["date"],
                    r["booktype"],
                    r["voucherno"],
                    r["name"],
                    r.get("billno", ""),
                    f"{_f(r['subtotal']):.2f}",
                    f"{_f(r['vat']):.2f}",
                    f"{_f(r['advat']):.2f}",
                    f"{_f(r['total']):.2f}",
                ),
            )

    def _register_load_selected(self) -> None:
        sel = self.reg_tree.selection()
        if not sel:
            return
        vals = self.reg_tree.item(sel[0], "values")
        self.nb.select(self.tab_grn)
        self.gr_voucher_var.set(str(vals[2]))
        self.gr_booktype_var.set(str(vals[1]))
        self._grn_load()

    # ------------------------------------------------------------------
    # Purchase returns
    # ------------------------------------------------------------------
    def _build_returns_tab(self) -> None:
        frm = ttk.LabelFrame(self.tab_returns, text="Purchase Return / Debit Note (w_returngst_entry)", padding=8)
        frm.pack(fill=tk.X)
        self.ret_voucher_var = tk.StringVar()
        self.ret_date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.ret_supplier_var = tk.StringVar()
        self.ret_billno_var = tk.StringVar()
        r1 = ttk.Frame(frm)
        r1.pack(fill=tk.X)
        for lbl, var, width, kind in [
            ("Return No (blank=new):", self.ret_voucher_var, 8, None),
            ("Date:", self.ret_date_var, 11, None),
            ("Supplier:", self.ret_supplier_var, 26, "supplier"),
            ("Against Purchase Voucher:", self.ret_billno_var, 10, None),
        ]:
            ttk.Label(r1, text=lbl).pack(side=tk.LEFT, padx=(4, 2))
            if kind == "supplier":
                ttk.Combobox(r1, textvariable=var, values=self._supplier_names, width=width).pack(side=tk.LEFT, padx=(0, 10))
            else:
                ttk.Entry(r1, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 10))

        add = ttk.Frame(frm)
        add.pack(fill=tk.X, pady=(6, 0))
        self.ret_item_var = tk.StringVar()
        self.ret_batch_var = tk.StringVar()
        self.ret_qty_var = tk.StringVar(value="1")
        self.ret_rate_var = tk.StringVar(value="0")
        self.ret_cgst_var = tk.StringVar(value="6")
        self.ret_sgst_var = tk.StringVar(value="6")
        for lbl, var, width in [
            ("Item:", self.ret_item_var, 24),
            ("Batch:", self.ret_batch_var, 10),
            ("Qty:", self.ret_qty_var, 7),
            ("Rate:", self.ret_rate_var, 8),
            ("CGST%:", self.ret_cgst_var, 5),
            ("SGST%:", self.ret_sgst_var, 5),
        ]:
            ttk.Label(add, text=lbl).pack(side=tk.LEFT, padx=(3, 2))
            if lbl == "Item:":
                ttk.Combobox(add, textvariable=var, values=list(self.item_map.keys()), width=width).pack(side=tk.LEFT, padx=(0, 6))
            else:
                ttk.Entry(add, textvariable=var, width=width).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(add, text="Add Return Row", command=self._ret_add_row).pack(side=tk.LEFT, padx=4)

        self.ret_tree = ttk.Treeview(
            self.tab_returns, columns=("item", "batch", "qty", "rate", "total"), show="headings", height=7
        )
        for c, w in [("item", 320), ("batch", 120), ("qty", 90), ("rate", 90), ("total", 110)]:
            self.ret_tree.heading(c, text=c.upper())
            self.ret_tree.column(c, width=w)
        self.ret_tree.pack(fill=tk.BOTH, expand=True, pady=6)

        btns = ttk.Frame(self.tab_returns)
        btns.pack(fill=tk.X)
        if self.perms.get("pharm_returns", "X") == "RW":
            ttk.Button(btns, text="Save Purchase Return", command=self._ret_save).pack(side=tk.LEFT, padx=4)
            ttk.Button(btns, text="Delete Return", command=self._ret_delete).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Load Return", command=self._ret_load).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Remove Row", command=lambda: self._remove_row(self.ret_tree, self.return_lines)).pack(side=tk.LEFT, padx=4)
        self.ret_total_var = tk.StringVar(value="Return Total: 0.00")
        ttk.Label(btns, textvariable=self.ret_total_var, font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=8)

    def _ret_add_row(self) -> None:
        name = self.ret_item_var.get().strip()
        item = self.item_map.get(name)
        if not item:
            messagebox.showwarning("Item Required", "Select a valid item.", parent=self)
            return
        qty = _f(self.ret_qty_var.get())
        if qty <= 0:
            messagebox.showwarning("Invalid Qty", "Return quantity must be positive.", parent=self)
            return
        rate = _f(self.ret_rate_var.get(), _f(item.get("purch_rate")))
        cgst, sgst = _f(self.ret_cgst_var.get()), _f(self.ret_sgst_var.get())
        total = round(qty * rate * (1 + (cgst + sgst) / 100.0), 2)
        row = {
            "itemcode": int(item["no"]),
            "item": item["item_name"],
            "batchno": self.ret_batch_var.get().strip(),
            "qty": qty,
            "rate": rate,
            "vatrt": cgst,
            "advatrt": sgst,
            "total": total,
        }
        self.return_lines.append(row)
        self.ret_tree.insert("", tk.END, values=(row["item"], row["batchno"], f"{qty:.3f}", f"{rate:.2f}", f"{total:.2f}"))
        self.ret_total_var.set(f"Return Total: {sum(r['total'] for r in self.return_lines):.2f}")

    def _ret_save(self) -> None:
        supplier = self.ret_supplier_var.get().strip()
        if not supplier:
            messagebox.showwarning("Supplier Required", "Enter/select a supplier.", parent=self)
            return
        if not self.return_lines:
            messagebox.showwarning("Rows Required", "Add at least one return row.", parent=self)
            return
        payload = {
            "voucherno": int(self.ret_voucher_var.get() or 0),
            "date": self.ret_date_var.get().strip(),
            "name": supplier,
            "acc_code": self._supplier_code(supplier),
            "billno": int(self.ret_billno_var.get() or 0),
            "items": self.return_lines,
        }
        try:
            res = self.api.save_purchase_return(payload)
            self.ret_voucher_var.set(str(res["header"]["voucherno"]))
            messagebox.showinfo("Saved", f"Purchase return {res['header']['voucherno']} saved. Total {res['header']['total']:.2f}", parent=self)
        except ApiError as exc:
            messagebox.showerror("Purchase Return Error", str(exc), parent=self)

    def _ret_load(self) -> None:
        vou = self.ret_voucher_var.get().strip()
        if not vou:
            messagebox.showwarning("Return No Required", "Enter a purchase return number.", parent=self)
            return
        try:
            res = self.api.get_purchase_return(int(vou))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return
        hd = res["header"]
        self.ret_date_var.set(hd["date"])
        self.ret_supplier_var.set(hd["name"])
        self.ret_billno_var.set(str(hd.get("billno") or ""))
        self.return_lines = []
        self.ret_tree.delete(*self.ret_tree.get_children())
        for it in res["items"]:
            row = {
                "itemcode": int(it["itemcode"]),
                "item": it["itemname"],
                "batchno": it["batchno"],
                "qty": _f(it["qty"]),
                "rate": _f(it["rate"]),
                "vatrt": _f(it["vatrt"]),
                "advatrt": _f(it["advatrt"]),
                "total": _f(it["totalamount"]),
            }
            self.return_lines.append(row)
            self.ret_tree.insert("", tk.END, values=(row["item"], row["batchno"], f"{row['qty']:.3f}", f"{row['rate']:.2f}", f"{row['total']:.2f}"))
        self.ret_total_var.set(f"Return Total: {sum(r['total'] for r in self.return_lines):.2f}")

    def _ret_delete(self) -> None:
        vou = self.ret_voucher_var.get().strip()
        if not vou:
            return
        if not messagebox.askyesno("Delete Return", f"Delete purchase return {vou} and restore stock?", parent=self):
            return
        try:
            self.api.delete_purchase_return(int(vou))
            self.ret_voucher_var.set("")
            self.return_lines = []
            self.ret_tree.delete(*self.ret_tree.get_children())
            self.ret_total_var.set("Return Total: 0.00")
        except ApiError as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)

    # ------------------------------------------------------------------
    # Patient sales returns / credit notes
    # ------------------------------------------------------------------
    def _build_sales_returns_tab(self) -> None:
        frm = ttk.LabelFrame(self.tab_sales_returns, text="Patient Sales Return / Credit Note (w_credit_note)", padding=8)
        frm.pack(fill=tk.X)
        self.sr_booktype_var = tk.StringVar(value="TI")
        self.sr_billno_var = tk.StringVar()
        self.sr_voucher_var = tk.StringVar()
        self.sr_date_var = tk.StringVar(value=_today_ddmmyyyy())
        self.sr_mode_var = tk.StringVar(value="CASH")
        self.sr_name_var = tk.StringVar()
        self.sr_reason_var = tk.StringVar()

        r1 = ttk.Frame(frm)
        r1.pack(fill=tk.X)
        ttk.Label(r1, text="Invoice Book:").pack(side=tk.LEFT, padx=(4, 2))
        ttk.Combobox(r1, textvariable=self.sr_booktype_var, values=["TI", "NG"], state="readonly", width=5).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(r1, text="Invoice No:").pack(side=tk.LEFT, padx=(4, 2))
        ttk.Entry(r1, textvariable=self.sr_billno_var, width=8).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(r1, text="Load Invoice", command=self._sr_load_invoice).pack(side=tk.LEFT, padx=4)
        ttk.Label(r1, text="Return No (blank=new):").pack(side=tk.LEFT, padx=(12, 2))
        ttk.Entry(r1, textvariable=self.sr_voucher_var, width=8).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(r1, text="Date:").pack(side=tk.LEFT, padx=(4, 2))
        ttk.Entry(r1, textvariable=self.sr_date_var, width=11).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(r1, text="Refund Mode:").pack(side=tk.LEFT, padx=(4, 2))
        ttk.Combobox(r1, textvariable=self.sr_mode_var, values=["CASH", "CREDIT"], state="readonly", width=8).pack(side=tk.LEFT, padx=(0, 10))

        r2 = ttk.Frame(frm)
        r2.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(r2, text="Patient:").pack(side=tk.LEFT, padx=(4, 2))
        ttk.Entry(r2, textvariable=self.sr_name_var, width=28).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(r2, text="Reason:").pack(side=tk.LEFT, padx=(4, 2))
        ttk.Entry(r2, textvariable=self.sr_reason_var, width=34).pack(side=tk.LEFT, padx=(0, 10))

        self.sr_tree = ttk.Treeview(
            self.tab_sales_returns,
            columns=("item", "batch", "expdt", "sold", "returned", "returnable", "ret_qty", "mrp"),
            show="headings",
            height=8,
        )
        for c, w in [("item", 240), ("batch", 105), ("expdt", 90), ("sold", 70), ("returned", 80), ("returnable", 85), ("ret_qty", 80), ("mrp", 70)]:
            self.sr_tree.heading(c, text=c.upper())
            self.sr_tree.column(c, width=w)
        self.sr_tree.pack(fill=tk.BOTH, expand=True, pady=6)
        self.sr_tree.bind("<Double-1>", lambda _e: self._sr_set_qty())
        self.sr_hint_var = tk.StringVar(value="Load an invoice, then double-click a line to set the return quantity.")
        ttk.Label(self.tab_sales_returns, textvariable=self.sr_hint_var, foreground="#b45309").pack(anchor=tk.W)

        btns = ttk.Frame(self.tab_sales_returns)
        btns.pack(fill=tk.X, pady=4)
        if self.perms.get("pharm_returns", "X") == "RW":
            ttk.Button(btns, text="Save Sales Return", command=self._sr_save).pack(side=tk.LEFT, padx=4)
            ttk.Button(btns, text="Delete Return", command=self._sr_delete).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Load Return", command=self._sr_load).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Print Credit Note", command=self._sr_print).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="New / Clear", command=self._sr_clear).pack(side=tk.LEFT, padx=4)
        self.sr_total_var = tk.StringVar(value="Approx. Return Total: 0.00")
        ttk.Label(btns, textvariable=self.sr_total_var, font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=8)

        reg = ttk.LabelFrame(self.tab_sales_returns, text="Saved Sales Returns", padding=6)
        reg.pack(fill=tk.BOTH, expand=True)
        ttk.Button(reg, text="Refresh Returns", command=self._refresh_sales_returns).pack(anchor=tk.W)
        self.sr_reg_tree = ttk.Treeview(
            reg,
            columns=("voucherno", "date", "name", "mode", "against", "total", "refund_vch", "reason"),
            show="headings",
            height=5,
        )
        for c, w in [("voucherno", 70), ("date", 90), ("name", 200), ("mode", 70), ("against", 110), ("total", 85), ("refund_vch", 120), ("reason", 180)]:
            self.sr_reg_tree.heading(c, text=c.upper())
            self.sr_reg_tree.column(c, width=w)
        self.sr_reg_tree.pack(fill=tk.BOTH, expand=True, pady=4)
        self.sr_reg_tree.bind("<Double-1>", lambda _e: self._sr_load_selected())

    def _sr_render(self) -> None:
        self.sr_tree.delete(*self.sr_tree.get_children())
        for r in self.sr_lines:
            self.sr_tree.insert(
                "",
                tk.END,
                values=(
                    r["item"],
                    r["batchno"],
                    r.get("expdt", ""),
                    f"{r['sold_qty']:.3f}",
                    f"{r['returned_qty']:.3f}",
                    f"{r['returnable_qty']:.3f}",
                    f"{r.get('return_qty', 0.0):.3f}",
                    f"{r['mrp']:.2f}",
                ),
            )
        approx = sum(r.get("return_qty", 0.0) * r["mrp"] for r in self.sr_lines)
        self.sr_total_var.set(f"Approx. Return Total: {approx:.2f}")

    def _sr_load_invoice(self) -> None:
        book = self.sr_booktype_var.get().strip().upper() or "TI"
        try:
            no = int(self.sr_billno_var.get().strip())
        except ValueError:
            messagebox.showwarning("Invoice Required", "Enter a sales invoice number.", parent=self)
            return
        if no <= 0:
            messagebox.showwarning("Invoice Required", "Enter a sales invoice number.", parent=self)
            return
        try:
            res = self.api.invoice_returnable_lines(book, no)
        except ApiError as exc:
            messagebox.showerror("Invoice Load Failed", str(exc), parent=self)
            return
        hd = res["header"]
        self.sr_name_var.set(hd.get("name", ""))
        self.sr_lines = []
        for it in res.get("items", []):
            self.sr_lines.append(
                {
                    "itemcode": int(it["itemcode"]),
                    "item": it["item"],
                    "batchno": it["batchno"],
                    "expdt": it.get("expdt", ""),
                    "sold_qty": _f(it["sold_qty"]),
                    "returned_qty": _f(it["returned_qty"]),
                    "returnable_qty": _f(it["returnable_qty"]),
                    "return_qty": 0.0,
                    "mrp": _f(it["mrp"]),
                    "cdper": _f(it["cdper"]),
                    "price_per": _f(it["price_per"], 1.0),
                    "vatrt": _f(it["vatrt"]),
                    "advatrt": _f(it["advatrt"]),
                    "cstrt": _f(it["cstrt"]),
                }
            )
        self._sr_render()
        self.sr_hint_var.set(
            f"Invoice {hd['booktype']}/{hd['voucherno']} dated {hd['date']} loaded. Double-click a line to set the return quantity."
        )

    def _sr_set_qty(self) -> None:
        sel = self.sr_tree.selection()
        if not sel:
            return
        idx = self.sr_tree.index(sel[0])
        if not (0 <= idx < len(self.sr_lines)):
            return
        row = self.sr_lines[idx]
        limit = _f(row["returnable_qty"])
        if limit <= 0:
            messagebox.showinfo("Nothing To Return", "This line has no returnable quantity left.", parent=self)
            return
        val = simpledialog.askfloat(
            "Return Quantity",
            f"{row['item']} batch {row['batchno']} (returnable {limit:.3f}):",
            parent=self,
            minvalue=0.0,
            maxvalue=limit,
            initialvalue=limit,
        )
        if val is None:
            return
        row["return_qty"] = round(min(_f(val), limit), 3)
        self._sr_render()

    def _sr_save(self) -> None:
        lines = [r for r in self.sr_lines if _f(r.get("return_qty")) > 0]
        if not lines:
            messagebox.showwarning("Rows Required", "Double-click a line and set a return quantity.", parent=self)
            return
        if not self.sr_name_var.get().strip():
            messagebox.showwarning("Patient Required", "Load an invoice or enter the patient name.", parent=self)
            return
        payload = {
            "voucherno": int(self.sr_voucher_var.get().strip() or 0),
            "date": self.sr_date_var.get().strip(),
            "name": self.sr_name_var.get().strip(),
            "mode": self.sr_mode_var.get().strip(),
            "reason": self.sr_reason_var.get().strip(),
            "against_booktype": self.sr_booktype_var.get().strip().upper(),
            "against_voucherno": int(self.sr_billno_var.get().strip() or 0),
            "items": [
                {
                    "itemcode": r["itemcode"],
                    "item": r["item"],
                    "batchno": r["batchno"],
                    "expdt": r.get("expdt", ""),
                    "qty": _f(r["return_qty"]),
                    "mrp": _f(r["mrp"]),
                    "cdper": _f(r["cdper"]),
                    "price_per": _f(r["price_per"], 1.0),
                    "vatrt": _f(r["vatrt"]),
                    "advatrt": _f(r["advatrt"]),
                    "cstrt": _f(r["cstrt"]),
                }
                for r in lines
            ],
        }
        try:
            res = self.api.save_sales_return(payload)
        except ApiError as exc:
            messagebox.showerror("Sales Return Error", str(exc), parent=self)
            return
        hd = res["header"]
        self.sr_voucher_var.set(str(hd["voucherno"]))
        messagebox.showinfo("Saved", f"Sales return SR/{hd['voucherno']} saved. Total {_f(hd['total']):.2f}", parent=self)
        self._sr_load_invoice()
        self._refresh_sales_returns()

    def _sr_clear(self) -> None:
        self.sr_voucher_var.set("")
        self.sr_billno_var.set("")
        self.sr_name_var.set("")
        self.sr_reason_var.set("")
        self.sr_date_var.set(_today_ddmmyyyy())
        self.sr_lines = []
        self._sr_render()
        self.sr_hint_var.set("Load an invoice, then double-click a line to set the return quantity.")

    def _sr_load(self) -> None:
        vou = self.sr_voucher_var.get().strip()
        if not vou:
            messagebox.showwarning("Return No Required", "Enter a sales return number.", parent=self)
            return
        try:
            res = self.api.get_sales_return(int(vou))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return
        hd = res["header"]
        self.sr_date_var.set(hd["date"])
        self.sr_name_var.set(hd["name"])
        self.sr_mode_var.set(hd.get("mode", "CASH"))
        self.sr_reason_var.set(hd.get("reason", ""))
        self.sr_booktype_var.set(hd.get("against_booktype") or "TI")
        self.sr_billno_var.set(str(hd.get("against_voucherno") or ""))
        self.sr_lines = []
        for it in res["items"]:
            qty = _f(it["qty"])
            self.sr_lines.append(
                {
                    "itemcode": int(it["itemcode"]),
                    "item": it["item"],
                    "batchno": it["batchno"],
                    "expdt": it.get("expdt", ""),
                    "sold_qty": qty,
                    "returned_qty": qty,
                    "returnable_qty": qty,
                    "return_qty": qty,
                    "mrp": _f(it["mrp"]),
                    "cdper": _f(it["cdper"]),
                    "price_per": _f(it["price_per"], 1.0),
                    "vatrt": _f(it["vatrt"]),
                    "advatrt": _f(it["advatrt"]),
                    "cstrt": _f(it["cstrt"]),
                }
            )
        self._sr_render()
        # Show the true sold / returned / returnable figures from the invoice.
        if self.sr_billno_var.get().strip():
            try:
                live = self.api.invoice_returnable_lines(self.sr_booktype_var.get().strip().upper() or "TI", int(self.sr_billno_var.get().strip()))
            except (ApiError, ValueError):
                live = None
            if live:
                for row in self.sr_lines:
                    key = (row["itemcode"], row["batchno"])
                    for it in live.get("items", []):
                        if (int(it["itemcode"]), it["batchno"]) == key:
                            row["sold_qty"] = _f(it["sold_qty"])
                            row["returned_qty"] = _f(it["returned_qty"])
                            row["returnable_qty"] = _f(it["returnable_qty"])
                            break
                self._sr_render()
        self.sr_hint_var.set(f"Sales return SR/{hd['voucherno']} loaded.")
        if hd.get("cashvoucher_no"):
            self.sr_hint_var.set(
                f"Sales return SR/{hd['voucherno']} loaded. Refund voucher #{hd['cashvoucher_no']} posted."
            )

    def _sr_print(self) -> None:
        vou = self.sr_voucher_var.get().strip()
        if not vou:
            messagebox.showwarning("Return No Required", "Load a saved sales return first.", parent=self)
            return
        try:
            res = self.api.get_sales_return(int(vou))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Print Error", str(exc), parent=self)
            return
        hd = res["header"]
        try:
            self.api.audit_print("SalesReturn", f"SR:{hd['voucherno']}", f"total={_f(hd['total']):.2f}")
        except ApiError:
            pass
        _show_print_preview(self, f"Credit Note SR/{hd['voucherno']}", format_credit_note(res))

    def _sr_load_selected(self) -> None:
        sel = self.sr_reg_tree.selection()
        if not sel:
            return
        vou = self.sr_reg_tree.item(sel[0], "values")[0]
        self.sr_voucher_var.set(str(vou))
        self._sr_load()

    def _sr_delete(self) -> None:
        vou = self.sr_voucher_var.get().strip()
        if not vou:
            return
        if not messagebox.askyesno("Delete Sales Return", f"Delete sales return {vou} and take the stock back?", parent=self):
            return
        try:
            self.api.delete_sales_return(int(vou))
        except (ApiError, ValueError) as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)
            return
        self._sr_clear()
        self._refresh_sales_returns()

    def _refresh_sales_returns(self) -> None:
        try:
            rows = self.api.list_sales_returns()
        except ApiError:
            return
        self.sr_register = {str(r["voucherno"]): r for r in rows}
        self.sr_reg_tree.delete(*self.sr_reg_tree.get_children())
        for r in rows:
            against = f"{r.get('against_booktype', '')}/{r.get('against_voucherno', 0)}" if r.get("against_voucherno") else ""
            self.sr_reg_tree.insert(
                "",
                tk.END,
                values=(
                    r["voucherno"],
                    r["date"],
                    r["name"],
                    r["mode"],
                    against,
                    f"{_f(r['total']):.2f}",
                    (f"{r.get('cashvoucher_type') or 'VOUCHER'} #{r['cashvoucher_no']}" if int(r.get("cashvoucher_no") or 0) else ""),
                    r.get("reason", ""),
                ),
            )

    # ------------------------------------------------------------------
    # PO due register
    # ------------------------------------------------------------------
    def _build_due_tab(self) -> None:
        top = ttk.Frame(self.tab_due)
        top.pack(fill=tk.X)
        ttk.Button(top, text="Refresh PO Due Register", command=self._refresh_due).pack(side=tk.LEFT)
        self.due_tree = ttk.Treeview(
            self.tab_due,
            columns=("ono", "date", "supplier", "item", "qty", "received", "due", "rate"),
            show="headings",
        )
        for c, w in [("ono", 70), ("date", 90), ("supplier", 230), ("item", 250), ("qty", 90), ("received", 90), ("due", 90), ("rate", 80)]:
            self.due_tree.heading(c, text=c.upper())
            self.due_tree.column(c, width=w)
        self.due_tree.pack(fill=tk.BOTH, expand=True, pady=6)

    def _refresh_due(self) -> None:
        try:
            rows = self.api.purchase_order_due_register()
        except ApiError:
            return
        self.due_tree.delete(*self.due_tree.get_children())
        for r in rows:
            self.due_tree.insert(
                "",
                tk.END,
                values=(r["voucher_no"], r["date"], r["supplier"], r["item_name"], f"{_f(r['qty']):.3f}", f"{_f(r['received_qty']):.3f}", f"{_f(r['due_qty']):.3f}", f"{_f(r['rate']):.2f}"),
            )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _remove_row(self, tree: ttk.Treeview, rows: list[Dict[str, Any]]) -> None:
        sel = tree.selection()
        if not sel:
            return
        idx = tree.index(sel[0])
        tree.delete(sel[0])
        if 0 <= idx < len(rows):
            rows.pop(idx)
        if tree is self.po_tree:
            self._update_po_total()
        elif tree is self.grn_tree:
            self._update_grn_total()
        elif tree is self.ret_tree:
            self.ret_total_var.set(f"Return Total: {sum(r['total'] for r in rows):.2f}")

    def _refresh_all(self) -> None:
        self._refresh_register()
        self._refresh_due()
        self._refresh_sales_returns()
