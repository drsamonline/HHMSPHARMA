"""Automated Slice 6A verification tests (hospital registers, pharmacy reports, RBAC)."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app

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

    dep = tc.post("/api/v1/hms/masters/departments", headers=h, json={"department_name": "General"}).json()
    doc = tc.post(
        "/api/v1/hms/masters/doctors",
        headers=h,
        json={"dr_name": "Dr. R. Joshi", "department_name": dep["department_name"], "casefee": 300.0, "casefee_old": 100.0, "days": 15, "type": "RMO"},
    ).json()
    stay = tc.post("/api/v1/hms/masters/stay-types", headers=h, json={"ward": "General Ward", "charge": 800.0}).json()
    tc.post("/api/v1/hms/masters/rooms", headers=h, json={"room": "GW-01", "ward": stay["code"], "flag": 0})

    opd_charges = tc.get("/api/v1/hms/masters/opdcharge", headers=h).json()
    case_fee = next(c for c in opd_charges if c["charges"] == "Case Fee")
    tc.post("/api/v1/hms/masters/opdcharge", headers=h, json={"code": case_fee["code"], "charges": "Case Fee", "rate": 300.0})
    dressing = tc.post("/api/v1/hms/masters/opdcharge", headers=h, json={"charges": "Dressing Charge", "rate": 100.0}).json()
    head = next(c for c in tc.get("/api/v1/hms/masters/chargehead", headers=h).json() if c["head"] == "Room Charge")
    charge = tc.post(
        "/api/v1/hms/masters/chargesmaster", headers=h, json={"head": head["no"], "charges": "General Ward Bed Charge"}
    ).json()
    ins = tc.post("/api/v1/hms/masters/inscompany", headers=h, json={"name": "Star Health Insurance", "city": "Mumbai"}).json()

    item = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={"item_name": "Arnica 30", "mrp": 112.0, "sales_rate": 100.0, "purch_rate": 70.0, "taxrate": 6.0, "advatrt": 6.0, "igst": 0.0, "qty_pcak": 1.0},
    ).json()
    tc.post(
        "/api/v1/pharmacy/opening-stock",
        headers=h,
        json={"itemcode": item["no"], "batchno": "ARN-01", "expdt": "31/12/2027", "date": "01/04/2026", "qty": 20.0, "mrp": 112.0, "purrt": 70.0},
    )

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

    # OPD deposit + cash memo (400 subtotal, 50 less other, 100 deposit -> 250 net)
    tc.post(
        "/api/v1/hms/billing/deposits/OPD",
        headers=h,
        json={"date": "06/04/2026", "indoorcaseno": opd["caseno2"], "amount": 500, "mode": "CASH"},
    )
    memo = tc.post(
        "/api/v1/hms/billing/opd-cash-memos",
        headers=h,
        json={
            "date": "06/04/2026",
            "opd_caseno": opd["caseno2"],
            "mode": "CASH",
            "lessother": 50,
            "lessdeposit": 100,
            "items": [{"charge": case_fee["code"], "qty": 1}, {"charge": dressing["code"], "qty": 1}],
        },
    ).json()
    assert memo["header"]["total"] == 250.0

    # IPD deposit, insurance, bill (1800 subtotal, 200 deposit -> 1600 net, 1000 insurer)
    tc.post(
        "/api/v1/hms/billing/deposits/IPD",
        headers=h,
        json={"date": "07/04/2026", "indoorcaseno": ipd["ipdno2"], "amount": 800, "mode": "CARD"},
    )
    tc.post(
        "/api/v1/hms/billing/ipd-insurance",
        headers=h,
        json={
            "ipdno": ipd["ipdno2"],
            "inscomp_code": ins["code"],
            "policyno": "POL-2026-77",
            "creditlimit": 100000,
            "validfrom": "01/04/2026",
            "validto": "31/03/2027",
            "cardno": "CARD-77",
        },
    )
    bill = tc.post(
        "/api/v1/hms/billing/ipd-cash-memos",
        headers=h,
        json={
            "date": "10/04/2026",
            "indoorcaseno": ipd["ipdno2"],
            "lessdeposit": 200,
            "inscompany": "Star Health Insurance",
            "insupaid": 1000,
            "mode": "INSURANCE",
            "items": [{"charge": charge["code"], "qty": 2, "rate": 800}, {"charge": charge["code"], "qty": 1, "rate": 200}],
        },
    ).json()
    assert bill["header"]["total"] == 1600.0
    tc.post(
        "/api/v1/hms/billing/insurance-settle",
        headers=h,
        json={"cashmemono": bill["header"]["cashmemono"], "amount": 400, "recinsu_date": "12/04/2026"},
    )

    # Pharmacy sale: 4 x MRP 112 inclusive of 6% CGST + 6% SGST = 400 taxable + 48 tax = 448
    sale = tc.post(
        "/api/v1/pharmacy/sales",
        headers=h,
        json={
            "invoice_format": "PATIENT_GST",
            "date": "10/04/2026",
            "mode": "CASH",
            "name": "Asha Mehta",
            "items": [{"itemcode": item["no"], "batchno": "ARN-01", "qty": 4.0, "mrp": 112.0}],
        },
    )
    assert sale.status_code == 200, sale.text

    # Pharmacy purchase: 10 x 60 = 600 taxable + 36 CGST + 36 SGST = 672
    purchase = tc.post(
        "/api/v1/pharmacy/purchases",
        headers=h,
        json={
            "date": "11/04/2026",
            "booktype": "PI",
            "mode": "CREDIT",
            "name": "MediDistributors",
            "items": [{"itemcode": item["no"], "batchno": "ARN-02", "expdt": "31/12/2027", "qty": 10.0, "rate": 60.0, "mrp": 112.0}],
        },
    )
    assert purchase.status_code == 200, purchase.text

    return tc, h


def _sale_total(tc: TestClient, h: dict[str, str]) -> float:
    return float(tc.get("/api/v1/reports/pharm_sales_register", headers=h).json()["totals"]["total"])


def test_hospital_opd_registers_and_totals(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)

    cases = tc.get(f"/api/v1/reports/opd_case_register?{RANGE}", headers=h)
    assert cases.status_code == 200, cases.text
    body = cases.json()
    assert body["row_count"] == 1
    assert body["totals"]["netfee"] == 300.0

    cash = tc.get(f"/api/v1/reports/opd_cash_register?{RANGE}", headers=h).json()
    assert cash["row_count"] == 1
    assert cash["totals"]["total1"] == 400.0
    assert cash["totals"]["lessother"] == 50.0
    assert cash["totals"]["lessdeposit"] == 100.0
    assert cash["totals"]["total"] == 250.0

    chargewise = tc.get(f"/api/v1/reports/opd_chargewise?{RANGE}", headers=h).json()
    assert chargewise["row_count"] == 2
    assert chargewise["totals"]["amount"] == 400.0
    by_charge = {r["charge"]: r["amount"] for r in chargewise["rows"]}
    assert by_charge["Case Fee"] == 300.0
    assert by_charge["Dressing Charge"] == 100.0

    departmentwise = tc.get(f"/api/v1/reports/opd_departmentwise?{RANGE}", headers=h).json()
    assert departmentwise["row_count"] == 1
    assert departmentwise["totals"]["total"] == 250.0

    doctorwise = tc.get(f"/api/v1/reports/opd_doctorwise?{RANGE}", headers=h).json()
    assert doctorwise["totals"]["total"] == 250.0

    deposits = tc.get(f"/api/v1/reports/opd_deposit_register?{RANGE}", headers=h).json()
    assert deposits["row_count"] == 1
    assert deposits["totals"]["deposits"] == 500.0
    assert deposits["totals"]["net_amount"] == 500.0

    # Date filtering excludes later periods
    empty = tc.get("/api/v1/reports/opd_cash_register?date_from=11/04/2026&date_to=30/04/2026", headers=h).json()
    assert empty["row_count"] == 0


def test_ipd_registers_insurance_and_totals(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)

    cases = tc.get(f"/api/v1/reports/ipd_case_register?{RANGE}", headers=h).json()
    assert cases["row_count"] == 1

    bills = tc.get(f"/api/v1/reports/ipd_bill_register?{RANGE}", headers=h).json()
    assert bills["row_count"] == 1
    assert bills["totals"]["subtotal"] == 1800.0
    assert bills["totals"]["lessdeposit"] == 200.0
    assert bills["totals"]["total"] == 1600.0
    assert bills["totals"]["insupaid"] == 1000.0
    assert bills["totals"]["selfpaid"] == 600.0
    assert bills["totals"]["recinsu_amt"] == 400.0
    assert bills["totals"]["ins_outstanding"] == 600.0

    chargewise = tc.get(f"/api/v1/reports/ipd_chargewise?{RANGE}", headers=h).json()
    assert chargewise["totals"]["amount"] == 1800.0

    doctorwise = tc.get(f"/api/v1/reports/ipd_doctorwise?{RANGE}", headers=h).json()
    assert doctorwise["totals"]["total"] == 1600.0
    assert doctorwise["totals"]["insupaid"] == 1000.0

    deposits = tc.get(f"/api/v1/reports/ipd_deposit_register?{RANGE}", headers=h).json()
    assert deposits["totals"]["deposits"] == 800.0

    receivables = tc.get(f"/api/v1/reports/insurance_receivables?{RANGE}", headers=h).json()
    assert receivables["row_count"] == 1
    assert receivables["totals"]["outstanding"] == 600.0


def test_pharmacy_registers_stock_and_gst(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)

    sales = tc.get(f"/api/v1/reports/pharm_sales_register?{RANGE}", headers=h).json()
    assert sales["row_count"] == 1
    assert sales["totals"]["subtotal"] == 400.0
    assert sales["totals"]["tax"] == 48.0
    assert sales["totals"]["total"] == 448.0

    itemwise = tc.get(f"/api/v1/reports/pharm_sales_itemwise?{RANGE}", headers=h).json()
    assert itemwise["row_count"] == 1
    assert itemwise["rows"][0]["item"] == "Arnica 30"
    assert itemwise["totals"]["qty"] == 4.0
    assert itemwise["totals"]["total"] == 448.0

    purchases = tc.get(f"/api/v1/reports/pharm_purchase_register?{RANGE}", headers=h).json()
    assert purchases["row_count"] == 1
    assert purchases["totals"]["subtotal"] == 600.0
    assert purchases["totals"]["tax"] == 72.0
    assert purchases["totals"]["total"] == 672.0

    stock = tc.get(f"/api/v1/reports/pharm_stock_summary?{RANGE}", headers=h).json()
    batches = {r["batchno"]: r for r in stock["rows"]}
    assert set(batches) == {"ARN-01", "ARN-02"}
    assert batches["ARN-01"]["lastqty"] == 16.0
    assert batches["ARN-02"]["lastqty"] == 10.0
    assert stock["totals"]["lastqty"] == 26.0

    expiry = tc.get("/api/v1/reports/pharm_expiry?date_to=31/12/2028", headers=h).json()
    assert expiry["row_count"] == 2
    expiry_none = tc.get("/api/v1/reports/pharm_expiry?date_to=31/12/2026", headers=h).json()
    assert expiry_none["row_count"] == 0

    gst = tc.get(f"/api/v1/reports/pharm_gst_summary?{RANGE}", headers=h).json()
    by_section = {r["section"]: r for r in gst["rows"]}
    assert by_section["Sales"]["taxable"] == 400.0
    assert by_section["Sales"]["cgst"] == 24.0
    assert by_section["Sales"]["sgst"] == 24.0
    assert by_section["Purchase"]["taxable"] == 600.0
    assert by_section["Purchase"]["cgst"] == 36.0
    assert by_section["Purchase"]["sgst"] == 36.0


def test_report_rbac_catalog_and_validation(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    total = _sale_total(tc, h)
    assert total == 448.0

    tc.post("/api/v1/users", headers=h, json={"username": "nurse6a", "password": "NursePass123", "role": "Nurse", "can_add": True, "can_edit": True, "can_delete": False})
    tc.post("/api/v1/users", headers=h, json={"username": "pharm6a", "password": "PharmPass123", "role": "Pharmacist", "can_add": True, "can_edit": True, "can_delete": False})
    ntok = tc.post("/api/v1/auth/login", json={"username": "nurse6a", "password": "NursePass123"}).json()["access_token"]
    ptok = tc.post("/api/v1/auth/login", json={"username": "pharm6a", "password": "PharmPass123"}).json()["access_token"]
    nh = {"Authorization": f"Bearer {ntok}"}
    ph = {"Authorization": f"Bearer {ptok}"}

    nurse_catalog = {r["key"] for r in tc.get("/api/v1/reports/catalog", headers=nh).json()["reports"]}
    assert "opd_cash_register" in nurse_catalog
    assert "hms_reports" not in nurse_catalog
    assert "pharm_sales_register" not in nurse_catalog

    pharm_catalog = {r["key"] for r in tc.get("/api/v1/reports/catalog", headers=ph).json()["reports"]}
    assert "pharm_sales_register" in pharm_catalog
    assert "opd_cash_register" not in pharm_catalog

    assert tc.get(f"/api/v1/reports/opd_cash_register?{RANGE}", headers=nh).status_code == 200
    assert tc.get(f"/api/v1/reports/pharm_sales_register?{RANGE}", headers=nh).status_code == 403
    assert tc.get(f"/api/v1/reports/pharm_sales_register?{RANGE}", headers=ph).status_code == 200
    assert tc.get(f"/api/v1/reports/opd_cash_register?{RANGE}", headers=ph).status_code == 403

    assert tc.get("/api/v1/reports/not_a_report", headers=h).status_code == 404
    assert tc.get("/api/v1/reports/opd_cash_register?date_from=31/02/2026", headers=h).status_code == 400
    assert tc.get("/api/v1/reports/catalog").status_code == 401

    # Client must never embed SQLite access
    client_dir = Path(__file__).resolve().parents[1] / "client"
    assert "sqlite3" not in (client_dir / "reports_ui.py").read_text(encoding="utf-8")
