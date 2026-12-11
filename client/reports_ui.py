"""Read-only report viewer (pure HTTP client, no local database access)."""

import html
import tempfile
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError
from client.ledger_ui import LedgerStatementWindow

NUMERIC_TYPES = {"int", "number", "money"}

# Reports whose rows name a ledger and can be drilled down to its statement.
DRILLDOWN_REPORTS = {"acct_trial_balance", "acct_day_book", "acct_cash_bank_book"}


def _format_cell(value: Any, col_type: str) -> str:
    if value is None:
        return ""
    if col_type == "money":
        try:
            return f"{float(value):.2f}"
        except (TypeError, ValueError):
            return str(value)
    if col_type == "number":
        try:
            num = float(value)
            return str(int(num)) if num.is_integer() else f"{num:.3f}".rstrip("0").rstrip(".")
        except (TypeError, ValueError):
            return str(value)
    return str(value)


class ReportsDialog(tk.Toplevel):
    """Generic grouped report viewer with date/filter entries and CSV export."""

    def __init__(
        self,
        parent: tk.Tk,
        api: HmsPharmacyApiClient,
        session: Optional[Dict[str, Any]] = None,
        default_group: str = "",
    ) -> None:
        super().__init__(parent)
        self.title("HMS & Pharmacy Reports")
        self.geometry("1180x700")
        self.api = api
        self.session = session or {}
        self.default_group = default_group
        self.catalog: List[Dict[str, Any]] = []
        self.current_report: Optional[Dict[str, Any]] = None
        self.current_rows: List[Dict[str, Any]] = []
        self._ledgers: List[Dict[str, Any]] = []

        perms = (self.session.get("user") or {}).get("permissions") or {}
        company = self.session.get("company") or {}

        top = ttk.Frame(self, padding=8)
        top.pack(fill=tk.X)
        ttk.Label(top, text="From (dd/MM/yyyy):").pack(side=tk.LEFT)
        self.date_from_var = tk.StringVar(value=company.get("fromdate", ""))
        ttk.Entry(top, textvariable=self.date_from_var, width=12).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(top, text="To (dd/MM/yyyy):").pack(side=tk.LEFT)
        self.date_to_var = tk.StringVar(value=company.get("todate", ""))
        ttk.Entry(top, textvariable=self.date_to_var, width=12).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(top, text="Doctor:").pack(side=tk.LEFT)
        self.doctor_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.doctor_var, width=16).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(top, text="Department:").pack(side=tk.LEFT)
        self.department_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.department_var, width=16).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(top, text="Export CSV", command=self.export_csv).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(top, text="Print / Preview", command=self.print_report).pack(side=tk.LEFT, padx=(4, 0))

        body = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        left = ttk.Frame(body, width=300)
        right = ttk.Frame(body)
        body.add(left, weight=0)
        body.add(right, weight=1)

        ttk.Label(left, text="Available Reports", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(0, 4))
        self.report_tree = ttk.Treeview(left, show="tree", height=24)
        self.report_tree.pack(fill=tk.BOTH, expand=True)
        self.report_tree.bind("<<TreeviewSelect>>", self._on_report_select)

        self.tree = ttk.Treeview(right, show="headings")
        vsb = ttk.Scrollbar(right, orient=tk.VERTICAL, command=self.tree.yview)
        hsb = ttk.Scrollbar(right, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<Double-1>", self._drill_down)
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        self.summary_var = tk.StringVar(value="Select a report, then Refresh.")
        ttk.Label(right, textvariable=self.summary_var).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(4, 0))

        self._load_catalog(perms)

    # ------------------------------------------------------------------
    def _load_catalog(self, perms: Dict[str, str]) -> None:
        try:
            data = self.api.report_catalog()
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Report Catalog Failed", str(exc), parent=self)
            return
        self.catalog = [
            item
            for item in data.get("reports", [])
            if not perms or perms.get(item.get("permission", ""), "X") in ("R", "RW")
        ]
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for item in self.catalog:
            groups.setdefault(item["group"], []).append(item)

        self.report_tree.delete(*self.report_tree.get_children())
        first_iid: Optional[str] = None
        default_iid: Optional[str] = None
        for group in ("OPD", "IPD", "Pharmacy", "Accounts", "Payroll", "Inventory"):
            items = groups.get(group, [])
            if not items:
                continue
            gid = f"group::{group}"
            self.report_tree.insert("", tk.END, iid=gid, text=group, open=True)
            for item in items:
                iid = f"report::{item['key']}"
                self.report_tree.insert("", tk.END, iid=iid, parent=gid, text=item["title"])
                if first_iid is None:
                    first_iid = iid
                if group == self.default_group and default_iid is None:
                    default_iid = iid
        target = default_iid or first_iid
        if target:
            self.report_tree.selection_set(target)
            self.report_tree.focus(target)
            self.refresh()

    def _selected_report(self) -> Optional[Dict[str, Any]]:
        sel = self.report_tree.selection()
        if not sel or not sel[0].startswith("report::"):
            return None
        key = sel[0].split("::", 1)[1]
        return next((item for item in self.catalog if item["key"] == key), None)

    def _on_report_select(self, _event: tk.Event) -> None:
        if self._selected_report() is not None:
            self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        report = self._selected_report()
        if report is None:
            self.summary_var.set("Select a report from the list.")
            return
        try:
            data = self.api.run_report(
                report["key"],
                date_from=self.date_from_var.get().strip(),
                date_to=self.date_to_var.get().strip(),
                doctor=self.doctor_var.get().strip(),
                department=self.department_var.get().strip(),
            )
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Report Failed", str(exc), parent=self)
            return
        self.current_report = data
        self.current_rows = list(data.get("rows", []))
        self._render(data)

    def _render(self, data: Dict[str, Any]) -> None:
        columns: List[Dict[str, str]] = data.get("columns", [])
        keys = [col["key"] for col in columns]
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = keys
        for col in columns:
            numeric = col.get("type") in NUMERIC_TYPES
            self.tree.heading(col["key"], text=col.get("label", col["key"]))
            width = 120 if col.get("type") == "money" else (80 if numeric else 140)
            self.tree.column(col["key"], width=width, anchor=tk.E if numeric else tk.W)

        for row in data.get("rows", []):
            self.tree.insert(
                "",
                tk.END,
                values=[_format_cell(row.get(key), col.get("type", "text")) for key, col in zip(keys, columns)],
            )

        totals: Dict[str, Any] = data.get("totals") or {}
        if totals and keys:
            totals_row = ["TOTAL"]
            for key in keys[1:]:
                col_type = next((c.get("type", "text") for c in columns if c["key"] == key), "text")
                totals_row.append(_format_cell(totals.get(key, ""), col_type))
            self.tree.insert("", tk.END, values=totals_row)

        extra = [f"{k}={v}" for k, v in totals.items() if k not in keys]
        summary = (
            f"{data.get('title', '')} | rows={data.get('row_count', 0)}"
            f" | {data.get('date_from', '') or '...'} to {data.get('date_to', '') or '...'}"
        )
        if extra:
            summary += " | " + ", ".join(extra)
        if data.get("report") in DRILLDOWN_REPORTS:
            summary += " | double-click a row for its ledger statement"
        self.summary_var.set(summary)

    # ------------------------------------------------------------------
    def _ledger_list(self) -> List[Dict[str, Any]]:
        if not self._ledgers:
            try:
                self._ledgers = self.api.list_account_ledgers()
            except (ApiError, ServerUnreachableError) as exc:
                messagebox.showerror("Ledger Statement", str(exc), parent=self)
                return []
        return self._ledgers

    def _drill_down(self, _event: tk.Event) -> None:
        report = self._selected_report()
        if report is None or report["key"] not in DRILLDOWN_REPORTS:
            return
        sel = self.tree.selection()
        if not sel:
            return
        index = self.tree.index(sel[0])
        if index >= len(self.current_rows):
            return
        row = self.current_rows[index]
        acc_code = row.get("acc_code")
        if not acc_code:
            name = str(row.get("account") or "").strip()
            ledger = next((l for l in self._ledger_list() if l["name"] == name), None)
            if ledger is None:
                messagebox.showinfo("Ledger Statement", "Select a row that names a ledger.", parent=self)
                return
            acc_code = ledger["acc_code"]
        filters = self._filters()
        LedgerStatementWindow(
            self,
            self.api,
            int(acc_code),
            date_from=filters["date_from"],
            date_to=filters["date_to"],
            title_name=str(row.get("account") or ""),
        )

    # ------------------------------------------------------------------
    def _filters(self) -> Dict[str, str]:
        applied = (self.current_report or {}).get("filters") or {}
        return {
            "date_from": applied.get("date_from", ""),
            "date_to": applied.get("date_to", ""),
            "doctor": applied.get("doctor", ""),
            "department": applied.get("department", ""),
        }

    def export_csv(self) -> None:
        if not self.current_report:
            messagebox.showinfo("Export CSV", "Run a report first.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Export Report to CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"{self.current_report.get('report', 'report')}.csv",
        )
        if not path:
            return
        # Server renders the CSV so the export itself lands in the audit trail (EXPORT).
        filters = self._filters()
        try:
            content = self.api.export_report(self.current_report["report"], **filters)
        except (ApiError, ServerUnreachableError) as exc:
            messagebox.showerror("Export Failed", str(exc), parent=self)
            return
        try:
            Path(path).write_bytes(content)
        except OSError as exc:
            messagebox.showerror("Export Failed", str(exc), parent=self)
            return
        messagebox.showinfo("Export CSV", f"Saved report to:\n{path}", parent=self)

    def print_report(self) -> None:
        if not self.current_report:
            messagebox.showinfo("Print / Preview", "Run a report first.", parent=self)
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = self.current_report.get("report", "report")
        path = Path(tempfile.gettempdir()) / f"hms_report_{name}_{stamp}.html"
        try:
            path.write_text(self._print_html(self.current_report), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Print Failed", str(exc), parent=self)
            return
        webbrowser.open(path.as_uri())

    def _print_html(self, data: Dict[str, Any]) -> str:
        company = self.session.get("company") or {}
        hospital = company.get("hospital_name") or "Hospital"
        pharmacy = company.get("pharmacy_name") or ""
        columns: List[Dict[str, str]] = data.get("columns", [])
        filters = data.get("filters") or {}
        scope = " to ".join(v for v in (filters.get("date_from", ""), filters.get("date_to", "")) if v) or "All dates"
        extra = [
            f"{label}: {filters[key]}"
            for key, label in (("doctor", "Doctor"), ("department", "Department"))
            if filters.get(key)
        ]

        head = "".join(f"<th class='{'num' if col.get('type') in NUMERIC_TYPES else ''}'>{html.escape(col.get('label', col['key']))}</th>" for col in columns)
        body: List[str] = []
        for row in data.get("rows", []):
            cells = "".join(
                f"<td class='{'num' if col.get('type') in NUMERIC_TYPES else ''}'>{html.escape(_format_cell(row.get(col['key']), col.get('type', 'text')))}</td>"
                for col in columns
            )
            body.append(f"<tr>{cells}</tr>")
        totals = data.get("totals") or {}
        foot = ""
        if totals and columns:
            cells = "<td>TOTAL</td>" + "".join(
                f"<td class='num'>{html.escape(_format_cell(totals.get(col['key'], ''), col.get('type', 'text')))}</td>"
                for col in columns[1:]
            )
            foot = f"<tfoot><tr>{cells}</tr></tfoot>"
        meta = " &middot; ".join(html.escape(part) for part in [scope, *extra] if part)
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{html.escape(data.get('title', 'Report'))}</title>
<style>
  body {{ font-family: Arial, sans-serif; margin: 18px; color: #111; }}
  h1 {{ font-size: 18px; margin: 0; }}
  h2 {{ font-size: 15px; margin: 4px 0 2px; }}
  .meta {{ font-size: 12px; color: #444; margin-bottom: 10px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 11px; }}
  th, td {{ border: 1px solid #999; padding: 3px 5px; text-align: left; }}
  th {{ background: #eee; }}
  td.num, th.num {{ text-align: right; }}
  tfoot td {{ font-weight: bold; background: #f6f6f6; }}
  .actions {{ margin-bottom: 10px; }}
  @media print {{ .actions {{ display: none; }} body {{ margin: 0; }} }}
</style></head>
<body onload="window.print()">
<div class="actions"><button onclick="window.print()">Print</button></div>
<h1>{html.escape(hospital)}</h1>
<div class="meta">{html.escape(pharmacy)}</div>
<h2>{html.escape(data.get('title', 'Report'))}</h2>
<div class="meta">{meta} &middot; rows: {data.get('row_count', 0)} &middot; printed {datetime.now().strftime('%d/%m/%Y %H:%M')}</div>
<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody>{foot}</table>
</body></html>
"""
