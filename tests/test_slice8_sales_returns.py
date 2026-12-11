"""Slice 8 verification tests: patient sales returns / credit notes (stock re-credit, reversal accounting, guards, RBAC)."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app


def _setup(tmp_path: Path) -> tuple[TestClient, dict[str, str]]:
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

    item = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={
            "item_name": "Arnica 30",
            "mrp": 112.0,
            "sales_rate": 100.0,
            "purch_rate": 70.0,
            "taxrate": 6.0,
            "advatrt": 6.0,
            "igst": 0.0,
            "qty_pcak": 1.0,
        },
    ).json()
    tc.post(
        "/api/v1/pharmacy/opening-stock",
        headers=h,
        json={
            "itemcode": item["no"],
            "batchno": "ARN-01",
            "expdt": "31/12/2027",
            "date": "01/04/2026",
            "qty": 20.0,
            "mrp": 112.0,
            "purrt": 70.0,
        },
    )
    sale = tc.post(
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
            "items": [{"itemcode": item["no"], "batchno": "ARN-01", "qty": 4.0, "mrp": 112.0}],
        },
    )
    assert sale.status_code == 200
    assert sale.json()["header"]["total"] == 448.0
    return tc, {"Authorization": h["Authorization"], "item": str(item["no"])}


def test_sales_return_stock_ledger_and_guards(tmp_path: Path) -> None:
    tc, meta = _setup(tmp_path)
    h = {"Authorization": meta["Authorization"]}
    itemcode = int(meta["item"])

    # Invoice sold 4 of 20; returnable screen must report 4
    ret_lines = tc.get("/api/v1/pharmacy/sales-returns/returnable/TI/1", headers=h)
    assert ret_lines.status_code == 200
    assert ret_lines.json()["items"][0]["sold_qty"] == 4.0
    assert ret_lines.json()["items"][0]["returned_qty"] == 0.0
    assert ret_lines.json()["items"][0]["returnable_qty"] == 4.0

    # Out-of-fiscal-year return date is rejected
    bad_date = tc.post(
        "/api/v1/pharmacy/sales-returns",
        headers=h,
        json={
            "date": "01/04/2029",
            "name": "Ramesh Shah",
            "against_booktype": "TI",
            "against_voucherno": 1,
            "items": [{"itemcode": itemcode, "batchno": "ARN-01", "qty": 1.0, "mrp": 112.0}],
        },
    )
    assert bad_date.status_code == 400

    # Return all 4 units: GST-inclusive 448 -> taxable 400 + CGST 24 + SGST 24
    saved = tc.post(
        "/api/v1/pharmacy/sales-returns",
        headers=h,
        json={
            "date": "12/04/2026",
            "mode": "CASH",
            "name": "Ramesh Shah",
            "reason": "Patient returned unused strips",
            "against_booktype": "TI",
            "against_voucherno": 1,
            "items": [{"itemcode": itemcode, "batchno": "ARN-01", "qty": 4.0, "mrp": 112.0}],
        },
    )
    assert saved.status_code == 200, saved.text
    hd = saved.json()["header"]
    assert hd["voucherno"] == 1
    assert hd["subtotal"] == 400.0
    assert hd["vat"] == 24.0
    assert hd["advat"] == 24.0
    assert hd["total"] == 448.0
    assert hd["against_booktype"] == "TI" and hd["against_voucherno"] == 1

    # Stock is credited back (16 + 4 = 20)
    batches = tc.get(f"/api/v1/pharmacy/batches?itemcode={itemcode}", headers=h).json()
    assert batches[0]["lastqty"] == 20.0

    # Reversal accounting: SALES RETURN debit equals party credit
    ledgers = tc.get("/api/v1/hms/accounts/ledger-balances?date_from=01/04/2026&date_to=31/03/2027", headers=h).json()
    rows = {r["name"]: r for r in ledgers}
    assert "SALES RETURN" in rows
    assert rows["SALES RETURN"]["debit"] == 448.0
    assert rows["SALES RETURN"]["credit"] == 0.0

    # A cash refund is a real cash voucher, linked from the return
    refund = saved.json()["voucher"]
    assert refund is not None and refund["vtype"] == "PAYMENT"
    vch = tc.get(f"/api/v1/hms/accounts/vouchers/{refund['vno']}?vtype=PAYMENT", headers=h)
    assert vch.status_code == 200
    body = vch.json()
    assert body["amount"] == 448.0
    assert sum(line["debit"] for line in body["lines"]) == 448.0
    assert sum(line["credit"] for line in body["lines"]) == 448.0
    assert {line["account"] for line in body["lines"]} == {"SALES RETURN", "CASH"}

    # Nothing left to return on that invoice
    ret_lines = tc.get("/api/v1/pharmacy/sales-returns/returnable/TI/1", headers=h).json()
    assert ret_lines["items"][0]["returned_qty"] == 4.0
    assert ret_lines["items"][0]["returnable_qty"] == 0.0

    # Over-return is refused
    over = tc.post(
        "/api/v1/pharmacy/sales-returns",
        headers=h,
        json={
            "date": "13/04/2026",
            "name": "Ramesh Shah",
            "against_booktype": "TI",
            "against_voucherno": 1,
            "items": [{"itemcode": itemcode, "batchno": "ARN-01", "qty": 1.0, "mrp": 112.0}],
        },
    )
    assert over.status_code == 400
    assert "exceeds the returnable quantity" in over.json()["detail"]

    # The invoice with a linked return cannot be edited or deleted
    blocked_del = tc.delete("/api/v1/pharmacy/sales/TI/1", headers=h)
    assert blocked_del.status_code == 400
    assert "linked sales returns" in blocked_del.json()["detail"]
    blocked_edit = tc.post(
        "/api/v1/pharmacy/sales",
        headers=h,
        json={
            "voucherno": 1,
            "booktype": "TI",
            "date": "10/04/2026",
            "name": "Ramesh Shah",
            "items": [{"itemcode": itemcode, "batchno": "ARN-01", "qty": 2.0, "mrp": 112.0}],
        },
    )
    assert blocked_edit.status_code == 400
    assert "linked sales returns" in blocked_edit.json()["detail"]

    # Audit rows for the return
    audit = tc.get("/api/v1/audit?limit=200", headers=h).json()["rows"]
    assert any(e["module"] == "SalesReturn" and e["action"] == "CREATE" for e in audit)

    # Credit-note print payload carries the company block and amount in words
    loaded = tc.get("/api/v1/pharmacy/sales-returns/1", headers=h).json()
    pp = loaded["print_payload"]
    assert pp["company"]["companyname"] == "Hospital Medical Store"
    assert "Four Hundred Forty Eight" in pp["amount_in_words"]
    assert pp["items"][0]["totalamount"] == 448.0

    # HMS patient medicine report shows the credit note as a negative line
    report = tc.get("/api/v1/hms/patient-pharmacy-bills?case_no=1/26-27&patient_type=OPD", headers=h).json()
    docs = [(r["doc_type"], r["qty"], r["totalamount"]) for r in report["lines"]]
    assert docs == [("SALE", 4.0, 448.0), ("RETURN", -4.0, -448.0)]
    assert report["total_qty"] == 0.0
    assert report["total_amount"] == 0.0
    assert report["returned_amount"] == 448.0


def test_sales_return_delete_restores_stock_and_rbac(tmp_path: Path) -> None:
    tc, meta = _setup(tmp_path)
    h = {"Authorization": meta["Authorization"]}
    itemcode = int(meta["item"])

    saved = tc.post(
        "/api/v1/pharmacy/sales-returns",
        headers=h,
        json={
            "date": "12/04/2026",
            "mode": "CREDIT",
            "name": "Ramesh Shah",
            "against_booktype": "TI",
            "against_voucherno": 1,
            "items": [{"itemcode": itemcode, "batchno": "ARN-01", "qty": 2.0, "mrp": 112.0}],
        },
    )
    assert saved.status_code == 200, saved.text
    vou = saved.json()["header"]["voucherno"]
    assert tc.get(f"/api/v1/pharmacy/batches?itemcode={itemcode}", headers=h).json()[0]["lastqty"] == 18.0

    # A credit refund books a JOURNAL voucher, not a cash payment
    credit_voucher = saved.json()["voucher"]
    assert credit_voucher is not None and credit_voucher["vtype"] == "JOURNAL"

    # Editing the return re-posts instead of adding a second one
    edited = tc.post(
        "/api/v1/pharmacy/sales-returns",
        headers=h,
        json={
            "voucherno": vou,
            "date": "12/04/2026",
            "mode": "CREDIT",
            "name": "Ramesh Shah",
            "against_booktype": "TI",
            "against_voucherno": 1,
            "items": [{"itemcode": itemcode, "batchno": "ARN-01", "qty": 3.0, "mrp": 112.0}],
        },
    )
    assert edited.status_code == 200
    assert edited.json()["header"]["voucherno"] == vou
    assert tc.get(f"/api/v1/pharmacy/batches?itemcode={itemcode}", headers=h).json()[0]["lastqty"] == 19.0
    assert len(tc.get("/api/v1/pharmacy/sales-returns", headers=h).json()) == 1

    # Delete takes the stock back out, clears the ledger rows and drops the voucher
    deleted = tc.delete(f"/api/v1/pharmacy/sales-returns/{vou}", headers=h)
    assert deleted.status_code == 200
    gone = tc.get(f"/api/v1/hms/accounts/vouchers/{credit_voucher['vno']}?vtype=JOURNAL", headers=h)
    assert gone.status_code == 404
    assert tc.get(f"/api/v1/pharmacy/batches?itemcode={itemcode}", headers=h).json()[0]["lastqty"] == 16.0
    assert tc.get("/api/v1/pharmacy/sales-returns", headers=h).json() == []
    ret_lines = tc.get("/api/v1/pharmacy/sales-returns/returnable/TI/1", headers=h).json()
    assert ret_lines["items"][0]["returnable_qty"] == 4.0

    # RBAC: Pharmacy Cashier may read returns but not write them
    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "cashier1", "password": "CashierPass123", "role": "Pharmacy Cashier", "full_name": "Cashier One"},
    )
    cashier = tc.post("/api/v1/auth/login", json={"username": "cashier1", "password": "CashierPass123"}).json()
    ch = {"Authorization": f"Bearer {cashier['access_token']}"}
    assert tc.get("/api/v1/pharmacy/sales-returns", headers=ch).status_code == 200
    denied = tc.post(
        "/api/v1/pharmacy/sales-returns",
        headers=ch,
        json={
            "date": "12/04/2026",
            "name": "Ramesh Shah",
            "against_booktype": "TI",
            "against_voucherno": 1,
            "items": [{"itemcode": itemcode, "batchno": "ARN-01", "qty": 1.0, "mrp": 112.0}],
        },
    )
    assert denied.status_code == 403

    # Receptionist has no returns module at all
    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "recep1", "password": "RecepPass123", "role": "Receptionist", "full_name": "Recep One"},
    )
    recep = tc.post("/api/v1/auth/login", json={"username": "recep1", "password": "RecepPass123"}).json()
    rh = {"Authorization": f"Bearer {recep['access_token']}"}
    assert tc.get("/api/v1/pharmacy/sales-returns", headers=rh).status_code == 403
