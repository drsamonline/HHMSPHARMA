"""Slice 6D verification: hospital internal inventory masters, inward, issue and reports."""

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

    store = tc.post("/api/v1/hms/inventory/sites", headers=h, json={"site_name": "Main Store", "site_type": "STORE", "location": "Ground floor"}).json()
    ward = tc.post("/api/v1/hms/inventory/sites", headers=h, json={"site_name": "Nursing", "site_type": "DEPARTMENT"}).json()
    gloves = tc.post(
        "/api/v1/hms/inventory/items",
        headers=h,
        json={"item_name": "Surgical Gloves", "item_group": "Consumables", "unit": "BOX", "reorder_level": 10},
    ).json()
    cotton = tc.post(
        "/api/v1/hms/inventory/items",
        headers=h,
        json={"item_name": "Cotton Roll", "item_group": "Consumables", "unit": "ROLL", "reorder_level": 5},
    ).json()
    return tc, h


def _ids(tc: TestClient, h: dict[str, str]) -> tuple[int, int, int]:
    sites = {s["site_name"]: s["sitecode"] for s in tc.get("/api/v1/hms/inventory/sites", headers=h).json()}
    items = {i["item_name"]: i["itemcode"] for i in tc.get("/api/v1/hms/inventory/items", headers=h).json()}
    return int(sites["Main Store"]), int(sites["Nursing"]), int(items["Surgical Gloves"])


