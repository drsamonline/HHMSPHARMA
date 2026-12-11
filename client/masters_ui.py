"""Pure-UI Desktop Dialogs for Slice 1: Organization, Fiscal Year, Settings, and HMS + Pharmacy Masters."""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, List, Optional, Tuple

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError


def _can_write(session_data: Dict[str, Any], windowid: str) -> Tuple[bool, bool, bool]:
    """Return (can_add, can_edit, can_delete) respecting window RW/R and user CRUD flags."""
    user = session_data["user"]
    perm = user["permissions"].get(windowid, "X")
    if perm != "RW":
        return False, False, False
    if user["role"] == "System Administrator":
        return True, True, True
    crud = user.get("crud", {})
    return bool(crud.get("can_add", True)), bool(crud.get("can_edit", True)), bool(crud.get("can_delete", False))


class OrganizationAndSettingsDialog(tk.Toplevel):
    """Merged w_comp_master + w_compmast_entry_internal + w_setting + w_year_end."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Hospital / Pharmacy Settings, Company Setup & Year End")
        self.geometry("920x640")
        self.api = api
        self.can_add, self.can_edit, _ = _can_write(session_data, "admin_settings")

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.company_tab = ttk.Frame(nb, padding=12)
        self.settings_tab = ttk.Frame(nb, padding=12)
        self.yearend_tab = ttk.Frame(nb, padding=12)
        self.utility_tab = ttk.Frame(nb, padding=12)
        nb.add(self.company_tab, text="Company Profile")
        nb.add(self.settings_tab, text="HMS & Pharmacy Settings")
        nb.add(self.yearend_tab, text="Fiscal Years & Year End")
        nb.add(self.utility_tab, text="Case Counter & Room Status")

        self.comp_vars: Dict[str, tk.StringVar] = {}
        self.hms_vars: Dict[str, tk.StringVar] = {}
        self.pharm_vars: Dict[str, tk.StringVar] = {}

        self._build_company_tab()
        self._build_settings_tab()
        self._build_yearend_tab()
        self._build_utility_tab()
        self._load_all()

    def _build_company_tab(self) -> None:
        fields = [
            ("name", "Hospital Name:"),
            ("companyname", "Pharmacy Name:"),
            ("fromdate", "FY Start (dd/MM/yyyy):"),
            ("todate", "FY End (dd/MM/yyyy):"),
            ("address", "Address Line 1:"),
            ("address2", "Address Line 2:"),
            ("city", "City:"),
            ("state", "State:"),
            ("pincode", "Pincode:"),
            ("phone_no", "Phone No:"),
            ("mobile", "Mobile:"),
            ("fax", "Fax:"),
            ("email", "Email:"),
            ("website", "Website:"),
            ("gstin", "GSTIN:"),
            ("reg_no", "Hospital Reg No:"),
            ("drname", "Medical Director:"),
            ("dr_speciality", "Speciality:"),
            ("pathologist", "Pathologist:"),
            ("licno1", "Drug Lic No 1:"),
            ("licno2", "Drug Lic No 2:"),
            ("licno3", "Drug Lic No 3:"),
            ("licno4", "Drug Lic No 4:"),
            ("vattype", "Tax Type (RG/CM):"),
        ]
        grid = ttk.Frame(self.company_tab)
        grid.pack(fill=tk.BOTH, expand=True)
        for idx, (key, label) in enumerate(fields):
            r = idx // 2
            c = (idx % 2) * 2
            ttk.Label(grid, text=label).grid(row=r, column=c, sticky=tk.W, padx=6, pady=4)
            var = tk.StringVar()
            self.comp_vars[key] = var
            ttk.Entry(grid, textvariable=var, width=32).grid(row=r, column=c + 1, sticky=tk.EW, padx=6, pady=4)
        grid.columnconfigure(1, weight=1)
        grid.columnconfigure(3, weight=1)

        btn_row = ttk.Frame(self.company_tab)
        btn_row.pack(fill=tk.X, pady=(10, 0))
        save_btn = ttk.Button(btn_row, text="Save Company Profile", command=self._save_company)
        save_btn.pack(side=tk.RIGHT)
        if not self.can_edit:
            save_btn.config(state=tk.DISABLED)

    def _build_settings_tab(self) -> None:
        paned = ttk.PanedWindow(self.settings_tab, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        hms_box = ttk.LabelFrame(paned, text="HMS Settings (w_setting)", padding=10)
        pharm_box = ttk.LabelFrame(paned, text="Pharmacy Settings (w_setting)", padding=10)
        paned.add(hms_box, weight=1)
        paned.add(pharm_box, weight=1)

        hms_fields = [
            ("dateeditabel", "Date Editable (1=Yes, 0=No):", None),
            ("type", "Case Numbering:", ["Yearly", "Monthly"]),
            ("medical_store", "Medical Store Link (1/0):", None),
            ("medical_database", "Medical Store Target:", None),
            ("casepaper_print", "Casepaper Print (B/L/P):", ["B", "L", "P"]),
        ]
        for idx, (key, label, choices) in enumerate(hms_fields):
            ttk.Label(hms_box, text=label).grid(row=idx, column=0, sticky=tk.W, pady=4)
            var = tk.StringVar()
            self.hms_vars[key] = var
            if choices:
                ttk.Combobox(hms_box, textvariable=var, values=choices, state="readonly").grid(row=idx, column=1, sticky=tk.EW, pady=4)
            else:
                ttk.Entry(hms_box, textvariable=var).grid(row=idx, column=1, sticky=tk.EW, pady=4)
        hms_box.columnconfigure(1, weight=1)
        b_hms = ttk.Button(hms_box, text="Save HMS Settings", command=self._save_hms)
        b_hms.grid(row=len(hms_fields), column=1, sticky=tk.E, pady=10)
        if not self.can_edit:
            b_hms.config(state=tk.DISABLED)

        pharm_fields = [
            ("billformat", "Bill Format:", ["NORMAL VAT", "ITEM GROUP", "MULTI VAT", "REVERSE VAT", "TOUCHSCREEN", "DISTRIBUTOR"]),
            ("stockadd", "Stock Add On:", ["Bill", "Challan", "Both"]),
            ("stockdeduc", "Stock Deduct On:", ["Bill", "Challan", "Both"]),
            ("billprinton", "Bill Print On:", ["Half", "DMP"]),
            ("challansize", "Challan Size:", ["Half", "Full"]),
            ("roundoff", "Roundoff (YES/NO):", ["YES", "NO"]),
            ("printcopy", "Default Print Copies:", None),
            ("reminder", "Expiry Alert Days:", None),
        ]
        for idx, (key, label, choices) in enumerate(pharm_fields):
            ttk.Label(pharm_box, text=label).grid(row=idx, column=0, sticky=tk.W, pady=4)
            var = tk.StringVar()
            self.pharm_vars[key] = var
            if choices:
                ttk.Combobox(pharm_box, textvariable=var, values=choices, state="readonly").grid(row=idx, column=1, sticky=tk.EW, pady=4)
            else:
                ttk.Entry(pharm_box, textvariable=var).grid(row=idx, column=1, sticky=tk.EW, pady=4)
        pharm_box.columnconfigure(1, weight=1)
        b_ph = ttk.Button(pharm_box, text="Save Pharmacy Settings", command=self._save_pharm)
        b_ph.grid(row=len(pharm_fields), column=1, sticky=tk.E, pady=10)
        if not self.can_edit:
            b_ph.config(state=tk.DISABLED)

    def _build_yearend_tab(self) -> None:
        ttk.Label(
            self.yearend_tab,
            text="*Please take a verified backup before performing Year End procedure.",
            foreground="#8B0000",
            font=("Arial", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 8))

        self.fy_tree = ttk.Treeview(
            self.yearend_tab,
            columns=("company_code", "year_num", "yearword", "fromdate", "todate", "is_active"),
            show="headings",
            height=8,
        )
        for col, w in [("company_code", 100), ("year_num", 70), ("yearword", 220), ("fromdate", 120), ("todate", 120), ("is_active", 80)]:
            self.fy_tree.heading(col, text=col.upper())
            self.fy_tree.column(col, width=w)
        self.fy_tree.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        roll_box = ttk.LabelFrame(self.yearend_tab, text="Open New Fiscal Year (Year End Rollover)", padding=10)
        roll_box.pack(fill=tk.X)
        self.ye_code = tk.StringVar()
        self.ye_from = tk.StringVar(value="01/04/2027")
        self.ye_to = tk.StringVar(value="31/03/2028")
        ttk.Label(roll_box, text="New Company Code:").grid(row=0, column=0, sticky=tk.W, padx=6, pady=4)
        ttk.Entry(roll_box, textvariable=self.ye_code, width=16).grid(row=0, column=1, sticky=tk.W, padx=6, pady=4)
        ttk.Label(roll_box, text="New FY Start:").grid(row=0, column=2, sticky=tk.W, padx=6, pady=4)
        ttk.Entry(roll_box, textvariable=self.ye_from, width=16).grid(row=0, column=3, sticky=tk.W, padx=6, pady=4)
        ttk.Label(roll_box, text="New FY End:").grid(row=0, column=4, sticky=tk.W, padx=6, pady=4)
        ttk.Entry(roll_box, textvariable=self.ye_to, width=16).grid(row=0, column=5, sticky=tk.W, padx=6, pady=4)
        ye_btn = ttk.Button(roll_box, text="Run Year End Rollover", command=self._run_yearend)
        ye_btn.grid(row=0, column=6, padx=10)
        if not self.can_add:
            ye_btn.config(state=tk.DISABLED)

    def _load_all(self) -> None:
        try:
            comp_data = self.api.get_company_settings()
            sys_data = self.api.get_system_settings()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Load Error", str(exc), parent=self)
            return

        active = comp_data.get("active") or {}
        for k, var in self.comp_vars.items():
            var.set(str(active.get(k, "") or ""))

        hms = sys_data.get("hms") or {}
        for k, var in self.hms_vars.items():
            var.set(str(hms.get(k, "") or ""))

        pharm = sys_data.get("pharmacy") or {}
        for k, var in self.pharm_vars.items():
            var.set(str(pharm.get(k, "") or ""))

        for row in self.fy_tree.get_children():
            self.fy_tree.delete(row)
        for fy in comp_data.get("fiscal_years", []):
            self.fy_tree.insert(
                "",
                tk.END,
                values=(fy["company_code"], fy["year_num"], fy["yearword"], fy["fromdate"], fy["todate"], "Yes" if fy["is_active"] else "No"),
            )

    def _save_company(self) -> None:
        payload = {k: v.get().strip() for k, v in self.comp_vars.items()}
        try:
            self.api.update_company_settings(payload)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Save Error", str(exc), parent=self)
            return
        messagebox.showinfo("Success", "Company Profile Saved Successfully", parent=self)
        self._load_all()

    def _save_hms(self) -> None:
        try:
            payload = {
                "dateeditabel": int(self.hms_vars["dateeditabel"].get() or 1),
                "type": self.hms_vars["type"].get(),
                "medical_store": int(self.hms_vars["medical_store"].get() or 1),
                "medical_database": self.hms_vars["medical_database"].get().strip(),
                "casepaper_print": self.hms_vars["casepaper_print"].get(),
            }
            self.api.update_hms_settings(payload)
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Save Error", str(exc), parent=self)
            return
        messagebox.showinfo("Save", "Setting saved", parent=self)

    def _save_pharm(self) -> None:
        try:
            payload = {
                "billformat": self.pharm_vars["billformat"].get(),
                "stockadd": self.pharm_vars["stockadd"].get(),
                "stockdeduc": self.pharm_vars["stockdeduc"].get(),
                "billprinton": self.pharm_vars["billprinton"].get(),
                "challansize": self.pharm_vars["challansize"].get(),
                "roundoff": self.pharm_vars["roundoff"].get(),
                "printcopy": int(self.pharm_vars["printcopy"].get() or 1),
                "reminder": int(self.pharm_vars["reminder"].get() or 30),
            }
            self.api.update_pharm_settings(payload)
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Save Error", str(exc), parent=self)
            return
        messagebox.showinfo("Settings Saved", "Pharmacy settings updated.", parent=self)

    def _run_yearend(self) -> None:
        code = self.ye_code.get().strip()
        if not code:
            messagebox.showwarning("Warning", "Enter new company code", parent=self)
            return
        if not messagebox.askyesno("Confirm Year End", f"Open fiscal year '{self.ye_from.get()} - {self.ye_to.get()}' under code '{code}'?", parent=self):
            return
        try:
            self.api.perform_year_end(
                new_company_code=code,
                new_fromdate=self.ye_from.get().strip(),
                new_todate=self.ye_to.get().strip(),
            )
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Year End Failed", str(exc), parent=self)
            return
        messagebox.showinfo("Done", "Year End Procedure Completed", parent=self)
        self.ye_code.set("")
        self._load_all()

    def _build_utility_tab(self) -> None:
        cc_box = ttk.LabelFrame(self.utility_tab, text="Case Counter (w_case_counter)", padding=10)
        cc_box.pack(fill=tk.X, pady=(0, 12))
        self.cc_opd = tk.StringVar(value="0")
        self.cc_ind = tk.StringVar(value="0")
        self.cc_year = tk.StringVar(value="26-27")
        ttk.Label(cc_box, text="OPD Counter:").grid(row=0, column=0, padx=6, pady=4)
        ttk.Entry(cc_box, textvariable=self.cc_opd, width=10).grid(row=0, column=1, padx=6, pady=4)
        ttk.Label(cc_box, text="IPD Counter:").grid(row=0, column=2, padx=6, pady=4)
        ttk.Entry(cc_box, textvariable=self.cc_ind, width=10).grid(row=0, column=3, padx=6, pady=4)
        ttk.Label(cc_box, text="Year Suffix:").grid(row=0, column=4, padx=6, pady=4)
        ttk.Entry(cc_box, textvariable=self.cc_year, width=10).grid(row=0, column=5, padx=6, pady=4)
        ttk.Button(cc_box, text="Load", command=self._load_case_counter).grid(row=0, column=6, padx=6)
        b_cc = ttk.Button(cc_box, text="Save Counter", command=self._save_case_counter)
        b_cc.grid(row=0, column=7, padx=6)
        if not self.can_edit:
            b_cc.config(state=tk.DISABLED)

        rm_box = ttk.LabelFrame(self.utility_tab, text="Room Status Alter (w_wardroom_alter)", padding=10)
        rm_box.pack(fill=tk.X)
        self.rm_no = tk.StringVar()
        self.rm_flag = tk.StringVar(value="0")
        ttk.Label(rm_box, text="Room No:").grid(row=0, column=0, padx=6, pady=4)
        ttk.Entry(rm_box, textvariable=self.rm_no, width=16).grid(row=0, column=1, padx=6, pady=4)
        ttk.Label(rm_box, text="Flag (0=Empty, 1=Occupied):").grid(row=0, column=2, padx=6, pady=4)
        ttk.Combobox(rm_box, textvariable=self.rm_flag, values=["0", "1"], state="readonly", width=8).grid(row=0, column=3, padx=6, pady=4)
        b_rm = ttk.Button(rm_box, text="Update Room Status", command=self._alter_room_status)
        b_rm.grid(row=0, column=4, padx=8)
        if not self.can_edit:
            b_rm.config(state=tk.DISABLED)

    def _load_case_counter(self) -> None:
        try:
            cc = self.api.get_case_counter()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self.cc_opd.set(str(cc["opd"]))
        self.cc_ind.set(str(cc["ind"]))
        self.cc_year.set(str(cc["year"]))

    def _save_case_counter(self) -> None:
        try:
            self.api.update_case_counter(int(self.cc_opd.get() or 0), int(self.cc_ind.get() or 0), self.cc_year.get().strip())
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("SAVE", "Case counter updated", parent=self)

    def _alter_room_status(self) -> None:
        try:
            self.api.alter_room_status(self.rm_no.get().strip(), int(self.rm_flag.get() or 0))
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("Successful", "Your entry is saved Succesfully", parent=self)


class _MasterPanel(ttk.Frame):
    """Reusable list + form CRUD panel preserving PowerBuilder master window ergonomics."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        fields: List[Dict[str, Any]],
        columns: List[Tuple[str, str, int]],
        pk_field: str,
        loader: Callable[[], List[Dict[str, Any]]],
        saver: Callable[[Dict[str, Any]], Dict[str, Any]],
        deleter: Optional[Callable[[str], Any]],
        can_add: bool,
        can_edit: bool,
        can_delete: bool,
        hidden_fields: Optional[set[str]] = None,
    ) -> None:
        super().__init__(parent, padding=10)
        self.fields = fields
        self.columns = columns
        self.pk_field = pk_field
        self.loader = loader
        self.saver = saver
        self.deleter = deleter
        self.can_add = can_add
        self.can_edit = can_edit
        self.can_delete = can_delete
        self.hidden_fields = hidden_fields or set()
        self.records: List[Dict[str, Any]] = []
        self.current_pk: Optional[Any] = None
        self.current_rec: Optional[Dict[str, Any]] = None
        self.vars: Dict[str, tk.StringVar] = {}

        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        form_outer = ttk.Frame(paned, padding=8)
        list_outer = ttk.Frame(paned, padding=8)
        paned.add(form_outer, weight=1)
        paned.add(list_outer, weight=1)

        form_grid = ttk.Frame(form_outer)
        form_grid.pack(fill=tk.BOTH, expand=True)
        row_idx = 0
        for f in fields:
            name = f["name"]
            if name in self.hidden_fields:
                continue
            ttk.Label(form_grid, text=f["label"]).grid(row=row_idx, column=0, sticky=tk.W, pady=3, padx=(0, 8))
            var = tk.StringVar(value=str(f.get("default", "")))
            self.vars[name] = var
            choices = f.get("choices")
            if choices is not None:
                ttk.Combobox(form_grid, textvariable=var, values=choices, state="readonly", width=28).grid(
                    row=row_idx, column=1, sticky=tk.EW, pady=3
                )
            else:
                ent = ttk.Entry(form_grid, textvariable=var, width=30)
                if f.get("readonly"):
                    ent.config(state="readonly")
                ent.grid(row=row_idx, column=1, sticky=tk.EW, pady=3)
            row_idx += 1
        form_grid.columnconfigure(1, weight=1)

        btn_bar = ttk.Frame(form_outer)
        btn_bar.pack(fill=tk.X, pady=(10, 0))
        self.btn_reset = ttk.Button(btn_bar, text="&Reset", command=self.reset_form)
        self.btn_reset.pack(side=tk.LEFT)
        self.btn_save = ttk.Button(btn_bar, text="&Save", command=self.save_record)
        self.btn_save.pack(side=tk.RIGHT)
        if not (can_add or can_edit):
            self.btn_save.config(state=tk.DISABLED)
        if deleter is not None:
            self.btn_delete = ttk.Button(btn_bar, text="&Delete", command=self.delete_record)
            self.btn_delete.pack(side=tk.RIGHT, padx=(0, 8))
            if not can_delete:
                self.btn_delete.config(state=tk.DISABLED)

        search_row = ttk.Frame(list_outer)
        search_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(search_row, text="Search:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_args: self._render_tree())
        ttk.Entry(search_row, textvariable=self.search_var).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 6))
        ttk.Button(search_row, text="Refresh", command=self.refresh).pack(side=tk.RIGHT)

        self.tree = ttk.Treeview(list_outer, columns=[c[0] for c in columns], show="headings", height=16)
        for col_id, heading, width in columns:
            self.tree.heading(col_id, text=heading)
            self.tree.column(col_id, width=width)
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.refresh()

    def refresh(self) -> None:
        try:
            self.records = self.loader()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Load Failed", str(exc), parent=self)
            return
        self._render_tree()

    def _render_tree(self) -> None:
        q = self.search_var.get().strip().lower()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for idx, rec in enumerate(self.records):
            vals = [rec.get(c[0], "") for c in self.columns]
            if q and not any(q in str(v).lower() for v in vals):
                continue
            self.tree.insert("", tk.END, iid=str(idx), values=vals)

    def _on_select(self, _event: tk.Event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        rec = self.records[int(sel[0])]
        self.current_rec = rec
        self.current_pk = rec.get(self.pk_field)
        for f in self.fields:
            name = f["name"]
            if name in self.vars:
                val = rec.get(name, f.get("default", ""))
                self.vars[name].set("" if val is None else str(val))

    def reset_form(self) -> None:
        self.current_pk = None
        self.current_rec = None
        for f in self.fields:
            name = f["name"]
            if name in self.vars:
                self.vars[name].set(str(f.get("default", "")))
        for sel in self.tree.selection():
            self.tree.selection_remove(sel)

    def save_record(self) -> None:
        payload: Dict[str, Any] = {}
        for f in self.fields:
            name = f["name"]
            if name not in self.vars:
                continue
            raw = self.vars[name].get().strip()
            ftype = f.get("type", "str")
            if f.get("readonly"):
                if raw:
                    payload[name] = int(raw) if ftype == "int" else raw
                continue
            if ftype == "int":
                payload[name] = int(raw) if raw else 0
            elif ftype == "float":
                payload[name] = float(raw) if raw else 0.0
            else:
                payload[name] = raw
        if self.current_pk is not None and self.pk_field not in payload:
            payload[self.pk_field] = self.current_pk
        try:
            self.saver(payload)
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Validation / Save Error", str(exc), parent=self)
            return
        messagebox.showinfo("Successful", "Your entry is saved Succesfully", parent=self)
        self.reset_form()
        self.refresh()

    def delete_record(self) -> None:
        if self.current_pk is None or self.deleter is None:
            messagebox.showwarning("Warning", "Select Row you want to delete", parent=self)
            return
        if not messagebox.askyesno("Warning", "Do you really want to delete ?", parent=self):
            return
        try:
            del_key = str(self.current_pk)
            if self.current_rec and "mfg" in self.current_rec and "distributor" in self.current_rec and self.pk_field == "distributor":
                del_key = f"{self.current_rec['distributor']}::{self.current_rec['mfg']}"
            self.deleter(del_key)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)
            return
        self.reset_form()
        self.refresh()


