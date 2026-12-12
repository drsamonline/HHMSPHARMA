"""Pure-UI Desktop Client for Combined HMS + Pharmacy System (Slice 0).

Implements:
- LAN mDNS discovery + manual IP:port fallback (fails closed if server unreachable, never opens local DB)
- First-Run Admin Setup Wizard (when server has no System Administrator)
- w_login clone (sle_1 username, sle_2 masked password, OK, CANCEL, Enter-to-Tab)
- w_main unified MDI shell (merged HMS + Pharmacy menu structure, RBAC filtered)
- Admin dialogs: User Creation & Window Access (w_user_creation + w_windowaccess + w_user_roll),
  Backup & Restore Verification, and Append-Only Audit Log viewer.
- Headless verification via GUI_TEST_MODE=1.
"""

import os
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError
from client.licence_ui import BANNER_INTERVAL_MS, LicenceDialog, show_trial_notice


CREATOR_NAME = "Dr. Sohil Momin"
CREATOR_EMAIL = "sohilmomin2000@gmail.com"


def _first_launch_notice_path() -> str:
    """One small file records that the first-run notice already showed for this install."""
    return os.path.join(os.path.expanduser("~"), ".hms_pharmacy_notice_shown")


def _show_first_launch_notice() -> None:
    """Splash-style notice on first launch only, then remember it."""
    notice_path = _first_launch_notice_path()
    if os.path.exists(notice_path):
        return
    try:
        root = tk.Tk()
        root.withdraw()
        NoticeDialog(root)
        root.destroy()
    except Exception:
        pass
    try:
        with open(notice_path, "w", encoding="utf-8") as f:
            f.write("shown\n")
    except OSError:
        pass