def test_masters_and_validation(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    sites = tc.get("/api/v1/hms/inventory/sites", headers=h).json()
    assert {s["site_name"] for s in sites} == {"Main Store", "Nursing"}
    assert tc.post("/api/v1/hms/inventory/sites", headers=h, json={"site_name": "Main Store"}).status_code == 400
    assert tc.post("/api/v1/hms/inventory/sites", headers=h, json={"site_name": "OT", "site_type": "WARD"}).status_code == 400
    assert tc.post("/api/v1/hms/inventory/items", headers=h, json={"item_name": ""}).status_code == 400
    assert tc.post("/api/v1/hms/inventory/items", headers=h, json={"item_name": "Bad", "reorder_level": -1}).status_code == 400

    store, ward, gloves = _ids(tc, h)
    assert tc.post(
        "/api/v1/hms/inventory/inward",
        headers=h,
        json={"date": "05/04/2026", "sitecode": store, "items": [{"itemcode": gloves, "qty": 0, "rate": 100}]},
    ).status_code == 400
    assert tc.post(
        "/api/v1/hms/inventory/inward",
        headers=h,
        json={"date": "31/02/2026", "sitecode": store, "items": [{"itemcode": gloves, "qty": 1, "rate": 100}]},
    ).status_code == 400
    assert tc.post(
        "/api/v1/hms/inventory/inward",
        headers=h,
        json={"date": "05/04/2026", "sitecode": ward, "items": [{"itemcode": 999, "qty": 1, "rate": 100}]},
    ).status_code == 404


def test_inward_issue_stock_and_reports(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    store, ward, gloves = _ids(tc, h)

    inward = tc.post(
        "/api/v1/hms/inventory/inward",
        headers=h,
        json={
            "date": "05/04/2026",
            "sitecode": store,
            "party": "MedSupply Co",
            "items": [{"itemcode": gloves, "qty": 20, "rate": 100}],
        },
    )
    assert inward.status_code == 200, inward.text
    assert inward.json()["total"] == 2000.0
    assert inward.json()["voucherno"] == 1

    issue = tc.post(
        "/api/v1/hms/inventory/issue",
        headers=h,
        json={"date": "06/04/2026", "sitecode": store, "to_sitecode": ward, "items": [{"itemcode": gloves, "qty": 5}]},
    )
    assert issue.status_code == 200, issue.text
    assert issue.json()["total"] == 500.0

    too_much = tc.post(
        "/api/v1/hms/inventory/issue",
        headers=h,
        json={"date": "07/04/2026", "sitecode": store, "to_sitecode": ward, "items": [{"itemcode": gloves, "qty": 99}]},
    )
    assert too_much.status_code == 400
    same_site = tc.post(
        "/api/v1/hms/inventory/issue",
        headers=h,
        json={"date": "07/04/2026", "sitecode": store, "to_sitecode": store, "items": [{"itemcode": gloves, "qty": 1}]},
    )
    assert same_site.status_code == 400

    stock = tc.get("/api/v1/hms/inventory/stock", headers=h).json()
    by_site = {r["site_name"]: r for r in stock["rows"]}
    assert by_site["Main Store"]["qty"] == 15.0
    assert by_site["Nursing"]["qty"] == 5.0
    assert by_site["Main Store"]["stock_value"] == 1500.0
    assert by_site["Nursing"]["stock_value"] == 500.0
    assert tc.get(f"/api/v1/hms/inventory/stock?sitecode={ward}", headers=h).json()["rows"][0]["qty"] == 5.0

    summary = tc.get(f"/api/v1/reports/inv_stock_summary?{RANGE}", headers=h).json()
    assert summary["row_count"] == 2
    assert summary["totals"]["qty"] == 20.0
    assert summary["totals"]["stock_value"] == 2000.0

    ledger = tc.get(f"/api/v1/reports/inv_stock_ledger?{RANGE}", headers=h).json()
    assert ledger["row_count"] == 2
    assert ledger["totals"]["qty"] == 15.0
    assert sorted(r["amount"] for r in ledger["rows"]) == [500.0, 2000.0]

    issues = tc.get(f"/api/v1/reports/inv_issue_register?{RANGE}", headers=h).json()
    assert issues["row_count"] == 1
    assert issues["rows"][0]["to_site_name"] == "Nursing"
    assert issues["totals"]["qty"] == 5.0
    assert issues["totals"]["amount"] == 500.0

    reorder = tc.get(f"/api/v1/reports/inv_reorder_status?{RANGE}", headers=h).json()
    names = {r["item_name"] for r in reorder["rows"]}
    assert names == {"Cotton Roll"}
    assert reorder["rows"][0]["shortfall"] == 5.0

    # Masters with movements cannot be deleted
    assert tc.delete(f"/api/v1/hms/inventory/sites/{store}", headers=h).status_code == 400
    assert tc.delete(f"/api/v1/hms/inventory/items/{gloves}", headers=h).status_code == 400


def test_inventory_rbac_and_audit(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    store, ward, gloves = _ids(tc, h)
    tc.post(
        "/api/v1/hms/inventory/inward",
        headers=h,
        json={"date": "05/04/2026", "sitecode": store, "items": [{"itemcode": gloves, "qty": 3, "rate": 50}]},
    )

    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "store6d", "password": "StorePass123", "role": "Store / Inventory Manager", "can_add": True, "can_edit": True, "can_delete": False},
    )
    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "recep6d", "password": "RecepPass123", "role": "Receptionist", "can_add": True, "can_edit": True, "can_delete": False},
    )
    stok = tc.post("/api/v1/auth/login", json={"username": "store6d", "password": "StorePass123"}).json()["access_token"]
    ntok = tc.post("/api/v1/auth/login", json={"username": "recep6d", "password": "RecepPass123"}).json()["access_token"]
    sh = {"Authorization": f"Bearer {stok}"}
    nh = {"Authorization": f"Bearer {ntok}"}

    assert tc.get("/api/v1/hms/inventory/sites", headers=sh).status_code == 200
    assert tc.get("/api/v1/hms/inventory/sites", headers=nh).status_code == 403
    assert tc.get(f"/api/v1/reports/inv_stock_summary?{RANGE}", headers=nh).status_code == 403
    assert tc.get(f"/api/v1/reports/inv_stock_summary?{RANGE}", headers=sh).status_code == 200
    # Store manager has no delete flag on this account
    assert tc.delete(f"/api/v1/hms/inventory/sites/{ward}", headers=sh).status_code == 403
    assert tc.get("/api/v1/hms/inventory/sites").status_code == 401

    audit = tc.get("/api/v1/audit?limit=100", headers=h).json()["rows"]
    modules = {(r["module"], r["action"]) for r in audit}
    assert ("InvSite", "CREATE") in modules
    assert ("InvItem", "CREATE") in modules
    assert ("InvInward", "CREATE") in modules

    client_dir = Path(__file__).resolve().parents[1] / "client"
    assert "sqlite3" not in (client_dir / "inventory_ui.py").read_text(encoding="utf-8")
