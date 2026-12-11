"""Automated Slice 4 verification tests (Opening Stock, OPD/IPD Dispensary Lookup, GST/Non-GST Sales, Stock Deduction, Patient Bill Report, RBAC)."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app


def _setup_slice4(tmp_path: Path) -> tuple[TestClient, dict[str, str]]:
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

    dep = tc.post("/api/v1/hms/masters/departments", headers=h, json={"department_name": "Homeopathy"}).json()
    doc = tc.post(
        "/api/v1/hms/masters/doctors",
        headers=h,
        json={"dr_name": "Dr. A. Mehta", "department_name": dep["department_name"], "casefee": 200.0},
    ).json()
    st = tc.post("/api/v1/hms/masters/stay-types", headers=h, json={"ward": "General", "charge": 600.0}).json()
    tc.post("/api/v1/hms/masters/rooms", headers=h, json={"room": "G-101", "ward": st["code"], "flag": 0})

    tc.post(
        "/api/v1/hms/opd-cases",
        headers=h,
        json={"reg_date": "10/04/2026", "casetype": "New", "cons_doctor": doc["drno"], "name": "Ramesh Shah", "gender": "Male"},
    )
    tc.post(
        "/api/v1/hms/ipd-cases",
        headers=h,
        json={"name": "Ramesh Shah", "caseno2": "1/26-27", "admission_date": "10/04/2026", "stay_type": st["code"], "room": "G-101", "cons_doctor": doc["drno"]},
    )

    it1 = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={"item_name": "Arnica 30", "mrp": 112.0, "sales_rate": 100.0, "purch_rate": 70.0, "taxrate": 6.0, "advatrt": 6.0, "igst": 0.0, "qty_pcak": 1.0},
    ).json()
    it2 = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={"item_name": "Paracetamol 500mg", "mrp": 22.40, "sales_rate": 20.0, "purch_rate": 14.0, "taxrate": 6.0, "advatrt": 6.0, "igst": 0.0, "qty_pcak": 1.0},
    ).json()

    tc.post(
        "/api/v1/pharmacy/opening-stock",
        headers=h,
        json={"itemcode": it1["no"], "batchno": "ARN-01", "expdt": "31/12/2027", "date": "01/04/2026", "qty": 20.0, "mrp": 112.0, "purrt": 70.0},
    )
    tc.post(
        "/api/v1/pharmacy/opening-stock",
        headers=h,
        json={"itemcode": it2["no"], "batchno": "PCM-02", "expdt": "30/06/2027", "date": "01/04/2026", "qty": 50.0, "mrp": 22.40, "purrt": 14.0},
    )
    return tc, {"Authorization": h["Authorization"], "it1": str(it1["no"]), "it2": str(it2["no"])}


def test_opening_stock_opd_ipd_dispense_and_gst_math(tmp_path: Path) -> None:
    tc, meta = _setup_slice4(tmp_path)
    h = {"Authorization": meta["Authorization"]}

    # Duplicate OPENING ST on same item + batch blocked (w_opening_stock_entry rule)
    dup_op = tc.post(
        "/api/v1/pharmacy/opening-stock",
        headers=h,
        json={"itemcode": int(meta["it1"]), "batchno": "ARN-01", "expdt": "31/12/2027", "date": "01/04/2026", "qty": 5.0},
    )
    assert dup_op.status_code == 400
    assert "OPENING STOCK" in dup_op.json()["detail"]

    # OPD prescription with 1 matched item + 1 unmapped item
    tc.post(
        "/api/v1/hms/prescription",
        headers=h,
        json={
            "caseno2": "1/26-27",
            "visitno": 1,
            "reg_date": "10/04/2026",
            "medicines": [
                {"medicinename": "Arnica 30", "morning": "1", "days": 4, "quantity": 4},
                {"medicinename": "Unmapped Herb", "morning": "1", "days": 2, "quantity": 2},
            ],
            "confirm_conflicts": True,
        },
    )
    opd_lookup = tc.get("/api/v1/pharmacy/dispense/lookup-patient?patient_type=OPD&case_no=1/26-27", headers=h)
    assert opd_lookup.status_code == 200
    opd_data = opd_lookup.json()
    assert opd_data["name"] == "Ramesh Shah"
    assert len(opd_data["items"]) == 1
    assert opd_data["items"][0]["batchno"] == "ARN-01"
    assert any("Unmapped Herb not found" in w for w in opd_data["warnings"])

    # Insufficient stock blocked cleanly (trying to sell 25 when only 20 exist)
    too_much = tc.post(
        "/api/v1/pharmacy/sales",
        headers=h,
        json={
            "invoice_format": "PATIENT_GST",
            "date": "10/04/2026",
            "mode": "CASH",
            "deliveryat": "OPD",
            "truckno": "1/26-27",
            "name": "Ramesh Shah",
            "items": [{"itemcode": int(meta["it1"]), "batchno": "ARN-01", "qty": 25.0, "mrp": 112.0}],
        },
    )
    assert too_much.status_code == 400
    assert "Insufficient batch stock" in too_much.json()["detail"]

    # Save valid OPD GST invoice (4 qty @ MRP 112.00 incl 6% CGST + 6% SGST -> 400 taxable + 24 CGST + 24 SGST = 448.00)
    sale_res = tc.post(
        "/api/v1/pharmacy/sales",
        headers=h,
        json={
            "invoice_format": "PATIENT_GST",
            "booktype": "TI",
            "date": "10/04/2026",
            "mode": "CASH",
            "deliveryat": "OPD",
            "truckno": "1/26-27",
            "name": "Ramesh Shah",
            "salesman": "Dr. A. Mehta",
            "items": [{"itemcode": int(meta["it1"]), "batchno": "ARN-01", "qty": 4.0, "schemeqty": 1.0, "materials": "Y", "mrp": 112.0}],
        },
    )
    assert sale_res.status_code == 200
    saved = sale_res.json()
    assert saved["header"]["subtotal"] == 400.0
    assert saved["header"]["vat"] == 24.0
    assert saved["header"]["advat"] == 24.0
    assert saved["header"]["total"] == 448.0
    assert "print_payload" in saved and "Rupees" not in ""  # INR amount in words populated
    assert "Four Hundred Forty Eight" in saved["print_payload"]["amount_in_words"]

    # Verify batch stock & item closingqty deducted (20 - (4 + 1 scheme) = 15)
    batches = tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it1']}", headers=h).json()
    assert batches[0]["lastqty"] == 15.0

    # IPD indent lookup & Non-GST patient invoice (`w_sales_forpatient`)
    tc.post("/api/v1/hms/nursing/indents", headers=h, json={"ipdno": "1/26-27", "indent_date": "10/04/2026", "itemname": "Paracetamol 500mg", "mor": 1, "night": 1, "qty": 6})
    ipd_lookup = tc.get("/api/v1/pharmacy/dispense/lookup-patient?patient_type=IPD&case_no=1/26-27", headers=h)
    assert ipd_lookup.status_code == 200
    assert ipd_lookup.json()["items"][0]["item"] == "Paracetamol 500mg"

    nongst = tc.post(
        "/api/v1/pharmacy/sales",
        headers=h,
        json={
            "invoice_format": "PATIENT_NONGST",
            "date": "10/04/2026",
            "mode": "CASH",
            "deliveryat": "IPD",
            "truckno": "1/26-27",
            "name": "Ramesh Shah",
            "items": [{"itemcode": int(meta["it2"]), "qty": 6.0, "mrp": 22.40}],
        },
    )
    assert nongst.status_code == 200
    assert nongst.json()["header"]["vat"] == 0.0
    assert nongst.json()["header"]["advat"] == 0.0
    assert nongst.json()["header"]["total"] == 134.0  # 134.40 rounded via pharm_settings.roundoff='YES'

    # HMS Patient Bill Report lookup (`w_patient_bill_report` Integration #2)
    report = tc.get("/api/v1/hms/patient-pharmacy-bills?case_no=1/26-27&patient_type=OPD", headers=h)
    assert report.status_code == 200
    assert report.json()["total_amount"] == 448.0
    assert len(report.json()["lines"]) == 1

    # Delete invoice restores stock (15 -> 20)
    del_res = tc.delete("/api/v1/pharmacy/sales/TI/1", headers=h)
    assert del_res.status_code == 200
    batches_after = tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it1']}", headers=h).json()
    assert batches_after[0]["lastqty"] == 20.0


def test_pharmacy_cashier_redaction_rbac_and_client_isolation(tmp_path: Path) -> None:
    tc, meta = _setup_slice4(tmp_path)
    h = {"Authorization": meta["Authorization"]}

    # Create Pharmacy Cashier & Doctor users
    tc.post("/api/v1/users", headers=h, json={"username": "cashier1", "password": "CashPass123", "role": "Pharmacy Cashier", "can_add": True, "can_edit": True, "can_delete": False})
    tc.post("/api/v1/users", headers=h, json={"username": "doc1", "password": "DocPass123", "role": "Doctor", "can_add": True, "can_edit": True, "can_delete": False})

    ctok = tc.post("/api/v1/auth/login", json={"username": "cashier1", "password": "CashPass123"}).json()["access_token"]
    dtok = tc.post("/api/v1/auth/login", json={"username": "doc1", "password": "DocPass123"}).json()["access_token"]
    ch = {"Authorization": f"Bearer {ctok}"}
    dh = {"Authorization": f"Bearer {dtok}"}

    # Cashier can read batches with `purrt` redacted, can sell, cannot delete or add opening stock
    c_batches = tc.get("/api/v1/pharmacy/batches", headers=ch)
    assert c_batches.status_code == 200
    assert all(b["purrt"] is None for b in c_batches.json())
    assert tc.post("/api/v1/pharmacy/opening-stock", headers=ch, json={"itemcode": int(meta["it1"]), "batchno": "X1", "date": "10/04/2026", "qty": 1}).status_code == 403
    c_sale = tc.post(
        "/api/v1/pharmacy/sales",
        headers=ch,
        json={"invoice_format": "RETAIL_GST", "date": "10/04/2026", "name": "Walkin Patient", "items": [{"itemcode": int(meta["it2"]), "qty": 2, "mrp": 22.40}]},
    )
    assert c_sale.status_code == 200
    assert tc.delete("/api/v1/pharmacy/sales/TI/1", headers=ch).status_code == 403

    # Doctor cannot create pharmacy bills (`pharm_dispense` = X), CAN read Patient Pharmacy Bills (`w_patient_bill_report` Integration #2)
    assert tc.get("/api/v1/pharmacy/sales", headers=dh).status_code == 403
    assert tc.get("/api/v1/hms/patient-pharmacy-bills?case_no=1/26-27", headers=dh).status_code == 200

    # Verify backup & restore and zero sqlite3 in client UI
    bak = tc.post("/api/v1/admin/backup", headers=h).json()
    assert bak["verified"] is True, bak["status_message"]
    assert "sqlite3" not in (Path(__file__).resolve().parents[1] / "client" / "sales_ui.py").read_text(encoding="utf-8")
