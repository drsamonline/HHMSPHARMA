"""Standalone Server Executable Entrypoint (Server PC ONLY)."""

import argparse
import getpass
import sys
from pathlib import Path

import uvicorn

from server.app import create_app
from server.config import default_base_dir, load_or_create_config, save_config
from shared.lan_discovery import LanDiscoveryResponder
from server.main_db import MainDatabase
from server.security import hash_password, validate_password_policy
from shared.version import APP_VERSION


def run_cli_first_run_wizard(base_dir: Path) -> None:
    """Interactive console setup wizard when no System Administrator exists yet."""
    cfg, cfg_path = load_or_create_config(base_dir)
    main_db = MainDatabase(cfg.db_path)
    if main_db.is_initialized():
        return

    print("============================================================")
    print(f" HMS + Pharmacy Server First-Run Setup (v{APP_VERSION})")
    print("============================================================")
    hospital_name = input("Hospital Name [Rudra Homeopathic Hospital]: ").strip() or "Rudra Homeopathic Hospital"
    pharmacy_name = input("Pharmacy Store Name [Hospital Medical Store]: ").strip() or "Hospital Medical Store"
    fromdate = input("Financial Year Start (dd/MM/yyyy) [01/04/2026]: ").strip() or "01/04/2026"
    todate = input("Financial Year End (dd/MM/yyyy) [31/03/2027]: ").strip() or "31/03/2027"
    admin_user = input("System Administrator Username [sysadmin]: ").strip() or "sysadmin"

    while True:
        pw1 = getpass.getpass("System Administrator Password (min 8 chars, upper+lower+digit): ")
        pw2 = getpass.getpass("Confirm Password: ")
        if pw1 != pw2:
            print("Passwords do not match. Try again.")
            continue
        try:
            validate_password_policy(pw1, cfg.min_password_length)
            break
        except ValueError as exc:
            print(f"Policy error: {exc}")

    main_db.initialize_first_run(
        admin_username=admin_user,
        admin_password_hash=hash_password(pw1),
        hospital_name=hospital_name,
        pharmacy_name=pharmacy_name,
        fromdate=fromdate,
        todate=todate,
        max_concurrent_users=cfg.max_concurrent_users,
        session_timeout_minutes=cfg.session_timeout_minutes,
    )
    cfg.initialized = True
    save_config(cfg, cfg_path)
    print(f"[OK] Server initialized. Admin account '{admin_user}' created.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Combined HMS + Pharmacy LAN Server")
    parser.add_argument("--data-dir", type=str, default=None, help="Local server data directory")
    parser.add_argument("--host", type=str, default=None, help="Bind LAN IP (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="Bind TCP port (default 8765)")
    parser.add_argument("--init-only", action="store_true", help="Run first-run wizard and exit")
    args = parser.parse_args()

    base_dir = Path(args.data_dir).resolve() if args.data_dir else default_base_dir()
    cfg, cfg_path = load_or_create_config(base_dir)
    if args.host:
        cfg.host = args.host
    if args.port:
        cfg.port = args.port
    save_config(cfg, cfg_path)

    if args.init_only:
        run_cli_first_run_wizard(base_dir)
        return 0

    app = create_app(base_dir=base_dir, enable_scheduler=True)
    responder = LanDiscoveryResponder(server_port=cfg.port)
    responder.start()
    try:
        uvicorn.run(app, host=cfg.host, port=cfg.port, log_level="info")
    finally:
        responder.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
