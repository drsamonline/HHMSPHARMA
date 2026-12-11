"""Automated Slice 5B verification tests (Hospital OPD/IPD cash memos, deposits, insurance, RBAC)."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app


def _setup(tmp_path: Path) -> tuple[TestClient, dict[str, str], dict[str, int]]:
    data_dir = tmp_path / "server_data"
    app = create_app(base_dir=data_dir, enable_scheduler=False)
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

    dep = tc.post("/api/v1/hms/masters/departments", headers=h, json={"department_name": "General"}).json()
    doc = tc.post(
        "/api/v1/hms/masters/doctors",
        headers=h,
        json={"dr_name": "Dr. R. Joshi", "department_name": dep["department_name"], "casefee": 300.0, "casefee_old": 100.0, "days": 15, "type": "RMO"},
    ).json()
    stay = tc.post("/api/v1/hms/masters/stay-types", headers=h, json={"ward": "General Ward", "charge": 800.0}).json()
    tc.post("/api/v1/hms/masters/rooms", headers=h, json={"room": "GW-01", "ward": stay["code"], "flag": 0})

    opd_charges = tc.get("/api/v1/hms/masters/opdcharge", headers=h).json()
    for c in opd_charges:
        if c["charges"] == "Case Fee":
            tc.post("/api/v1/hms/masters/opdcharge", headers=h, json={"code": c["code"], "charges": "Case Fee", "rate": 300.0})
    dressing = tc.post("/api/v1/hms/masters/opdcharge", headers=h, json={"charges": "Dressing Charge", "rate": 100.0}).json()
    heads = tc.get("/api/v1/hms/masters/chargehead", headers=h).json()
    head = next(c for c in heads if c["head"] == "Room Charge")
    charge = tc.post(
        "/api/v1/hms/masters/chargesmaster", headers=h, json={"head": head["no"], "charges": "General Ward Bed Charge"}
    ).json()
    ins = tc.post("/api/v1/hms/masters/inscompany", headers=h, json={"name": "Star Health Insurance", "city": "Mumbai"}).json()

    opd = tc.post(
        "/api/v1/hms/opd-cases",
        headers=h,
        json={"reg_date": "06/04/2026", "casetype": "New", "cons_doctor": doc["drno"], "name": "Asha Mehta", "gender": "Female", "age": "32", "phone": "9876543210"},
    ).json()
    ipd = tc.post(
        "/api/v1/hms/ipd-cases",
        headers=h,
        json={
            "admission_date": "07/04/2026",
            "cons_doctor": doc["drno"],
            "name": "Ramesh Patel",
            "gender": "Male",
            "age": "58",
            "stay_type": stay["code"],
            "room": "GW-01",
            "caseno2": opd["caseno2"],
        },
    ).json()
    return tc, h, {
        "opd": opd["caseno2"],
        "ipd": ipd["ipdno2"],
        "ins_code": ins["code"],
        "charge_code": charge["code"],
        "dressing_code": dressing["code"],
        "drno": doc["drno"],
    }


def test_opd_cash_memo_deposit_adjustment_and_reversal(tmp_path: Path) -> None:
    tc, h, ids = _setup(tmp_path)

    dep = tc.post(
        "/api/v1/hms/billing/deposits/OPD",
        headers=h,
        json={"date": "06/04/2026", "indoorcaseno": ids["opd"], "amount": 500, "mode": "CASH"},
    )
    assert dep.status_code == 200, dep.text
    assert dep.json()["receiptno"] == 1
    assert dep.json()["type"] == "Deposit"

    bal = tc.get(f"/api/v1/hms/billing/deposit-balance?patient_type=OPD&case_no={ids['opd']}", headers=h).json()
    assert bal["balance"] == 500.0

    memo = tc.post(
        "/api/v1/hms/billing/opd-cash-memos",
        headers=h,
        json={
            "date": "06/04/2026",
            "opd_caseno": ids["opd"],
            "mode": "CASH",
            "lessother": 50,
            "lessdeposit": 100,
            "items": [{"charge": 1, "qty": 1}, {"charge": ids["dressing_code"], "qty": 1}],
        },
    )
    assert memo.status_code == 200, memo.text
    saved = memo.json()
    assert saved["header"]["patient_name"] == "Asha Mehta"
    assert saved["header"]["total1"] == 400.0
    assert saved["header"]["total"] == 250.0
    assert len(saved["items"]) == 2
    assert saved["items"][0]["rate"] == 300.0

    bal = tc.get(f"/api/v1/hms/billing/deposit-balance?patient_type=OPD&case_no={ids['opd']}", headers=h).json()
    assert bal["balance"] == 400.0

    # Editing replaces detail rows and re-computes deposit usage
    edited = tc.post(
        "/api/v1/hms/billing/opd-cash-memos",
        headers=h,
        json={
            "cashmemono": saved["header"]["cashmemono"],
            "date": "06/04/2026",
            "opd_caseno": ids["opd"],
            "lessother": 0,
            "lessdeposit": 25,
            "items": [{"charge": 1, "qty": 1}],
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["header"]["total"] == 275.0
    assert len(edited.json()["items"]) == 1
    bal = tc.get(f"/api/v1/hms/billing/deposit-balance?patient_type=OPD&case_no={ids['opd']}", headers=h).json()
    assert bal["balance"] == 475.0

    over = tc.post(
        "/api/v1/hms/billing/opd-cash-memos",
        headers=h,
                    json={"date": "06/04/2026", "opd_caseno": ids["opd"], "lessdeposit": 500, "items": [{"charge": 1, "qty": 2}]},
    )
    assert over.status_code == 400
    assert "Deposit adjustment exceeds" in over.json()["detail"]

    assert tc.delete(f"/api/v1/hms/billing/opd-cash-memos/{saved['header']['cashmemono']}", headers=h).status_code == 200
    bal = tc.get(f"/api/v1/hms/billing/deposit-balance?patient_type=OPD&case_no={ids['opd']}", headers=h).json()
    assert bal["balance"] == 500.0

    assert tc.delete(f"/api/v1/hms/billing/deposits/OPD/{dep.json()['no']}", headers=h).status_code == 200
    bal = tc.get(f"/api/v1/hms/billing/deposit-balance?patient_type=OPD&case_no={ids['opd']}", headers=h).json()
    assert bal["balance"] == 0.0


def test_ipd_cash_memo_insurance_split_and_settlement(tmp_path: Path) -> None:
    tc, h, ids = _setup(tmp_path)

    tc.post(
        "/api/v1/hms/billing/deposits/IPD",
        headers=h,
        json={"date": "07/04/2026", "indoorcaseno": ids["ipd"], "amount": 800, "mode": "CARD"},
    )

    ins = tc.post(
        "/api/v1/hms/billing/ipd-insurance",
        headers=h,
        json={
            "ipdno": ids["ipd"],
            "inscomp_code": ids["ins_code"],
            "policyno": "POL-2026-77",
            "creditlimit": 100000,
            "validfrom": "01/04/2026",
            "validto": "31/03/2027",
            "cardno": "CARD-77",
        },
    )
    assert ins.status_code == 200, ins.text
    assert ins.json()["company_name"] == "Star Health Insurance"

    ctx = tc.get(f"/api/v1/hms/billing/patient-context?patient_type=IPD&case_no={ids['ipd']}", headers=h).json()
    assert ctx["name"] == "Ramesh Patel"
    assert ctx["deposit_balance"] == 800.0
    assert ctx["insurance"]["policyno"] == "POL-2026-77"

    bill = tc.post(
        "/api/v1/hms/billing/ipd-cash-memos",
        headers=h,
        json={
            "date": "10/04/2026",
            "indoorcaseno": ids["ipd"],
            "lessdeposit": 200,
            "inscompany": "Star Health Insurance",
            "insupaid": 1000,
            "mode": "INSURANCE",
            "items": [{"charge": ids["charge_code"], "qty": 2, "rate": 800}, {"charge": ids["charge_code"], "qty": 1, "rate": 200}],
        },
    )
    assert bill.status_code == 200, bill.text
    saved = bill.json()
    assert saved["header"]["subtotal"] == 1800.0
    assert saved["header"]["total"] == 1600.0
    assert saved["header"]["insupaid"] == 1000.0
    assert saved["header"]["selfpaid"] == 600.0
    assert saved["header"]["inscompany"] == "Star Health Insurance"

    bal = tc.get(f"/api/v1/hms/billing/deposit-balance?patient_type=IPD&case_no={ids['ipd']}", headers=h).json()
    assert bal["balance"] == 600.0

    receivables = tc.get("/api/v1/hms/billing/insurance-receivables", headers=h).json()
    assert receivables[0]["outstanding"] == 1000.0

    s1 = tc.post("/api/v1/hms/billing/insurance-settle", headers=h, json={"cashmemono": saved["header"]["cashmemono"], "amount": 400, "recinsu_date": "12/04/2026"})
    assert s1.status_code == 200, s1.text
    assert s1.json()["header"]["recinsu_amt"] == 400.0

    s2 = tc.post("/api/v1/hms/billing/insurance-settle", headers=h, json={"cashmemono": saved["header"]["cashmemono"], "amount": 700, "recinsu_date": "13/04/2026"})
    assert s2.status_code == 400
    assert "exceeds insurance outstanding" in s2.json()["detail"]

    s3 = tc.post("/api/v1/hms/billing/insurance-settle", headers=h, json={"cashmemono": saved["header"]["cashmemono"], "amount": 600, "recinsu_date": "13/04/2026"})
    assert s3.status_code == 200
    assert s3.json()["header"]["recinsu_amt"] == 1000.0
    assert tc.get("/api/v1/hms/billing/insurance-receivables", headers=h).json()[0]["outstanding"] == 0.0

    # A bill with received insurance cannot be deleted
    assert tc.delete(f"/api/v1/hms/billing/ipd-cash-memos/{saved['header']['cashmemono']}", headers=h).status_code == 400

    # Reducing insurance payable below already-received amount is rejected
    under = tc.post(
        "/api/v1/hms/billing/ipd-cash-memos",
        headers=h,
        json={
            "cashmemono": saved["header"]["cashmemono"],
            "date": "10/04/2026",
            "indoorcaseno": ids["ipd"],
            "lessdeposit": 200,
            "inscompany": "Star Health Insurance",
            "insupaid": 500,
            "items": [{"charge": ids["charge_code"], "qty": 1, "rate": 1800}],
        },
    )
    assert under.status_code == 400
    assert "already received" in under.json()["detail"]


def test_deposit_returns_and_rbac(tmp_path: Path) -> None:
    tc, h, ids = _setup(tmp_path)

    dep = tc.post(
        "/api/v1/hms/billing/deposits/OPD",
        headers=h,
        json={"date": "06/04/2026", "indoorcaseno": ids["opd"], "amount": 500},
    ).json()

    over = tc.post(
        "/api/v1/hms/billing/deposits/OPD",
        headers=h,
        json={"date": "06/04/2026", "indoorcaseno": ids["opd"], "amount": 600, "type": "Return"},
    )
    assert over.status_code == 400
    assert "Refund exceeds" in over.json()["detail"]

    ret = tc.post(
        "/api/v1/hms/billing/deposits/OPD",
        headers=h,
        json={"date": "06/04/2026", "indoorcaseno": ids["opd"], "amount": 200, "type": "Return"},
    )
    assert ret.status_code == 200, ret.text
    assert ret.json()["type"] == "Return"
    bal = tc.get(f"/api/v1/hms/billing/deposit-balance?patient_type=OPD&case_no={ids['opd']}", headers=h).json()
    assert bal["balance"] == 300.0

    # Invalid date and missing case guards
    bad_date = tc.post(
        "/api/v1/hms/billing/deposits/OPD",
        headers=h,
        json={"date": "06/04/2025", "indoorcaseno": ids["opd"], "amount": 10},
    )
    assert bad_date.status_code == 400
    missing = tc.post(
        "/api/v1/hms/billing/deposits/OPD",
        headers=h,
        json={"date": "06/04/2026", "indoorcaseno": "999/26-27", "amount": 10},
    )
    assert missing.status_code == 404

    tc.post("/api/v1/users", headers=h, json={"username": "nurse5b", "password": "NursePass123", "role": "Nurse", "can_add": True, "can_edit": True, "can_delete": False})
    tc.post("/api/v1/users", headers=h, json={"username": "recep5b", "password": "RecepPass123", "role": "Receptionist", "can_add": True, "can_edit": True, "can_delete": False})
    ntok = tc.post("/api/v1/auth/login", json={"username": "nurse5b", "password": "NursePass123"}).json()["access_token"]
    rtok = tc.post("/api/v1/auth/login", json={"username": "recep5b", "password": "RecepPass123"}).json()["access_token"]
    nh = {"Authorization": f"Bearer {ntok}"}
    rh = {"Authorization": f"Bearer {rtok}"}

    assert tc.get("/api/v1/hms/billing/opd-cash-memos", headers=nh).status_code == 403
    assert tc.get("/api/v1/hms/billing/opd-cash-memos", headers=rh).status_code == 200
    assert tc.post(
        "/api/v1/hms/billing/opd-cash-memos",
        headers=rh,
        json={"date": "06/04/2026", "opd_caseno": ids["opd"], "items": [{"charge": 1, "qty": 1}]},
    ).status_code == 200
    assert tc.delete(f"/api/v1/hms/billing/deposits/OPD/{dep['no']}", headers=rh).status_code == 403

    # Client must never embed SQLite access
    assert "sqlite3" not in (Path(__file__).resolve().parents[1] / "client" / "billing_ui.py").read_text(encoding="utf-8")
