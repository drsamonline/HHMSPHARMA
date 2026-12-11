"""Slice 6C verification: payroll masters, muster, salary generation, reports and RBAC."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app

MONTH = "04/2026"
RANGE = "date_from=01/04/2026&date_to=30/04/2026"


def _setup(tmp_path: Path) -> tuple[TestClient, dict[str, str]]:
    app = create_app(base_dir=tmp_path / "server_data", enable_scheduler=False)
    tc = TestClient(app)
    tc.post(
        "/api/v1/setup/initialize",
        json={
            "admin_username": "sysadmin",
            "admin_password": "AdminPass123",
            "hospital_name": "Rudra Homeopathic Hospital",
            "pharmacy_name": "Hospital Medical Store",
            "fromdate": "01/04/2026",
            "todate": "31/03/2027",
        },
    )
    tok = tc.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "AdminPass123"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    tc.post("/api/v1/hms/payroll/designations", headers=h, json={"designation": "Staff Nurse", "basic": 30000})
    tc.post("/api/v1/hms/payroll/designations", headers=h, json={"designation": "Ward Boy", "basic": 20000})

    nurse = tc.post(
        "/api/v1/hms/payroll/employees",
        headers=h,
        json={
            "empcode": "EMP-01",
            "emp_name": "Sunita Kulkarni",
            "designation": "Staff Nurse",
            "department": "Nursing",
            "doj": "01/04/2026",
            "phone": "9876500011",
            "bank_account": "1122334455",
            "basic": 30000,
            "hra": 12000,
            "other_allow": 3000,
            "pf_percent": 12,
            "esi_percent": 0.75,
            "prof_tax": 200,
        },
    )
    assert nurse.status_code == 200, nurse.text
    ward = tc.post(
        "/api/v1/hms/payroll/employees",
        headers=h,
        json={
            "empcode": "EMP-02",
            "emp_name": "Ravi Shinde",
            "designation": "Ward Boy",
            "department": "Ward",
            "basic": 20000,
            "hra": 8000,
            "pf_percent": 12,
            "esi_percent": 0.75,
            "prof_tax": 200,
        },
    )
    assert ward.status_code == 200, ward.text
    return tc, h


def _empno(tc: TestClient, h: dict[str, str], code: str) -> int:
    return int(next(e["empno"] for e in tc.get("/api/v1/hms/payroll/employees", headers=h).json() if e["empcode"] == code))


def test_employee_master_and_attendance_validation(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    employees = tc.get("/api/v1/hms/payroll/employees", headers=h).json()
    assert {e["empcode"] for e in employees} == {"EMP-01", "EMP-02"}

    missing = tc.post("/api/v1/hms/payroll/employees", headers=h, json={"emp_name": ""})
    assert missing.status_code == 400
    bad_doj = tc.post(
        "/api/v1/hms/payroll/employees", headers=h, json={"emp_name": "Bad Date", "doj": "31/02/2026"}
    )
    assert bad_doj.status_code == 400

    empno = _empno(tc, h, "EMP-02")
    too_many = tc.post(
        "/api/v1/hms/payroll/attendance",
        headers=h,
        json={"empno": empno, "month": MONTH, "present_days": 25, "paid_leave": 10},
    )
    assert too_many.status_code == 400
    assert tc.post("/api/v1/hms/payroll/attendance", headers=h, json={"empno": empno, "month": "13/2026"}).status_code == 400

    attendance = tc.get(f"/api/v1/hms/payroll/attendance?month={MONTH}", headers=h).json()
    assert len(attendance) == 2
    assert all(row["present_days"] == 30.0 for row in attendance)  # default full month

    employee = next(e for e in tc.get("/api/v1/hms/payroll/employees", headers=h).json() if e["empcode"] == "EMP-01")
    assert employee["basic"] == 30000.0
    assert tc.delete(f"/api/v1/hms/payroll/designations/1", headers=h).status_code == 400  # assigned


def test_salary_generation_and_reports(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    nurse = _empno(tc, h, "EMP-01")
    ward = _empno(tc, h, "EMP-02")
    assert tc.post(
        "/api/v1/hms/payroll/attendance",
        headers=h,
        json={"empno": nurse, "month": MONTH, "present_days": 25, "paid_leave": 5},
    ).status_code == 200
    assert tc.post(
        "/api/v1/hms/payroll/attendance",
        headers=h,
        json={"empno": ward, "month": MONTH, "present_days": 15, "absent_days": 15},
    ).status_code == 200

    generated = tc.post("/api/v1/hms/payroll/salary/generate", headers=h, json={"month": MONTH, "mode": "BANK", "paid_date": "30/04/2026"})
    assert generated.status_code == 200, generated.text
    body = generated.json()
    assert body["row_count"] == 2
    rows = {r["empcode"]: r for r in body["rows"]}
    assert rows["EMP-01"]["gross"] == 45000.0
    assert rows["EMP-01"]["pf"] == 3600.0
    assert rows["EMP-01"]["esi"] == 337.5
    assert rows["EMP-01"]["deductions"] == 4137.5
    assert rows["EMP-01"]["net"] == 40862.5
    # 15 of 30 days paid -> half basic/HRA, PF and ESI on the reduced amounts
    assert rows["EMP-02"]["present_days"] == 15.0
    assert rows["EMP-02"]["gross"] == 14000.0
    assert rows["EMP-02"]["pf"] == 1200.0
    assert rows["EMP-02"]["esi"] == 105.0
    assert rows["EMP-02"]["net"] == 12495.0

    # Regenerating replaces the month instead of duplicating it
    again = tc.post("/api/v1/hms/payroll/salary/generate", headers=h, json={"month": MONTH}).json()
    assert again["row_count"] == 2
    assert len(tc.get(f"/api/v1/hms/payroll/salary?month={MONTH}", headers=h).json()) == 2

    register = tc.get(f"/api/v1/reports/payroll_salary_register?{RANGE}", headers=h)
    assert register.status_code == 200, register.text
    report = register.json()
    assert report["row_count"] == 2
    assert report["totals"]["gross"] == 59000.0
    assert report["totals"]["net"] == 53357.5
    assert report["totals"]["pf"] == 4800.0

    departmentwise = tc.get(f"/api/v1/reports/payroll_departmentwise?{RANGE}", headers=h).json()
    assert {r["department"] for r in departmentwise["rows"]} == {"Nursing", "Ward"}
    assert departmentwise["totals"]["net"] == 53357.5

    pf_summary = tc.get(f"/api/v1/reports/payroll_pf_summary?{RANGE}", headers=h).json()
    assert pf_summary["rows"][0]["month"] == MONTH
    assert pf_summary["totals"]["esi"] == 442.5
    assert pf_summary["totals"]["prof_tax"] == 400.0
    assert pf_summary["totals"]["deductions"] == 5642.5

    # The next month is empty until it is generated
    assert tc.get("/api/v1/reports/payroll_salary_register?date_from=01/05/2026&date_to=31/05/2026", headers=h).json()["row_count"] == 0

    payslip = tc.get(f"/api/v1/hms/payroll/payslip/{body['rows'][0]['id']}", headers=h).json()
    assert payslip["employee"]["empcode"] == body["rows"][0]["empcode"]
    assert payslip["company"]["name"] == "Rudra Homeopathic Hospital"


def test_payroll_rbac_delete_guards_and_audit(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    assert tc.post("/api/v1/hms/payroll/salary/generate", headers=h, json={"month": MONTH}).status_code == 200
    nurse = _empno(tc, h, "EMP-01")

    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "nurse6c", "password": "NursePass123", "role": "Nurse", "can_add": True, "can_edit": True, "can_delete": False},
    )
    ntok = tc.post("/api/v1/auth/login", json={"username": "nurse6c", "password": "NursePass123"}).json()["access_token"]
    nh = {"Authorization": f"Bearer {ntok}"}
    assert tc.get("/api/v1/hms/payroll/employees", headers=nh).status_code == 403
    assert tc.get(f"/api/v1/reports/payroll_salary_register?{RANGE}", headers=nh).status_code == 403
    assert tc.get("/api/v1/hms/payroll/employees").status_code == 401

    assert tc.delete(f"/api/v1/hms/payroll/employees/{nurse}", headers=h).status_code == 400  # salary exists
    assert tc.delete("/api/v1/hms/payroll/salary/999999", headers=h).status_code == 404

    salary_rows = tc.get(f"/api/v1/hms/payroll/salary?month={MONTH}", headers=h).json()
    salary_id = next(r["id"] for r in salary_rows if int(r["empno"]) == nurse)
    assert tc.delete(f"/api/v1/hms/payroll/salary/{salary_id}", headers=h).status_code == 200
    assert len(tc.get(f"/api/v1/hms/payroll/salary?month={MONTH}", headers=h).json()) == 1
    assert tc.delete(f"/api/v1/hms/payroll/employees/{nurse}", headers=h).status_code == 200

    remaining = tc.get(f"/api/v1/hms/payroll/salary?month={MONTH}", headers=h).json()[0]
    assert tc.get(f"/api/v1/hms/payroll/payslip/{remaining['id']}", headers=h).status_code == 200

    audit = tc.get("/api/v1/audit?limit=100", headers=h).json()["rows"]
    modules = {(r["module"], r["action"]) for r in audit}
    assert ("PayrollEmployee", "CREATE") in modules
    assert ("PayrollEmployee", "DELETE") in modules
    assert ("PayrollSalary", "GENERATE") in modules
    assert ("PayrollSalary", "PAYSLIP") in modules

    client_dir = Path(__file__).resolve().parents[1] / "client"
    assert "sqlite3" not in (client_dir / "payroll_ui.py").read_text(encoding="utf-8")
