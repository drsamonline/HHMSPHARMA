# Security Policy (`SECURITY.md`)

## Supported Versions

| Version | Supported | Notes |
| :--- | :---: | :--- |
| `1.0.x` (`1.0.0-slice8b`) | Yes | Current release series |
| `< 1.0.0` | No | Pre-release / legacy slices |

## Security Architecture Built Into HHMSPHARMA

- **Zero Hardcoded Credentials:** First-run setup generates a per-install 256-bit `jwt_secret` in `config.json` and requires the administrator to choose a strong password (no default admin password is shipped).
- **Password Policy & Hashing:** Passwords require at least 8 characters with uppercase, lowercase, and numeric characters, hashed using salted `scrypt` (`server/security.py`).
- **Session & Concurrency Controls:** HS256 JWT bearer tokens with configurable idle session timeout (default `30` minutes) and concurrent active-session cap (default `25`, ceiling `50`).
- **Strict RBAC & Pure-UI Client:** 10 staff roles (`shared/roles.py`) plus per-user `can_add` / `can_edit` / `can_delete` flags; `client/` never imports `sqlite3` and fails closed when the server is unreachable.
- **Tamper-Resistant Audit Trail:** `live_db/audit.db` enforces `BEFORE UPDATE` and `BEFORE DELETE` SQLite `RAISE(ABORT, ...)` triggers (`server/audit_db.py`) and rotates at `500 MB`.
- **Offline Licence Checks:** A licence key is ECDSA P-256 signed and verified against a public key compiled into the software (`shared/licence.py`), so it cannot be edited to change licensee, seats or expiry, and it is bound to one machine by an activation code hashed from the Windows `MachineGuid` and system-drive volume serial. No activation server, no outbound request, nothing to intercept (`server/licence_store.py`, `server/licence_routes.py`).
- **Login Throttle:** Five wrong passwords for one username from one computer inside fifteen minutes returns `429` with the wait time and writes a `LOGIN_THROTTLED` audit row. The counter is in memory, so restarting the server clears it rather than locking the clinic out.
- **Response Headers:** Every response carries `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and `Cache-Control: no-store`.
- **Expired Evaluation Is Read-Only, Not Off:** After the 30-day evaluation the server rejects writes with `402` while reads, reports, prints and backups continue, and `/api/v1/licence/*`, login and setup stay reachable so a key can still be entered.

## Deployment Hardening Recommendations

- Run `hms-pharmacy-server.exe` only on a trusted local NTFS drive on the Server PC (never on a network share or SMB mapped drive).
- Restrict TCP port `8765` and UDP port `5354` via Windows Firewall to your trusted clinic/pharmacy LAN subnet only.
- Enable BitLocker / full-disk encryption on the Server PC storing `live_db/` and `backups/`, and store off-PC encrypted backups for disaster recovery.
- If operating over a multi-VLAN or untrusted LAN, terminate TLS in front of Uvicorn via a local reverse proxy.
- Keep `licence.json` (next to `config.json`) inside the same protected folder as `live_db/`; it holds the activation key and the trial start date. Deleting it restarts a fresh 30-day evaluation, which is a licensing question rather than a security one, but it is the first thing to check if a clinic reports losing its licence.
- A key is bound to the server PC. Replacing or reinstalling that machine needs a re-issued key; send the new activation code rather than copying `licence.json` across, because the code will not match.

## Reporting a Vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Report privately to **`sohilmomin2000@gmail.com`** or through a GitHub Private Security Advisory on `drsamonline/HHMSPHARMA`.

Please include:
- Affected version / commit SHA
- Component (`server/`, `client/`, or packaged `.exe`) and reproduction steps
- Potential impact and any suggested mitigation

| Stage | Target |
| :--- | :--- |
| Acknowledgement | Within 48 hours |
| Initial assessment | Within 7 days |
| Critical fix target | Within 30 days |

Out of scope: physical access to an unlocked Server PC/workstation, social engineering, or third-party OS/network infrastructure outside this codebase.
