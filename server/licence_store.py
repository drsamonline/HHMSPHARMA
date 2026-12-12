"""Licence state for this installation: trial clock, activated key, seat count.

State lives in ``licence.json`` next to ``config.json`` on the server PC. Nothing
here talks to the network: the file records when this installation was first run
and which licence key, if any, has been activated on this machine.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Optional

from shared.licence import (
    MAX_SEATS,
    Licence,
    LicenceError,
    machine_code,
    normalise_machine_code,
    parse_licence,
    trial_days_left,
)

LICENCE_FILE = "licence.json"


class LicenceStore:
    """Read, write and evaluate the licence for one installation."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self.path = self.base_dir / LICENCE_FILE
        self._data: Dict[str, Any] = self._load()
        self._status_cache: tuple[tuple[str, str, str], Dict[str, Any]] | None = None

    # ------------------------------------------------------------------ storage
    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return raw
            except (OSError, json.JSONDecodeError):
                # A damaged file must not lock a clinic out; start a fresh trial clock
                # and keep the damaged copy for support.
                try:
                    self.path.rename(self.path.with_suffix(".json.damaged"))
                except OSError:
                    pass
        data: Dict[str, Any] = {"first_run": date.today().isoformat(), "key": "", "activated_at": ""}
        self._write(data)
        return data

    def _write(self, data: Dict[str, Any]) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    # -------------------------------------------------------------------- state
    @property
    def key(self) -> str:
        """Return the stored licence key, if one has been activated."""
        return str(self._data.get("key", "") or "")

    def first_run(self) -> date:
        """Return the date this installation first started."""
        raw = str(self._data.get("first_run", "")) or date.today().isoformat()
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            return date.today()

    def this_machine(self) -> str:
        """Return this machine's activation code."""
        return machine_code()

    def current_licence(self) -> Optional[Licence]:
        """Return the activated licence if it still verifies on this machine."""
        if not self.key:
            return None
        try:
            return parse_licence(self.key, expected_machine=self.this_machine())
        except LicenceError:
            return None

    def activate(self, key: str) -> Licence:
        """Verify a key against this machine and store it, or raise LicenceError."""
        licence = parse_licence(key, expected_machine=self.this_machine())
        self._data["key"] = "".join(key.split())
        self._data["activated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._write(self._data)
        self._status_cache = None
        return licence

    def status(self) -> Dict[str, Any]:
        """Return the licence state the client shows and the server enforces."""
        memo_key = (self.key, self.first_run().isoformat(), date.today().isoformat())
        if self._status_cache is not None and self._status_cache[0] == memo_key:
            return dict(self._status_cache[1])
        result = self._compute_status()
        self._status_cache = (memo_key, result)
        return dict(result)

    def _compute_status(self) -> Dict[str, Any]:
        licence = self.current_licence()
        machine = self.this_machine()
        if licence is not None:
            return {
                "mode": "full",
                "tier": licence.tier,
                "licensee": licence.licensee,
                "licence_id": licence.licence_id,
                "expires": licence.expires.isoformat() if licence.expires else None,
                "days_left": licence.days_left(),
                "seats": min(licence.seats, MAX_SEATS),
                "machine_code": machine,
                "message": f"Licensed to {licence.licensee}.",
            }

        remaining = trial_days_left(self.first_run())
        if remaining > 0:
            return {
                "mode": "trial",
                "tier": "trial",
                "licensee": "",
                "licence_id": "",
                "expires": None,
                "days_left": remaining,
                "seats": 1,
                "machine_code": machine,
                "message": f"Evaluation copy: {remaining} day{'s' if remaining != 1 else ''} left.",
            }
        return {
            "mode": "expired",
            "tier": "expired",
            "licensee": "",
            "licence_id": "",
            "expires": None,
            "days_left": 0,
            "seats": 0,
            "machine_code": machine,
            "message": "The 30-day evaluation has ended. Enter a licence key to carry on recording.",
        }

    def is_read_only(self) -> bool:
        """Return True when the trial has ended and no valid key is present."""
        return self.status()["mode"] == "expired"


def machine_code_or_placeholder() -> str:
    """Return the machine code, or a readable placeholder if hardware is unreadable."""
    try:
        return machine_code()
    except LicenceError:
        return "UNAVAILABLE"


__all__ = ["LicenceStore", "LICENCE_FILE", "normalise_machine_code", "machine_code_or_placeholder"]
