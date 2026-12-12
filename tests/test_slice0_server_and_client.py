"""Automated Slice 0 verification tests (Server, Auth, RBAC, Audit, Backup, Handshake, Client)."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from client.api_client import HmsPharmacyApiClient, ServerUnreachableError
from server.app import create_app
from shared.roles import ROLES
from shared.version import APP_VERSION


def _setup_client(tmp_path: Path) -> tuple[TestClient, Path]:
    data_dir = tmp_path / "server_data"
    app = create_app(base_dir=data_dir, enable_scheduler=False)
    return TestClient(app), data_dir


def test_handshake_version_compatibility(tmp_path: Path) -> None:
    tc, _ = _setup_client(tmp_path)
    resp = tc.post("/api/v1/handshake", json={"client_version": APP_VERSION})
    assert resp.status_code == 200
    body = resp.json()
    assert body["compatible"] is True
    assert body["server_version"] == APP_VERSION
    assert body["min_supported"] == "1.0.0"

    bad = tc.post("/api/v1/handshake", json={"client_version": "0.1.0"})
    assert bad.status_code == 200
    assert bad.json()["compatible"] is False


def test_first_run_setup_and_no_hardcoded_secret(tmp_path: Path) -> None:
    tc1, d1 = _setup_client(tmp_path / "inst1")
    tc2, d2 = _setup_client(tmp_path / "inst2")

    cfg1 = (d1 / "config.json").read_text(encoding="utf-8")
    cfg2 = (d2 / "config.json").read_text(encoding="utf-8")
    assert cfg1 != cfg2  # Per-install JWT secret must differ

    assert tc1.get("/api/v1/setup/status").json()["initialized"] is False

    # Weak password rejected
    weak = tc1.post(
        "/api/v1/setup/initialize",
        json={
            "admin_username": "sysadmin",
            "admin_password": "password",
            "hospital_name": "Demo Hospital",
            "pharmacy_name": "Demo Pharmacy",
            "fromdate": "01/04/2026",
            "todate": "31/03/2027",
        },
    )
    assert weak.status_code == 400

    # Valid admin setup succeeds
    ok = tc1.post(
        "/api/v1/setup/initialize",
        json={
            "admin_username": "sysadmin",
            "admin_password": "AdminPass123",
            "hospital_name": "Demo Hospital",
            "pharmacy_name": "Demo Pharmacy",
            "fromdate": "01/04/2026",
            "todate": "31/03/2027",
        },
    )
    assert ok.status_code == 200
    assert tc1.get("/api/v1/setup/status").json()["initialized"] is True

    # Cannot re-initialize
    again = tc1.post(
        "/api/v1/setup/initialize",
        json={
            "admin_username": "hacker",
            "admin_password": "AdminPass123",
            "hospital_name": "Hospital X",
            "pharmacy_name": "Pharmacy Y",
            "fromdate": "01/04/2026",
            "todate": "31/03/2027",
        },
    )
    assert again.status_code == 409


def test_auth_rbac_audit_immutability_and_backup_verify(tmp_path: Path) -> None:
    tc, data_dir = _setup_client(tmp_path)
    tc.post(
        "/api/v1/setup/initialize",
        json={
            "admin_username": "sysadmin",
            "admin_password": "AdminPass123",
            "hospital_name": "Demo Hospital",
            "pharmacy_name": "Demo Pharmacy",
            "fromdate": "01/04/2026",
            "todate": "31/03/2027",
        },
    )

    # Failed login must be rejected & logged in audit.db
    bad_login = tc.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "WrongPass1"})
    assert bad_login.status_code == 401

    # Admin login succeeds
    login_res = tc.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "AdminPass123"})
    assert login_res.status_code == 200
    admin_token = login_res.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Verify WAL mode on both SQLite DBs
    with sqlite3.connect(str(data_dir / "live_db" / "hms_pharmacy.db")) as conn:
        assert conn.execute("PRAGMA journal_mode;").fetchone()[0].lower() == "wal"
    with sqlite3.connect(str(data_dir / "live_db" / "audit.db")) as conn:
        assert conn.execute("PRAGMA journal_mode;").fetchone()[0].lower() == "wal"
        # Append-only trigger test: UPDATE and DELETE must fail
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("UPDATE audit_log SET action = 'TAMPERED' WHERE id = 1;")
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("DELETE FROM audit_log WHERE id = 1;")

    # Create a Pharmacist user and verify RBAC blocks admin endpoints
    assert len(ROLES) == 10
    cu = tc.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "pharma1",
            "password": "PharmaPass1",
            "role": "Pharmacist",
            "can_add": True,
            "can_edit": True,
            "can_delete": False,
        },
    )
    assert cu.status_code == 200

    p_login = tc.post("/api/v1/auth/login", json={"username": "pharma1", "password": "PharmaPass1"})
    assert p_login.status_code == 200
    p_data = p_login.json()
    assert p_data["user"]["permissions"]["pharm_dispense"] == "RW"
    assert p_data["user"]["permissions"]["admin_users"] == "X"
    p_headers = {"Authorization": f"Bearer {p_data['access_token']}"}
    assert tc.get("/api/v1/users", headers=p_headers).status_code == 403
    assert tc.get("/api/v1/audit", headers=p_headers).status_code == 403

    # Trigger backup & verify restore (must live outside live_db)
    bak = tc.post("/api/v1/admin/backup", headers=admin_headers)
    assert bak.status_code == 200
    bak_body = bak.json()
    assert bak_body["verified"] is True, bak_body["status_message"]
    assert Path(bak_body["backup_folder"]).parent.resolve() != (data_dir / "live_db").resolve()

    # Logout & confirm token revocation
    assert tc.post("/api/v1/auth/logout", headers=p_headers).status_code == 200
    assert tc.get("/api/v1/auth/me", headers=p_headers).status_code == 401

    # Verify audit log captured setup, failed login, logins, create user, backup, logout
    audit = tc.get("/api/v1/audit", headers=admin_headers).json()
    actions = {r["action"] for r in audit["rows"]}
    assert {"FIRST_RUN_INITIALIZE", "FAILED_LOGIN", "LOGIN", "CREATE", "BACKUP_VERIFY", "LOGOUT"}.issubset(actions)


def test_client_fails_closed_when_server_unreachable(tmp_path: Path) -> None:
    client = HmsPharmacyApiClient("http://127.0.0.1:59999", timeout=0.5)
    with pytest.raises(ServerUnreachableError):
        client.handshake()
    # Ensure no SQLite files were silently created in cwd or tmp_path
    assert list(tmp_path.glob("*.db")) == []


def test_first_run_wizard_form_check_accepts_a_valid_form() -> None:
    """The wizard validates its own form before sending; a NameError here blocks every setup."""
    from client.ui_app import setup_form_problem

    assert setup_form_problem(
        hospital="Rudra Hospital",
        pharmacy="Rudra Medical",
        username="sysadmin",
        pw1="Passw0rd1",
        pw2="Passw0rd1",
        fromdate="01/04/2026",
        todate="31/03/2027",
    ) == ""
    assert "dd/MM/yyyy" in setup_form_problem(
        hospital="Rudra Hospital",
        pharmacy="Rudra Medical",
        username="sysadmin",
        pw1="Passw0rd1",
        pw2="Passw0rd1",
        fromdate="2026-04-01",
        todate="31/03/2027",
    )


def test_gui_client_headless_test_mode() -> None:
    env = dict(os.environ)
    env["GUI_TEST_MODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "client.run_client"],
        cwd=str(Path(__file__).resolve().parents[1]),
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
