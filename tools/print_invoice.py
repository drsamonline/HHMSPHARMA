"""Render a pharmacy sales invoice to PDF through print-kit.

Run it with python3 (no shebang: this checkout is on a filesystem that cannot set the
executable bit, and a shebang without one is a lint finding).

    python3 tools/print_invoice.py --check
    python3 tools/print_invoice.py invoice.json -o invoice.pdf
    python3 tools/print_invoice.py invoice.json --md          # the markdown only
    python3 tools/print_invoice.py invoice.json --typ         # the .typ source

``invoice.json`` is what ``GET /api/v1/pharmacy/sales/{booktype}/{voucherno}``
returns — save that response and this prints the bill. Needs print-kit
(``PRINT_KIT=/path/to/print-kit.js``, or cloned beside this repo) and a typst
binary for it to find (``PRINT_KIT_TYPST``).

Exit 0 ok, 2 bad input, 3 print-kit or typst missing.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from server.invoice_md import invoice_to_markdown


def find_kit() -> Path | None:
    env = os.environ.get("PRINT_KIT")
    for c in ([Path(env)] if env else []) + [
        REPO_ROOT.parent / "Print-kit" / "print-kit.js",
        REPO_ROOT / "vendor" / "print-kit.js",
    ]:
        if c.is_file():
            return c
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="A pharmacy invoice as a PDF, through print-kit.")
    ap.add_argument("invoice", nargs="?", help="saved JSON response, or - for stdin")
    ap.add_argument("-o", "--out")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--typ", action="store_true")
    # A4 is what this repository's own HTML print path formats for (ADMIN_MANUAL,
    # "Print / Preview"), and it keeps a two-item bill on one page; A5 took two.
    ap.add_argument("--size", default="a4")
    ap.add_argument("--header", default="")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    kit = find_kit()
    if args.check:
        if not kit:
            print("print-kit not found. Clone drsamonline/Print-kit beside this repo, or set PRINT_KIT.")
            return 3
        r = subprocess.run(["node", str(kit), "--check"], capture_output=True, text=True, check=False)
        print((r.stdout or r.stderr).strip())
        return 0 if r.returncode == 0 else 3

    if not args.invoice:
        print("print_invoice: give a saved invoice JSON (or --check)", file=sys.stderr)
        return 2
    try:
        raw = sys.stdin.read() if args.invoice == "-" else Path(args.invoice).read_text(encoding="utf-8")
        payload = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"print_invoice: {exc}", file=sys.stderr)
        return 2
    try:
        md = invoice_to_markdown(payload, {"footer": "Computer-generated invoice."})
    except (TypeError, ValueError) as exc:
        print(f"print_invoice: {exc}", file=sys.stderr)
        return 2

    if args.md:
        sys.stdout.write(md)
        return 0
    if not kit:
        print(
            "print_invoice: print-kit not found. Clone drsamonline/Print-kit beside this repo, "
            "or set PRINT_KIT=/path/to/print-kit.js",
            file=sys.stderr,
        )
        return 3
    if not args.typ and not args.out:
        print("print_invoice: give -o invoice.pdf (or --typ)", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "invoice.md"
        src.write_text(md, encoding="utf-8")
        extra = ["--typ"] if args.typ else ["-o", str(Path(args.out).resolve())]
        r = subprocess.run(
            ["node", str(kit), str(src), *extra, "--size", args.size, "--header", args.header],
            capture_output=True, text=True, check=False,
        )
    if r.stdout:
        sys.stdout.write(r.stdout)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        print(f"print_invoice: {msg}", file=sys.stderr)
        return 3 if "typst" in msg.lower() or "print-kit" in msg.lower() else 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
