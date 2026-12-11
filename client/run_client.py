"""Standalone Client Executable Entrypoint (UI-only, zero SQLite access)."""

import argparse
import sys

from client.ui_app import run_gui


def main() -> int:
    parser = argparse.ArgumentParser(description="Combined HMS + Pharmacy Desktop Client")
    parser.add_argument("--server", type=str, default="http://127.0.0.1:8765", help="Server URL fallback")
    args = parser.parse_args()
    return run_gui(default_server_url=args.server)


if __name__ == "__main__":
    sys.exit(main())
