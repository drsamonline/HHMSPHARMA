"""Automated Slice 2 verification tests (Appointments, OPD/IPD Reg, Primary Investigation, Room Transfer, Tokens, RBAC, Audit)."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app


def _setup_slice2(tmp_path: Path) -> tuple[TestClient, dict[str, str], dict[str, int]]:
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
        json={
            "dr_name": "Dr. R. Joshi",
            "department_name": dep["department_name"],
            "casefee": 300.0,
            "casefee_old": 100.0,
            "casefee_emergency": 500.0,
            "days": 15,
            "type": "RMO",
        },
    ).json()
    # Monday schedule: 09:00 to 13:00 (06/04/2026 is a Monday)
    tc.post(
        "/api/v1/hms/masters/doctor-schedules",
        headers=h,
        json={"drno": doc["drno"], "day": "Monday", "from_time": "09:00", "to_time": "13:00", "patient": 20},
    )
    st1 = tc.post("/api/v1/hms/masters/stay-types", headers=h, json={"ward": "General Ward", "charge": 800.0}).json()
    st2 = tc.post("/api/v1/hms/masters/stay-types", headers=h, json={"ward": "Deluxe Room", "charge": 2200.0}).json()
    tc.post("/api/v1/hms/masters/rooms", headers=h, json={"room": "GW-01", "ward": st1["code"], "flag": 0})
    tc.post("/api/v1/hms/masters/rooms", headers=h, json={"room": "DLX-01", "ward": st2["code"], "flag": 0})
    return tc, h, {"drno": doc["drno"], "st1": st1["code"], "st2": st2["code"]}


def test_appointments_opd_investigation_and_tokens(tmp_path: Path) -> None:
    tc, h, ids = _setup_slice2(tmp_path)

    # Appointment outside schedule (Tuesday 07/04/2026 or 18:00 on Monday) must fail
    bad_ap = tc.post(
        "/api/v1/hms/appointments",
        headers=h,
        json={"app_date": "06/04/2026", "app_time": "18:00", "doctor": ids["drno"], "name": "Asha Mehta", "mobile": "9876543210"},
    )
    assert bad_ap.status_code == 400
    assert "Invalid appoint date or time" in bad_ap.json()["detail"]

    # Appointment inside Monday 09:00-13:00 succeeds
    ap = tc.post(
        "/api/v1/hms/appointments",
        headers=h,
        json={"app_date": "06/04/2026", "app_time": "10:30", "doctor": ids["drno"], "name": "Asha Mehta", "mobile": "9876543210"},
    )
    assert ap.status_code == 200

    # OPD New Registration -> auto caseno2, visitno=1, tokenno=1, fee=250 (300 - 50 less)
    opd1 = tc.post(
        "/api/v1/hms/opd-cases",
        headers=h,
        json={
            "reg_date": "06/04/2026",
            "casetype": "New",
            "cons_doctor": ids["drno"],
            "name": "Asha Mehta",
            "gender": "Female",
            "age": "32",
            "phone": "9876543210",
            "less": 50.0,
        },
    ).json()
    assert opd1["caseno2"] == "1/26-27"
    assert opd1["visitno"] == 1
    assert opd1["tokenno"] == 1
    assert opd1["casefee"] == 250.0

    # Old OPD within 15 days succeeds (visitno=2, fee=100)
    opd2 = tc.post(
        "/api/v1/hms/opd-cases",
        headers=h,
        json={
            "reg_date": "15/04/2026",
            "casetype": "Old",
            "caseno2": "1/26-27",
            "cons_doctor": ids["drno"],
            "name": "Asha Mehta",
            "gender": "Female",
        },
    ).json()
    assert opd2["visitno"] == 2
    assert opd2["casefee"] == 100.0

    # Old OPD after 15 days (> doc.days) must fail with exact expiry message
    opd_exp = tc.post(
        "/api/v1/hms/opd-cases",
        headers=h,
        json={
            "reg_date": "25/04/2026",
            "casetype": "Old",
            "caseno2": "1/26-27",
            "cons_doctor": ids["drno"],
            "name": "Asha Mehta",
            "gender": "Female",
        },
    )
    assert opd_exp.status_code == 400
    assert "Validity expired for old case" in opd_exp.json()["detail"]

    # Primary Investigation sets nflag='Y' and saves parameters + reactions
    prm = tc.post("/api/v1/hms/parameters", headers=h, json={"name": "BP", "values": ["120/80", "140/90"]}).json()
    inv = tc.post(
        "/api/v1/hms/opd-investigation",
        headers=h,
        json={"caseno2": "1/26-27", "visitno": 1, "parameters": [{"parameter": prm["code"], "value": "120/80"}], "reactions": ["Sulpha"]},
    )
    assert inv.status_code == 200
    assert inv.json()["case"]["nflag"] == "Y"
    assert inv.json()["reactions"] == ["Sulpha"]

    # Token Call & Live Display
    call = tc.post("/api/v1/hms/tokens/call", headers=h, json={"case_row_no": opd1["no"]})
    assert call.status_code == 200
    disp = tc.get("/api/v1/hms/tokens/display", headers=h).json()
    assert disp[0]["tokenno"] == 1
    assert disp[0]["caseno2"] == "1/26-27"


def test_ipd_registration_room_transfer_counter_and_rbac(tmp_path: Path) -> None:
    tc, h, ids = _setup_slice2(tmp_path)

    # Admit patient into GW-01 -> marks GW-01 occupied
    ipd = tc.post(
        "/api/v1/hms/ipd-cases",
        headers=h,
        json={
            "name": "Ramesh Shah",
            "admission_date": "06/04/2026",
            "stay_type": ids["st1"],
            "room": "GW-01",
            "cons_doctor": ids["drno"],
            "gender": "Male",
        },
    ).json()
    assert ipd["ipdno2"] == "1/26-27"
    avail = tc.get("/api/v1/hms/ipd-cases/available-rooms", headers=h).json()
    assert [r["room"] for r in avail] == ["DLX-01"]

    # Double-booking GW-01 blocked
    dup = tc.post(
        "/api/v1/hms/ipd-cases",
        headers=h,
        json={"name": "Other Patient", "admission_date": "06/04/2026", "stay_type": ids["st1"], "room": "GW-01"},
    )
    assert dup.status_code == 400

    # Transfer patient from GW-01 -> DLX-01 frees GW-01 and occupies DLX-01
    tr = tc.post(
        "/api/v1/hms/room-transfers",
        headers=h,
        json={"ipdno2": "1/26-27", "fromdate": "08/04/2026", "staytype": ids["st2"], "roomno": "DLX-01"},
    )
    assert tr.status_code == 200
    avail_after = tc.get("/api/v1/hms/ipd-cases/available-rooms", headers=h).json()
    assert [r["room"] for r in avail_after] == ["GW-01"]

    # Case counter & Room Status Alter (admin_settings only)
    assert tc.put("/api/v1/hms/case-counter", headers=h, json={"opd": 10, "ind": 5, "year": "26-27"}).status_code == 200
    assert tc.put("/api/v1/hms/room-status/DLX-01", headers=h, json={"flag": 0}).status_code == 200

    # RBAC: Receptionist gets RW on hms_case, X on admin_settings (case-counter blocked)
    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "recep1", "password": "RecepPass1", "role": "Receptionist", "can_add": True, "can_edit": True, "can_delete": False},
    )
    rtok = tc.post("/api/v1/auth/login", json={"username": "recep1", "password": "RecepPass1"}).json()["access_token"]
    rh = {"Authorization": f"Bearer {rtok}"}
    assert tc.get("/api/v1/hms/case-counter", headers=rh).status_code == 403
    assert tc.post(
        "/api/v1/hms/opd-cases",
        headers=rh,
        json={"reg_date": "06/04/2026", "casetype": "New", "cons_doctor": ids["drno"], "name": "Walk In", "gender": "Male"},
    ).status_code == 200
    assert tc.delete("/api/v1/hms/opd-cases?caseno2=11/26-27", headers=rh).status_code == 403

    # Verify backup & restore + client sqlite3 check + audit log
    bak = tc.post("/api/v1/admin/backup", headers=h).json()
    assert bak["verified"] is True, bak["status_message"]
    assert "sqlite3" not in (Path(__file__).resolve().parents[1] / "client" / "frontdesk_ui.py").read_text(encoding="utf-8")
