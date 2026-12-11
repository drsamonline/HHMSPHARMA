"""Tk UI for Slice 6C: Hospital Staff Payroll (pure HTTP client, no local database)."""

import html
import tempfile
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from tkinter import messagebox, ttk

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError


def _num(text: str, label: str) -> float:
    text = (text or "").strip()
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(f"{label} must be a number") from exc


class PayrollDialog(tk.Toplevel):
    """Employee master, designation master, monthly muster and salary generation."""

    EMP_FIELDS = [
        ("Code", "empcode", 10), ("Employee Name", "emp_name", 24),
        ("Department", "department", 16), ("Date of Joining", "doj", 12),
        ("Date of Birth", "dob", 12), ("Gender", "gender", 10),
        ("Phone", "phone", 14), ("Address", "address", 28),
        ("Bank Name", "bank_name", 16), ("Bank A/c No", "bank_account", 16),
        ("PF No", "pf_no", 14), ("ESI No", "esi_no", 14),
        ("Basic Pay", "basic", 10), ("HRA", "hra", 10),
        ("Other Allowance", "other_allow", 10), ("PF %", "pf_percent", 7),
        ("ESI %", "esi_percent", 7), ("Professional Tax", "prof_tax", 10),
        ("Other Deduction", "other_deduction", 10),
    ]

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(parent)
        self.title("Hospital Staff Payroll (payroll.pbl)")
        self.geometry("1180x720")
        self.api = api
        self.session = session or {}
        self.employees: List[Dict[str, Any]] = []
        self.salary_rows: List[Dict[str, Any]] = []
        self.current_empno = 0
        self.current_salary_id = 0
        self.current_month = datetime.now().strftime("%m/%Y")

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.tab_emp = ttk.Frame(nb, padding=6)
        self.tab_desig = ttk.Frame(nb, padding=6)
        self.tab_att = ttk.Frame(nb, padding=6)
        self.tab_sal = ttk.Frame(nb, padding=6)
        nb.add(self.tab_emp, text="Employees")
        nb.add(self.tab_desig, text="Designations")
        nb.add(self.tab_att, text="Attendance (Muster)")
        nb.add(self.tab_sal, text="Salary Run")

        self._build_employees()
        self._build_designations()
        self._build_attendance()
        self._build_salary()
        self._load_designations()
        self._load_employees()

    # ------------------------------------------------------------------
    # shared helpers
    # ------------------------------------------------------------------
    def _fail(self, exc: Exception) -> None:
        messagebox.showerror("Payroll", str(exc), parent=self)

    def _load_designations(self) -> None:
        try:
            self.designations = self.api.list_designations()
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            self.designations = []
        self._fill_designations()

    def _fill_designations(self) -> None:
        names = [d["designation"] for d in self.designations]
        self.desig_combo["values"] = names
        self.desig_tree.delete(*self.desig_tree.get_children())
        for d in self.designations:
            self.desig_tree.insert("", tk.END, iid=str(d["no"]), values=(d["designation"], f"{float(d['basic']):.2f}"))

    # ------------------------------------------------------------------
    # Employees
    # ------------------------------------------------------------------
    def _build_employees(self) -> None:
        form = ttk.LabelFrame(self.tab_emp, text="Employee Master", padding=6)
        form.pack(fill=tk.X)
        self.emp_vars: Dict[str, tk.StringVar] = {}
        self.desig_var = tk.StringVar()
        for index, (label, key, width) in enumerate(self.EMP_FIELDS):
            row, col = divmod(index, 4)
            ttk.Label(form, text=label + ":").grid(row=row, column=col * 2, sticky=tk.W, padx=(0, 3), pady=2)
            var = tk.StringVar()
            self.emp_vars[key] = var
            if key == "designation":
                continue
            ttk.Entry(form, textvariable=var, width=width).grid(row=row, column=col * 2 + 1, sticky=tk.W, padx=(0, 10))

        next_row = (len(self.EMP_FIELDS) + 3) // 4
        ttk.Label(form, text="Designation:").grid(row=next_row, column=0, sticky=tk.W, padx=(0, 3), pady=2)
        self.desig_combo = ttk.Combobox(form, textvariable=self.desig_var, width=22)
        self.desig_combo.grid(row=next_row, column=1, sticky=tk.W, padx=(0, 10))
        self.active_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form, text="Active", variable=self.active_var).grid(row=next_row, column=2, sticky=tk.W)

        buttons = ttk.Frame(self.tab_emp)
        buttons.pack(fill=tk.X, pady=4)
        ttk.Button(buttons, text="New", command=self._new_employee).pack(side=tk.LEFT, padx=2)
        ttk.Button(buttons, text="Save Employee", command=self._save_employee).pack(side=tk.LEFT, padx=2)
        ttk.Button(buttons, text="Delete", command=self._delete_employee).pack(side=tk.LEFT, padx=2)

        self.emp_tree = ttk.Treeview(
            self.tab_emp,
            columns=("empno", "code", "name", "designation", "department", "basic", "hra", "allow", "active"),
            show="headings",
        )
        for col, label, width in [
            ("empno", "Emp No", 60), ("code", "Code", 70), ("name", "Employee", 190),
            ("designation", "Designation", 150), ("department", "Department", 130),
            ("basic", "Basic", 80), ("hra", "HRA", 70), ("allow", "Other Allow", 90), ("active", "Active", 60),
        ]:
            self.emp_tree.heading(col, text=label)
            self.emp_tree.column(col, width=width, anchor=tk.E if col in ("basic", "hra", "allow") else tk.W)
        self.emp_tree.pack(fill=tk.BOTH, expand=True)
        self.emp_tree.bind("<<TreeviewSelect>>", self._on_employee_select)

    def _load_employees(self) -> None:
        try:
            self.employees = self.api.list_employees()
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.emp_tree.delete(*self.emp_tree.get_children())
        for e in self.employees:
            self.emp_tree.insert(
                "",
                tk.END,
                iid=str(e["empno"]),
                values=(
                    e["empno"], e["empcode"], e["emp_name"], e["designation"], e["department"],
                    f"{float(e['basic']):.2f}", f"{float(e['hra']):.2f}", f"{float(e['other_allow']):.2f}",
                    "Yes" if e["is_active"] else "No",
                ),
            )

    def _on_employee_select(self, _event: tk.Event) -> None:
        sel = self.emp_tree.selection()
        if not sel:
            return
        empno = int(sel[0])
        emp = next((e for e in self.employees if int(e["empno"]) == empno), None)
        if emp is None:
            return
        self.current_empno = empno
        for _label, key, _width in self.EMP_FIELDS:
            self.emp_vars[key].set(str(emp.get(key, "") if key not in ("basic", "hra", "other_allow", "pf_percent", "esi_percent", "prof_tax", "other_deduction") else f"{float(emp.get(key) or 0):g}"))
        self.desig_var.set(str(emp.get("designation") or ""))
        self.active_var.set(bool(emp.get("is_active")))

    def _new_employee(self) -> None:
        self.current_empno = 0
        for var in self.emp_vars.values():
            var.set("")
        self.desig_var.set("")
        self.active_var.set(True)
        self.emp_vars["pf_percent"].set("12")
        self.emp_vars["esi_percent"].set("0.75")
        self.emp_vars["prof_tax"].set("200")

    def _save_employee(self) -> None:
        try:
            payload: Dict[str, Any] = {"empno": self.current_empno, "designation": self.desig_var.get().strip(), "is_active": self.active_var.get()}
            for _label, key, _width in self.EMP_FIELDS:
                text = self.emp_vars[key].get().strip()
                if key in ("basic", "hra", "other_allow", "pf_percent", "esi_percent", "prof_tax", "other_deduction"):
                    payload[key] = _num(text, key)
                else:
                    payload[key] = text
            saved = self.api.save_employee(payload)
        except (ApiError, ServerUnreachableError, ValueError) as exc:
            self._fail(exc)
            return
        self.current_empno = int(saved["empno"])
        self._load_employees()
        messagebox.showinfo("Payroll", f"Employee {saved['emp_name']} saved.", parent=self)

    def _delete_employee(self) -> None:
        if not self.current_empno:
            messagebox.showinfo("Payroll", "Select an employee first.", parent=self)
            return
        if not messagebox.askyesno("Payroll", "Delete this employee?", parent=self):
            return
        try:
            self.api.delete_employee(self.current_empno)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._new_employee()
        self._load_employees()

    # ------------------------------------------------------------------
    # Designations
    # ------------------------------------------------------------------
    def _build_designations(self) -> None:
        top = ttk.Frame(self.tab_desig)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="Designation:").pack(side=tk.LEFT)
        self.desig_name = tk.StringVar()
        ttk.Entry(top, textvariable=self.desig_name, width=26).pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Default Basic:").pack(side=tk.LEFT)
        self.desig_basic = tk.StringVar(value="0")
        ttk.Entry(top, textvariable=self.desig_basic, width=10).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Save", command=self._save_designation).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Delete", command=self._delete_designation).pack(side=tk.LEFT, padx=2)

        self.desig_tree = ttk.Treeview(self.tab_desig, columns=("designation", "basic"), show="headings")
        self.desig_tree.heading("designation", text="Designation")
        self.desig_tree.heading("basic", text="Default Basic")
        self.desig_tree.column("designation", width=280)
        self.desig_tree.column("basic", width=120, anchor=tk.E)
        self.desig_tree.pack(fill=tk.BOTH, expand=True)

    def _save_designation(self) -> None:
        payload = {"designation": self.desig_name.get().strip(), "basic": _num(self.desig_basic.get(), "Default Basic")}
        if not payload["designation"]:
            messagebox.showinfo("Payroll", "Enter a designation name.", parent=self)
            return
        try:
            self.api.save_designation(payload)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.desig_name.set("")
        self._load_designations()
        self._load_employees()

    def _delete_designation(self) -> None:
        sel = self.desig_tree.selection()
        if not sel:
            messagebox.showinfo("Payroll", "Select a designation first.", parent=self)
            return
        try:
            self.api.delete_designation(int(sel[0]))
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._load_designations()

    # ------------------------------------------------------------------
    # Attendance
    # ------------------------------------------------------------------
    def _build_attendance(self) -> None:
        top = ttk.Frame(self.tab_att)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="Month (MM/YYYY):").pack(side=tk.LEFT)
        self.att_month = tk.StringVar(value=self.current_month)
        ttk.Entry(top, textvariable=self.att_month, width=10).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Load", command=self._load_attendance).pack(side=tk.LEFT, padx=2)

        edit = ttk.LabelFrame(self.tab_att, text="Selected Employee", padding=6)
        edit.pack(fill=tk.X, pady=(0, 6))
        self.att_selected = tk.StringVar(value="(none)")
        ttk.Label(edit, textvariable=self.att_selected, width=34).grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        self.att_present = tk.StringVar()
        self.att_leave = tk.StringVar()
        self.att_absent = tk.StringVar()
        self.att_remark = tk.StringVar()
        for col, (label, var, width) in enumerate(
            [("Present", self.att_present, 7), ("Paid Leave", self.att_leave, 7), ("Absent", self.att_absent, 7), ("Remark", self.att_remark, 24)]
        ):
            ttk.Label(edit, text=label + ":").grid(row=0, column=col * 2 + 1, padx=(0, 3))
            ttk.Entry(edit, textvariable=var, width=width).grid(row=0, column=col * 2 + 2, padx=(0, 8))
        ttk.Button(edit, text="Save Days", command=self._save_attendance).grid(row=0, column=10, padx=4)

        self.att_tree = ttk.Treeview(
            self.tab_att,
            columns=("empno", "code", "name", "designation", "total", "present", "leave", "absent", "remark"),
            show="headings",
        )
        for col, label, width in [
            ("empno", "Emp No", 60), ("code", "Code", 70), ("name", "Employee", 180),
            ("designation", "Designation", 140), ("total", "Days", 55), ("present", "Present", 70),
            ("leave", "Paid Leave", 80), ("absent", "Absent", 65), ("remark", "Remark", 170),
        ]:
            self.att_tree.heading(col, text=label)
            self.att_tree.column(col, width=width, anchor=tk.E if col in ("total", "present", "leave", "absent") else tk.W)
        self.att_tree.pack(fill=tk.BOTH, expand=True)
        self.att_tree.bind("<<TreeviewSelect>>", self._on_attendance_select)
        self.att_status = tk.StringVar(value="Set the month and click Load.")
        ttk.Label(self.tab_att, textvariable=self.att_status).pack(anchor=tk.W, pady=(4, 0))

    def _load_attendance(self) -> None:
        try:
            rows = self.api.list_payroll_attendance(self.att_month.get().strip())
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.att_tree.delete(*self.att_tree.get_children())
        for r in rows:
            self.att_tree.insert(
                "",
                tk.END,
                iid=str(r["empno"]),
                values=(
                    r["empno"], r["empcode"], r["emp_name"], r["designation"], f"{float(r['total_days']):g}",
                    f"{float(r['present_days']):g}", f"{float(r['paid_leave']):g}", f"{float(r['absent_days']):g}", r["remark"],
                ),
            )
        self.att_status.set(f"{len(rows)} active employee(s) for {rows[0]['month'] if rows else self.att_month.get()}")

    def _on_attendance_select(self, _event: tk.Event) -> None:
        sel = self.att_tree.selection()
        if not sel:
            return
        values = self.att_tree.item(sel[0], "values")
        self.att_selected.set(f"{values[1]} - {values[2]}")
        self.att_present.set(values[5])
        self.att_leave.set(values[6])
        self.att_absent.set(values[7])
        self.att_remark.set(values[8])

    def _save_attendance(self) -> None:
        sel = self.att_tree.selection()
        if not sel:
            messagebox.showinfo("Payroll", "Select an employee row first.", parent=self)
            return
        payload = {
            "empno": int(sel[0]),
            "month": self.att_month.get().strip(),
            "present_days": _num(self.att_present.get(), "Present"),
            "paid_leave": _num(self.att_leave.get(), "Paid Leave"),
            "absent_days": _num(self.att_absent.get(), "Absent"),
            "remark": self.att_remark.get().strip(),
        }
        try:
            self.api.save_payroll_attendance(payload)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._load_attendance()

    # ------------------------------------------------------------------
    # Salary run
    # ------------------------------------------------------------------
    def _build_salary(self) -> None:
        top = ttk.Frame(self.tab_sal)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="Month (MM/YYYY):").pack(side=tk.LEFT)
        self.sal_month = tk.StringVar(value=self.current_month)
        ttk.Entry(top, textvariable=self.sal_month, width=10).pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Mode:").pack(side=tk.LEFT)
        self.sal_mode = tk.StringVar(value="BANK")
        ttk.Combobox(top, textvariable=self.sal_mode, values=("BANK", "CASH", "CHEQUE"), width=8, state="readonly").pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Paid On:").pack(side=tk.LEFT)
        self.sal_paid = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        ttk.Entry(top, textvariable=self.sal_paid, width=11).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Generate Salary", command=self._generate_salary).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Load", command=self._load_salary).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Delete Row", command=self._delete_salary).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Print Payslip", command=self._print_payslip).pack(side=tk.LEFT, padx=2)

        self.sal_tree = ttk.Treeview(
            self.tab_sal,
            columns=("id", "empcode", "name", "department", "days", "gross", "pf", "esi", "tax", "ded", "net"),
            show="headings",
        )
        for col, label, width in [
            ("id", "Ref", 50), ("empcode", "Code", 70), ("name", "Employee", 170), ("department", "Department", 130),
            ("days", "Paid Days", 80), ("gross", "Gross", 90), ("pf", "PF", 75), ("esi", "ESI", 70),
            ("tax", "Prof. Tax", 80), ("ded", "Deductions", 90), ("net", "Net Pay", 95),
        ]:
            self.sal_tree.heading(col, text=label)
            self.sal_tree.column(col, width=width, anchor=tk.E if col in ("days", "gross", "pf", "esi", "tax", "ded", "net") else tk.W)
        self.sal_tree.pack(fill=tk.BOTH, expand=True)
        self.sal_tree.bind("<<TreeviewSelect>>", self._on_salary_select)
        self.sal_status = tk.StringVar(value="Generate a month to build the salary register.")
        ttk.Label(self.tab_sal, textvariable=self.sal_status).pack(anchor=tk.W, pady=(4, 0))

    def _load_salary(self) -> None:
        try:
            rows = self.api.list_salary(month=self.sal_month.get().strip())
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.salary_rows = rows
        self.sal_tree.delete(*self.sal_tree.get_children())
        for r in rows:
            self.sal_tree.insert(
                "",
                tk.END,
                iid=str(r["id"]),
                values=(
                    r["id"], r["empcode"], r["emp_name"], r["department"], f"{float(r['present_days']):g}",
                    f"{float(r['gross']):.2f}", f"{float(r['pf']):.2f}", f"{float(r['esi']):.2f}",
                    f"{float(r['prof_tax']):.2f}", f"{float(r['deductions']):.2f}", f"{float(r['net']):.2f}",
                ),
            )
        totals = {
            key: round(sum(float(r[key]) for r in rows), 2)
            for key in ("gross", "pf", "esi", "prof_tax", "deductions", "net")
        }
        self.sal_status.set(
            f"{len(rows)} employee(s) | Gross={totals['gross']:.2f} Deductions={totals['deductions']:.2f} Net={totals['net']:.2f}"
            if rows
            else "No salary generated for this month."
        )

    def _generate_salary(self) -> None:
        if not messagebox.askyesno(
            "Payroll",
            f"Generate / regenerate salary for {self.sal_month.get().strip()}?\nExisting rows for the month are replaced.",
            parent=self,
        ):
            return
        try:
            res = self.api.generate_salary(
                {"month": self.sal_month.get().strip(), "mode": self.sal_mode.get(), "paid_date": self.sal_paid.get().strip()}
            )
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self._load_salary()
        messagebox.showinfo("Payroll", f"Salary generated for {res['row_count']} employee(s).", parent=self)

    def _on_salary_select(self, _event: tk.Event) -> None:
        sel = self.sal_tree.selection()
        if sel:
            self.current_salary_id = int(sel[0])

    def _delete_salary(self) -> None:
        if not self.current_salary_id:
            messagebox.showinfo("Payroll", "Select a salary row first.", parent=self)
            return
        if not messagebox.askyesno("Payroll", "Delete this salary row?", parent=self):
            return
        try:
            self.api.delete_salary(self.current_salary_id)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        self.current_salary_id = 0
        self._load_salary()

    def _print_payslip(self) -> None:
        if not self.current_salary_id:
            messagebox.showinfo("Payroll", "Select a salary row to print its payslip.", parent=self)
            return
        try:
            payload = self.api.payslip(self.current_salary_id)
        except (ApiError, ServerUnreachableError) as exc:
            self._fail(exc)
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = Path(tempfile.gettempdir()) / f"hms_payslip_{self.current_salary_id}_{stamp}.html"
        try:
            path.write_text(self._payslip_html(payload), encoding="utf-8")
        except OSError as exc:
            self._fail(exc)
            return
        webbrowser.open(path.as_uri())

    def _payslip_html(self, payload: Dict[str, Any]) -> str:
        sal = payload.get("salary") or {}
        emp = payload.get("employee") or {}
        company = payload.get("company") or {}
        hospital = html.escape(str(company.get("name") or "Hospital"))
        address = html.escape(" ".join(str(company.get(k) or "") for k in ("address", "city", "phone")).strip())

        def money(key: str) -> str:
            return f"{float(sal.get(key) or 0):,.2f}"

        earnings = [
            ("Basic Pay", money("basic")),
            ("HRA", money("hra")),
            ("Other Allowance", money("other_allow")),
        ]
        deductions = [
            ("Provident Fund", money("pf")),
            ("ESI", money("esi")),
            ("Professional Tax", money("prof_tax")),
            ("Other Deduction", money("other_deduction")),
        ]
        rows = ""
        for index in range(max(len(earnings), len(deductions))):
            earn = earnings[index] if index < len(earnings) else ("", "")
            ded = deductions[index] if index < len(deductions) else ("", "")
            rows += f"<tr><td>{html.escape(earn[0])}</td><td class='num'>{earn[1]}</td><td>{html.escape(ded[0])}</td><td class='num'>{ded[1]}</td></tr>"
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Payslip - {html.escape(str(sal.get('emp_name') or ''))}</title>
<style>
  body {{ font-family: Arial, sans-serif; margin: 18px; color: #111; }}
  h1 {{ font-size: 17px; margin: 0; }} h2 {{ font-size: 14px; margin: 6px 0; }}
  .meta {{ font-size: 12px; color: #444; margin-bottom: 8px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 12px; }}
  th, td {{ border: 1px solid #999; padding: 4px 6px; text-align: left; }}
  th {{ background: #eee; }} td.num {{ text-align: right; }}
  tfoot td {{ font-weight: bold; background: #f6f6f6; }}
  .actions {{ margin-bottom: 8px; }} @media print {{ .actions {{ display: none; }} }}
</style></head><body onload="window.print()">
<div class="actions"><button onclick="window.print()">Print</button></div>
<h1>{hospital}</h1><div class="meta">{address}</div>
<h2>Pay Slip — {html.escape(str(sal.get('month') or ''))}</h2>
<div class="meta">Employee: {html.escape(str(sal.get('emp_name') or ''))} ({html.escape(str(sal.get('empcode') or ''))}) &middot;
Designation: {html.escape(str(sal.get('designation') or ''))} &middot; Department: {html.escape(str(sal.get('department') or ''))}<br>
Paid Days: {float(sal.get('present_days') or 0):g} / {float(sal.get('total_days') or 0):g} &middot;
Bank A/c: {html.escape(str(emp.get('bank_account') or ''))} &middot; Mode: {html.escape(str(sal.get('mode') or ''))} &middot;
Paid On: {html.escape(str(sal.get('paid_date') or ''))}</div>
<table><thead><tr><th>Earnings</th><th class="num">Amount</th><th>Deductions</th><th class="num">Amount</th></tr></thead>
<tbody>{rows}</tbody>
<tfoot><tr><td>Gross</td><td class="num">{money('gross')}</td><td>Total Deductions</td><td class="num">{money('deductions')}</td></tr>
<tr><td colspan="3">Net Pay</td><td class="num">{money('net')}</td></tr></tfoot></table>
<div class="meta">Printed {datetime.now().strftime('%d/%m/%Y %H:%M')}</div>
</body></html>
"""
