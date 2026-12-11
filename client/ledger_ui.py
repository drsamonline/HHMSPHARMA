"""Ledger statement window shared by the accounting dialog and the report viewer.

Pure HTTP client: the statement is rendered by the server, this module only draws it.
"""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, Optional

from client.api_client import ApiError, HmsPharmacyApiClient, ServerUnreachableError


class LedgerStatementWindow(tk.Toplevel):
    """Running-balance statement for one ledger over a date range."""

    def __init__(
        self,
        parent: tk.Tk,
        api: HmsPharmacyApiClient,
        acc_code: int,
        date_from: str = "",
        date_to: str = "",
        title_name: str = "",
    ) -> None:
        super().__init__(parent)
        self.geometry("880x440")
        self.title(f"Ledger Statement - {title_name or acc_code}")
        try:
            data = api.ledger_statement(int(acc_code), date_from=date_from, date_to=date_to)
        except (ApiError, ServerUnreachableError) as exc:
            self.destroy()
            messagebox.showerror("Ledger Statement", str(exc), parent=parent)
            return
        ledger: Dict[str, Any] = data.get("ledger") or {}
        self.title(f"Ledger Statement - {ledger.get('name') or title_name or acc_code}")

        top = ttk.Frame(self, padding=6)
        top.pack(fill=tk.X)
        scope = " to ".join(part for part in (date_from, date_to) if part) or "All dates"
        ttk.Label(
            top,
            text=(
                f"{ledger.get('name', '')}  |  Group: {ledger.get('group_name', '')}  |  {scope}"
            ),
        ).pack(anchor=tk.W)

        tree = ttk.Treeview(
            self,
            columns=("date", "vtype", "vno", "narration", "debit", "credit", "balance"),
            show="headings",
        )
        for col, label, width, anchor in [
            ("date", "Date", 90, tk.W),
            ("vtype", "Type", 90, tk.W),
            ("vno", "Voucher", 70, tk.W),
            ("narration", "Narration", 300, tk.W),
            ("debit", "Debit", 90, tk.E),
            ("credit", "Credit", 90, tk.E),
            ("balance", "Balance", 100, tk.E),
        ]:
            tree.heading(col, text=label)
            tree.column(col, width=width, anchor=anchor)
        for row in data.get("rows", []):
            tree.insert(
                "",
                tk.END,
                values=(
                    row["date"],
                    row["trans_type"],
                    row["voucher_no"],
                    row["narration"],
                    f"{float(row['debit'] or 0.0):.2f}",
                    f"{float(row['credit'] or 0.0):.2f}",
                    f"{float(row.get('balance') or 0.0):.2f}",
                ),
            )
        tree.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        opening: Optional[float] = data.get("opening")
        if opening is None:
            signed = float(ledger.get("openingbal") or 0.0)
            opening = signed if str(ledger.get("drcr")).upper() == "DR" else -signed
        ttk.Label(
            self,
            text=(
                f"Opening: {opening:.2f} {ledger.get('drcr') or ''}    "
                f"Closing: {float(data.get('closing') or 0.0):.2f}"
            ),
        ).pack(anchor=tk.W, padx=6, pady=(0, 6))