class NoticeDialog(tk.Toplevel):
    """Small first-launch splash with creator and contact details."""

    def __init__(self, parent: tk.Tk) -> None:
        super().__init__(parent)
        self.title("HMS + Pharmacy")
        self.geometry("460x260")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        frame = ttk.Frame(self, padding=18)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text="HMS + Pharmacy",
            font=("Arial", 14, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        ttk.Label(
            frame,
            text="Combined Hospital Management + Pharmacy System",
            foreground="#555555",
        ).pack(anchor=tk.W, pady=(0, 18))

        ttk.Label(
            frame,
            text=f"Created by {CREATOR_NAME}",
            font=("Arial", 11),
        ).pack(anchor=tk.W, pady=(0, 2))

        ttk.Label(
            frame,
            text=f"Contact: {CREATOR_EMAIL}",
            foreground="#333333",
        ).pack(anchor=tk.W, pady=(0, 18))

        ttk.Button(frame, text="Continue", command=self.destroy).pack(anchor=tk.E)

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.after(100, self.center_on_parent)

    def center_on_parent(self) -> None:
        try:
            parent_geom = self.master.geometry()
            if parent_geom and "x" in parent_geom:
                px, py = (int(v) for v in parent_geom.split("+")[1:3])
                pw, ph = (int(v) for v in parent_geom.split("+")[0].split("x"))
                w, h = (int(v) for v in self.geometry().split("+")[0].split("x"))
                x = px + (pw - w) // 2
                y = py + (ph - h) // 2
                self.geometry(f"+ {x} {y}")
        except Exception:
            pass


from client.clinical_ui import (
    DischargeCertDialog,
    IpdCareDialog,
    LabDialog,
    NursingDialog,
    OperationDialog,
    PrescriptionDialog,
    RadiologyDialog,
)
from client.accounts_ui import AccountsDialog
from client.billing_ui import HospitalBillingDialog
from client.frontdesk_ui import FrontDeskDialog
from client.inventory_ui import InventoryDialog
from client.masters_ui import HmsMastersDialog, OrganizationAndSettingsDialog, PharmacyMastersDialog
from client.payroll_ui import PayrollDialog
from client.purchase_ui import PharmacyPurchaseDialog
from client.reports_ui import ReportsDialog
from client.sales_ui import PatientPharmacyBillDialog, PharmacyDispensaryDialog, PharmacyStockDialog
from shared.lan_discovery import discover_lan_servers
from shared.roles import ROLES
from shared.version import APP_VERSION, PRODUCT_NAME


class ServerConnectDialog(tk.Toplevel):
    """LAN discovery and manual Server IP:Port connection dialog."""

    def __init__(self, parent: tk.Tk, default_url: str = "http://127.0.0.1:8765") -> None:
        super().__init__(parent)
        self.title(f"Connect to Server - {PRODUCT_NAME}")
        self.geometry("520x320")
        self.resizable(False, False)
        self.api_client: Optional[HmsPharmacyApiClient] = None
        self.setup_needed: bool = False

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Discovered LAN Servers (mDNS):", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        self.server_list = tk.Listbox(frame, height=5)
        self.server_list.pack(fill=tk.X, pady=(4, 8))
        self.server_list.bind("<<ListboxSelect>>", self._on_select)

        url_row = ttk.Frame(frame)
        url_row.pack(fill=tk.X, pady=4)
        ttk.Label(url_row, text="Server URL (IP:Port):").pack(side=tk.LEFT)
        self.url_var = tk.StringVar(value=default_url)
        self.url_entry = ttk.Entry(url_row, textvariable=self.url_var)
        self.url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0))

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X, pady=12)
        ttk.Button(btn_row, text="Scan LAN", command=self._scan_lan).pack(side=tk.LEFT)
        ttk.Button(btn_row, text="Cancel", command=self._cancel).pack(side=tk.RIGHT)
        ttk.Button(btn_row, text="Connect", command=self._connect).pack(side=tk.RIGHT, padx=(0, 8))

        self.status_var = tk.StringVar(value="Ready to connect.")
        ttk.Label(frame, textvariable=self.status_var, foreground="#333333").pack(anchor=tk.W)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self._scan_lan()

    def _scan_lan(self) -> None:
        self.server_list.delete(0, tk.END)
        servers = discover_lan_servers(timeout_seconds=0.4)
        for srv in servers:
            self.server_list.insert(tk.END, f"http://{srv['ip']}:{srv['port']} ({srv.get('name', 'Server')})")
        if not servers:
            self.status_var.set("No LAN broadcast replies; enter Server IP:Port manually.")
        else:
            self.status_var.set(f"Found {len(servers)} LAN server(s).")

    def _on_select(self, _event: tk.Event) -> None:
        sel = self.server_list.curselection()
        if sel:
            text = self.server_list.get(sel[0])
            self.url_var.set(text.split(" ", 1)[0])

    def _connect(self) -> None:
        url = self.url_var.get().strip()
        if not url.startswith("http"):
            url = f"http://{url}"
        client = HmsPharmacyApiClient(url)
        try:
            client.handshake()
            status = client.setup_status()
        except ServerUnreachableError as exc:
            messagebox.showerror("Server Unreachable", str(exc), parent=self)
            self.status_var.set("Connection failed. No local database fallback allowed.")
            return
        except ApiError as exc:
            messagebox.showerror("Server Error", exc.detail, parent=self)
            return

        self.api_client = client
        self.setup_needed = not bool(status.get("initialized"))
        self.destroy()

    def _cancel(self) -> None:
        self.api_client = None
        self.destroy()


def password_problem(password: str, min_length: int = 8) -> str:
    """Return a short problem text for a weak password, or '' when it is strong enough."""
    if len(password) < min_length:
        return f"The admin password must be at least {min_length} characters long."
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_upper and has_lower and has_digit):
        return "The admin password needs an uppercase letter, a lowercase letter and a digit."
    return ""


