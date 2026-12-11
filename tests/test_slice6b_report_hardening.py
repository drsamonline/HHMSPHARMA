"""Slice 6B verification: legacy expiry formats, audited report runs/exports and print layout."""

import json
from pathlib import Path
from typing import Any, Dict

from fastapi.testclient import TestClient

from client.reports_ui import ReportsDialog
from server.report_db import normalize_expiry
from tests.test_slice6a_reports import RANGE, _setup


def test_normalize_expiry_accepts_legacy_formats() -> None:
    assert normalize_expiry("31/12/2027") == "20271231"
    assert normalize_expiry("12/2027") == "20271201"
    assert normalize_expiry("12-2027") == "20271201"
    assert normalize_expiry("2027-12") == "20271201"
    assert normalize_expiry("2027-12-31") == "20271231"
    assert normalize_expiry("") == ""
    assert normalize_expiry(None) == ""
    assert normalize_expiry("not a date") == ""
    assert normalize_expiry("31/02/2027") == ""


def test_expiry_report_filters_month_only_batches(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    item = tc.get("/api/v1/pharmacy/masters/items", headers=h).json()[0]
    # Legacy databases hold month-only expiry text (MM/YYYY); the API rejects it,
    # so seed the batch row directly to reproduce migrated data.
    main_db = tc.app.state.server_state.main_db
    with main_db.connect() as conn:
        conn.execute(
            "INSERT INTO balance (batchno, itemcode, lastqty, expdt, salert, purrt, mrp, distcode, location) "
            "VALUES ('ARN-M1', ?, 5.0, '01/2028', 0.0, 70.0, 112.0, 0, '')",
            (item["no"],),
        )
        conn.commit()

    # 31/12/2027 batches stay inside the year; the MM/YYYY batch sorts after them.
    through_2027 = tc.get("/api/v1/reports/pharm_expiry?date_to=31/12/2027", headers=h).json()
    assert through_2027["row_count"] == 2
    assert all(row["batchno"].startswith("ARN-0") for row in through_2027["rows"])

    through_2028 = tc.get("/api/v1/reports/pharm_expiry?date_to=31/01/2028", headers=h).json()
    assert through_2028["row_count"] == 3
    assert through_2028["rows"][-1]["batchno"] == "ARN-M1"
    assert through_2028["rows"][-1]["expdt"] == "01/2028"
    assert through_2028["totals"]["lastqty"] == 31.0


def test_report_runs_and_csv_exports_are_audited(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)

    assert tc.get(f"/api/v1/reports/opd_cash_register?{RANGE}", headers=h).status_code == 200
    runs = [
        r
        for r in tc.get("/api/v1/audit?limit=50", headers=h).json()["rows"]
        if r["module"] == "Report" and r["action"] == "RUN"
    ]
    assert runs
    detail = json.loads(runs[0]["new_value"])
    assert runs[0]["record_id"] == "opd_cash_register"
    assert detail["row_count"] == 1
    assert detail["filters"]["date_from"] == "01/04/2026"

    export = tc.get(f"/api/v1/reports/opd_cash_register/export?{RANGE}", headers=h)
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    assert 'attachment; filename="opd_cash_register.csv"' == export.headers["content-disposition"]
    lines = export.content.decode("utf-8-sig").strip().splitlines()
    assert lines[0].startswith("Memo No,")
    assert len(lines) == 3  # headings + one memo + totals
    assert lines[-1].startswith("TOTAL,")
    assert "250.00" in lines[-1]

    exports = [
        r
        for r in tc.get("/api/v1/audit?limit=50", headers=h).json()["rows"]
        if r["module"] == "Report" and r["action"] == "EXPORT"
    ]
    assert exports
    assert json.loads(exports[0]["new_value"])["format"] == "csv"
    assert exports[0]["record_id"] == "opd_cash_register"


def test_export_rbac_and_validation(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "pharm6b", "password": "PharmPass123", "role": "Pharmacist", "can_add": True, "can_edit": True, "can_delete": False},
    )
    ptok = tc.post("/api/v1/auth/login", json={"username": "pharm6b", "password": "PharmPass123"}).json()["access_token"]
    ph = {"Authorization": f"Bearer {ptok}"}

    assert tc.get(f"/api/v1/reports/pharm_sales_register/export?{RANGE}", headers=ph).status_code == 200
    assert tc.get(f"/api/v1/reports/opd_cash_register/export?{RANGE}", headers=ph).status_code == 403
    assert tc.get(f"/api/v1/reports/not_a_report/export", headers=h).status_code == 404
    assert tc.get("/api/v1/reports/opd_cash_register/export?date_to=31/02/2026", headers=h).status_code == 400
    assert tc.get("/api/v1/reports/opd_cash_register/export").status_code == 401


class _FakeDialog:
    session: Dict[str, Any] = {
        "company": {"hospital_name": "Rudra Homeopathic Hospital", "pharmacy_name": "Hospital Medical Store"}
    }


def test_print_layout_renders_totals_and_escapes_cells() -> None:
    report = {
        "report": "opd_cash_register",
        "title": "OPD Cash Register",
        "columns": [
            {"key": "patient_name", "label": "Patient", "type": "text"},
            {"key": "total", "label": "Net Total", "type": "money"},
        ],
        "rows": [
            {"patient_name": "Asha <script>alert(1)</script>", "total": 250.0},
        ],
        "totals": {"total": 250.0},
        "row_count": 1,
        "filters": {"date_from": "01/04/2026", "date_to": "30/04/2026", "doctor": "", "department": "General"},
    }
    page = ReportsDialog._print_html(_FakeDialog(), report)  # type: ignore[arg-type]
    assert "Rudra Homeopathic Hospital" in page
    assert "OPD Cash Register" in page
    assert "250.00" in page
    assert "TOTAL" in page
    assert "Department: General" in page
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page

    client_dir = Path(__file__).resolve().parents[1] / "client"
    assert "sqlite3" not in (client_dir / "reports_ui.py").read_text(encoding="utf-8")
