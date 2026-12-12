"""Offline licence keys, bound to one machine.

A licence key is a short signed string:

    HHMS1.<base64url(payload json)>.<base64url(ECDSA P-256 / SHA-256 signature)>

The payload names the customer, the machine it is locked to, the tier and an
optional expiry date. The server verifies it with the public key below; only the
private key, held off this repository, can produce a valid key. Verification is
entirely local: no server, no account and no network call is involved.

Machine binding uses a code the customer can read out from the app. It is a hash
of identifiers that survive normal use but change with the machine: the Windows
MachineGuid and the volume serial number of the system drive. On a non-Windows
development machine it falls back to the host name and the network node id.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import uuid
from dataclasses import dataclass
from datetime import date, datetime

KEY_PREFIX = "HHMS1"
TRIAL_DAYS = 30
MAX_SEATS = 50

# Public half of the issuing key pair. The private half lives outside this repo.
LICENCE_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEOaY9Lc4wHL4eeR7ObqoTwJ8YRugw
Rtg8LeYyfKU+ZNVLX3h+03QpGB9A2VT05GO4RI6P8JVBMjK0NeHrWVyOJw==
-----END PUBLIC KEY-----
"""


class LicenceError(ValueError):
    """Raised when a licence key cannot be used."""


@dataclass(frozen=True)
class Licence:
    """A verified licence key."""

    licence_id: str
    licensee: str
    tier: str
    machine_code: str
    expires: date | None
    seats: int

    def days_left(self, today: date | None = None) -> int | None:
        """Return whole days until expiry, or None for a perpetual licence."""
        if self.expires is None:
            return None
        return (self.expires - (today or date.today())).days

    def is_expired(self, today: date | None = None) -> bool:
        """Return True when the expiry date has passed."""
        if self.expires is None:
            return False
        return (today or date.today()) > self.expires


def _b64u_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _windows_machine_guid() -> str:
    try:
        import winreg  # noqa: PLC0415 - Windows only
    except ImportError:
        return ""
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0),
        ) as key:
            value, _ = winreg.QueryValueEx(key, "MachineGuid")
            return str(value)
    except OSError:
        return ""


def _windows_volume_serial() -> str:
    if platform.system() != "Windows":
        return ""
    try:
        import ctypes  # noqa: PLC0415 - Windows only
        from ctypes import wintypes

        serial = wintypes.DWORD()
        root = os.environ.get("SystemDrive", "C:") + "\\"
        ok = ctypes.windll.kernel32.GetVolumeInformationW(  # type: ignore[attr-defined]
            ctypes.c_wchar_p(root),
            None,
            0,
            ctypes.byref(serial),
            None,
            None,
            None,
            0,
        )
        return f"{serial.value:08X}" if ok else ""
    except Exception:  # pragma: no cover - defensive on odd Windows installs
        return ""


def fingerprint_parts() -> list[str]:
    """Return the raw identifiers used for machine binding, strongest first."""
    parts = [_windows_machine_guid(), _windows_volume_serial()]
    if not any(parts):
        parts = [platform.node() or "", f"{uuid.getnode():012X}"]
    return [p for p in parts if p]


def machine_code() -> str:
    """Return this machine's 20-character activation code, e.g. K7QM-3XPD-9RTB-2VHA-6NLE."""
    parts = fingerprint_parts()
    if not parts:
        raise LicenceError("This machine did not report any hardware identifier.")
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).digest()
    code = base64.b32encode(digest).decode("ascii").rstrip("=")[:20]
    return "-".join(code[i : i + 4] for i in range(0, 20, 4))


def normalise_machine_code(code: str) -> str:
    """Strip spaces and dashes, upper-case, and regroup a machine code."""
    cleaned = "".join(ch for ch in (code or "").upper() if ch.isalnum())
    return "-".join(cleaned[i : i + 4] for i in range(0, len(cleaned), 4))


def _verify_signature(payload: bytes, signature: bytes) -> None:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError as exc:  # pragma: no cover - dependency is declared in pyproject
        raise LicenceError("The 'cryptography' package is required to check a licence key.") from exc

    public_key = serialization.load_pem_public_key(LICENCE_PUBLIC_KEY_PEM.encode("utf-8"))
    if not isinstance(public_key, ec.EllipticCurvePublicKey):
        raise LicenceError("The built-in licence public key is not an ECDSA key.")
    try:
        public_key.verify(signature, payload, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as exc:
        raise LicenceError("This licence key was not issued by Dr. Sohil Momin, or it was edited after issue.") from exc


def parse_licence(key: str, *, expected_machine: str | None = None, today: date | None = None) -> Licence:
    """Verify a licence key and return it, or raise LicenceError with a reason."""
    text = "".join((key or "").split())
    if not text:
        raise LicenceError("Enter a licence key first.")
    parts = text.split(".")
    if len(parts) != 3 or parts[0] != KEY_PREFIX:
        raise LicenceError(f"A licence key looks like {KEY_PREFIX}.<payload>.<signature>.")

    try:
        payload_bytes = _b64u_decode(parts[1])
        signature = _b64u_decode(parts[2])
    except Exception as exc:
        raise LicenceError("This licence key is damaged. Copy it again from the email, in one piece.") from exc

    _verify_signature(payload_bytes, signature)

    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LicenceError("The licence payload inside this key is not readable.") from exc

    expires_raw = payload.get("exp")
    expires: date | None = None
    if expires_raw:
        try:
            expires = datetime.strptime(str(expires_raw), "%Y-%m-%d").date()
        except ValueError as exc:
            raise LicenceError("The expiry date inside this key is not valid.") from exc

    licence = Licence(
        licence_id=str(payload.get("id", "")),
        licensee=str(payload.get("name", "")),
        tier=str(payload.get("tier", "full")),
        machine_code=normalise_machine_code(str(payload.get("mc", ""))),
        expires=expires,
        seats=int(payload.get("seats", MAX_SEATS) or MAX_SEATS),
    )

    if expected_machine is not None:
        wanted = normalise_machine_code(expected_machine)
        if licence.machine_code != wanted:
            raise LicenceError(
                "This key was issued for a different machine. Send the activation code shown on this "
                "computer to Dr. Momin and ask for the key to be re-issued."
            )

    if licence.is_expired(today):
        raise LicenceError(f"This licence expired on {licence.expires.isoformat()}.")

    return licence


def trial_days_left(first_run: date, today: date | None = None) -> int:
    """Return whole days of trial remaining; 0 means the trial is over."""
    remaining = TRIAL_DAYS - ((today or date.today()) - first_run).days
    return max(0, remaining)
