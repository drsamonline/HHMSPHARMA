"""Pure-UI Desktop Dialogs for Slice 3: OPD Prescription, Nursing, IPD Care, OT, Discharge/Certificates, Lab & Radiology."""

import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Any, Dict, List

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError
from client.masters_ui import _can_write


class PrescriptionDialog(tk.Toplevel):
    """Clone of w_prescription_entry.srw (Complaints, Diagnosis, Medicines + Conflict Alert, Instructions)."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("OPD Consultation & Prescription (w_prescription_entry)")
        self.geometry("1040x680")
        self.api = api
        self.can_add, self.can_edit, _ = _can_write(session_data, "hms_prescription")

        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        self.caseno = tk.StringVar()
        self.visitno = tk.StringVar(value="1")
        ttk.Label(top, text="OPD Case No:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.caseno, width=14).pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Visit:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.visitno, width=6).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Open History", command=self._load).pack(side=tk.LEFT, padx=6)
        self.status_lbl = ttk.Label(top, text="", foreground="#0055AA")
        self.status_lbl.pack(side=tk.LEFT, padx=12)

        body = ttk.Frame(self, padding=10)
        body.pack(fill=tk.BOTH, expand=True)
        self.complain_var = tk.StringVar()
        self.diag_var = tk.StringVar()
        self.treat_var = tk.StringVar()
        self.inv_var = tk.StringVar()
        self.med_var = tk.StringVar()
        self.dosage_var = tk.StringVar(value="1-0-1")
        self.days_var = tk.StringVar(value="7")
        self.qty_var = tk.StringVar(value="14")
        self.next_var = tk.StringVar()
        self.inst_var = tk.StringVar()

        fields = [
            ("Complaint:", self.complain_var),
            ("Diagnosis:", self.diag_var),
            ("OPD Treatment:", self.treat_var),
            ("Advised Investigation:", self.inv_var),
            ("Medicine Name:", self.med_var),
            ("Dosage (M-N-E-Nt):", self.dosage_var),
            ("Days:", self.days_var),
            ("Quantity:", self.qty_var),
            ("Next Visit Date:", self.next_var),
            ("Instructions:", self.inst_var),
        ]
        for idx, (lbl, var) in enumerate(fields):
            ttk.Label(body, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=3)
            ttk.Entry(body, textvariable=var, width=52).grid(row=idx, column=1, sticky=tk.EW, pady=3)
        body.columnconfigure(1, weight=1)

        btns = ttk.Frame(self, padding=10)
        btns.pack(fill=tk.X)
        b_save = ttk.Button(btns, text="&Save Consultation", command=lambda: self._save(False))
        b_save.pack(side=tk.RIGHT)
        if not (self.can_add or self.can_edit):
            b_save.config(state=tk.DISABLED)

    def _load(self) -> None:
        try:
            res = self.api.get_opd_consultation(self.caseno.get().strip(), int(self.visitno.get() or 1))
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self.status_lbl.config(text=f"Patient: {res['case']['name']} | Attend={res['case']['attend']}")
        if res["complaints"]:
            self.complain_var.set(res["complaints"][0]["complain"])
        if res["diagnoses"]:
            self.diag_var.set(res["diagnoses"][0]["diagnosys"])
        if res["medicines"]:
            self.med_var.set(res["medicines"][0]["medicinename"])

    def _save(self, confirm_conflicts: bool) -> None:
        parts = (self.dosage_var.get().strip() + "---").split("-")
        payload = {
            "caseno2": self.caseno.get().strip(),
            "visitno": int(self.visitno.get() or 1),
            "complaints": [{"complain": self.complain_var.get().strip()}] if self.complain_var.get().strip() else [],
            "diagnoses": [{"diagnosys": self.diag_var.get().strip()}] if self.diag_var.get().strip() else [],
            "treatments": [{"treatment": self.treat_var.get().strip()}] if self.treat_var.get().strip() else [],
            "investigations": [{"investigation": self.inv_var.get().strip()}] if self.inv_var.get().strip() else [],
            "medicines": [
                {
                    "medicinename": self.med_var.get().strip(),
                    "morning": parts[0],
                    "noon": parts[1],
                    "evening": parts[2],
                    "night": parts[3],
                    "days": int(self.days_var.get() or 1),
                    "quantity": float(self.qty_var.get() or 1),
                }
            ]
            if self.med_var.get().strip()
            else [],
            "instruction": self.inst_var.get().strip(),
            "nextvisit": self.next_var.get().strip(),
            "confirm_conflicts": confirm_conflicts,
        }
        try:
            self.api.save_opd_consultation(payload)
        except ApiError as exc:
            if "CONFLICT_WARNING:" in exc.detail and not confirm_conflicts:
                if messagebox.askyesno("Warning", f"{exc.detail}\nDo you want to select?", parent=self):
                    self._save(True)
                return
            messagebox.showerror("Error", exc.detail, parent=self)
            return
        except (ValueError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("Saved", "Consultation & Prescription saved (Attend=Y).", parent=self)


class NursingDialog(tk.Toplevel):
    """Clone of w_observation_entry + w_ipd_schedule_entry + w_indoor_medicine_indent."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Nursing Observation, IPD Daily Schedule & Medicine Indent")
        self.geometry("980x620")
        self.api = api
        self.can_add, _, _ = _can_write(session_data, "hms_nursing")

        top = ttk.Frame(self, padding=8)
        top.pack(fill=tk.X)
        self.ipd_var = tk.StringVar()
        ttk.Label(top, text="IPD No:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.ipd_var, width=14).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Load", command=self._load).pack(side=tk.LEFT)

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        t_obs = ttk.Frame(nb, padding=10)
        t_sch = ttk.Frame(nb, padding=10)
        t_ind = ttk.Frame(nb, padding=10)
        nb.add(t_obs, text="Observation")
        nb.add(t_sch, text="IPD Daily Schedule")
        nb.add(t_ind, text="IPD Medicine Indent")

        # Observation
        self.obs_param = tk.StringVar(value="1")
        self.obs_val = tk.StringVar()
        r1 = ttk.Frame(t_obs)
        r1.pack(fill=tk.X)
        ttk.Label(r1, text="Param Code:").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.obs_param, width=6).pack(side=tk.LEFT, padx=4)
        ttk.Label(r1, text="Value:").pack(side=tk.LEFT)
        ttk.Entry(r1, textvariable=self.obs_val, width=20).pack(side=tk.LEFT, padx=4)
        b_o = ttk.Button(r1, text="Save Obs", command=self._save_obs)
        b_o.pack(side=tk.LEFT, padx=6)
        if not self.can_add:
            b_o.config(state=tk.DISABLED)
        self.obs_tree = ttk.Treeview(t_obs, columns=("date", "time", "param", "val"), show="headings")
        for c, w in [("date", 100), ("time", 90), ("param", 160), ("val", 180)]:
            self.obs_tree.heading(c, text=c.upper())
            self.obs_tree.column(c, width=w)
        self.obs_tree.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        # Daily Schedule
        self.sch_inst = tk.StringVar()
        r2 = ttk.Frame(t_sch)
        r2.pack(fill=tk.X)
        ttk.Label(r2, text="Instruction:").pack(side=tk.LEFT)
        ttk.Entry(r2, textvariable=self.sch_inst, width=42).pack(side=tk.LEFT, padx=6)
        b_s = ttk.Button(r2, text="Add Schedule", command=self._save_sched)
        b_s.pack(side=tk.LEFT)
        if not self.can_add:
            b_s.config(state=tk.DISABLED)
        self.sch_tree = ttk.Treeview(t_sch, columns=("date", "time", "instruction", "status"), show="headings")
        for c, w in [("date", 100), ("time", 80), ("instruction", 320), ("status", 90)]:
            self.sch_tree.heading(c, text=c.upper())
            self.sch_tree.column(c, width=w)
        self.sch_tree.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        # Medicine Indent
        self.ind_item = tk.StringVar()
        self.ind_qty = tk.StringVar(value="1")
        r3 = ttk.Frame(t_ind)
        r3.pack(fill=tk.X)
        ttk.Label(r3, text="Pharmacy Item:").pack(side=tk.LEFT)
        ttk.Entry(r3, textvariable=self.ind_item, width=30).pack(side=tk.LEFT, padx=6)
        ttk.Label(r3, text="Qty:").pack(side=tk.LEFT)
        ttk.Entry(r3, textvariable=self.ind_qty, width=8).pack(side=tk.LEFT, padx=6)
        b_i = ttk.Button(r3, text="Save Indent", command=self._save_indent)
        b_i.pack(side=tk.LEFT)
        if not self.can_add:
            b_i.config(state=tk.DISABLED)
        self.ind_tree = ttk.Treeview(t_ind, columns=("date", "item", "qty", "time"), show="headings")
        for c, w in [("date", 100), ("item", 260), ("qty", 80), ("time", 90)]:
            self.ind_tree.heading(c, text=c.upper())
            self.ind_tree.column(c, width=w)
        self.ind_tree.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

    def _load(self) -> None:
        ipd = self.ipd_var.get().strip()
        if not ipd:
            return
        for t in (self.obs_tree, self.sch_tree, self.ind_tree):
            for r in t.get_children():
                t.delete(r)
        try:
            for obs in self.api.list_observations(ipd):
                for d in obs.get("details", []):
                    self.obs_tree.insert("", tk.END, values=(obs["obs_date"], obs["obs_time"], d.get("parameter_name") or d["parameter"], d["value"]))
            for s in self.api.list_ipd_schedules(ipd):
                self.sch_tree.insert("", tk.END, values=(s["sched_date"], s["sched_time"], s["instruction"], s["status"]))
            for ind in self.api.list_ipd_indents(ipd):
                self.ind_tree.insert("", tk.END, values=(ind["indent_date"], ind["itemname"], ind["qty"], ind["entry_time"]))
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _save_obs(self) -> None:
        try:
            self.api.save_observation({"caseno": self.ipd_var.get().strip(), "details": [{"parameter": int(self.obs_param.get() or 1), "value": self.obs_val.get().strip()}]})
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._load()

    def _save_sched(self) -> None:
        try:
            self.api.save_ipd_schedule({"ipdno": self.ipd_var.get().strip(), "instruction": self.sch_inst.get().strip()})
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._load()

    def _save_indent(self) -> None:
        try:
            self.api.save_ipd_indent({"ipdno": self.ipd_var.get().strip(), "itemname": self.ind_item.get().strip(), "qty": float(self.ind_qty.get() or 1)})
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("Success", "Data Saved !!!", parent=self)
        self._load()


