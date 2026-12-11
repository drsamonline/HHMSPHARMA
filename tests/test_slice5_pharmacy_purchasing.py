"""Automated Slice 5A verification tests (Purchase Orders, GRN Purchases, Purchase Returns, Stock, Accounting, RBAC)."""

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

    supplier = tc.post(
        "/api/v1/pharmacy/masters/ledgers",
        headers=h,
        json={"name": "Shree Distributors", "group_name": "SUNDRY CREDITORS", "taxtype": "TI", "state": "Gujarat"},
    ).json()
    it1 = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={"item_name": "Arnica 30", "mrp": 112.0, "rate": 100.0, "purch_rate": 70.0, "taxrate": 6.0, "advatrt": 6.0, "igst": 0.0, "packing": "1x100ml"},
    ).json()
    it2 = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={"item_name": "Paracetamol 500mg", "mrp": 22.40, "rate": 20.0, "purch_rate": 14.0, "taxrate": 6.0, "advatrt": 6.0, "igst": 0.0, "packing": "10x10"},
    ).json()
    return tc, {
        "Authorization": h["Authorization"],
        "supplier_code": str(supplier["acc_code"]),
        "it1": str(it1["no"]),
        "it2": str(it2["no"]),
    }


def _purchase_headers(meta: dict[str, str]) -> dict[str, str]:
    return {"Authorization": meta["Authorization"]}