def setup_form_problem(
    hospital: str, pharmacy: str, fromdate: str, todate: str, username: str, pw1: str, pw2: str
) -> str:
    """Return the first problem in the first-run form, or '' when it can be sent."""
    for label, value, low in (
        ("Hospital name", hospital, 2),
        ("Pharmacy name", pharmacy, 2),
        ("Admin username", username, 3),
    ):
        if len(value) < low:
            return f"{label} must be at least {low} characters."
    if pw1 != pw2:
        return "The two passwords do not match."
    weak = password_problem(pw1)
    if weak:
        return weak
    dates = []
    for label, value in (("Fiscal year start", fromdate), ("Fiscal year end", todate)):
        try:
            dates.append(datetime.strptime(value, "%d/%m/%Y"))
        except ValueError:
            return f"{label} must be a date as dd/MM/yyyy."
    if dates[0] >= dates[1]:
        return "The fiscal year start must be before the end."
    return ""


class FirstRunWizardDialog(tk.Toplevel):
    """First-run wizard for System Administrator and organization setup."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient) -> None:
        super().__init__(parent)
        self.title("First-Run Server Setup")
        self.geometry("540x470")
        self.resizable(False, False)
        self.api = api
        self.completed = False

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text="Set Up the Server",
            font=("Arial", 12, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 4))

        ttk.Label(
            frame,
            text="Create the first System Administrator and store the basic hospital and pharmacy details.",
            foreground="#555555",
            wraplength=510,
            justify=tk.LEFT,
        ).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(0, 8))

        intro = ttk.Label(
            frame,
            text="Run this only once on a new server. After setup, the client will ask you to log in.",
            foreground="#555555",
            wraplength=510,
            justify=tk.LEFT,
        )
        intro.grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))

        fields = [
            ("Hospital Name:", "Rudra Homeopathic Hospital"),
            ("Pharmacy Name:", "Hospital Medical Store"),
            ("Fiscal Year Start (dd/MM/yyyy):", "01/04/2026"),
            ("Fiscal Year End (dd/MM/yyyy):", "31/03/2027"),
            ("Admin Username:", "sysadmin"),
            ("Admin Password:", ""),
            ("Confirm Password:", ""),
        ]
        self.vars: List[tk.StringVar] = []
        for idx, (label, default) in enumerate(fields, start=1):
            ttk.Label(frame, text=label).grid(row=idx, column=0, sticky=tk.W, pady=4)
            var = tk.StringVar(value=default)
            show = "*" if "Password" in label else ""
            ttk.Entry(frame, textvariable=var, show=show, width=38).grid(row=idx, column=1, sticky=tk.EW, pady=4)
            self.vars.append(var)

        pw_hint = tk.StringVar()
        ttk.Label(
            frame,
            textvariable=pw_hint,
            foreground="#333333",
            wraplength=510,
            justify=tk.LEFT,
        ).grid(row=9, column=0, columnspan=2, sticky=tk.W, pady=(10, 0))
        self.pw_hint = pw_hint

        btns = ttk.Frame(frame)
        btns.grid(row=10, column=0, columnspan=2, sticky=tk.E, pady=(4, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(btns, text="Set Up Server", command=self._submit).pack(side=tk.RIGHT, padx=(0, 8))
        frame.columnconfigure(1, weight=1)

        # Keep the live hint in sync with the first password entry so the user sees the rule early.
        self.vars[5].trace_add("write", lambda *a: self._refresh_password_hint())
        self.vars[6].trace_add("write", lambda *a: self._refresh_password_hint())
        self._refresh_password_hint()

    def _refresh_password_hint(self) -> None:
        pw1 = self.vars[5].get()
        pw2 = self.vars[6].get()
        if pw1 != pw2:
            self.pw_hint.set("The two passwords must match.")
            return
        problem = password_problem(pw1)
        if problem:
            self.pw_hint.set(problem)
            return
        self.pw_hint.set("Password looks strong enough.")

    def _submit(self) -> None:
        hosp, pharm, fdt, tdt, uname, pw1, pw2 = [v.get().strip() for v in self.vars]
        problem = setup_form_problem(hosp, pharm, fdt, tdt, uname, pw1, pw2)
        if problem:
            messagebox.showwarning("Check the Details", problem, parent=self)
            return
        try:
            self.api.initialize_server(
                admin_username=uname,
                admin_password=pw1,
                hospital_name=hosp,
                pharmacy_name=pharm,
                fromdate=fdt,
                todate=tdt,
            )
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Initialization Failed", str(exc), parent=self)
            return
        self.completed = True
        messagebox.showinfo(
            "Server Ready",
            f"System Administrator '{uname}' created.\r\nThe server is initialized and ready for login.",
            parent=self,
        )
        self.destroy()


class LoginDialog(tk.Toplevel):
    """Clone of w_login.srw (sle_1 Username, sle_2 Password, OK, CANCEL)."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient) -> None:
        super().__init__(parent)
        self.title("Login - HMS + Pharmacy")
        self.geometry("420x250")
        self.resizable(False, False)
        self.api = api
        self.login_result: Optional[Dict[str, Any]] = None

        frame = ttk.Frame(self, padding=18)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text=PRODUCT_NAME, font=("Arial", 11, "bold")).pack(anchor=tk.W, pady=(0, 12))

        ttk.Label(frame, text="Username:").pack(anchor=tk.W)
        self.sle_1_var = tk.StringVar()
        self.sle_1 = ttk.Entry(frame, textvariable=self.sle_1_var, font=("Arial", 11))
        self.sle_1.pack(fill=tk.X, pady=(2, 10))

        ttk.Label(frame, text="Password:").pack(anchor=tk.W)
        self.sle_2_var = tk.StringVar()
        self.sle_2 = ttk.Entry(frame, textvariable=self.sle_2_var, show="*", font=("Arial", 11))
        self.sle_2.pack(fill=tk.X, pady=(2, 14))

        self.sle_1.bind("<Return>", lambda _e: self.sle_2.focus_set())
        self.sle_2.bind("<Return>", lambda _e: self._on_ok())
        self.bind("<Escape>", lambda _e: self._on_cancel())

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X)
        self.cb_2 = ttk.Button(btn_row, text="CANCEL", command=self._on_cancel)
        self.cb_2.pack(side=tk.RIGHT)
        self.cb_1 = ttk.Button(btn_row, text="OK", command=self._on_ok)
        self.cb_1.pack(side=tk.RIGHT, padx=(0, 8))

        self.sle_1.focus_set()
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

    def _on_ok(self) -> None:
        un = self.sle_1_var.get().strip()
        pw = self.sle_2_var.get()
        if not un or not pw:
            messagebox.showwarning("Warnning", "Wrong Username or Password !!!!", parent=self)
            return
        try:
            self.login_result = self.api.login(un, pw)
        except ApiError as exc:
            messagebox.showwarning("Warnning", exc.detail, parent=self)
            self.sle_1.focus_set()
            return
        except ServerUnreachableError as exc:
            messagebox.showerror("Server Unreachable", str(exc), parent=self)
            return
        self.destroy()

    def _on_cancel(self) -> None:
        self.login_result = None
        self.destroy()


