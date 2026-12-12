# Contributing to HHMSPHARMA (`CONTRIBUTING.md`)

Thank you for your interest in contributing to `HHMSPHARMA`.

## Before You Contribute

By submitting a pull request or patch, you agree that your contribution is licensed to the project under the repository's `LICENSE` (`inbound = outbound`: you keep your copyright and grant the project a perpetual, worldwide, royalty-free licence to use, modify, and distribute your contribution under the project's terms).

## What We Do Not Accept

- Code copied from GPL/AGPL or incompatible repositories (see `LICENSES.md` — runtime dependencies must remain GPL/AGPL-free).
- Real patient records, clinical data, phone numbers, credentials, or production SQLite `.db` files in test fixtures or commits.
- Client-side `sqlite3` imports (`client/` must stay pure HTTP UI).

## Local Development Setup

Requires Python `3.11` and [`uv`](https://docs.astral.sh/uv/):

```powershell
# 1. Install locked dependencies
uv sync --locked

# 2. Run the full test suite (all 14 slices, 56 tests)
uv run pytest tests -q

# 3. Verify headless client UI smoke check
$env:GUI_TEST_MODE = "1"
uv run python -m client.run_client

# 4. Run server & client locally from source
uv run python -m server.run_server --data-dir .\server_data --host 127.0.0.1 --port 8765
uv run python -m client.run_client --server http://127.0.0.1:8765
```

## Packaging Windows Executables

```powershell
uv run pyinstaller --noconfirm hms-pharmacy-server.spec
uv run pyinstaller --noconfirm hms-pharmacy-client.spec
```

## Pull Request Checklist

1. Keep changes scoped to the slice/module and add or update tests in `tests/`.
2. Ensure `uv run pytest tests -q` passes completely (all 43+ tests green).
3. Update `TECH_DOCS.md`, `ADMIN_MANUAL.md`, or `CHANGELOG.md` if endpoints, settings, or workflows change.
4. Keep `PRIVACY.md` and `SECURITY.md` accurate if any storage or network behaviour changes.
