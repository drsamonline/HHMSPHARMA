"""Licence dialogs for the desktop client.

Two jobs: let the System Administrator read this computer's activation code and
paste a key, and remind everyone once every ten minutes that an evaluation copy
is running. Nothing here talks to the internet; the client only asks its own
server, which holds the key file.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, Optional

from client.api_client import ApiError, HmsPharmacyApiClient

CREATOR_EMAIL = "sohilmomin2000@gmail.com"
BANNER_INTERVAL_MS = 10 * 60 * 1000


class LicenceDialog(tk.Toplevel):
    """Show the licence state, this computer's activation code, and take a key."""

    def __init__(self, parent: tk.Tk, api: HmsPharmacyApiClient, *, can_activate: bool = True) -> None:
        super().__init__(parent)
        self.api = api
        self.can_activate = can_activate
        self.result: Optional[Dict[str, Any]] = None

        self.title("Licence")
        self.geometry("620x430")
        self.resizable(False, False)
        self.transient(parent)

        frame = ttk.Frame(self, padding=18)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Licence", font=("Arial", 14, "bold")).pack(anchor=tk.W)

        self.status_label = ttk.Label(frame, text="Reading licence…", foreground="#333333")
        self.status_label.pack(anchor=tk.W, pady=(6, 2))

        self.detail_label = ttk.Label(frame, text="", foreground="#555555", wraplength=580, justify=tk.LEFT)
        self.detail_label.pack(anchor=tk.W, pady=(0, 12))

        ttk.Label(frame, text="Activation code for this computer", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        code_row = ttk.Frame(frame)
        code_row.pack(fill=tk.X, pady=(4, 12))
        self.code_var = tk.StringVar(value="—")
        code_entry = ttk.Entry(code_row, textvariable=self.code_var, state="readonly", font=("Consolas", 11))
        code_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(code_row, text="Copy", command=self._copy_code).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(
            frame,
            text="Send this code to Dr. Momin with the name of your hospital, and you will get a key back.",
            foreground="#555555",
            wraplength=580,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 12))

        ttk.Label(frame, text="Licence key", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        self.key_text = tk.Text(frame, height=5, wrap=tk.CHAR, font=("Consolas", 9))
        self.key_text.pack(fill=tk.BOTH, expand=True, pady=(4, 10))

        buttons = ttk.Frame(frame)
        buttons.pack(fill=tk.X)
        self.activate_btn = ttk.Button(buttons, text="Activate", command=self._activate)
        self.activate_btn.pack(side=tk.LEFT)
        ttk.Button(buttons, text="Close", command=self.destroy).pack(side=tk.RIGHT)
        if not can_activate:
            self.activate_btn.state(["disabled"])
            ttk.Label(
                buttons,
                text="Only the System Administrator can activate a key.",
                foreground="#8a4b00",
            ).pack(side=tk.LEFT, padx=(10, 0))

        self.refresh()

    # ------------------------------------------------------------------ helpers
    def _copy_code(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.code_var.get())

    def refresh(self) -> None:
        """Re-read the licence state from the server and redraw."""
        try:
            self.result = self.api.licence_status()
        except (ApiError, Exception) as exc:  # noqa: BLE001 - shown to the user, never swallowed
            self.status_label.config(text="Could not read the licence", foreground="#a11")
            self.detail_label.config(text=str(exc))
            return

        mode = self.result.get("mode", "unknown")
        self.code_var.set(self.result.get("machine_code", "—"))
        colours = {"full": "#0a6b2d", "trial": "#8a4b00", "expired": "#a11"}
        self.status_label.config(text=self.result.get("message", mode), foreground=colours.get(mode, "#333333"))

        bits = []
        if self.result.get("licensee"):
            bits.append(f"Licensed to {self.result['licensee']} ({self.result.get('licence_id', '')})")
        if self.result.get("expires"):
            bits.append(f"Valid until {self.result['expires']} ({self.result.get('days_left')} days left)")
        elif mode == "full":
            bits.append("No expiry date.")
        if mode == "full":
            bits.append(f"Workstations allowed: {self.result.get('seats')}")
        bits.append(f"Questions: {CREATOR_EMAIL}")
        self.detail_label.config(text=" · ".join(bits))

    def _activate(self) -> None:
        key = self.key_text.get("1.0", tk.END).strip()
        if not key:
            messagebox.showinfo("Licence", "Paste the licence key first.", parent=self)
            return
        try:
            self.result = self.api.activate_licence(key)
        except ApiError as exc:
            messagebox.showerror("Licence", str(exc), parent=self)
            return
        except Exception as exc:  # noqa: BLE001 - a network drop must say so, not vanish
            messagebox.showerror("Licence", f"Could not reach the server: {exc}", parent=self)
            return
        self.key_text.delete("1.0", tk.END)
        self.refresh()
        messagebox.showinfo("Licence", self.result.get("message", "Licence activated."), parent=self)


def show_trial_notice(parent: tk.Misc, status: Dict[str, Any]) -> None:
    """One plain reminder that this is an evaluation copy."""
    mode = status.get("mode")
    if mode == "trial":
        messagebox.showwarning(
            "Evaluation copy",
            f"{status.get('message', 'This is an evaluation copy.')}\n\n"
            "Enter a licence key under Admin > Licence to keep full use.\n"
            f"Activation code for this computer: {status.get('machine_code', '')}\n"
            f"Key requests: {CREATOR_EMAIL}",
            parent=parent,
        )
    elif mode == "expired":
        messagebox.showerror(
            "Evaluation ended",
            "The 30-day evaluation has ended and the system is read-only.\n\n"
            "Enter a licence key under Admin > Licence.\n"
            f"Activation code for this computer: {status.get('machine_code', '')}\n"
            f"Key requests: {CREATOR_EMAIL}",
            parent=parent,
        )
