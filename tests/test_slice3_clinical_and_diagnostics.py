"""Automated Slice 3 verification tests (OPD Rx + Conflict, Nursing Indent, IPD Care, OT, Discharge, Lab, Radiology, RBAC)."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app


def _setup_slice3(tmp_path: Path) -> tuple[TestClient, dict[str, str]]:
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
        json={"dr_name": "Dr. S. Desai", "department_name": dep["department_name"], "casefee": 200.0},
    ).json()
    st = tc.post("/api/v1/hms/masters/stay-types", headers=h, json={"ward": "Semi-Private", "charge": 1200.0}).json()
    tc.post("/api/v1/hms/masters/rooms", headers=h, json={"room": "SP-201", "ward": st["code"], "flag": 0})
    ch = tc.post("/api/v1/hms/masters/chargehead", headers=h, json={"head": "Procedure", "prior": 5}).json()
    sub = tc.post("/api/v1/hms/masters/chargesmaster", headers=h, json={"head": ch["no"], "charges": "Nebulization"}).json()

    tc.post(
        "/api/v1/hms/opd-cases",
        headers=h,
        json={"reg_date": "06/04/2026", "casetype": "New", "cons_doctor": doc["drno"], "name": "Kiran Patel", "gender": "Male"},
    )
    tc.post(
        "/api/v1/hms/ipd-cases",
        headers=h,
        json={"name": "Kiran Patel", "caseno2": "1/26-27", "admission_date": "06/04/2026", "stay_type": st["code"], "room": "SP-201", "cons_doctor": doc["drno"]},
    )
    return tc, {"Authorization": h["Authorization"], "head": str(ch["no"]), "sub": str(sub["code"])}


def test_prescription_conflicts_and_consultation(tmp_path: Path) -> None:
    tc, meta = _setup_slice3(tmp_path)
    h = {"Authorization": meta["Authorization"]}

    # Medicines + Generic conflict + Patient allergy
    tc.post("/api/v1/hms/medicines", headers=h, json={"name": "Nux Vomica 30", "genericname": "NuxVomica"})
    tc.post("/api/v1/hms/medicines", headers=h, json={"name": "Coffea Cruda 30", "genericname": "Coffea"})
    tc.post("/api/v1/hms/medicine-conflicts", headers=h, json={"genericname": "NuxVomica", "congenericname": "Coffea"})

    prm = tc.post("/api/v1/hms/parameters", headers=h, json={"name": "Pulse"}).json()
    tc.post(
        "/api/v1/hms/opd-investigation",
        headers=h,
        json={"caseno2": "1/26-27", "visitno": 1, "parameters": [{"parameter": prm["code"], "value": "76"}], "reactions": ["Sulpha"]},
    )

    # Without confirm_conflicts=True, conflict raises 400 CONFLICT_WARNING
    bad_rx = tc.post(
        "/api/v1/hms/prescription",
        headers=h,
        json={
            "caseno2": "1/26-27",
            "visitno": 1,
            "complaints": [{"complain": "Gastritis"}],
            "diagnoses": [{"diagnosys": "Dyspepsia"}],
            "medicines": [
                {"medicinename": "Nux Vomica 30", "morning": "1", "days": 5, "quantity": 5},
                {"medicinename": "Coffea Cruda 30", "night": "1", "days": 5, "quantity": 5},
            ],
            "confirm_conflicts": False,
        },
    )
    assert bad_rx.status_code == 400
    assert "CONFLICT_WARNING" in bad_rx.json()["detail"]

    # Confirmed override saves prescription and sets caseregister.attend = 'Y'
    ok_rx = tc.post(
        "/api/v1/hms/prescription",
        headers=h,
        json={
            "caseno2": "1/26-27",
            "visitno": 1,
            "complaints": [{"complain": "Gastritis"}],
            "diagnoses": [{"diagnosys": "Dyspepsia"}],
            "medicines": [
                {"medicinename": "Nux Vomica 30", "morning": "1", "days": 5, "quantity": 5},
                {"medicinename": "Coffea Cruda 30", "night": "1", "days": 5, "quantity": 5},
            ],
            "confirm_conflicts": True,
        },
    )
    assert ok_rx.status_code == 200
    assert ok_rx.json()["case"]["attend"] == "Y"
    assert len(ok_rx.json()["medicines"]) == 2


def test_nursing_ipd_ot_discharge_lab_radiology_and_rbac(tmp_path: Path) -> None:
    tc, meta = _setup_slice3(tmp_path)
    h = {"Authorization": meta["Authorization"]}

    # Pharmacy item -> Nurse IPD medicine indent (Integration #3)
    tc.post("/api/v1/pharmacy/masters/items", headers=h, json={"item_name": "Paracetamol 500mg", "mrp": 20.0})
    ind = tc.post("/api/v1/hms/nursing/indents", headers=h, json={"ipdno": "1/26-27", "itemname": "Paracetamol 500mg", "mor": 1, "night": 1, "qty": 6})
    assert ind.status_code == 200
    assert ind.json()["itemname"] == "Paracetamol 500mg"

    # Observation + IPD Daily Treatment
    p = tc.post("/api/v1/hms/nursing/parameters", headers=h, json={"ipd_parameter": "Temp"}).json()
    assert tc.post("/api/v1/hms/nursing/observations", headers=h, json={"caseno": "1/26-27", "details": [{"parameter": p["no"], "value": "98.6 F"}]}).status_code == 200
    tr = tc.post("/api/v1/hms/ipd/treatments", headers=h, json={"ipdno": "1/26-27", "head": int(meta["head"]), "subhead": int(meta["sub"]), "qty": 2, "rate": 150.0})
    assert tr.status_code == 200
    assert tr.json()["amount"] == 300.0

    # Operation limit guard (max 3 operations per IPD no)
    for i in range(3):
        assert tc.post("/api/v1/hms/ot/operations", headers=h, json={"indoor_caseno_s": "1/26-27", "name": "Kiran Patel", "operationname": f"Op {i+1}"}).status_code == 200
    fourth = tc.post("/api/v1/hms/ot/operations", headers=h, json={"indoor_caseno_s": "1/26-27", "name": "Kiran Patel", "operationname": "Op 4"})
    assert fourth.status_code == 400
    assert "Already three entry found" in fourth.json()["detail"]

    # Discharge summary frees SP-201 room & saves take-home medicine
    dis = tc.post(
        "/api/v1/hms/discharge",
        headers=h,
        json={
            "ipdno": "1/26-27",
            "discharge_date": "09/04/2026",
            "diagnoses": [{"diagnosis": "Recovered"}],
            "medicines": [{"medicinename": "Arsenicum 30", "morning": "1", "days": 5, "quantity": 5}],
            "finalize_discharge": True,
        },
    )
    assert dis.status_code == 200
    assert dis.json()["ipd"]["discharge_date"] == "09/04/2026"
    assert any(r["room"] == "SP-201" for r in tc.get("/api/v1/hms/ipd-cases/available-rooms", headers=h).json())

    # Certificate + Lab Entry + Specialty Lab Report + Radiology
    assert tc.post("/api/v1/hms/certificates", headers=h, json={"status": "Fitness", "caseno": "1/26-27", "name": "Kiran Patel"}).status_code == 200
    tc.post("/api/v1/hms/lab/tests", headers=h, json={"name": "Haemogram", "amount": 350.0, "department": "HEMATOLOGY"})
    lab = tc.post("/api/v1/hms/lab/entries", headers=h, json={"patientname": "Kiran Patel", "opdcaseno": "1/26-27", "tests": [{"test": "Haemogram", "charge": 350.0}]}).json()
    rep = tc.post(
        "/api/v1/hms/lab/reports",
        headers=h,
        json={"entryno": lab["entryno"], "department": "HEMATOLOGY", "panel_name": "Haemogram", "items": [{"parameter_name": "Hb", "result_value": "13.5", "unit": "g/dL"}]},
    )
    assert rep.status_code == 200
    assert tc.get("/api/v1/hms/lab/entries", headers=h).json()[0]["flag"] == 1

    rad = tc.post("/api/v1/hms/radiology/entries", headers=h, json={"department": "XRAY", "casetyp": "OPD", "patientname": "Kiran Patel", "details": [{"region": "Chest PA", "qty": 1, "rate": 400.0}]})
    assert rad.status_code == 200

    # RBAC: Lab Technician can write hms_lab, blocked on hms_radiology & hms_prescription
    tc.post("/api/v1/users", headers=h, json={"username": "lab1", "password": "LabPass123", "role": "Lab Technician", "can_add": True, "can_edit": True, "can_delete": False})
    ltok = tc.post("/api/v1/auth/login", json={"username": "lab1", "password": "LabPass123"}).json()["access_token"]
    lh = {"Authorization": f"Bearer {ltok}"}
    assert tc.post("/api/v1/hms/lab/tests", headers=lh, json={"name": "Sugar", "amount": 100.0, "department": "BIO CHEMISTRY"}).status_code == 200
    assert tc.get("/api/v1/hms/radiology/entries", headers=lh).status_code == 403
    assert tc.get("/api/v1/hms/prescription?caseno2=1/26-27&visitno=1", headers=lh).status_code == 403

    # Verify backup & restore + zero sqlite3 on client
    bak = tc.post("/api/v1/admin/backup", headers=h).json()
    assert bak["verified"] is True, bak["status_message"]
    assert "sqlite3" not in (Path(__file__).resolve().parents[1] / "client" / "clinical_ui.py").read_text(encoding="utf-8")
