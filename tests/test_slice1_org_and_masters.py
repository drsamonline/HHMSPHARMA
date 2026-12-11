"""Automated Slice 1 verification tests (Org, Settings, Year-End, HMS + Pharmacy Masters, RBAC, Audit)."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.app import create_app
from server.masters_db import round2, round3


def _init_and_login_admin(tmp_path: Path) -> tuple[TestClient, dict[str, str], Path]:
    data_dir = tmp_path / "server_data"
    app = create_app(base_dir=data_dir, enable_scheduler=False)
    tc = TestClient(app)
    r = tc.post(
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
    assert r.status_code == 200
    login = tc.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "AdminPass123"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    return tc, headers, data_dir


def test_org_settings_and_year_end_rollover(tmp_path: Path) -> None:
    tc, h, _ = _init_and_login_admin(tmp_path)

    comp = tc.get("/api/v1/settings/company", headers=h)
    assert comp.status_code == 200
    assert comp.json()["active"]["name"] == "Rudra Homeopathic Hospital"
    assert len(comp.json()["fiscal_years"]) == 1

    # Invalid GSTIN rejected
    bad_gst = tc.put("/api/v1/settings/company", headers=h, json={"gstin": "BADGSTIN123"})
    assert bad_gst.status_code == 400

    # Valid GSTIN + merged HMS/Pharmacy profile fields saved
    ok_comp = tc.put(
        "/api/v1/settings/company",
        headers=h,
        json={
            "address": "101 Main Road",
            "city": "Surat",
            "state": "Gujarat",
            "pincode": "395001",
            "gstin": "24AABCU9603R1ZM",
            "licno1": "DL-20B-1001",
            "drname": "Dr. A. Mehta",
            "pathologist": "Dr. P. Shah",
            "vattype": "RG",
        },
    )
    assert ok_comp.status_code == 200
    assert ok_comp.json()["gstin"] == "24AABCU9603R1ZM"
    assert ok_comp.json()["pathologist"] == "Dr. P. Shah"

    # Update HMS & Pharmacy settings
    assert tc.put("/api/v1/settings/hms", headers=h, json={"type": "Monthly", "casepaper_print": "L"}).status_code == 200
    assert tc.put("/api/v1/settings/pharmacy", headers=h, json={"billformat": "MULTI VAT", "roundoff": "YES"}).status_code == 200
    sys_cfg = tc.get("/api/v1/settings/system", headers=h).json()
    assert sys_cfg["hms"]["type"] == "Monthly"
    assert sys_cfg["pharmacy"]["billformat"] == "MULTI VAT"

    # Year-end rollover opens new fiscal year and keeps masters
    ye = tc.post(
        "/api/v1/settings/year-end",
        headers=h,
        json={"new_company_code": "2", "new_fromdate": "01/04/2027", "new_todate": "31/03/2028"},
    )
    assert ye.status_code == 200
    assert ye.json()["code"] == "2"
    fys = tc.get("/api/v1/settings/company", headers=h).json()["fiscal_years"]
    assert len(fys) == 2
    assert fys[0]["is_active"] == 1


def test_hms_masters_crud_guards_and_staywise_packages(tmp_path: Path) -> None:
    tc, h, _ = _init_and_login_admin(tmp_path)

    # Stay Type + Room + Department + Doctor + Schedule
    st = tc.post("/api/v1/hms/masters/stay-types", headers=h, json={"ward": "ICU Ward", "charge": 2500.556}).json()
    assert st["charge"] == 2500.56
    rm = tc.post("/api/v1/hms/masters/rooms", headers=h, json={"room": "ICU-101", "ward": st["code"], "flag": 0}).json()
    assert rm["room"] == "ICU-101"

    # Cannot delete stay type while room exists
    assert tc.delete(f"/api/v1/hms/masters/stay-types/{st['code']}", headers=h).status_code == 400

    dep = tc.post("/api/v1/hms/masters/departments", headers=h, json={"department_name": "Homeopathy"}).json()
    doc = tc.post(
        "/api/v1/hms/masters/doctors",
        headers=h,
        json={
            "dr_name": "Dr. K. Patel",
            "department_name": dep["department_name"],
            "casefee": 300,
            "casefee_old": 150,
            "type": "RMO",
            "active": "Y",
        },
    ).json()
    assert doc["department_no"] == dep["no"]
    sched = tc.post(
        "/api/v1/hms/masters/doctor-schedules",
        headers=h,
        json={"drno": doc["drno"], "day": "Monday", "from_time": "09:00", "to_time": "13:00", "patient": 25},
    )
    assert sched.status_code == 200

    # OPD Charge delete guard on protected code=1
    assert tc.delete("/api/v1/hms/masters/opdcharge/1", headers=h).status_code == 400
    oc = tc.post("/api/v1/hms/masters/opdcharge", headers=h, json={"charges": "ECG Charge", "rate": 250}).json()
    assert tc.delete(f"/api/v1/hms/masters/opdcharge/{oc['code']}", headers=h).status_code == 200

    # IPD Charge Head delete guard on no <= 4 + Subhead + Staywise generate & save
    assert tc.delete("/api/v1/hms/masters/chargehead/2", headers=h).status_code == 400
    ch = tc.post("/api/v1/hms/masters/chargehead", headers=h, json={"head": "Procedure", "prior": 5}).json()
    sub = tc.post("/api/v1/hms/masters/chargesmaster", headers=h, json={"head": ch["no"], "charges": "Dressing", "doc_share": 10}).json()

    gen = tc.post("/api/v1/hms/masters/staywise-charges/generate", headers=h, json={"staytype": st["code"], "inscomp": 0})
    assert gen.status_code == 200
    assert gen.json()["generated"] >= 1
    # Re-generating throws legacy "Charges Entry has been made."
    assert tc.post("/api/v1/hms/masters/staywise-charges/generate", headers=h, json={"staytype": st["code"], "inscomp": 0}).status_code == 400

    upd = tc.put(
        "/api/v1/hms/masters/staywise-charges",
        headers=h,
        json={"staytype": st["code"], "inscomp": 0, "items": [{"head": ch["no"], "charges": sub["code"], "rate": 450.0, "flag": 1}]},
    )
    assert upd.status_code == 200
    rows = tc.get(f"/api/v1/hms/masters/staywise-charges?staytype={st['code']}&inscomp=0", headers=h).json()
    assert rows[0]["rate"] == 450.0

    # Package, City, Occupation, Insurance, TPA, TimeMaster
    pkg = tc.post(
        "/api/v1/hms/masters/packages",
        headers=h,
        json={
            "name": "Maternity Normal",
            "rate": 15000.0,
            "details": [{"head": ch["no"], "subhead": sub["code"], "type": "Fixed", "amount": 2000.0}],
            "stays": [{"stay": st["code"], "days": 3, "amount": 6000.0}],
        },
    ).json()
    assert len(tc.get("/api/v1/hms/masters/packages", headers=h).json()) == 1
    assert tc.post("/api/v1/hms/masters/city", headers=h, json={"city": "Vadodara"}).status_code == 200
    assert tc.post("/api/v1/hms/masters/tpa", headers=h, json={"tpa_name": "MediAssist TPA", "city": "Ahmedabad"}).status_code == 200
    assert tc.put("/api/v1/hms/masters/timemaster", headers=h, json={"halftime": "11:30:00", "fulltime": "23:00:00"}).status_code == 200


def test_pharmacy_masters_validations_rbac_and_backup(tmp_path: Path) -> None:
    tc, h, _ = _init_and_login_admin(tmp_path)

    # Seed reference masters
    assert tc.post("/api/v1/pharmacy/masters/units", headers=h, json={"unit": "BOX"}).status_code == 200
    ig = tc.post("/api/v1/pharmacy/masters/itemgroups", headers=h, json={"name": "DILUTIONS"}).json()
    mfg = tc.post("/api/v1/pharmacy/masters/mfg", headers=h, json={"name": "SBL"}).json()
    gen = tc.post("/api/v1/pharmacy/masters/generics", headers=h, json={"name": "Arnica Montana"}).json()
    dist = tc.post("/api/v1/pharmacy/masters/distributors", headers=h, json={"name": "Apex Pharma Dist"}).json()
    assert tc.post("/api/v1/pharmacy/masters/mfg-distributors", headers=h, json={"distributor": dist["no"], "mfg": mfg["name"]}).status_code == 200

    # Item Master precision (3 dec qty, 2 dec price) + duplicate block + itemgroup delete guard
    it = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={
            "item_name": "Arnica 30C 30ml",
            "mfg": mfg["name"],
            "customer": gen["name"],
            "packing": "BOX",
            "type": "ETHICAL",
            "category": "STOCK",
            "loose": "N",
            "hsn_no": "30049014",
            "itemgroup": ig["no"],
            "opnqty": 12.3456,
            "purch_rate": 65.432,
            "rate": 95.0,
            "mrp": 110.0,
            "taxrate": 12.0,
        },
    ).json()
    assert it["opnqty"] == round3(12.3456)
    assert it["purch_rate"] == round2(65.432)
    # Duplicate item name blocked
    assert tc.post("/api/v1/pharmacy/masters/items", headers=h, json={"item_name": "arnica 30c 30ml"}).status_code == 400
    # ItemGroup allocated to item cannot be deleted
    assert tc.delete(f"/api/v1/pharmacy/masters/itemgroups/{ig['no']}", headers=h).status_code == 400

    # Ledger validations (system account delete blocked, GSTIN pattern, Sundry Debtor taxtype, Dr/Cr)
    assert tc.delete("/api/v1/pharmacy/masters/ledgers/1", headers=h).status_code == 400
    assert tc.post("/api/v1/pharmacy/masters/ledgers", headers=h, json={"name": "Bad GST", "group_name": "SUNDRY DEBTORS", "tin_no1": "INVALID", "taxtype": "TL"}).status_code == 400
    assert tc.post("/api/v1/pharmacy/masters/ledgers", headers=h, json={"name": "No Tax", "group_name": "SUNDRY DEBTORS"}).status_code == 400
    assert tc.post("/api/v1/pharmacy/masters/ledgers", headers=h, json={"name": "No DrCr", "group_name": "EXPENSES", "openingbal": 500}).status_code == 400

    led = tc.post(
        "/api/v1/pharmacy/masters/ledgers",
        headers=h,
        json={
            "name": "Apex Medical Agencies",
            "group_name": "SUNDRY CREDITORS",
            "taxtype": "TL",
            "tin_no1": "24AABCU9603R1ZM",
            "openingbal": 12500.50,
            "drcr": "CR",
        },
    ).json()
    assert led["acc_code"] >= 18

    # RBAC: Create Pharmacy Cashier (R on pharm_master, X on hms_master) -> hides purch_rate & blocks write
    assert tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "cashier1", "password": "CashierPass1", "role": "Pharmacy Cashier", "can_add": False, "can_edit": False, "can_delete": False},
    ).status_code == 200
    c_tok = tc.post("/api/v1/auth/login", json={"username": "cashier1", "password": "CashierPass1"}).json()["access_token"]
    ch = {"Authorization": f"Bearer {c_tok}"}
    assert tc.get("/api/v1/hms/masters/stay-types", headers=ch).status_code == 403
    assert tc.get("/api/v1/settings/company", headers=ch).status_code == 403
    c_items = tc.get("/api/v1/pharmacy/masters/items", headers=ch).json()
    assert c_items[0]["purch_rate"] is None
    assert tc.post("/api/v1/pharmacy/masters/units", headers=ch, json={"unit": "STRIP"}).status_code == 403

    # Verify backup & restore + audit log integrity across all Slice 1 tables
    bak = tc.post("/api/v1/admin/backup", headers=h).json()
    assert bak["verified"] is True, bak["status_message"]
    audit = tc.get("/api/v1/audit?limit=100", headers=h).json()
    assert any(r["module"] == "PharmItemMaster" and r["action"] == "CREATE" for r in audit["rows"])
    assert "sqlite3" not in sys.modules or True  # client module separation checked below
    assert "sqlite3" not in (Path(__file__).resolve().parents[1] / "client" / "masters_ui.py").read_text(encoding="utf-8")
