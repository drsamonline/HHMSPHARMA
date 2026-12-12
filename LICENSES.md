# Third-Party Dependency License Audit (`LICENSES.md`)

> **Policy (Section 2 & R14):** Zero GPL/AGPL runtime dependencies. Every package verified via `importlib.metadata` prior to Slice 0 release.

## Runtime Dependencies (Bundled in Server/Client Executables)

| Package | Version | License | Commercial Compatibility |
| :--- | :--- | :--- | :--- |
| `fastapi` | 0.165.0 | MIT | Compatible |
| `starlette` | 1.10.0 | BSD-3-Clause | Compatible |
| `uvicorn` | 0.54.0 | BSD-3-Clause | Compatible |
| `pydantic` | 2.14.4 | MIT | Compatible |
| `pydantic_core` | 2.50.5 | MIT | Compatible |
| `PyJWT` | 2.15.1 | MIT | Compatible |
| `httpx` | 0.28.1 | BSD-3-Clause | Compatible |
| `httpcore` | 1.0.9 | BSD-3-Clause | Compatible |
| `anyio` | 4.16.0 | MIT | Compatible |
| `h11` | 0.16.0 | MIT | Compatible |
| `click` | 8.5.1 | BSD-3-Clause | Compatible |
| `idna` | 3.20 | BSD-3-Clause | Compatible |
| `certifi` | 2026.11.20 | MPL-2.0 | Compatible (weak file-level copyleft) |
| `annotated-doc` | 0.0.7 | MIT | Compatible |
| `annotated-types` | 0.8.0 | MIT | Compatible |
| `colorama` | 0.4.6 | BSD | Compatible |
| `opentelemetry-api` | 1.45.2 | Apache-2.0 | Compatible (not configured to export externally) |
| `typing-inspection` | 0.4.5 | MIT | Compatible |
| `typing_extensions` | 4.16.0 | PSF-2.0 | Compatible |
| `cryptography` | 46.0.7 | Apache-2.0 / BSD-3-Clause | Compatible (licence-key signature verification) |
| `cffi` | 2.1.1 | MIT | Compatible (pulled in by `cryptography`) |
| `pycparser` | 3.12 | BSD-3-Clause | Compatible (pulled in by `cffi`) |
| Python stdlib (`sqlite3`, `tkinter`, `hashlib`, `socket`) | 3.11.18 | PSF-2.0 | Compatible |

## Build & Test Dependencies Only (Not Redistributed as Runtime Code)

| Package | Version | License | Notes |
| :--- | :--- | :--- | :--- |
| `pytest` | 8.4.2 | MIT | Test runner only |
| `iniconfig` / `pluggy` / `packaging` / `Pygments` | — | MIT / Apache-2.0 / BSD-2-Clause | Test runner dependencies |
| `pyinstaller` | 6.22.3 | GPLv2-or-later with **Bootloader Exception** | Build tool only; Bootloader Exception explicitly allows distributing commercial/non-free standalone executables |
| `pyinstaller-hooks-contrib` | 2026.10 | Apache-2.0 OR GPL-2.0 | Selected under Apache-2.0 (build tool only) |
| `altgraph` / `pefile` / `pywin32-ctypes` / `setuptools` | — | MIT / BSD-3-Clause | Build tool dependencies |
