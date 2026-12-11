"""Tk UI for Slice 6D: Hospital Internal Inventory (pure HTTP client, no local database)."""

import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError


def _num(text: str, label: str, *, allow_zero: bool = True) -> float:
    text = (text or "").strip()
    if not text:
        if allow_zero:
            return 0.0
        raise ValueError(f"{label} is required")
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(f"{label} must be a number") from exc
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"{label} must be greater than zero")
    return value


class InventoryDialog(tk.Toplevel):
    """Store masters, inward receipts, department issues and stock status."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(parent)
        self.title("Hospital Internal Inventory (inventory.pbl)")
        self.geometry("1180x720")
        self.api = api
        self.session = session or {}
        self.items: List[Dict[str, Any]] = []
        self.sites: List[Dict[str, Any]] = []
        self.current_itemcode = 0
        self.current_sitecode = 0
        self.inward_lines: List[Dict[str, Any]] = []
        self.issue_lines: List[Dict[str, Any]] = []

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.tab_masters = ttk.Frame(nb, padding=6)
        self.tab_inward = ttk.Frame(nb, padding=6)
        self.tab_issue = ttk.Frame(nb, padding=6)
        self.tab_stock = ttk.Frame(nb, padding=6)
        nb.add(self.tab_masters, text="Items & Sites")
        nb.add(self.tab_inward, text="Inward")
        nb.add(self.tab_issue, text="Issue / Consumption")
        nb.add(self.tab_stock, text="Stock")

        self._build_masters()
        self._build_inward()
        self._build_issue()
        self._build_stock()
        self._load_sites()
        self._load_items()

    # ------------------------------------------------------------------
    def _fail(self, exc: Exception) -> None:
        messagebox.showerror("Inventory", str(exc), parent=self)

    def _load_sites(self) -> None:
        try:
            self.sites = self.api.list_inventory_sites()
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        names = [s["site_name"] for s in self.sites]
        self.site_tree.delete(*self.site_tree.get_children())
        for s in self.sites:
            self.site_tree.insert("", tk.END, iid=str(s["sitecode"]), values=(s["site_name"], s["site_type"], s["location"], "Yes" if s["is_active"] else "No"))
        for combo in (self.in_site_combo, self.issue_from_combo, self.issue_to_combo, self.stock_site_combo):
            current = combo.get()
            combo["values"] = (["All Sites"] + names) if combo is self.stock_site_combo else names
            if current in combo["values"]:
                combo.set(current)
            elif combo is not self.stock_site_combo and names:
                combo.set(names[0])

    def _load_items(self) -> None:
        try:
            self.items = self.api.list_inventory_items()
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.item_tree.delete(*self.item_tree.get_children())
        for it in self.items:
            self.item_tree.insert(
                "", tk.END, iid=str(it["itemcode"]),
                values=(it["itemcode"], it["item_name"], it["item_group"], it["unit"], f"{float(it['reorder_level']):g}", "Yes" if it["is_active"] else "No"),
            )
        names = [f"{it['itemcode']} - {it['item_name']}" for it in self.items if it["is_active"]]
        self.in_item_combo["values"] = names
        self.issue_item_combo["values"] = names

    # ------------------------------------------------------------------
    # Items & Sites
    # ------------------------------------------------------------------
    def _build_masters(self) -> None:
        panes = ttk.PanedWindow(self.tab_masters, orient=tk.HORIZONTAL)
        panes.pack(fill=tk.BOTH, expand=True)
        items = ttk.LabelFrame(panes, text="Item Master", padding=6)
        sites = ttk.LabelFrame(panes, text="Sites / Stores", padding=6)
        panes.add(items, weight=3)
        panes.add(sites, weight=2)

        self.item_name = tk.StringVar()
        self.item_group = tk.StringVar()
        self.item_unit = tk.StringVar(value="NOS")
        self.item_reorder = tk.StringVar(value="0")
        self.item_active = tk.BooleanVar(value=True)
        form = ttk.Frame(items)
        form.pack(fill=tk.X, pady=(0, 6))
        for row, (label, var, width) in enumerate(
            [("Item Name", self.item_name, 26), ("Group", self.item_group, 14), ("Unit", self.item_unit, 8), ("Reorder Level", self.item_reorder, 8)]
        ):
            ttk.Label(form, text=label + ":").grid(row=row, column=0, sticky=tk.W, padx=(0, 4), pady=2)
            ttk.Entry(form, textvariable=var, width=width).grid(row=row, column=1, sticky=tk.W, pady=2)
        ttk.Checkbutton(form, text="Active", variable=self.item_active).grid(row=0, column=2, padx=8)

        buttons = ttk.Frame(items)
        buttons.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(buttons, text="New", command=self._new_item).pack(side=tk.LEFT, padx=2)
        ttk.Button(buttons, text="Save Item", command=self._save_item).pack(side=tk.LEFT, padx=2)
        ttk.Button(buttons, text="Delete", command=self._delete_item).pack(side=tk.LEFT, padx=2)

        self.item_tree = ttk.Treeview(items, columns=("code", "name", "group", "unit", "reorder", "active"), show="headings")
        for col, label, width in [
            ("code", "Code", 55), ("name", "Item", 200), ("group", "Group", 120),
            ("unit", "Unit", 65), ("reorder", "Reorder", 75), ("active", "Active", 60),
        ]:
            self.item_tree.heading(col, text=label)
            self.item_tree.column(col, width=width, anchor=tk.E if col == "reorder" else tk.W)
        self.item_tree.pack(fill=tk.BOTH, expand=True)
        self.item_tree.bind("<<TreeviewSelect>>", self._on_item_select)

        self.site_name = tk.StringVar()
        self.site_type = tk.StringVar(value="STORE")
        self.site_location = tk.StringVar()
        self.site_active = tk.BooleanVar(value=True)
        sform = ttk.Frame(sites)
        sform.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(sform, text="Site Name:").grid(row=0, column=0, sticky=tk.W)
        ttk.Entry(sform, textvariable=self.site_name, width=22).grid(row=0, column=1, sticky=tk.W, pady=2)
        ttk.Label(sform, text="Type:").grid(row=1, column=0, sticky=tk.W)
        ttk.Combobox(sform, textvariable=self.site_type, values=("STORE", "DEPARTMENT"), width=14, state="readonly").grid(row=1, column=1, sticky=tk.W, pady=2)
        ttk.Label(sform, text="Location:").grid(row=2, column=0, sticky=tk.W)
        ttk.Entry(sform, textvariable=self.site_location, width=22).grid(row=2, column=1, sticky=tk.W, pady=2)
        ttk.Checkbutton(sform, text="Active", variable=self.site_active).grid(row=3, column=0, sticky=tk.W, pady=2)

        sbuttons = ttk.Frame(sites)
        sbuttons.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(sbuttons, text="New", command=self._new_site).pack(side=tk.LEFT, padx=2)
        ttk.Button(sbuttons, text="Save Site", command=self._save_site).pack(side=tk.LEFT, padx=2)
        ttk.Button(sbuttons, text="Delete", command=self._delete_site).pack(side=tk.LEFT, padx=2)

        self.site_tree = ttk.Treeview(sites, columns=("name", "type", "location", "active"), show="headings")
        for col, label, width in [("name", "Site", 150), ("type", "Type", 100), ("location", "Location", 110), ("active", "Active", 55)]:
            self.site_tree.heading(col, text=label)
            self.site_tree.column(col, width=width)
        self.site_tree.pack(fill=tk.BOTH, expand=True)
        self.site_tree.bind("<<TreeviewSelect>>", self._on_site_select)

    def _new_item(self) -> None:
        self.current_itemcode = 0
        self.item_name.set("")
        self.item_group.set("")
        self.item_unit.set("NOS")
        self.item_reorder.set("0")
        self.item_active.set(True)

    def _on_item_select(self, _event: tk.Event) -> None:
        sel = self.item_tree.selection()
        if not sel:
            return
        item = next((i for i in self.items if str(i["itemcode"]) == sel[0]), None)
        if item is None:
            return
        self.current_itemcode = int(item["itemcode"])
        self.item_name.set(item["item_name"])
        self.item_group.set(item["item_group"])
        self.item_unit.set(item["unit"])
        self.item_reorder.set(f"{float(item['reorder_level']):g}")
        self.item_active.set(bool(item["is_active"]))

    def _save_item(self) -> None:
        try:
            payload = {
                "itemcode": self.current_itemcode,
                "item_name": self.item_name.get().strip(),
                "item_group": self.item_group.get().strip(),
                "unit": self.item_unit.get().strip(),
                "reorder_level": _num(self.item_reorder.get(), "Reorder Level"),
                "is_active": self.item_active.get(),
            }
            saved = self.api.save_inventory_item(payload)
        except (ApiError, ServerUnreachableError, ValueError) as exc:
            self._fail(exc)
            return
        self.current_itemcode = int(saved["itemcode"])
        self._load_items()

    def _delete_item(self) -> None:
        if not self.current_itemcode:
            messagebox.showinfo("Inventory", "Select an item first.", parent=self)
            return
        try:
            self.api.delete_inventory_item(self.current_itemcode)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._new_item()
        self._load_items()

    def _new_site(self) -> None:
        self.current_sitecode = 0
        self.site_name.set("")
        self.site_type.set("STORE")
        self.site_location.set("")
        self.site_active.set(True)

    def _on_site_select(self, _event: tk.Event) -> None:
        sel = self.site_tree.selection()
        if not sel:
            return
        site = next((s for s in self.sites if str(s["sitecode"]) == sel[0]), None)
        if site is None:
            return
        self.current_sitecode = int(site["sitecode"])
        self.site_name.set(site["site_name"])
        self.site_type.set(site["site_type"])
        self.site_location.set(site["location"])
        self.site_active.set(bool(site["is_active"]))

    def _save_site(self) -> None:
        try:
            saved = self.api.save_inventory_site(
                {
                    "sitecode": self.current_sitecode,
                    "site_name": self.site_name.get().strip(),
                    "site_type": self.site_type.get(),
                    "location": self.site_location.get().strip(),
                    "is_active": self.site_active.get(),
                }
            )
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.current_sitecode = int(saved["sitecode"])
        self._load_sites()

    def _delete_site(self) -> None:
        if not self.current_sitecode:
            messagebox.showinfo("Inventory", "Select a site first.", parent=self)
            return
        try:
            self.api.delete_inventory_site(self.current_sitecode)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._new_site()
        self._load_sites()

    # ------------------------------------------------------------------
    # Inward
    # ------------------------------------------------------------------
    def _build_inward(self) -> None:
        top = ttk.Frame(self.tab_inward)
        top.pack(fill=tk.X, pady=(0, 6))
        self.in_date = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.in_party = tk.StringVar()
        self.in_remark = tk.StringVar()
        for col, (label, var, width) in enumerate(
            [("Date", self.in_date, 11), ("Supplier / Party", self.in_party, 24), ("Remark", self.in_remark, 24)]
        ):
            ttk.Label(top, text=label + ":").pack(side=tk.LEFT, padx=(0 if col == 0 else 8, 3))
            ttk.Entry(top, textvariable=var, width=width).pack(side=tk.LEFT)
        ttk.Label(top, text="Store:").pack(side=tk.LEFT, padx=(8, 3))
        self.in_site_combo = ttk.Combobox(top, width=20, state="readonly")
        self.in_site_combo.pack(side=tk.LEFT)

        line = ttk.Frame(self.tab_inward)
        line.pack(fill=tk.X, pady=(0, 6))
        self.in_item_combo = ttk.Combobox(line, width=32, state="readonly")
        self.in_item_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.in_qty = tk.StringVar(value="1")
        self.in_rate = tk.StringVar(value="0")
        ttk.Label(line, text="Qty:").pack(side=tk.LEFT)
        ttk.Entry(line, textvariable=self.in_qty, width=8).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(line, text="Rate:").pack(side=tk.LEFT)
        ttk.Entry(line, textvariable=self.in_rate, width=9).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Button(line, text="Add Line", command=self._add_inward_line).pack(side=tk.LEFT, padx=2)
        ttk.Button(line, text="Remove Line", command=lambda: self._remove_line(self.in_tree, self.inward_lines)).pack(side=tk.LEFT, padx=2)

        self.in_tree = ttk.Treeview(self.tab_inward, columns=("item", "qty", "rate", "amount"), show="headings", height=12)
        for col, label, width, anchor in [
            ("item", "Item", 420, tk.W), ("qty", "Qty", 90, tk.E), ("rate", "Rate", 90, tk.E), ("amount", "Amount", 110, tk.E),
        ]:
            self.in_tree.heading(col, text=label)
            self.in_tree.column(col, width=width, anchor=anchor)
        self.in_tree.pack(fill=tk.BOTH, expand=True)

        bottom = ttk.Frame(self.tab_inward)
        bottom.pack(fill=tk.X, pady=6)
        ttk.Button(bottom, text="Post Inward", command=self._post_inward).pack(side=tk.LEFT, padx=2)
        self.in_status = tk.StringVar(value="Add lines, then post the inward voucher.")
        ttk.Label(bottom, textvariable=self.in_status).pack(side=tk.LEFT, padx=12)

    def _selected_item(self, combo: ttk.Combobox) -> Optional[Dict[str, Any]]:
        text = combo.get().strip()
        if not text:
            return None
        code = text.split(" - ", 1)[0]
        return next((i for i in self.items if str(i["itemcode"]) == code), None)

    def _add_inward_line(self) -> None:
        item = self._selected_item(self.in_item_combo)
        if item is None:
            messagebox.showinfo("Inventory", "Select an item.", parent=self)
            return
        try:
            qty = _num(self.in_qty.get(), "Qty", allow_zero=False)
            rate = _num(self.in_rate.get(), "Rate")
        except ValueError as exc:
            self._fail(exc)
            return
        self.inward_lines.append({"itemcode": item["itemcode"], "item_name": item["item_name"], "qty": qty, "rate": rate})
        self._refresh_lines(self.in_tree, self.inward_lines)

    def _remove_line(self, tree: ttk.Treeview, lines: List[Dict[str, Any]], *, issue: bool = False) -> None:
        sel = tree.selection()
        if not sel:
            return
        index = tree.index(sel[0])
        if 0 <= index < len(lines):
            lines.pop(index)
        self._refresh_lines(tree, lines, issue=issue)

    def _refresh_lines(self, tree: ttk.Treeview, lines: List[Dict[str, Any]], *, issue: bool = False) -> None:
        tree.delete(*tree.get_children())
        for row in lines:
            amount = row["qty"] * row["rate"]
            tree.insert("", tk.END, values=(row["item_name"], f"{row['qty']:g}", f"{row['rate']:.2f}", f"{amount:.2f}"))
        total = sum(r["qty"] * r["rate"] for r in lines)
        if tree is self.in_tree and not issue:
            self.in_status.set(f"{len(lines)} line(s) | Total={total:.2f}")
        else:
            self.issue_status.set(f"{len(lines)} line(s) | Total={total:.2f}")

    def _post_inward(self) -> None:
        if not self.inward_lines:
            messagebox.showinfo("Inventory", "Add at least one line.", parent=self)
            return
        site = next((s for s in self.sites if s["site_name"] == self.in_site_combo.get()), None)
        if site is None:
            messagebox.showinfo("Inventory", "Select a store.", parent=self)
            return
        try:
            res = self.api.save_inventory_inward(
                {
                    "date": self.in_date.get().strip(),
                    "sitecode": site["sitecode"],
                    "party": self.in_party.get().strip(),
                    "remark": self.in_remark.get().strip(),
                    "items": [{"itemcode": r["itemcode"], "qty": r["qty"], "rate": r["rate"]} for r in self.inward_lines],
                }
            )
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.inward_lines = []
        self._refresh_lines(self.in_tree, self.inward_lines)
        self.in_status.set(f"Inward voucher #{res['voucherno']} posted (Total={res['total']:.2f})")
        self._load_stock()

    # ------------------------------------------------------------------
    # Issue
    # ------------------------------------------------------------------
    def _build_issue(self) -> None:
        top = ttk.Frame(self.tab_issue)
        top.pack(fill=tk.X, pady=(0, 6))
        self.is_date = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.is_remark = tk.StringVar()
        ttk.Label(top, text="Date:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.is_date, width=11).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(top, text="From:").pack(side=tk.LEFT)
        self.issue_from_combo = ttk.Combobox(top, width=20, state="readonly")
        self.issue_from_combo.pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(top, text="To:").pack(side=tk.LEFT)
        self.issue_to_combo = ttk.Combobox(top, width=20, state="readonly")
        self.issue_to_combo.pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(top, text="Remark:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.is_remark, width=20).pack(side=tk.LEFT, padx=(3, 0))

        line = ttk.Frame(self.tab_issue)
        line.pack(fill=tk.X, pady=(0, 6))
        self.issue_item_combo = ttk.Combobox(line, width=32, state="readonly")
        self.issue_item_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.is_qty = tk.StringVar(value="1")
        ttk.Label(line, text="Qty:").pack(side=tk.LEFT)
        ttk.Entry(line, textvariable=self.is_qty, width=8).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Button(line, text="Add Line", command=self._add_issue_line).pack(side=tk.LEFT, padx=2)
        ttk.Button(line, text="Remove Line", command=lambda: self._remove_line(self.issue_tree, self.issue_lines, issue=True)).pack(side=tk.LEFT, padx=2)

        self.issue_tree = ttk.Treeview(self.tab_issue, columns=("item", "qty", "rate", "amount"), show="headings", height=12)
        for col, label, width, anchor in [
            ("item", "Item", 420, tk.W), ("qty", "Qty", 90, tk.E), ("rate", "Rate", 90, tk.E), ("amount", "Amount", 110, tk.E),
        ]:
            self.issue_tree.heading(col, text=label)
            self.issue_tree.column(col, width=width, anchor=anchor)
        self.issue_tree.pack(fill=tk.BOTH, expand=True)

        bottom = ttk.Frame(self.tab_issue)
        bottom.pack(fill=tk.X, pady=6)
        ttk.Button(bottom, text="Post Issue", command=self._post_issue).pack(side=tk.LEFT, padx=2)
        self.issue_status = tk.StringVar(value="Issue stock from a store to a department.")
        ttk.Label(bottom, textvariable=self.issue_status).pack(side=tk.LEFT, padx=12)

    def _add_issue_line(self) -> None:
        item = self._selected_item(self.issue_item_combo)
        if item is None:
            messagebox.showinfo("Inventory", "Select an item.", parent=self)
            return
        try:
            qty = _num(self.is_qty.get(), "Qty", allow_zero=False)
        except ValueError as exc:
            self._fail(exc)
            return
        site = next((s for s in self.sites if s["site_name"] == self.issue_from_combo.get()), None)
        if self.issue_from_combo.get() == self.issue_to_combo.get():
            messagebox.showinfo("Inventory", "From and To sites must differ.", parent=self)
            return
        rate = 0.0
        try:
            rows = self.api.inventory_stock(sitecode=int(site["sitecode"]) if site else 0)["rows"]
            rate = next((float(r["rate"]) for r in rows if int(r["itemcode"]) == int(item["itemcode"])), 0.0)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.issue_lines.append({"itemcode": item["itemcode"], "item_name": item["item_name"], "qty": qty, "rate": rate})
        self._refresh_lines(self.issue_tree, self.issue_lines, issue=True)

    def _post_issue(self) -> None:
        if not self.issue_lines:
            messagebox.showinfo("Inventory", "Add at least one line.", parent=self)
            return
        from_site = next((s for s in self.sites if s["site_name"] == self.issue_from_combo.get()), None)
        to_site = next((s for s in self.sites if s["site_name"] == self.issue_to_combo.get()), None)
        if from_site is None or to_site is None:
            messagebox.showinfo("Inventory", "Select issue-from and issue-to sites.", parent=self)
            return
        try:
            res = self.api.save_inventory_issue(
                {
                    "date": self.is_date.get().strip(),
                    "sitecode": from_site["sitecode"],
                    "to_sitecode": to_site["sitecode"],
                    "remark": self.is_remark.get().strip(),
                    "items": [{"itemcode": r["itemcode"], "qty": r["qty"], "rate": r["rate"]} for r in self.issue_lines],
                }
            )
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.issue_lines = []
        self._refresh_lines(self.issue_tree, self.issue_lines, issue=True)
        self.issue_status.set(f"Issue voucher #{res['voucherno']} posted (Total={res['total']:.2f})")
        self._load_stock()

    # ------------------------------------------------------------------
    # Stock
    # ------------------------------------------------------------------
    def _build_stock(self) -> None:
        top = ttk.Frame(self.tab_stock)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="Site:").pack(side=tk.LEFT)
        self.stock_site_combo = ttk.Combobox(top, width=22, state="readonly", values=["All Sites"])
        self.stock_site_combo.set("All Sites")
        self.stock_site_combo.pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Load Stock", command=self._load_stock).pack(side=tk.LEFT, padx=2)

        self.stock_tree = ttk.Treeview(
            self.tab_stock,
            columns=("item", "group", "unit", "site", "qty", "rate", "value"),
            show="headings",
        )
        for col, label, width, anchor in [
            ("item", "Item", 300, tk.W), ("group", "Group", 130, tk.W), ("unit", "Unit", 70, tk.W),
            ("site", "Site", 170, tk.W), ("qty", "Qty", 90, tk.E), ("rate", "Rate", 90, tk.E), ("value", "Stock Value", 110, tk.E),
        ]:
            self.stock_tree.heading(col, text=label)
            self.stock_tree.column(col, width=width, anchor=anchor)
        self.stock_tree.pack(fill=tk.BOTH, expand=True)
        self.stock_status = tk.StringVar(value="Click Load Stock.")
        ttk.Label(self.tab_stock, textvariable=self.stock_status).pack(anchor=tk.W, pady=(4, 0))

    def _load_stock(self) -> None:
        site = next((s for s in self.sites if s["site_name"] == self.stock_site_combo.get()), None)
        try:
            data = self.api.inventory_stock(sitecode=int(site["sitecode"]) if site else 0)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        rows = data.get("rows", [])
        self.stock_tree.delete(*self.stock_tree.get_children())
        for r in rows:
            self.stock_tree.insert(
                "",
                tk.END,
                values=(
                    r["item_name"], r["item_group"], r["unit"], r["site_name"],
                    f"{float(r['qty']):g}", f"{float(r['rate']):.2f}", f"{float(r['stock_value']):.2f}",
                ),
            )
        total = sum(float(r["stock_value"]) for r in rows)
        self.stock_status.set(f"{len(rows)} batch/site row(s) | Stock value={total:.2f}")