class IpdCareDialog(tk.Toplevel):
    """Clone of w_treatmentipd_entry + w_ipd_diagnosis_entry."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("IPD Daily Treatment Charge & Diagnosis")
        self.geometry("920x580")
        self.api = api
        self.can_add, _, _ = _can_write(session_data, "hms_ipd")

        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        self.ipd_var = tk.StringVar()
        self.head_var = tk.StringVar(value="1")
        self.sub_var = tk.StringVar(value="1")
        self.qty_var = tk.StringVar(value="1")
        self.rate_var = tk.StringVar(value="0")
        for lbl, var, w in [("IPD No:", self.ipd_var, 12), ("Head:", self.head_var, 6), ("Subhead:", self.sub_var, 6), ("Qty:", self.qty_var, 6), ("Rate:", self.rate_var, 8)]:
            ttk.Label(top, text=lbl).pack(side=tk.LEFT, padx=(4, 2))
            ttk.Entry(top, textvariable=var, width=w).pack(side=tk.LEFT)
        ttk.Button(top, text="Load", command=self._load).pack(side=tk.LEFT, padx=6)
        b = ttk.Button(top, text="Add Charge", command=self._save)
        b.pack(side=tk.LEFT)
        if not self.can_add:
            b.config(state=tk.DISABLED)

        self.tree = ttk.Treeview(self, columns=("no", "date", "head", "subhead", "qty", "rate", "amt"), show="headings")
        for c, w in [("no", 50), ("date", 90), ("head", 140), ("subhead", 180), ("qty", 60), ("rate", 80), ("amt", 90)]:
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    def _load(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        try:
            for row in self.api.list_ipd_treatments(self.ipd_var.get().strip()):
                self.tree.insert("", tk.END, values=(row["no"], row["treat_date"], row.get("head_name") or row["head"], row.get("subhead_name") or row["subhead"], row["qty"], row["rate"], row["amount"]))
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _save(self) -> None:
        try:
            self.api.save_ipd_treatment(
                {
                    "ipdno": self.ipd_var.get().strip(),
                    "head": int(self.head_var.get() or 0),
                    "subhead": int(self.sub_var.get() or 0),
                    "qty": float(self.qty_var.get() or 1),
                    "rate": float(self.rate_var.get() or 0),
                }
            )
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._load()


class OperationDialog(tk.Toplevel):
    """Clone of w_ot_schedule + w_operation_reg."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("OT Schedule & Operation Entry")
        self.geometry("940x580")
        self.api = api
        self.can_add, _, _ = _can_write(session_data, "hms_operation")

        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        self.ipd_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.op_var = tk.StringVar()
        self.surgeon_var = tk.StringVar()
        for lbl, var, w in [("IPD No:", self.ipd_var, 12), ("Patient:", self.name_var, 18), ("Operation:", self.op_var, 20), ("Surgeon:", self.surgeon_var, 16)]:
            ttk.Label(top, text=lbl).pack(side=tk.LEFT, padx=(4, 2))
            ttk.Entry(top, textvariable=var, width=w).pack(side=tk.LEFT)
        b1 = ttk.Button(top, text="Schedule OT", command=self._save_sched)
        b1.pack(side=tk.LEFT, padx=4)
        b2 = ttk.Button(top, text="Record Operation", command=self._save_op)
        b2.pack(side=tk.LEFT)
        if not self.can_add:
            b1.config(state=tk.DISABLED)
            b2.config(state=tk.DISABLED)

        self.tree = ttk.Treeview(self, columns=("no", "ipd", "name", "operation", "surgeon", "date"), show="headings")
        for c, w in [("no", 50), ("ipd", 90), ("name", 160), ("operation", 200), ("surgeon", 140), ("date", 90)]:
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self._load()

    def _load(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        try:
            for op in self.api.list_operations():
                self.tree.insert("", tk.END, values=(op["no"], op["indoor_caseno_s"], op["name"], op["operationname"], op["operatedby"], op["op_date"]))
        except (ApiError, ServerUnreachableError):
            pass

    def _save_sched(self) -> None:
        try:
            self.api.save_ot_schedule({"indoor_caseno_s": self.ipd_var.get().strip(), "name": self.name_var.get().strip(), "operationname": self.op_var.get().strip(), "operatedby": self.surgeon_var.get().strip()})
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("Success", "Record is Saved Successfully.", parent=self)

    def _save_op(self) -> None:
        try:
            self.api.save_operation({"indoor_caseno_s": self.ipd_var.get().strip(), "name": self.name_var.get().strip(), "operationname": self.op_var.get().strip(), "operatedby": self.surgeon_var.get().strip()})
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Restrict", str(exc), parent=self)
            return
        messagebox.showinfo("Success", "Record is Saved Successfully.", parent=self)
        self._load()


class DischargeCertDialog(tk.Toplevel):
    """Clone of w_discharge_summary + Medical Certificates (Leave, Illness, Refer, Thanks, Police, Fitness, Followup)."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Discharge Summary & Medical Certificates")
        self.geometry("960x600")
        self.api = api
        self.can_add, _, _ = _can_write(session_data, "hms_discharge")

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        t_dis = ttk.Frame(nb, padding=10)
        t_cert = ttk.Frame(nb, padding=10)
        nb.add(t_dis, text="Discharge Summary")
        nb.add(t_cert, text="Certificates")

        self.dis_ipd = tk.StringVar()
        self.dis_date = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.dis_diag = tk.StringVar()
        self.dis_cond = tk.StringVar(value="Stable")
        self.dis_adv = tk.StringVar()
        for idx, (lbl, var) in enumerate([("IPD No:", self.dis_ipd), ("Discharge Date:", self.dis_date), ("Final Diagnosis:", self.dis_diag), ("Condition:", self.dis_cond), ("Advice:", self.dis_adv)]):
            ttk.Label(t_dis, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=4)
            ttk.Entry(t_dis, textvariable=var, width=48).grid(row=idx, column=1, sticky=tk.EW, pady=4)
        b_d = ttk.Button(t_dis, text="Finalize Discharge", command=self._save_discharge)
        b_d.grid(row=5, column=1, sticky=tk.E, pady=10)
        if not self.can_add:
            b_d.config(state=tk.DISABLED)

        self.c_type = tk.StringVar(value="Fitness")
        self.c_name = tk.StringVar()
        self.c_case = tk.StringVar()
        self.c_days = tk.StringVar()
        r = ttk.Frame(t_cert)
        r.pack(fill=tk.X)
        ttk.Combobox(r, textvariable=self.c_type, values=["Leave", "Illness", "Refer", "Thanks", "Police", "Fitness", "Followup"], state="readonly", width=12).pack(side=tk.LEFT, padx=4)
        ttk.Entry(r, textvariable=self.c_case, width=12).pack(side=tk.LEFT, padx=4)
        ttk.Entry(r, textvariable=self.c_name, width=22).pack(side=tk.LEFT, padx=4)
        ttk.Entry(r, textvariable=self.c_days, width=8).pack(side=tk.LEFT, padx=4)
        b_c = ttk.Button(r, text="Issue Certificate", command=self._save_cert)
        b_c.pack(side=tk.LEFT, padx=6)
        if not self.can_add:
            b_c.config(state=tk.DISABLED)

        self.cert_tree = ttk.Treeview(t_cert, columns=("srno", "status", "caseno", "name", "date", "days"), show="headings")
        for c, w in [("srno", 60), ("status", 90), ("caseno", 90), ("name", 200), ("date", 90), ("days", 70)]:
            self.cert_tree.heading(c, text=c.upper())
            self.cert_tree.column(c, width=w)
        self.cert_tree.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        self._load_certs()

    def _save_discharge(self) -> None:
        try:
            self.api.save_discharge_summary(
                {
                    "ipdno": self.dis_ipd.get().strip(),
                    "discharge_date": self.dis_date.get().strip(),
                    "diagnoses": [{"diagnosis": self.dis_diag.get().strip()}] if self.dis_diag.get().strip() else [],
                    "conditions": [{"condition_text": self.dis_cond.get().strip()}] if self.dis_cond.get().strip() else [],
                    "advice": [self.dis_adv.get().strip()] if self.dis_adv.get().strip() else [],
                    "finalize_discharge": True,
                }
            )
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        messagebox.showinfo("Discharged", "Discharge Summary saved & room released.", parent=self)

    def _load_certs(self) -> None:
        for r in self.cert_tree.get_children():
            self.cert_tree.delete(r)
        try:
            for c in self.api.list_certificates():
                self.cert_tree.insert("", tk.END, values=(c["srno"], c["status"], c["caseno"], c["name"], c["certidate"], c["restdays"]))
        except (ApiError, ServerUnreachableError):
            pass

    def _save_cert(self) -> None:
        try:
            self.api.save_certificate({"status": self.c_type.get(), "caseno": self.c_case.get().strip(), "name": self.c_name.get().strip(), "restdays": self.c_days.get().strip()})
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._load_certs()


class LabDialog(tk.Toplevel):
    """Clone of w_lab_entry + Pathology Specialty Report Entry."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Pathology Laboratory (w_lab_entry & Reports)")
        self.geometry("980x600")
        self.api = api
        self.can_add, _, _ = _can_write(session_data, "hms_lab")

        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        self.pat_var = tk.StringVar()
        self.case_var = tk.StringVar()
        self.test_var = tk.StringVar(value="CBC")
        self.chg_var = tk.StringVar(value="350")
        for lbl, var, w in [("Patient:", self.pat_var, 18), ("Case No:", self.case_var, 12), ("Test:", self.test_var, 16), ("Charge:", self.chg_var, 8)]:
            ttk.Label(top, text=lbl).pack(side=tk.LEFT, padx=(4, 2))
            ttk.Entry(top, textvariable=var, width=w).pack(side=tk.LEFT)
        b1 = ttk.Button(top, text="Register Lab", command=self._save_entry)
        b1.pack(side=tk.LEFT, padx=6)
        if not self.can_add:
            b1.config(state=tk.DISABLED)

        self.tree = ttk.Treeview(self, columns=("entryno", "labno", "date", "patient", "subtotal", "flag"), show="headings")
        for c, w in [("entryno", 70), ("labno", 70), ("date", 90), ("patient", 200), ("subtotal", 90), ("flag", 70)]:
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self._load()

    def _load(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        try:
            for e in self.api.list_lab_entries():
                self.tree.insert("", tk.END, values=(e["entryno"], e["labno"], e["entry_date"], e["patientname"], e["subtotal"], "Done" if e["flag"] else "Pending"))
        except (ApiError, ServerUnreachableError):
            pass

    def _save_entry(self) -> None:
        try:
            self.api.save_lab_entry({"patientname": self.pat_var.get().strip(), "opdcaseno": self.case_var.get().strip(), "tests": [{"test": self.test_var.get().strip(), "charge": float(self.chg_var.get() or 0)}]})
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._load()


class RadiologyDialog(tk.Toplevel):
    """Clone of w_xrayentry + w_sonoentry."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        super().__init__(parent)
        self.title("Radiology (X-Ray / Sonography)")
        self.geometry("960x580")
        self.api = api
        self.can_add, _, _ = _can_write(session_data, "hms_radiology")

        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        self.dept_var = tk.StringVar(value="XRAY")
        self.type_var = tk.StringVar(value="OPD")
        self.pat_var = tk.StringVar()
        self.reg_var = tk.StringVar(value="Chest PA")
        self.rate_var = tk.StringVar(value="400")
        ttk.Combobox(top, textvariable=self.dept_var, values=["XRAY", "SONOGRAPHY"], state="readonly", width=12).pack(side=tk.LEFT, padx=4)
        ttk.Combobox(top, textvariable=self.type_var, values=["OPD", "INDOOR", "OUTSIDE"], state="readonly", width=10).pack(side=tk.LEFT, padx=4)
        ttk.Entry(top, textvariable=self.pat_var, width=20).pack(side=tk.LEFT, padx=4)
        ttk.Entry(top, textvariable=self.reg_var, width=18).pack(side=tk.LEFT, padx=4)
        ttk.Entry(top, textvariable=self.rate_var, width=8).pack(side=tk.LEFT, padx=4)
        b = ttk.Button(top, text="Save Entry", command=self._save)
        b.pack(side=tk.LEFT, padx=6)
        if not self.can_add:
            b.config(state=tk.DISABLED)

        self.tree = ttk.Treeview(self, columns=("entryno", "dept", "casetyp", "patient", "total", "date"), show="headings")
        for c, w in [("entryno", 70), ("dept", 100), ("casetyp", 80), ("patient", 200), ("total", 90), ("date", 90)]:
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self._load()

    def _load(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        try:
            for e in self.api.list_radiology_entries():
                self.tree.insert("", tk.END, values=(e["entryno"], e["department"], e["casetyp"], e["patientname"], e["total"], e["entry_date"]))
        except (ApiError, ServerUnreachableError):
            pass

    def _save(self) -> None:
        try:
            self.api.save_radiology_entry({"department": self.dept_var.get(), "casetyp": self.type_var.get(), "patientname": self.pat_var.get().strip(), "details": [{"region": self.reg_var.get().strip(), "qty": 1, "rate": float(self.rate_var.get() or 0)}]})
        except (ValueError, ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self._load()