class UserManagementDialog(tk.Toplevel):
    """Unified clone of w_user_creation + w_user_roll + w_windowaccess."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, menu_catalog: List[Dict[str, str]]) -> None:
        super().__init__(parent)
        self.title("User & RBAC Management")
        self.geometry("760x480")
        self.api = api
        self.menu_catalog = menu_catalog

        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        left = ttk.Frame(paned, padding=8)
        right = ttk.Frame(paned, padding=8)
        paned.add(left, weight=1)
        paned.add(right, weight=1)

        ttk.Label(left, text="Create New User", font=("Arial", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 8))
        ttk.Label(left, text="Username:").grid(row=1, column=0, sticky=tk.W, pady=3)
        self.u_name = tk.StringVar()
        ttk.Entry(left, textvariable=self.u_name).grid(row=1, column=1, sticky=tk.EW, pady=3)

        ttk.Label(left, text="Password:").grid(row=2, column=0, sticky=tk.W, pady=3)
        self.u_pass = tk.StringVar()
        ttk.Entry(left, textvariable=self.u_pass, show="*").grid(row=2, column=1, sticky=tk.EW, pady=3)

        ttk.Label(left, text="Role:").grid(row=3, column=0, sticky=tk.W, pady=3)
        self.u_role = tk.StringVar(value=ROLES[1])
        ttk.Combobox(left, textvariable=self.u_role, values=ROLES, state="readonly").grid(row=3, column=1, sticky=tk.EW, pady=3)

        self.c_add = tk.BooleanVar(value=True)
        self.c_edit = tk.BooleanVar(value=True)
        self.c_del = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text="Allow Add", variable=self.c_add).grid(row=4, column=1, sticky=tk.W)
        ttk.Checkbutton(left, text="Allow Edit", variable=self.c_edit).grid(row=5, column=1, sticky=tk.W)
        ttk.Checkbutton(left, text="Allow Delete", variable=self.c_del).grid(row=6, column=1, sticky=tk.W)
        ttk.Button(left, text="Save User", command=self._create_user).grid(row=7, column=1, sticky=tk.E, pady=10)
        left.columnconfigure(1, weight=1)

        ttk.Label(right, text="Existing Users", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(0, 6))
        self.tree = ttk.Treeview(right, columns=("uid", "username", "role", "active"), show="headings", height=14)
        for col, w in [("uid", 50), ("username", 120), ("role", 170), ("active", 60)]:
            self.tree.heading(col, text=col.upper())
            self.tree.column(col, width=w)
        self.tree.pack(fill=tk.BOTH, expand=True)
        ttk.Button(right, text="Refresh", command=self._refresh).pack(anchor=tk.E, pady=(6, 0))
        self._refresh()

    def _refresh(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)
        try:
            users = self.api.list_users()
        except ApiError as exc:
            messagebox.showerror("Error", exc.detail, parent=self)
            return
        for u in users:
            self.tree.insert("", tk.END, values=(u["uid"], u["username"], u["role"], "Yes" if u["is_active"] else "No"))

    def _create_user(self) -> None:
        try:
            self.api.create_user(
                username=self.u_name.get().strip(),
                password=self.u_pass.get(),
                role=self.u_role.get(),
                can_add=self.c_add.get(),
                can_edit=self.c_edit.get(),
                can_delete=self.c_del.get(),
            )
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return
        self.u_name.set("")
        self.u_pass.set("")
        self._refresh()


class AuditAndBackupDialog(tk.Toplevel):
    """Admin dialog for backup verification and append-only audit log inspection."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient) -> None:
        super().__init__(parent)
        self.title("Backup Verification & Append-Only Audit Log")
        self.geometry("880x500")
        self.api = api

        top = ttk.Frame(self, padding=8)
        top.pack(fill=tk.X)
        ttk.Button(top, text="Run Backup & Verify Restore Now", command=self._run_backup).pack(side=tk.LEFT)
        ttk.Button(top, text="Refresh Audit Log", command=self._refresh_audit).pack(side=tk.LEFT, padx=8)

        self.tree = ttk.Treeview(
            self,
            columns=("id", "ts", "user", "role", "module", "action", "record", "ip"),
            show="headings",
        )
        for col, w in [("id", 45), ("ts", 145), ("user", 100), ("role", 140), ("module", 110), ("action", 120), ("record", 80), ("ip", 100)]:
            self.tree.heading(col, text=col.upper())
            self.tree.column(col, width=w)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self._refresh_audit()

    def _run_backup(self) -> None:
        try:
            res = self.api.trigger_backup()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Backup Failed", str(exc), parent=self)
            return
        messagebox.showinfo("Backup Verified", f"Verified={res['verified']}\n{res['status_message']}", parent=self)
        self._refresh_audit()

    def _refresh_audit(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        try:
            data = self.api.list_audit(limit=200)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Audit Read Failed", str(exc), parent=self)
            return
        for row in data.get("rows", []):
            self.tree.insert(
                "",
                tk.END,
                values=(
                    row["id"],
                    row["timestamp_local"],
                    row["username"],
                    row["role"],
                    row["module"],
                    row["action"],
                    row["record_id"],
                    row["client_ip"],
                ),
            )


class MainShellWindow:
    """Main unified Hospital + Pharmacy application shell (w_main clone)."""

    def __init__(self, root: tk.Tk, api: HmsPharmacyApiClient, session_data: Dict[str, Any]) -> None:
        self.root = root
        self.api = api
        self.session = session_data
        user = session_data["user"]
        company = session_data.get("company") or {}
        perms: Dict[str, str] = user["permissions"]

        title = f"{company.get('name', 'Hospital')} + {company.get('companyname', 'Pharmacy')} ({company.get('fromdate', '')} To {company.get('todate', '')}) | User: {user['username']} [{user['role']}]"
        self.root.title(title)
        self.root.geometry("1120x700")

        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # Build merged HMS + Pharmacy + Admin menus strictly filtered by RBAC permissions
        grouped: Dict[str, List[Dict[str, str]]] = {"HMS": [], "Pharmacy": [], "Admin": []}
        for item in session_data["menu_catalog"]:
            if perms.get(item["windowid"], "X") != "X":
                grouped.setdefault(item["module"], []).append(item)

        for mod_name in ["HMS", "Pharmacy", "Admin"]:
            items = grouped.get(mod_name, [])
            if not items:
                continue
            menu = tk.Menu(menubar, tearoff=0)
            for item in items:
                wid = item["windowid"]
                access = perms[wid]
                label = f"{item['label']} ({access})"
                menu.add_command(label=label, command=lambda w=wid, lbl=item["label"]: self._open_module(w, lbl))
            if mod_name == "HMS" and any(perms.get(k, "X") != "X" for k in ("hms_case", "hms_prescription", "hms_cash", "hms_reports")):
                menu.add_separator()
                menu.add_command(
                    label="Patient Pharmacy Bills (w_patient_bill_report) (R)",
                    command=lambda: PatientPharmacyBillDialog(self.root, self.api),
                )
            if mod_name == "Admin":
                menu.add_separator()
                menu.add_command(label="Licence…", command=self._open_licence)
            menubar.add_cascade(label=mod_name, menu=menu)

        session_menu = tk.Menu(menubar, tearoff=0)
        session_menu.add_command(label="Logout", command=self._logout)
        session_menu.add_command(label="Exit", command=self._exit_app)
        menubar.add_cascade(label="Session", menu=session_menu)

        body = ttk.Frame(self.root, padding=16)
        body.pack(fill=tk.BOTH, expand=True)
        ttk.Label(body, text=f"{PRODUCT_NAME} v{APP_VERSION}", font=("Arial", 14, "bold")).pack(anchor=tk.W)
        ttk.Label(
            body,
            text=f"Connected to Server: {api.base_url} | Role: {user['role']} | Add={user['crud']['can_add']} Edit={user['crud']['can_edit']} Delete={user['crud']['can_delete']}",
        ).pack(anchor=tk.W, pady=(4, 12))

        self.module_tree = ttk.Treeview(body, columns=("module", "windowid", "label", "access"), show="headings")
        for col, w in [("module", 100), ("windowid", 160), ("label", 420), ("access", 90)]:
            self.module_tree.heading(col, text=col.upper())
            self.module_tree.column(col, width=w)
        for item in session_data["menu_catalog"]:
            acc = perms.get(item["windowid"], "X")
            if acc != "X":
                self.module_tree.insert("", tk.END, values=(item["module"], item["windowid"], item["label"], acc))
        self.module_tree.pack(fill=tk.BOTH, expand=True)
        self._start_licence_watch()

        self.root.protocol("WM_DELETE_WINDOW", self._exit_app)

    # ------------------------------------------------------------------ licence
    def _is_admin(self) -> bool:
        return self.session["user"]["role"] == "System Administrator"

    def _open_licence(self) -> None:
        dlg = LicenceDialog(self.root, self.api, can_activate=self._is_admin())
        self.root.wait_window(dlg)

    def _start_licence_watch(self) -> None:
        """Show the evaluation banner now, and again every ten minutes while it lasts."""
        try:
            status = self.api.licence_status()
        except Exception:  # noqa: BLE001 - a licence read must never stop the app from opening
            return
        self._licence_tick(status)

    def _licence_tick(self, status: Optional[Dict[str, Any]] = None) -> None:
        try:
            current = status or self.api.licence_status()
        except Exception:  # noqa: BLE001 - stay quiet and try again on the next tick
            current = {}
        if current.get("mode") in ("trial", "expired"):
            show_trial_notice(self.root, current)
        self.root.after(BANNER_INTERVAL_MS, self._licence_tick)

    def _open_module(self, windowid: str, label: str) -> None:
        if windowid == "admin_users":
            UserManagementDialog(self.root, self.api, self.session["menu_catalog"])
            return
        if windowid == "admin_settings":
            OrganizationAndSettingsDialog(self.root, self.api, self.session)
            return
        if windowid == "admin_backup":
            AuditAndBackupDialog(self.root, self.api)
            return
        if windowid == "hms_master":
            HmsMastersDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_case":
            FrontDeskDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_prescription":
            PrescriptionDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_nursing":
            NursingDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_ipd":
            IpdCareDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_operation":
            OperationDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_discharge":
            DischargeCertDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_cash":
            HospitalBillingDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_lab":
            LabDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_radiology":
            RadiologyDialog(self.root, self.api, self.session)
            return
        if windowid == "pharm_master":
            PharmacyMastersDialog(self.root, self.api, self.session)
            return
        if windowid == "pharm_dispense":
            PharmacyDispensaryDialog(self.root, self.api, self.session)
            return
        if windowid == "pharm_stock":
            PharmacyStockDialog(self.root, self.api, self.session)
            return
        if windowid in ("pharm_purchase", "pharm_returns"):
            PharmacyPurchaseDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_payroll":
            PayrollDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_inventory":
            InventoryDialog(self.root, self.api, self.session)
            return
        if windowid == "hms_reports":
            ReportsDialog(self.root, self.api, self.session)
            return
        if windowid == "pharm_accounts":
            AccountsDialog(self.root, self.api, self.session)
            return
        messagebox.showinfo(
            label,
            f"Module '{label}' ({windowid}) is registered for Phase 1 Slices 2-6.",
            parent=self.root,
        )

    def _logout(self) -> None:
        self.api.logout()
        self.root.destroy()

    def _exit_app(self) -> None:
        self.api.logout()
        self.root.destroy()


def run_gui(default_server_url: str = "http://127.0.0.1:8765") -> int:
    """Launch desktop client GUI (supports GUI_TEST_MODE=1 headless smoke verification)."""
    if os.environ.get("GUI_TEST_MODE") == "1":
        # Headless CI verification: build hidden Tk widgets & verify client imports without SQLite
        root = tk.Tk()
        root.withdraw()
        assert "sqlite3" not in os.sys.modules, "Client must never import sqlite3"
        root.update_idletasks()
        root.destroy()
        return 0

    _show_first_launch_notice()

    root = tk.Tk()
    root.withdraw()

    conn_dlg = ServerConnectDialog(root, default_url=default_server_url)
    root.wait_window(conn_dlg)
    if conn_dlg.api_client is None:
        root.destroy()
        return 1

    if conn_dlg.setup_needed:
        wiz = FirstRunWizardDialog(root, conn_dlg.api_client)
        root.wait_window(wiz)
        if not wiz.completed:
            root.destroy()
            return 1

    login_dlg = LoginDialog(root, conn_dlg.api_client)
    root.wait_window(login_dlg)
    if login_dlg.login_result is None:
        root.destroy()
        return 0

    root.deiconify()
    MainShellWindow(root, conn_dlg.api_client, login_dlg.login_result)
    root.mainloop()
    return 0