def test_purchase_order_due_register_and_purchase_stock_accounting(tmp_path: Path) -> None:
    tc, meta = _setup(tmp_path)
    h = _purchase_headers(meta)
    supplier_code = int(meta["supplier_code"])

    po = tc.post(
        "/api/v1/pharmacy/purchase-orders",
        headers=h,
        json={
            "date": "02/04/2026",
            "accd_code": supplier_code,
            "name": "Shree Distributors",
            "partypono": "SUP-PO-77",
            "items": [
                {"itemcode": int(meta["it1"]), "qty": 20, "rate": 70.0, "vatrt": 6.0, "advatrt": 6.0, "duedate": "15/04/2026"},
                {"itemcode": int(meta["it2"]), "qty": 50, "rate": 14.0, "vatrt": 6.0, "advatrt": 6.0},
            ],
        },
    )
    assert po.status_code == 200, po.text
    po_data = po.json()
    ono = po_data["header"]["ono"]
    assert po_data["header"]["subtotal"] == 1400.0 + 700.0
    assert po_data["header"]["amount"] == 2352.0  # (1400 + 700) * 1.12 (6% CGST + 6% SGST)
    assert len(po_data["items"]) == 2

    due = tc.get("/api/v1/pharmacy/purchase-orders/due", headers=h)
    assert due.status_code == 200
    due_rows = due.json()
    assert len(due_rows) == 2
    assert all(r["due_qty"] == r["qty"] for r in due_rows)

    purchase = tc.post(
        "/api/v1/pharmacy/purchases",
        headers=h,
        json={
            "booktype": "PI",
            "date": "05/04/2026",
            "mode": "CREDIT",
            "acc_code": supplier_code,
            "name": "Shree Distributors",
            "purchacc_code": supplier_code,
            "billno": "SUP-INV-1001",
            "billdate": "05/04/2026",
            "pono": ono,
            "items": [
                {"itemcode": int(meta["it1"]), "batchno": "ARN-77", "expdt": "31/12/2027", "qty": 20, "schemeqty": 2, "rate": 70.0, "mrp": 112.0, "vatrt": 6.0, "advatrt": 6.0},
                {"itemcode": int(meta["it2"]), "batchno": "PCM-77", "expdt": "30/06/2027", "qty": 50, "rate": 14.0, "mrp": 22.40, "vatrt": 6.0, "advatrt": 6.0},
            ],
        },
    )
    assert purchase.status_code == 200, purchase.text
    saved = purchase.json()
    assert saved["header"]["subtotal"] == 2100.0
    assert saved["header"]["vat"] == 126.0
    assert saved["header"]["advat"] == 126.0
    assert saved["header"]["total"] == 2352.0
    assert saved["header"]["qty"] == 72.0

    batches = tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it1']}", headers=h).json()
    assert batches[0]["batchno"] == "ARN-77"
    assert batches[0]["lastqty"] == 22.0  # 20 purchased + 2 scheme
    assert batches[0]["mrp"] == 112.0
    item = next(i for i in tc.get("/api/v1/pharmacy/masters/items", headers=h).json() if i["no"] == int(meta["it1"]))
    assert item["closingqty"] == 22.0
    assert item["purch_rate"] == 70.0

    due_after = tc.get("/api/v1/pharmacy/purchase-orders/due", headers=h).json()
    arnica_due = next(r for r in due_after if r["itemcode"] == int(meta["it1"]))
    assert arnica_due["received_qty"] == 20.0
    assert arnica_due["due_qty"] == 0.0

    # Purchase voucher must be balanced in voucher_transactions
    with tc.app.state.server_state.main_db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM voucher_transactions WHERE trans_type = 'PURCHASE' AND voucher_no = ?", (saved["header"]["voucherno"],)
        ).fetchall()
        assert len(rows) == 2
        assert round(sum(r["debit"] for r in rows), 2) == round(sum(r["credit"] for r in rows), 2) == 2352.0

    # Purchase order is now received and cannot be deleted
    assert tc.delete(f"/api/v1/pharmacy/purchase-orders/{ono}", headers=h).status_code == 400

    # Editing the purchase replaces stock atomically (22 -> 12)
    edited = tc.post(
        "/api/v1/pharmacy/purchases",
        headers=h,
        json={
            "voucherno": saved["header"]["voucherno"],
            "booktype": "PI",
            "date": "05/04/2026",
            "mode": "CREDIT",
            "acc_code": supplier_code,
            "name": "Shree Distributors",
            "purchacc_code": supplier_code,
            "billno": "SUP-INV-1001",
            "pono": ono,
            "items": [
                {"itemcode": int(meta["it1"]), "batchno": "ARN-77", "expdt": "31/12/2027", "qty": 10, "rate": 70.0, "mrp": 112.0, "vatrt": 6.0, "advatrt": 6.0}
            ],
        },
    )
    assert edited.status_code == 200, edited.text
    assert tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it1']}", headers=h).json()[0]["lastqty"] == 10.0
    pcm_batches = tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it2']}", headers=h).json()
    assert pcm_batches[0]["lastqty"] == 0.0

    # Validation guards
    outside = tc.post(
        "/api/v1/pharmacy/purchases",
        headers=h,
        json={"date": "05/04/2025", "name": "Shree Distributors", "booktype": "PI", "items": [{"itemcode": int(meta["it1"]), "batchno": "X", "qty": 1, "rate": 70}]},
    )
    assert outside.status_code == 400
    missing_batch = tc.post(
        "/api/v1/pharmacy/purchases",
        headers=h,
        json={"date": "05/04/2026", "name": "Shree Distributors", "booktype": "PI", "items": [{"itemcode": int(meta["it1"]), "qty": 1, "rate": 70}]},
    )
    assert missing_batch.status_code == 400