class HmsMastersDialog(tk.Toplevel):
    """Unified HMS Master Catalog Console (Stay, Room, Dept, Doctor, Schedule, Charges, Package, TPA, etc.)."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Hospital Master Catalogs")
        self.geometry("1040x680")
        self.api = api
        can_add, can_edit, can_del = _can_write(session_data, "hms_master")

        outer = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        outer.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        nav = ttk.Frame(outer, width=210)
        self.content = ttk.Frame(outer)
        outer.add(nav, weight=0)
        outer.add(self.content, weight=1)

        self.sections = [
            ("stay-types", "Stay Type (w_room_master)"),
            ("rooms", "Room / Bed (w_wardroom_master)"),
            ("departments", "Department (w_department)"),
            ("doctors", "Doctor (w_consdoctromaster)"),
            ("doctor-schedules", "Doctor Schedule"),
            ("freeship", "Freeship (w_freeship_master)"),
            ("opdcharge", "OPD Charge (w_opdcharge_master)"),
            ("otmaster", "OT Master (w_ot_master)"),
            ("refer", "Refer Doctor (w_refer_master)"),
            ("chargehead", "IPD Charge Head"),
            ("chargesmaster", "IPD Charge Subhead"),
            ("staywise", "IPD Charge Staywise"),
            ("packages", "Package (w_package_entry)"),
            ("city", "City (w_city_master)"),
            ("occupation", "Occupation"),
            ("inscompany", "Insurance Company"),
            ("tpa", "TPA Master"),
            ("timemaster", "IPD Charge Time"),
        ]
        self.nav_list = tk.Listbox(nav, width=30)
        for _, title in self.sections:
            self.nav_list.insert(tk.END, title)
        self.nav_list.pack(fill=tk.BOTH, expand=True)
        self.nav_list.bind("<<ListboxSelect>>", lambda _e: self._open_selected(can_add, can_edit, can_del))
        self.nav_list.selection_set(0)
        self._open_selected(can_add, can_edit, can_del)

    def _clear_content(self) -> None:
        for w in self.content.winfo_children():
            w.destroy()

    def _open_selected(self, can_add: bool, can_edit: bool, can_del: bool) -> None:
        sel = self.nav_list.curselection()
        if not sel:
            return
        key = self.sections[sel[0]][0]
        self._clear_content()

        if key == "staywise":
            self._build_staywise_panel(can_add, can_edit)
            return
        if key == "timemaster":
            self._build_timemaster_panel(can_edit)
            return

        specs = {
            "stay-types": (
                "code",
                [
                    {"name": "code", "label": "Code:", "type": "int", "readonly": True},
                    {"name": "ward", "label": "Stay / Ward Name:"},
                    {"name": "charge", "label": "Default Charge:", "type": "float", "default": "0.00"},
                ],
                [("code", "CODE", 60), ("ward", "WARD", 180), ("charge", "CHARGE", 90)],
            ),
            "rooms": (
                "room",
                [
                    {"name": "room", "label": "Room No:"},
                    {"name": "ward", "label": "Stay Type Code:", "type": "int"},
                    {"name": "flag", "label": "Status (0=Empty,1=Occupied):", "type": "int", "choices": ["0", "1"], "default": "0"},
                ],
                [("room", "ROOM", 120), ("ward", "STAY CODE", 80), ("ward_name", "STAY TYPE", 130), ("flag", "OCC", 60)],
            ),
            "departments": (
                "no",
                [
                    {"name": "no", "label": "Dept No:", "type": "int", "readonly": True},
                    {"name": "department_name", "label": "Department Name:"},
                ],
                [("no", "NO", 60), ("department_name", "DEPARTMENT", 240)],
            ),
            "doctors": (
                "drno",
                [
                    {"name": "drno", "label": "Dr No:", "type": "int", "readonly": True},
                    {"name": "dr_name", "label": "Doctor Name:"},
                    {"name": "department_name", "label": "Department:"},
                    {"name": "speciality", "label": "Speciality:"},
                    {"name": "type", "label": "Type:", "choices": ["RMO", "Visting", "Other"], "default": "RMO"},
                    {"name": "casefee", "label": "New Case Fee:", "type": "float", "default": "0.00"},
                    {"name": "casefee_old", "label": "Old Case Fee:", "type": "float", "default": "0.00"},
                    {"name": "casefee_emergency", "label": "Emergency Fee:", "type": "float", "default": "0.00"},
                    {"name": "casefee_refer", "label": "Refer Fee:", "type": "float", "default": "0.00"},
                    {"name": "days", "label": "Validity Days:", "type": "int", "default": "0"},
                    {"name": "phone_no", "label": "Phone:"},
                    {"name": "city", "label": "City:"},
                    {"name": "active", "label": "Active (Y/N):", "choices": ["Y", "N"], "default": "Y"},
                ],
                [("drno", "DRNO", 60), ("dr_name", "DOCTOR", 170), ("department_name", "DEPT", 110), ("casefee", "FEE", 70), ("active", "ACT", 50)],
            ),
            "doctor-schedules": (
                "no",
                [
                    {"name": "drno", "label": "Doctor No:", "type": "int"},
                    {"name": "day", "label": "Day:", "choices": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], "default": "Monday"},
                    {"name": "from_time", "label": "Morning From:", "default": "09:00"},
                    {"name": "to_time", "label": "Morning To:", "default": "13:00"},
                    {"name": "patient", "label": "Morning Max Patients:", "type": "int", "default": "20"},
                    {"name": "from2", "label": "Evening From:", "default": ""},
                    {"name": "to2", "label": "Evening To:", "default": ""},
                    {"name": "patient2", "label": "Evening Max:", "type": "int", "default": "0"},
                    {"name": "na", "label": "Not Available (1/0):", "choices": ["0", "1"], "default": "0"},
                ],
                [("no", "NO", 50), ("dr_name", "DOCTOR", 140), ("day", "DAY", 90), ("from_time", "FROM", 70), ("to_time", "TO", 70), ("na", "NA", 40)],
            ),
            "freeship": (
                "code",
                [{"name": "code", "label": "Code:", "type": "int", "readonly": True}, {"name": "free", "label": "Freeship Head:"}],
                [("code", "CODE", 60), ("free", "FREESHIP", 240)],
            ),
            "opdcharge": (
                "code",
                [
                    {"name": "code", "label": "Code:", "type": "int", "readonly": True},
                    {"name": "charges", "label": "Charge Name:"},
                    {"name": "rate", "label": "Rate (INR):", "type": "float", "default": "0.00"},
                ],
                [("code", "CODE", 60), ("charges", "CHARGES", 190), ("rate", "RATE", 90)],
            ),
            "otmaster": (
                "no",
                [{"name": "no", "label": "OT No:", "type": "int", "readonly": True}, {"name": "name", "label": "OT Name:"}],
                [("no", "NO", 60), ("name", "OT NAME", 240)],
            ),
            "refer": (
                "no",
                [{"name": "no", "label": "No:", "type": "int", "readonly": True}, {"name": "name", "label": "Refer Doctor Name:"}],
                [("no", "NO", 60), ("name", "REFER DOCTOR", 240)],
            ),
            "chargehead": (
                "no",
                [
                    {"name": "no", "label": "Head No:", "type": "int", "readonly": True},
                    {"name": "head", "label": "Charge Head:"},
                    {"name": "prior", "label": "Priority:", "type": "int", "default": "1"},
                ],
                [("no", "NO", 60), ("head", "HEAD", 190), ("prior", "PRIORITY", 80)],
            ),
            "chargesmaster": (
                "code",
                [
                    {"name": "code", "label": "Code:", "type": "int", "readonly": True},
                    {"name": "head", "label": "Charge Head No:", "type": "int"},
                    {"name": "charges", "label": "Subhead Name:"},
                    {"name": "doctor", "label": "Doctor Linked (0/1):", "type": "int", "default": "0"},
                    {"name": "doc_share", "label": "Doctor Share (%):", "type": "float", "default": "0.00"},
                ],
                [("code", "CODE", 55), ("head_name", "HEAD", 130), ("charges", "SUBHEAD", 170), ("doc_share", "SHARE%", 70)],
            ),
            "packages": (
                "charges",
                [
                    {"name": "charges", "label": "Package Code:", "type": "int", "readonly": True},
                    {"name": "name", "label": "Package Name:"},
                    {"name": "rate", "label": "Package Rate:", "type": "float", "default": "0.00"},
                ],
                [("charges", "CODE", 60), ("name", "PACKAGE", 220), ("rate", "RATE", 90)],
            ),
            "city": ("city", [{"name": "city", "label": "City Name:"}], [("city", "CITY", 260)]),
            "occupation": ("occupation", [{"name": "occupation", "label": "Occupation:"}], [("occupation", "OCCUPATION", 260)]),
            "inscompany": (
                "code",
                [
                    {"name": "code", "label": "Code:", "type": "int", "readonly": True},
                    {"name": "name", "label": "Company Name:"},
                    {"name": "city", "label": "City:"},
                    {"name": "state", "label": "State:"},
                    {"name": "contactperson", "label": "Contact Person:"},
                    {"name": "contactno", "label": "Contact No:"},
                    {"name": "status", "label": "Status:", "choices": ["Active", "Inactive"], "default": "Active"},
                ],
                [("code", "CODE", 60), ("name", "INSURANCE CO", 200), ("status", "STATUS", 80)],
            ),
            "tpa": (
                "tpa_name",
                [
                    {"name": "tpa_name", "label": "TPA Name:"},
                    {"name": "address", "label": "Address:"},
                    {"name": "city", "label": "City:"},
                    {"name": "phone", "label": "Phone:"},
                    {"name": "contact_person", "label": "Contact Person:"},
                    {"name": "email", "label": "Email:"},
                    {"name": "status", "label": "Status (Y/N):", "choices": ["Y", "N"], "default": "Y"},
                ],
                [("tpa_name", "TPA NAME", 200), ("city", "CITY", 100), ("status", "ACT", 50)],
            ),
        }
        pk, fields, cols = specs[key]
        panel = _MasterPanel(
            self.content,
            fields=fields,
            columns=cols,
            pk_field=pk,
            loader=lambda k=key: self.api.list_hms_master(k),
            saver=lambda payload, k=key: self.api.save_hms_master(k, payload),
            deleter=lambda rec_key, k=key: self.api.delete_hms_master(k, rec_key),
            can_add=can_add,
            can_edit=can_edit,
            can_delete=can_del,
        )
        panel.pack(fill=tk.BOTH, expand=True)

    def _build_staywise_panel(self, can_add: bool, can_edit: bool) -> None:
        box = ttk.Frame(self.content, padding=12)
        box.pack(fill=tk.BOTH, expand=True)
        top = ttk.Frame(box)
        top.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(top, text="Stay Type Code:").pack(side=tk.LEFT)
        st_var = tk.StringVar(value="1")
        ttk.Entry(top, textvariable=st_var, width=8).pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Insurance Code (0=Cash):").pack(side=tk.LEFT)
        ins_var = tk.StringVar(value="0")
        ttk.Entry(top, textvariable=ins_var, width=8).pack(side=tk.LEFT, padx=6)

        tree = ttk.Treeview(box, columns=("head", "charges", "head_name", "charge_name", "rate"), show="headings")
        for col, lbl, w in [("head", "HD", 50), ("charges", "CD", 50), ("head_name", "HEAD", 150), ("charge_name", "SUBHEAD", 200), ("rate", "RATE", 90)]:
            tree.heading(col, text=lbl)
            tree.column(col, width=w)
        tree.pack(fill=tk.BOTH, expand=True)

        def _load() -> None:
            for r in tree.get_children():
                tree.delete(r)
            try:
                rows = self.api.list_staywise_charges(int(st_var.get() or 1), int(ins_var.get() or 0))
            except (ValueError, ApiError, ServerUnreachableError) as exc:
                messagebox.showerror("Error", str(exc), parent=self)
                return
            for row in rows:
                tree.insert("", tk.END, values=(row["head"], row["charges"], row["head_name"], row["charge_name"], row["rate"]))

        def _generate() -> None:
            try:
                res = self.api.generate_staywise_charges(int(st_var.get() or 1), int(ins_var.get() or 0))
            except (ValueError, ApiError, ServerUnreachableError) as exc:
                messagebox.showerror("Generate", str(exc), parent=self)
                return
            messagebox.showinfo("Generated", f"Generated {res['generated']} charge rows.", parent=self)
            _load()

        ttk.Button(top, text="Load", command=_load).pack(side=tk.LEFT, padx=6)
        gen_btn = ttk.Button(top, text="&Generate", command=_generate)
        gen_btn.pack(side=tk.LEFT)
        if not (can_add or can_edit):
            gen_btn.config(state=tk.DISABLED)

    def _build_timemaster_panel(self, can_edit: bool) -> None:
        box = ttk.Frame(self.content, padding=16)
        box.pack(fill=tk.BOTH, expand=True)
        ht = tk.StringVar(value="12:00:00")
        ft = tk.StringVar(value="24:00:00")
        try:
            cur = self.api.get_timemaster()
            ht.set(cur.get("halftime", "12:00:00"))
            ft.set(cur.get("fulltime", "24:00:00"))
        except (ApiError, ServerUnreachableError):
            pass
        ttk.Label(box, text="Half Day Cutoff Time (HH:MM:SS):").grid(row=0, column=0, sticky=tk.W, pady=6)
        ttk.Entry(box, textvariable=ht, width=20).grid(row=0, column=1, sticky=tk.W, pady=6)
        ttk.Label(box, text="Full Day Cutoff Time (HH:MM:SS):").grid(row=1, column=0, sticky=tk.W, pady=6)
        ttk.Entry(box, textvariable=ft, width=20).grid(row=1, column=1, sticky=tk.W, pady=6)

        def _save() -> None:
            try:
                self.api.update_timemaster(ht.get(), ft.get())
            except (ApiError, ServerUnreachableError) as exc:
                messagebox.showerror("Error", str(exc), parent=self)
                return
            messagebox.showinfo("Save", "Time saved", parent=self)

        b = ttk.Button(box, text="&Save", command=_save)
        b.grid(row=2, column=1, sticky=tk.E, pady=10)
        if not can_edit:
            b.config(state=tk.DISABLED)


class PharmacyMastersDialog(tk.Toplevel):
    """Unified Pharmacy Master Catalog Console (Item Master, Generic, Unit, Group, MFG, Distributor, Ledger)."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Pharmacy Master Catalogs")
        self.geometry("1080x700")
        self.api = api
        self.role = session_data["user"]["role"]
        can_add, can_edit, can_del = _can_write(session_data, "pharm_master")

        outer = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        outer.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        nav = ttk.Frame(outer, width=220)
        self.content = ttk.Frame(outer)
        outer.add(nav, weight=0)
        outer.add(self.content, weight=1)

        self.sections = [
            ("items", "Item Master (w_item_master_entry)"),
            ("generics", "Generic Master"),
            ("units", "Unit Master"),
            ("itemgroups", "Item Groups"),
            ("mfg", "MFG / Chapterhead"),
            ("locations", "Location Master"),
            ("distributors", "Distributor Master"),
            ("mfg-distributors", "Distributor - MFG"),
            ("salesmen", "Doctor / Salesman"),
            ("subgroups", "Ledger Groups (Subgroup)"),
            ("ledgers", "Ledger Master (w_ledger_entry)"),
            ("freeship-heads", "Freeship Heads"),
            ("narrations", "Narrations"),
            ("billterms", "Bill Terms"),
        ]
        self.nav_list = tk.Listbox(nav, width=30)
        for _, title in self.sections:
            self.nav_list.insert(tk.END, title)
        self.nav_list.pack(fill=tk.BOTH, expand=True)
        self.nav_list.bind("<<ListboxSelect>>", lambda _e: self._open_selected(can_add, can_edit, can_del))
        self.nav_list.selection_set(0)
        self._open_selected(can_add, can_edit, can_del)

    def _open_selected(self, can_add: bool, can_edit: bool, can_del: bool) -> None:
        sel = self.nav_list.curselection()
        if not sel:
            return
        for w in self.content.winfo_children():
            w.destroy()
        key = self.sections[sel[0]][0]

        hidden = {"purch_rate", "value", "closingamount"} if self.role == "Pharmacy Cashier" else set()
        if key == "ledgers":
            try:
                acc_groups = [g["name"] for g in self.api.list_pharm_master("accounting-groups")]
            except (ApiError, ServerUnreachableError):
                acc_groups = ["SUNDRY DEBTORS", "SUNDRY CREDITORS", "CASH IN HAND", "BANK ACCOUNTS", "SALES ACCOUNT", "PURCHASE ACCOUNT"]
            fields = [
                {"name": "acc_code", "label": "Account Code:", "type": "int", "readonly": True},
                {"name": "name", "label": "Ledger Name:"},
                {"name": "group_name", "label": "Group:", "choices": acc_groups, "default": "SUNDRY DEBTORS"},
                {"name": "subgroup", "label": "Subgroup:"},
                {"name": "taxtype", "label": "Tax Type:", "choices": ["", "TL", "TI", "RL", "RI", "BS"], "default": "TL"},
                {"name": "tin_no1", "label": "GSTIN (15-char):"},
                {"name": "pan_bi", "label": "PAN:"},
                {"name": "address1", "label": "Address 1:"},
                {"name": "city", "label": "City:", "default": "."},
                {"name": "state", "label": "State:"},
                {"name": "phone_m", "label": "Mobile:"},
                {"name": "openingbal", "label": "Opening Bal:", "type": "float", "default": "0.00"},
                {"name": "drcr", "label": "Dr/Cr:", "choices": ["", "DR", "CR"], "default": ""},
                {"name": "credit_days", "label": "Credit Days:", "type": "int", "default": "0"},
                {"name": "credit_limit", "label": "Credit Limit:", "type": "float", "default": "0.00"},
                {"name": "salesuffix", "label": "Sale Suffix:"},
            ]
            cols = [("acc_code", "CODE", 55), ("name", "LEDGER NAME", 170), ("group_name", "GROUP", 130), ("tin_no1", "GSTIN", 120), ("openingbal", "OP BAL", 80)]
            _MasterPanel(
                self.content,
                fields=fields,
                columns=cols,
                pk_field="acc_code",
                loader=lambda: self.api.list_pharm_master("ledgers"),
                saver=lambda p: self.api.save_pharm_master("ledgers", p),
                deleter=lambda k: self.api.delete_pharm_master("ledgers", k),
                can_add=can_add,
                can_edit=can_edit,
                can_delete=can_del,
            ).pack(fill=tk.BOTH, expand=True)
            return

        if key == "items":
            fields = [
                {"name": "no", "label": "Item Code:", "type": "int", "readonly": True},
                {"name": "item_name", "label": "Item Name:"},
                {"name": "mfg", "label": "MFG:"},
                {"name": "customer", "label": "Generic:", "default": "."},
                {"name": "packing", "label": "Unit / Packing:"},
                {"name": "type", "label": "Type:", "choices": ["ETHICAL", "GENERIC"], "default": "ETHICAL"},
                {"name": "category", "label": "Category:", "choices": ["STOCK", "NON STOCK"], "default": "STOCK"},
                {"name": "loose", "label": "Loose (Y/N):", "choices": ["N", "Y"], "default": "N"},
                {"name": "hsn_no", "label": "HSN Code:"},
                {"name": "itemgroup", "label": "Item Group No:", "type": "int", "default": "0"},
                {"name": "opnqty", "label": "Opening Qty (3 dec):", "type": "float", "default": "0.000"},
                {"name": "purch_rate", "label": "Purchase Rate (2 dec):", "type": "float", "default": "0.00"},
                {"name": "rate", "label": "Sale Rate (2 dec):", "type": "float", "default": "0.00"},
                {"name": "mrp", "label": "MRP (2 dec):", "type": "float", "default": "0.00"},
                {"name": "taxrate", "label": "GST %:", "type": "float", "default": "0.00"},
                {"name": "mini", "label": "Min Level:", "type": "float", "default": "0.00"},
                {"name": "maxi", "label": "Max Level:", "type": "float", "default": "0.00"},
                {"name": "store_temp", "label": "Storage Temp / Rack:"},
            ]
            cols = [("no", "NO", 50), ("item_name", "ITEM NAME", 180), ("mfg", "MFG", 100), ("hsn_no", "HSN", 75), ("rate", "RATE", 70), ("mrp", "MRP", 70)]
            _MasterPanel(
                self.content,
                fields=fields,
                columns=cols,
                pk_field="no",
                loader=lambda: self.api.list_pharm_master("items"),
                saver=lambda p: self.api.save_pharm_master("items", p),
                deleter=lambda k: self.api.delete_pharm_master("items", k),
                can_add=can_add,
                can_edit=can_edit,
                can_delete=can_del,
                hidden_fields=hidden,
            ).pack(fill=tk.BOTH, expand=True)
            return

        specs = {
            "generics": ("code", [{"name": "code", "label": "Code:", "type": "int", "readonly": True}, {"name": "name", "label": "Generic Name:"}], [("code", "CODE", 60), ("name", "GENERIC", 260)]),
            "units": ("unit", [{"name": "unit", "label": "Unit Name:"}], [("unit", "UNIT", 260)]),
            "itemgroups": ("no", [{"name": "no", "label": "No:", "type": "int", "readonly": True}, {"name": "name", "label": "Group Name:"}], [("no", "NO", 60), ("name", "GROUP NAME", 240)]),
            "mfg": ("no", [{"name": "no", "label": "No:", "type": "int", "readonly": True}, {"name": "name", "label": "MFG Name:"}], [("no", "NO", 60), ("name", "MFG", 240)]),
            "locations": ("location", [{"name": "location", "label": "Location Code:"}], [("location", "LOCATION", 240)]),
            "distributors": ("no", [{"name": "no", "label": "No:", "type": "int", "readonly": True}, {"name": "name", "label": "Distributor Name:"}], [("no", "NO", 60), ("name", "DISTRIBUTOR", 240)]),
            "mfg-distributors": ("distributor", [{"name": "distributor", "label": "Distributor No:", "type": "int"}, {"name": "mfg", "label": "MFG Name:"}], [("distributor", "DIST NO", 70), ("distributor_name", "DISTRIBUTOR", 150), ("mfg", "MFG", 150)]),
            "salesmen": (
                "salesman",
                [
                    {"name": "salesman", "label": "Doctor / Salesman:"},
                    {"name": "address", "label": "Address:"},
                    {"name": "city", "label": "City:"},
                    {"name": "contact", "label": "Contact:"},
                    {"name": "mobile", "label": "Mobile:"},
                ],
                [("salesman", "DOCTOR / SALESMAN", 190), ("city", "CITY", 100), ("mobile", "MOBILE", 100)],
            ),
            "subgroups": ("subgroup", [{"name": "subgroup", "label": "Ledger Group:"}], [("subgroup", "SUBGROUP", 240)]),
            "freeship-heads": ("routmaster", [{"name": "routmaster", "label": "Freeship Head:"}], [("routmaster", "FREESHIP HEAD", 240)]),
            "narrations": ("narrration", [{"name": "narrration", "label": "Narration:"}], [("narrration", "NARRATION", 280)]),
            "billterms": ("company", [{"name": "terms", "label": "Sales Bill Terms:"}, {"name": "poterms", "label": "PO Terms:"}], [("company", "COMP", 60), ("terms", "TERMS", 190), ("poterms", "PO TERMS", 190)]),
        }
        pk, fields, cols = specs[key]
        deleter = None if key == "billterms" else (lambda rec_key, k=key: self.api.delete_pharm_master(k, rec_key))
        _MasterPanel(
            self.content,
            fields=fields,
            columns=cols,
            pk_field=pk,
            loader=lambda k=key: self.api.list_pharm_master(k),
            saver=lambda p, k=key: self.api.save_pharm_master(k, p),
            deleter=deleter,
            can_add=can_add,
            can_edit=can_edit,
            can_delete=can_del,
        ).pack(fill=tk.BOTH, expand=True)
