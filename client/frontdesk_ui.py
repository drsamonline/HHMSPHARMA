"""Pure-UI Desktop Dialogs for Slice 2: Appointments, OPD/IPD Registration, Primary Investigation, Room Transfer & Tokens."""

import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError
from client.masters_ui import _can_write


class FrontDeskDialog(tk.Toplevel):
    """Unified HMS Front Desk Console (w_appointment, w_opd_simple_reg, w_opd_new, w_indoor_reg, w_transfer_entry, w_token_list_call/display)."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Patient Registration & Front Desk (HMS Case)")
        self.geometry("1160x740")
        self.api = api
        self.can_add, self.can_edit, self.can_del = _can_write(session_data, "hms_case")

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.tab_appt = ttk.Frame(nb, padding=10)
        self.tab_opd = ttk.Frame(nb, padding=10)
        self.tab_inv = ttk.Frame(nb, padding=10)
        self.tab_ipd = ttk.Frame(nb, padding=10)
        self.tab_transfer = ttk.Frame(nb, padding=10)
        self.tab_token = ttk.Frame(nb, padding=10)
        self.tab_find = ttk.Frame(nb, padding=10)

        nb.add(self.tab_appt, text="Appointment")
        nb.add(self.tab_opd, text="OPD Registration (F1)")
        nb.add(self.tab_inv, text="Primary Investigation")
        nb.add(self.tab_ipd, text="IPD Registration")
        nb.add(self.tab_transfer, text="Room Transfer")
        nb.add(self.tab_token, text="OPD Token Call & Display")
        nb.add(self.tab_find, text="Find OPD / IPD")

        self._build_appointments_tab()
        self._build_opd_tab()
        self._build_investigation_tab()
        self._build_ipd_tab()
        self._build_transfer_tab()
        self._build_token_tab()
        self._build_find_tab()

    # ------------------------------------------------------------------
    # Tab 1: Appointment (w_appointment.srw)
    # ------------------------------------------------------------------
    def _build_appointments_tab(self) -> None:
        paned = ttk.PanedWindow(self.tab_appt, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)
        left = ttk.Frame(paned, padding=8)
        right = ttk.Frame(paned, padding=8)
        paned.add(left, weight=1)
        paned.add(right, weight=1)

        today = datetime.now().strftime("%d/%m/%Y")
        self.ap_no: Optional[int] = None
        self.ap_vars = {
            "app_date": tk.StringVar(value=today),
            "app_time": tk.StringVar(value="10:00"),
            "doctor": tk.StringVar(value="1"),
            "casetype": tk.StringVar(value="New"),
            "caseno": tk.StringVar(),
            "name": tk.StringVar(),
            "mobile": tk.StringVar(),
            "remark": tk.StringVar(),
        }
        rows = [
            ("Appointment Date (dd/MM/yyyy):", "app_date", None),
            ("Time (HH:MM):", "app_time", None),
            ("Doctor No:", "doctor", None),
            ("Case Type:", "casetype", ["New", "Old"]),
            ("Existing Case No (if Old):", "caseno", None),
            ("Patient Name:", "name", None),
            ("Mobile:", "mobile", None),
            ("Remark:", "remark", None),
        ]
        for idx, (lbl, k, ch) in enumerate(rows):
            ttk.Label(left, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=4)
            if ch:
                ttk.Combobox(left, textvariable=self.ap_vars[k], values=ch, state="readonly").grid(row=idx, column=1, sticky=tk.EW, pady=4)
            else:
                ttk.Entry(left, textvariable=self.ap_vars[k], width=28).grid(row=idx, column=1, sticky=tk.EW, pady=4)
        left.columnconfigure(1, weight=1)

        btns = ttk.Frame(left)
        btns.grid(row=len(rows), column=0, columnspan=2, sticky=tk.EW, pady=10)
        ttk.Button(btns, text="&Reset", command=self._reset_appt).pack(side=tk.LEFT)
        b_save = ttk.Button(btns, text="&Save", command=self._save_appt)
        b_save.pack(side=tk.RIGHT)
        b_del = ttk.Button(btns, text="&Delete", command=self._del_appt)
        b_del.pack(side=tk.RIGHT, padx=(0, 8))
        if not (self.can_add or self.can_edit):
            b_save.config(state=tk.DISABLED)
        if not self.can_del:
            b_del.config(state=tk.DISABLED)

        self.ap_tree = ttk.Treeview(right, columns=("no", "date", "time", "doctor", "name", "mobile", "type"), show="headings")
        for c, w in [("no", 45), ("date", 85), ("time", 60), ("doctor", 120), ("name", 140), ("mobile", 95), ("type", 50)]:
            self.ap_tree.heading(c, text=c.upper())
            self.ap_tree.column(c, width=w)
        self.ap_tree.pack(fill=tk.BOTH, expand=True)
        self.ap_tree.bind("<<TreeviewSelect>>", self._select_appt)
        ttk.Button(right, text="Refresh", command=self._load_appts).pack(anchor=tk.E, pady=(6, 0))
        self._load_appts()

    def _load_appts(self) -> None:
        for r in self.ap_tree.get_children():
            self.ap_tree.delete(r)
        try:
            self.ap_rows = self.api.list_appointments()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        for idx, a in enumerate(self.ap_rows):
            self.ap_tree.insert("", tk.END, iid=str(idx), values=(a["no"], a["app_date"], a["app_time"], a["doctor_name"], a["name"], a["mobile"], a["casetype"]))

    def _select_appt(self, _e: tk.Event) -> None:
        sel = self.ap_tree.selection()
        if not sel:
            return
        a = self.ap_rows[int(sel[0])]
        self.ap_no = a["no"]
        for k, var in self.ap_vars.items():
            var.set(str(a.get(k, "") or ""))

    def _reset_appt(self) -> None:
        self.ap_no = None
        for k in ("caseno", "name", "mobile", "remark"):
            self.ap_vars[k].set("")

    def _save_appt(self) -> None:
        payload: Dict[str, Any] = {k: v.get().strip() for k, v in self.ap_vars.items()}
        payload["doctor"] = int(payload["doctor"] or 0)
        if self.ap_no is not None:
            payload["no"] = self.ap_no
        try:
            self.api.save_appointment(payload)
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Warning", str(exc), parent=self)
            return
        messagebox.showinfo("SAVE", "Record Saved!", parent=self)
        self._reset_appt()
        self._load_appts()

    def _del_appt(self) -> None:
        if self.ap_no is None:
            return
        if not messagebox.askyesno("Warning", "Do you really want to delete ?", parent=self):
            return
        try:
            self.api.delete_appointment(self.ap_no)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._reset_appt()
        self._load_appts()

    # ------------------------------------------------------------------
    # Tab 2: OPD Registration (w_opd_simple_reg.srw)
    # ------------------------------------------------------------------
    def _build_opd_tab(self) -> None:
        paned = ttk.PanedWindow(self.tab_opd, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)
        left = ttk.Frame(paned, padding=8)
        right = ttk.Frame(paned, padding=8)
        paned.add(left, weight=1)
        paned.add(right, weight=1)

        today = datetime.now().strftime("%d/%m/%Y")
        self.opd_no: Optional[int] = None
        self.opd_vars = {
            "reg_date": tk.StringVar(value=today),
            "casetype": tk.StringVar(value="New"),
            "caseno2": tk.StringVar(),
            "cons_doctor": tk.StringVar(value="1"),
            "name": tk.StringVar(),
            "gender": tk.StringVar(value="Male"),
            "age": tk.StringVar(),
            "agetype": tk.StringVar(value="Years"),
            "phone": tk.StringVar(),
            "city": tk.StringVar(value="."),
            "address": tk.StringVar(),
            "less": tk.StringVar(value="0.00"),
            "pay_mode": tk.StringVar(value="Cash"),
            "mlc": tk.StringVar(value="N"),
            "referby_dr": tk.StringVar(),
        }
        rows = [
            ("Date (dd/MM/yyyy):", "reg_date", None),
            ("Case Type:", "casetype", ["New", "Old", "Emr", "Ren"]),
            ("OPD Case No (auto on New):", "caseno2", None),
            ("Doctor No:", "cons_doctor", None),
            ("Patient Name:", "name", None),
            ("Gender:", "gender", ["Male", "Female"]),
            ("Age:", "age", None),
            ("Age Unit:", "agetype", ["Years", "Months", "Days"]),
            ("Phone:", "phone", None),
            ("City:", "city", None),
            ("Address:", "address", None),
            ("Freeship Less (INR):", "less", None),
            ("Pay Mode:", "pay_mode", ["Cash", "Card", "UPI", "Credit"]),
            ("MLC (Y/N):", "mlc", ["N", "Y"]),
            ("Refer By Doctor:", "referby_dr", None),
        ]
        for idx, (lbl, k, ch) in enumerate(rows):
            ttk.Label(left, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=2)
            if ch:
                ttk.Combobox(left, textvariable=self.opd_vars[k], values=ch, state="readonly").grid(row=idx, column=1, sticky=tk.EW, pady=2)
            else:
                ttk.Entry(left, textvariable=self.opd_vars[k], width=28).grid(row=idx, column=1, sticky=tk.EW, pady=2)
        left.columnconfigure(1, weight=1)

        btns = ttk.Frame(left)
        btns.grid(row=len(rows), column=0, columnspan=2, sticky=tk.EW, pady=8)
        ttk.Button(btns, text="Lookup Old", command=self._lookup_old_opd).pack(side=tk.LEFT)
        ttk.Button(btns, text="&Reset", command=self._reset_opd).pack(side=tk.LEFT, padx=6)
        b_save = ttk.Button(btns, text="&Save OPD", command=self._save_opd)
        b_save.pack(side=tk.RIGHT)
        b_del = ttk.Button(btns, text="&Delete", command=self._del_opd)
        b_del.pack(side=tk.RIGHT, padx=(0, 8))
        if not (self.can_add or self.can_edit):
            b_save.config(state=tk.DISABLED)
        if not self.can_del:
            b_del.config(state=tk.DISABLED)

        self.opd_tree = ttk.Treeview(right, columns=("caseno2", "visitno", "token", "name", "type", "fee", "attend"), show="headings")
        for c, w in [("caseno2", 80), ("visitno", 45), ("token", 50), ("name", 150), ("type", 45), ("fee", 65), ("attend", 55)]:
            self.opd_tree.heading(c, text=c.upper())
            self.opd_tree.column(c, width=w)
        self.opd_tree.pack(fill=tk.BOTH, expand=True)
        self.opd_tree.bind("<<TreeviewSelect>>", self._select_opd)
        ttk.Button(right, text="Refresh", command=self._load_opd).pack(anchor=tk.E, pady=(6, 0))
        self._load_opd()

    def _load_opd(self) -> None:
        for r in self.opd_tree.get_children():
            self.opd_tree.delete(r)
        try:
            self.opd_rows = self.api.list_opd_cases()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        for idx, c in enumerate(self.opd_rows):
            self.opd_tree.insert("", tk.END, iid=str(idx), values=(c["caseno2"], c["visitno"], c["tokenno"], c["name"], c["casetype"], c["casefee"], c["attend"]))

    def _select_opd(self, _e: tk.Event) -> None:
        sel = self.opd_tree.selection()
        if not sel:
            return
        c = self.opd_rows[int(sel[0])]
        self.opd_no = c["no"]
        for k, var in self.opd_vars.items():
            var.set(str(c.get(k, "") or ""))

    def _lookup_old_opd(self) -> None:
        cno = self.opd_vars["caseno2"].get().strip()
        if not cno:
            return
        try:
            res = self.api.lookup_opd_case(cno)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showwarning("Lookup", str(exc), parent=self)
            return
        latest = res["latest"]
        self.opd_no = None
        for k in ("name", "gender", "age", "agetype", "phone", "city", "address"):
            self.opd_vars[k].set(str(latest.get(k, "") or ""))
        self.opd_vars["casetype"].set("Old")

    def _reset_opd(self) -> None:
        self.opd_no = None
        for k in ("caseno2", "name", "age", "phone", "address", "referby_dr"):
            self.opd_vars[k].set("")
        self.opd_vars["casetype"].set("New")
        self.opd_vars["less"].set("0.00")

    def _save_opd(self) -> None:
        payload: Dict[str, Any] = {k: v.get().strip() for k, v in self.opd_vars.items()}
        payload["cons_doctor"] = int(payload["cons_doctor"] or 0)
        payload["less"] = float(payload["less"] or 0.0)
        if self.opd_no is not None:
            payload["no"] = self.opd_no
        try:
            saved = self.api.save_opd_case(payload)
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Warning", str(exc), parent=self)
            return
        messagebox.showinfo("Saved", f"OPD Case {saved['caseno2']} (Visit {saved['visitno']}, Token #{saved['tokenno']}) saved.", parent=self)
        self._reset_opd()
        self._load_opd()

    def _del_opd(self) -> None:
        cno = self.opd_vars["caseno2"].get().strip()
        if not cno:
            messagebox.showwarning("Warning", "Select proper OPD case no", parent=self)
            return
        if not messagebox.askyesno("Warning", "Do you really want to delete ?", parent=self):
            return
        try:
            self.api.delete_opd_case(cno)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._reset_opd()
        self._load_opd()

    # ------------------------------------------------------------------
    # Tab 3: Primary Investigation (w_opd_new.srw)
    # ------------------------------------------------------------------
    def _build_investigation_tab(self) -> None:
        top = ttk.Frame(self.tab_inv)
        top.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(top, text="OPD Case No:").pack(side=tk.LEFT)
        self.inv_case = tk.StringVar()
        ttk.Entry(top, textvariable=self.inv_case, width=14).pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Visit No:").pack(side=tk.LEFT)
        self.inv_visit = tk.StringVar(value="1")
        ttk.Entry(top, textvariable=self.inv_visit, width=6).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Load", command=self._load_inv).pack(side=tk.LEFT)

        body = ttk.Frame(self.tab_inv)
        body.pack(fill=tk.BOTH, expand=True)
        ttk.Label(body, text="Parameter Code:").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.inv_pcode = tk.StringVar(value="1")
        ttk.Entry(body, textvariable=self.inv_pcode, width=10).grid(row=0, column=1, sticky=tk.W, pady=4)
        ttk.Label(body, text="Value:").grid(row=0, column=2, sticky=tk.W, pady=4, padx=(12, 0))
        self.inv_pval = tk.StringVar()
        ttk.Entry(body, textvariable=self.inv_pval, width=25).grid(row=0, column=3, sticky=tk.W, pady=4)
        ttk.Label(body, text="Drug Reactions (comma-separated):").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.inv_react = tk.StringVar()
        ttk.Entry(body, textvariable=self.inv_react, width=48).grid(row=1, column=1, columnspan=3, sticky=tk.EW, pady=4)

        b_save = ttk.Button(body, text="Save Primary Investigation", command=self._save_inv)
        b_save.grid(row=2, column=3, sticky=tk.E, pady=8)
        if not (self.can_add or self.can_edit):
            b_save.config(state=tk.DISABLED)

        self.inv_tree = ttk.Treeview(self.tab_inv, columns=("parameter", "name", "value"), show="headings", height=12)
        for c, w in [("parameter", 90), ("name", 200), ("value", 240)]:
            self.inv_tree.heading(c, text=c.upper())
            self.inv_tree.column(c, width=w)
        self.inv_tree.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

    def _load_inv(self) -> None:
        for r in self.inv_tree.get_children():
            self.inv_tree.delete(r)
        try:
            res = self.api.get_primary_investigation(self.inv_case.get().strip(), int(self.inv_visit.get() or 1))
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self.inv_react.set(", ".join(res.get("reactions", [])))
        for p in res.get("parameters", []):
            self.inv_tree.insert("", tk.END, values=(p["parameter"], p.get("parameter_name", ""), p["value"]))

    def _save_inv(self) -> None:
        reactions = [x.strip() for x in self.inv_react.get().split(",") if x.strip()]
        params = []
        if self.inv_pcode.get().strip() and self.inv_pval.get().strip():
            params.append({"parameter": int(self.inv_pcode.get()), "value": self.inv_pval.get().strip()})
        try:
            self.api.save_primary_investigation(
                self.inv_case.get().strip(),
                int(self.inv_visit.get() or 1),
                params,
                reactions,
            )
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("Successful", "Your entry is saved Succesfully", parent=self)
        self._load_inv()

    # ------------------------------------------------------------------
    # Tab 4: IPD Registration (w_indoor_reg.srw)
    # ------------------------------------------------------------------
    def _build_ipd_tab(self) -> None:
        paned = ttk.PanedWindow(self.tab_ipd, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)
        left = ttk.Frame(paned, padding=8)
        right = ttk.Frame(paned, padding=8)
        paned.add(left, weight=1)
        paned.add(right, weight=1)

        today = datetime.now().strftime("%d/%m/%Y")
        self.ipd_vars = {
            "ipdno2": tk.StringVar(),
            "caseno2": tk.StringVar(),
            "name": tk.StringVar(),
            "admission_date": tk.StringVar(value=today),
            "stay_type": tk.StringVar(value="1"),
            "room": tk.StringVar(),
            "cons_doctor": tk.StringVar(value="1"),
            "gender": tk.StringVar(value="Male"),
            "age": tk.StringVar(),
            "phone": tk.StringVar(),
            "city": tk.StringVar(),
            "reason": tk.StringVar(),
            "type": tk.StringVar(value="Normal"),
        }
        rows = [
            ("IPD No (auto on New):", "ipdno2", None),
            ("Linked OPD Case No:", "caseno2", None),
            ("Patient Name:", "name", None),
            ("Admit Date (dd/MM/yyyy):", "admission_date", None),
            ("Stay Type Code:", "stay_type", None),
            ("Room No:", "room", None),
            ("Doctor No:", "cons_doctor", None),
            ("Gender:", "gender", ["Male", "Female"]),
            ("Age:", "age", None),
            ("Phone:", "phone", None),
            ("City:", "city", None),
            ("Admission Reason:", "reason", None),
            ("IPD Type:", "type", ["Normal", "Emergency", "Package"]),
        ]
        for idx, (lbl, k, ch) in enumerate(rows):
            ttk.Label(left, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=2)
            if ch:
                ttk.Combobox(left, textvariable=self.ipd_vars[k], values=ch, state="readonly").grid(row=idx, column=1, sticky=tk.EW, pady=2)
            else:
                ent = ttk.Entry(left, textvariable=self.ipd_vars[k], width=28)
                if k == "ipdno2":
                    ent.config(state="readonly")
                ent.grid(row=idx, column=1, sticky=tk.EW, pady=2)
        left.columnconfigure(1, weight=1)

        btns = ttk.Frame(left)
        btns.grid(row=len(rows), column=0, columnspan=2, sticky=tk.EW, pady=8)
        ttk.Button(btns, text="&Reset", command=self._reset_ipd).pack(side=tk.LEFT)
        b_save = ttk.Button(btns, text="&Save IPD", command=self._save_ipd)
        b_save.pack(side=tk.RIGHT)
        b_del = ttk.Button(btns, text="&Delete", command=self._del_ipd)
        b_del.pack(side=tk.RIGHT, padx=(0, 8))
        if not (self.can_add or self.can_edit):
            b_save.config(state=tk.DISABLED)
        if not self.can_del:
            b_del.config(state=tk.DISABLED)

        self.ipd_tree = ttk.Treeview(right, columns=("ipdno2", "name", "stay", "room", "admit", "dis"), show="headings")
        for c, w in [("ipdno2", 80), ("name", 160), ("stay", 90), ("room", 75), ("admit", 85), ("dis", 85)]:
            self.ipd_tree.heading(c, text=c.upper())
            self.ipd_tree.column(c, width=w)
        self.ipd_tree.pack(fill=tk.BOTH, expand=True)
        self.ipd_tree.bind("<<TreeviewSelect>>", self._select_ipd)
        ttk.Button(right, text="Refresh", command=self._load_ipd).pack(anchor=tk.E, pady=(6, 0))
        self._load_ipd()

    def _load_ipd(self) -> None:
        for r in self.ipd_tree.get_children():
            self.ipd_tree.delete(r)
        try:
            self.ipd_rows = self.api.list_ipd_cases()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        for idx, c in enumerate(self.ipd_rows):
            self.ipd_tree.insert("", tk.END, iid=str(idx), values=(c["ipdno2"], c["name"], c.get("stay_name", c["stay_type"]), c["room"], c["admission_date"], c["discharge_date"]))

    def _select_ipd(self, _e: tk.Event) -> None:
        sel = self.ipd_tree.selection()
        if not sel:
            return
        c = self.ipd_rows[int(sel[0])]
        for k, var in self.ipd_vars.items():
            var.set(str(c.get(k, "") or ""))

    def _reset_ipd(self) -> None:
        for k in ("ipdno2", "caseno2", "name", "room", "age", "phone", "city", "reason"):
            self.ipd_vars[k].set("")

    def _save_ipd(self) -> None:
        payload: Dict[str, Any] = {k: v.get().strip() for k, v in self.ipd_vars.items()}
        payload["stay_type"] = int(payload["stay_type"] or 0)
        payload["cons_doctor"] = int(payload["cons_doctor"] or 0)
        if not payload["ipdno2"]:
            payload.pop("ipdno2", None)
        try:
            saved = self.api.save_ipd_case(payload)
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Warning", str(exc), parent=self)
            return
        messagebox.showinfo("Successful", f"IPD Case {saved['ipdno2']} saved.", parent=self)
        self._reset_ipd()
        self._load_ipd()
        self._load_transfers()

    def _del_ipd(self) -> None:
        ipd = self.ipd_vars["ipdno2"].get().strip()
        if not ipd:
            return
        if not messagebox.askyesno("Warning", "Do you really want to delete ?", parent=self):
            return
        try:
            self.api.delete_ipd_case(ipd)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._reset_ipd()
        self._load_ipd()

    # ------------------------------------------------------------------
    # Tab 5: Room Transfer (w_transfer_entry.srw)
    # ------------------------------------------------------------------
    def _build_transfer_tab(self) -> None:
        top = ttk.Frame(self.tab_transfer)
        top.pack(fill=tk.X, pady=(0, 10))
        self.tr_ipd = tk.StringVar()
        self.tr_date = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.tr_stay = tk.StringVar(value="1")
        self.tr_room = tk.StringVar()
        for lbl, var, w in [("IPD No:", self.tr_ipd, 12), ("Transfer Date:", self.tr_date, 12), ("New Stay Code:", self.tr_stay, 6), ("New Room:", self.tr_room, 12)]:
            ttk.Label(top, text=lbl).pack(side=tk.LEFT, padx=(6, 2))
            ttk.Entry(top, textvariable=var, width=w).pack(side=tk.LEFT, padx=(0, 6))
        b_tr = ttk.Button(top, text="Transfer Room", command=self._do_transfer)
        b_tr.pack(side=tk.LEFT, padx=8)
        if not (self.can_add or self.can_edit):
            b_tr.config(state=tk.DISABLED)
        ttk.Button(top, text="Refresh", command=self._load_transfers).pack(side=tk.RIGHT)

        self.tr_tree = ttk.Treeview(self.tab_transfer, columns=("ipd", "patient", "type", "stay", "room", "from", "to", "charge"), show="headings")
        for c, w in [("ipd", 85), ("patient", 150), ("type", 50), ("stay", 110), ("room", 85), ("from", 90), ("to", 90), ("charge", 75)]:
            self.tr_tree.heading(c, text=c.upper())
            self.tr_tree.column(c, width=w)
        self.tr_tree.pack(fill=tk.BOTH, expand=True)
        self._load_transfers()

    def _load_transfers(self) -> None:
        for r in self.tr_tree.get_children():
            self.tr_tree.delete(r)
        try:
            rows = self.api.list_room_transfers()
        except (ApiError, ServerUnreachableError):
            return
        for row in rows:
            self.tr_tree.insert("", tk.END, values=(row["indoorcaseno"], row.get("patient_name", ""), row["type"], row.get("stay_name", row["staytype"]), row["roomno"], row["fromdate"], row["todate"], row["charge"]))

    def _do_transfer(self) -> None:
        try:
            self.api.transfer_room(
                self.tr_ipd.get().strip(),
                self.tr_date.get().strip(),
                int(self.tr_stay.get() or 0),
                self.tr_room.get().strip(),
            )
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Transfer Failed", str(exc), parent=self)
            return
        messagebox.showinfo("Save", "Entry saved", parent=self)
        self._load_transfers()
        self._load_ipd()

    # ------------------------------------------------------------------
    # Tab 6: OPD Token Call & Display (w_token_list_call, w_token_list)
    # ------------------------------------------------------------------
    def _build_token_tab(self) -> None:
        paned = ttk.PanedWindow(self.tab_token, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)
        q_frame = ttk.LabelFrame(paned, text="Token Call Queue (w_token_list_call)", padding=8)
        d_frame = ttk.LabelFrame(paned, text="Live Token Display (w_token_list)", padding=8)
        paned.add(q_frame, weight=1)
        paned.add(d_frame, weight=1)

        top = ttk.Frame(q_frame)
        top.pack(fill=tk.X, pady=(0, 6))
        self.tok_date = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        ttk.Label(top, text="Date:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.tok_date, width=12).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Refresh Queue", command=self._load_tokens).pack(side=tk.LEFT)
        b_call = ttk.Button(top, text="Call Selected Token", command=self._call_selected_token)
        b_call.pack(side=tk.RIGHT)
        if not self.can_edit:
            b_call.config(state=tk.DISABLED)

        self.tok_q_tree = ttk.Treeview(q_frame, columns=("no", "token", "caseno2", "patient", "doctor", "status"), show="headings")
        for c, w in [("no", 45), ("token", 55), ("caseno2", 80), ("patient", 130), ("doctor", 120), ("status", 55)]:
            self.tok_q_tree.heading(c, text=c.upper())
            self.tok_q_tree.column(c, width=w)
        self.tok_q_tree.pack(fill=tk.BOTH, expand=True)

        self.tok_disp_tree = ttk.Treeview(d_frame, columns=("doctor", "token", "caseno2", "patient", "called_at"), show="headings")
        for c, w in [("doctor", 150), ("token", 65), ("caseno2", 85), ("patient", 140), ("called_at", 130)]:
            self.tok_disp_tree.heading(c, text=c.upper())
            self.tok_disp_tree.column(c, width=w)
        self.tok_disp_tree.pack(fill=tk.BOTH, expand=True)
        self._load_tokens()

    def _load_tokens(self) -> None:
        for r in self.tok_q_tree.get_children():
            self.tok_q_tree.delete(r)
        for r in self.tok_disp_tree.get_children():
            self.tok_disp_tree.delete(r)
        try:
            q = self.api.list_tokens_queue(reg_date=self.tok_date.get().strip())
            disp = self.api.get_token_display()
        except (ApiError, ServerUnreachableError):
            return
        for row in q:
            self.tok_q_tree.insert("", tk.END, values=(row["no"], row["tokenno"], row["caseno2"], row["patient_name"], row["dr_name"], row["status"]))
        for d in disp:
            self.tok_disp_tree.insert("", tk.END, values=(d["dr_name"], d["tokenno"], d["caseno2"], d["patient_name"], d["called_at_local"]))

    def _call_selected_token(self) -> None:
        sel = self.tok_q_tree.selection()
        if not sel:
            return
        vals = self.tok_q_tree.item(sel[0], "values")
        try:
            self.api.call_token(int(vals[0]))
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._load_tokens()

    # ------------------------------------------------------------------
    # Tab 7: Find OPD / Find IPD (w_case_search, w_ipd_list)
    # ------------------------------------------------------------------
    def _build_find_tab(self) -> None:
        top = ttk.Frame(self.tab_find)
        top.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(top, text="Search (Case/IPD/Name/Phone/Room):").pack(side=tk.LEFT)
        self.find_q = tk.StringVar()
        ttk.Entry(top, textvariable=self.find_q, width=32).pack(side=tk.LEFT, padx=8)
        ttk.Button(top, text="Search OPD & IPD", command=self._run_find).pack(side=tk.LEFT)

        paned = ttk.PanedWindow(self.tab_find, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True)
        self.find_opd_tree = ttk.Treeview(paned, columns=("caseno2", "visit", "date", "name", "phone", "city", "doctor"), show="headings")
        self.find_ipd_tree = ttk.Treeview(paned, columns=("ipdno2", "caseno2", "admit", "name", "room", "discharge"), show="headings")
        for c, w in [("caseno2", 90), ("visit", 50), ("date", 90), ("name", 180), ("phone", 110), ("city", 100), ("doctor", 140)]:
            self.find_opd_tree.heading(c, text=f"OPD {c.upper()}")
            self.find_opd_tree.column(c, width=w)
        for c, w in [("ipdno2", 90), ("caseno2", 90), ("admit", 95), ("name", 180), ("room", 90), ("discharge", 95)]:
            self.find_ipd_tree.heading(c, text=f"IPD {c.upper()}")
            self.find_ipd_tree.column(c, width=w)
        paned.add(self.find_opd_tree, weight=1)
        paned.add(self.find_ipd_tree, weight=1)

    def _run_find(self) -> None:
        q = self.find_q.get().strip()
        for t in (self.find_opd_tree, self.find_ipd_tree):
            for r in t.get_children():
                t.delete(r)
        try:
            opds = self.api.list_opd_cases(search=q)
            ipds = self.api.list_ipd_cases(search=q)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        for c in opds:
            self.find_opd_tree.insert("", tk.END, values=(c["caseno2"], c["visitno"], c["reg_date"], c["name"], c["phone"], c["city"], c["doctor_name"]))
        for i in ipds:
            self.find_ipd_tree.insert("", tk.END, values=(i["ipdno2"], i["caseno2"], i["admission_date"], i["name"], i["room"], i["discharge_date"]))