def test_purchase_return_stock_and_reversal(tmp_path: Path) -> None:
    tc, meta = _setup(tmp_path)
    h = _purchase_headers(meta)
    supplier_code = int(meta["supplier_code"])

    purchase = tc.post(
        "/api/v1/pharmacy/purchases",
        headers=h,
        json={
            "date": "05/04/2026",
            "acc_code": supplier_code,
            "name": "Shree Distributors",
            "purchacc_code": supplier_code,
            "billno": "SUP-INV-2002",
            "items": [{"itemcode": int(meta["it1"]), "batchno": "ARN-88", "expdt": "31/12/2027", "qty": 10, "rate": 70.0, "vatrt": 6.0, "advatrt": 6.0}],
        },
    ).json()

    ret = tc.post(
        "/api/v1/pharmacy/purchase-returns",
        headers=h,
        json={
            "date": "06/04/2026",
            "acc_code": supplier_code,
            "name": "Shree Distributors",
            "billno": purchase["header"]["voucherno"],
            "items": [{"itemcode": int(meta["it1"]), "batchno": "ARN-88", "qty": 4, "rate": 70.0, "vatrt": 6.0, "advatrt": 6.0}],
        },
    )
    assert ret.status_code == 200, ret.text
    ret_saved = ret.json()
    assert ret_saved["header"]["total"] == 313.6  # 280 + 33.6 tax
    assert tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it1']}", headers=h).json()[0]["lastqty"] == 6.0

    over = tc.post(
        "/api/v1/pharmacy/purchase-returns",
        headers=h,
        json={"date": "06/04/2026", "acc_code": supplier_code, "name": "Shree Distributors", "items": [{"itemcode": int(meta["it1"]), "batchno": "ARN-88", "qty": 7, "rate": 70.0}]},
    )
    assert over.status_code == 400
    assert "Insufficient stock" in over.json()["detail"]

    with tc.app.state.server_state.main_db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM voucher_transactions WHERE trans_type = 'PURCHASE RETURN' AND voucher_no = ?",
            (ret_saved["header"]["voucherno"],),
        ).fetchall()
        assert len(rows) == 2
        assert round(sum(r["debit"] for r in rows), 2) == round(sum(r["credit"] for r in rows), 2) == 313.6

    assert tc.delete(f"/api/v1/pharmacy/purchase-returns/{ret_saved['header']['voucherno']}", headers=h).status_code == 200
    assert tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it1']}", headers=h).json()[0]["lastqty"] == 10.0

    assert tc.delete(f"/api/v1/pharmacy/purchases/PI/{purchase['header']['voucherno']}", headers=h).status_code == 200
    assert tc.get(f"/api/v1/pharmacy/batches?itemcode={meta['it1']}", headers=h).json()[0]["lastqty"] == 0.0


def test_purchasing_rbac_and_client_isolation(tmp_path: Path) -> None:
    tc, meta = _setup(tmp_path)
    h = _purchase_headers(meta)

    tc.post("/api/v1/users", headers=h, json={"username": "cashier5", "password": "CashPass123", "role": "Pharmacy Cashier", "can_add": True, "can_edit": True, "can_delete": False})
    tc.post("/api/v1/users", headers=h, json={"username": "pharm5", "password": "PharmPass123", "role": "Pharmacist", "can_add": True, "can_edit": True, "can_delete": True})
    ctok = tc.post("/api/v1/auth/login", json={"username": "cashier5", "password": "CashPass123"}).json()["access_token"]
    ptok = tc.post("/api/v1/auth/login", json={"username": "pharm5", "password": "PharmPass123"}).json()["access_token"]
    ch = {"Authorization": f"Bearer {ctok}"}
    ph = {"Authorization": f"Bearer {ptok}"}

    assert tc.get("/api/v1/pharmacy/purchases", headers=ch).status_code == 403
    assert tc.post("/api/v1/pharmacy/purchase-orders", headers=ch, json={"date": "05/04/2026", "name": "X", "items": []}).status_code == 403

    ok_po = tc.post(
        "/api/v1/pharmacy/purchase-orders",
        headers=ph,
        json={"date": "05/04/2026", "name": "Shree Distributors", "items": [{"itemcode": int(meta["it1"]), "qty": 5, "rate": 70}]},
    )
    assert ok_po.status_code == 200, ok_po.text

    # Cashier has read-only returns access
    assert tc.get("/api/v1/pharmacy/purchase-returns", headers=ch).status_code == 200
    assert tc.post("/api/v1/pharmacy/purchase-returns", headers=ch, json={"date": "05/04/2026", "name": "X", "items": []}).status_code == 403

    assert tc.get("/api/v1/pharmacy/purchases", headers=ph).status_code == 200
    assert "sqlite3" not in (Path(__file__).resolve().parents[1] / "client" / "purchase_ui.py").read_text(encoding="utf-8")
