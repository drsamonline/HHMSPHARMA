"""FastAPI routes for Slice 1: Organization, Fiscal Year, Settings, and HMS + Pharmacy Master Catalogs."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field


class CompanyUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    companyname: Optional[str] = Field(default=None, min_length=2, max_length=100)
    fromdate: Optional[str] = None
    todate: Optional[str] = None
    address: Optional[str] = None
    address2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    phone_no: Optional[str] = None
    mobile: Optional[str] = None
    fax: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    gstin: Optional[str] = None
    reg_no: Optional[str] = None
    drname: Optional[str] = None
    dr_speciality: Optional[str] = None
    pathologist: Optional[str] = None
    licno1: Optional[str] = None
    licno2: Optional[str] = None
    licno3: Optional[str] = None
    licno4: Optional[str] = None
    vattype: Optional[str] = None
    exciseregno: Optional[str] = None
    servicetaxno: Optional[str] = None
    proftaxno: Optional[str] = None
    collectrorate: Optional[str] = None
    range_name: Optional[str] = None
    division: Optional[str] = None
    excise_office1: Optional[str] = None
    excise_office2: Optional[str] = None


class YearEndRequest(BaseModel):
    new_company_code: str = Field(..., min_length=1, max_length=10)
    new_fromdate: str = Field(..., min_length=8, max_length=20)
    new_todate: str = Field(..., min_length=8, max_length=20)


class HmsSettingsUpdateRequest(BaseModel):
    dateeditabel: Optional[int] = None
    type: Optional[str] = None
    medical_store: Optional[int] = None
    medical_database: Optional[str] = None
    casepaper_print: Optional[str] = None
    back_r: Optional[int] = None
    back_g: Optional[int] = None
    back_b: Optional[int] = None


class PharmSettingsUpdateRequest(BaseModel):
    company: Optional[str] = None
    entrydate: Optional[str] = None
    printcopy: Optional[int] = None
    billformat: Optional[str] = None
    stockadd: Optional[str] = None
    stockdeduc: Optional[str] = None
    billprinton: Optional[str] = None
    challansize: Optional[str] = None
    roundoff: Optional[str] = None
    includevat: Optional[str] = None
    due: Optional[int] = None
    receipt: Optional[str] = None
    payment: Optional[str] = None
    reminder: Optional[int] = None


class StayTypeRequest(BaseModel):
    code: Optional[int] = None
    ward: str
    charge: float = 0.0


class RoomRequest(BaseModel):
    room: str
    ward: int
    flag: int = 0


class DepartmentRequest(BaseModel):
    no: Optional[int] = None
    department_name: str


class DoctorRequest(BaseModel):
    drno: Optional[int] = None
    dr_name: str
    address: str = ""
    city: str = ""
    phone_no: str = ""
    speciality: str = ""
    department_no: int = 0
    department_name: str = ""
    casefee: float = 0.0
    casefee_old: float = 0.0
    casefee_emergency: float = 0.0
    casefee_refer: float = 0.0
    days: int = 0
    type: str = "RMO"
    print_flag: int = 1
    active: str = "Y"


class DoctorScheduleRequest(BaseModel):
    drno: int
    department: str = ""
    day: str
    from_time: str = "09:00"
    to_time: str = "13:00"
    patient: int = 0
    from2: str = ""
    to2: str = ""
    patient2: int = 0
    from3: str = ""
    to3: str = ""
    patient3: int = 0
    na: str = "0"


class TimeMasterRequest(BaseModel):
    halftime: str
    fulltime: str


class StaywiseGenerateRequest(BaseModel):
    staytype: int
    inscomp: int = 0


class StaywiseSaveRequest(BaseModel):
    staytype: int
    inscomp: int = 0
    items: List[Dict[str, Any]]


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True)


def build_masters_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["Slice1-Org-And-Masters"])

    def _check_perm(request: Request, user: Dict[str, Any], windowid: str, action_type: str) -> Any:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        acc = perms.get(windowid, "X")
        if acc == "X":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Access denied for module '{windowid}'")
        if action_type in ("add", "edit", "delete"):
            if acc != "RW":
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Write access denied for module '{windowid}'")
            if user["role"] != "System Administrator":
                crud = st.main_db.get_user_crud(user["username"])
                if action_type == "add" and not crud["can_add"]:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Add permission denied")
                if action_type == "edit" and not crud["can_edit"]:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Edit permission denied")
                if action_type == "delete" and not crud["can_delete"]:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Delete permission denied")
        return st

    def _audit(st: Any, user: Dict[str, Any], module: str, action: str, record_id: str, old_val: Any, new_val: Any) -> None:
        st.audit_db.log(
            user_id=user["uid"],
            username=user["username"],
            role=user["role"],
            module=module,
            action=action,
            record_id=record_id,
            old_value=_to_json_str(old_val),
            new_value=_to_json_str(new_val),
            client_ip=user["client_ip"],
        )

    def _handle_domain_error(exc: Exception) -> None:
        if isinstance(exc, ValueError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if isinstance(exc, KeyError):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    # ------------------------------------------------------------------
    # Organization, Fiscal Year & Settings (admin_settings)
    # ------------------------------------------------------------------
    @router.get("/settings/company")
    def get_company(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "read")
        return {
            "active": st.masters_db.get_active_company(),
            "companies": st.masters_db.list_companies(),
            "fiscal_years": st.masters_db.list_fiscal_years(),
        }

    @router.put("/settings/company")
    def update_company(req: CompanyUpdateRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "edit")
        try:
            old_v, new_v = st.masters_db.update_active_company(req.model_dump())
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "CompanySettings", "UPDATE", str(new_v["code"]), old_v, new_v)
        return new_v

    @router.post("/settings/year-end")
    def year_end_rollover(req: YearEndRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "add")
        old_comp = st.masters_db.get_active_company()
        try:
            new_comp = st.masters_db.perform_year_end_rollover(
                new_fromdate=req.new_fromdate,
                new_todate=req.new_todate,
                new_company_code=req.new_company_code,
            )
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "YearEnd", "YEAR_END", str(new_comp["code"]), old_comp, new_comp)
        return new_comp

    @router.get("/settings/system")
    def get_system_settings(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "read")
        return {
            "hms": st.masters_db.get_hms_settings(),
            "pharmacy": st.masters_db.get_pharm_settings(),
        }

    @router.put("/settings/hms")
    def update_hms_settings(req: HmsSettingsUpdateRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "edit")
        old_v, new_v = st.masters_db.update_hms_settings(req.model_dump())
        _audit(st, user, "HmsSettings", "UPDATE", "1", old_v, new_v)
        return new_v

    @router.put("/settings/pharmacy")
    def update_pharm_settings(req: PharmSettingsUpdateRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "edit")
        old_v, new_v = st.masters_db.update_pharm_settings(req.model_dump())
        _audit(st, user, "PharmSettings", "UPDATE", "1", old_v, new_v)
        return new_v

    # ------------------------------------------------------------------
    # HMS Master Endpoints (hms_master)
    # ------------------------------------------------------------------
    @router.get("/hms/masters/stay-types")
    def list_stay_types(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.list_stay_types()

    @router.post("/hms/masters/stay-types")
    def save_stay_type(req: StayTypeRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "edit" if req.code else "add")
        try:
            old_v, new_v, act = st.masters_db.save_stay_type(code=req.code, ward=req.ward, charge=req.charge)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsStayType", act, str(new_v["code"]), old_v, new_v)
        return new_v

    @router.delete("/hms/masters/stay-types/{code}")
    def delete_stay_type(code: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.masters_db.delete_stay_type(code)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsStayType", "DELETE", str(code), old_v, None)
        return {"status": "deleted", "code": code}

    @router.get("/hms/masters/rooms")
    def list_rooms(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.list_rooms()

    @router.post("/hms/masters/rooms")
    def save_room(req: RoomRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "add")
        try:
            old_v, new_v, act = st.masters_db.save_room(room=req.room, ward=req.ward, flag=req.flag)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsRoom", act, new_v["room"], old_v, new_v)
        return new_v

    @router.delete("/hms/masters/rooms/{room}")
    def delete_room(room: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.masters_db.delete_room(room)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsRoom", "DELETE", room, old_v, None)
        return {"status": "deleted", "room": room}

    @router.get("/hms/masters/departments")
    def list_departments(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.list_departments()

    @router.post("/hms/masters/departments")
    def save_department(req: DepartmentRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "edit" if req.no else "add")
        try:
            old_v, new_v, act = st.masters_db.save_department(no=req.no, department_name=req.department_name)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsDepartment", act, str(new_v["no"]), old_v, new_v)
        return new_v

    @router.delete("/hms/masters/departments/{no}")
    def delete_department(no: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.masters_db.delete_department(no)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsDepartment", "DELETE", str(no), old_v, None)
        return {"status": "deleted", "no": no}

    @router.get("/hms/masters/doctors")
    def list_doctors(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.list_doctors()

    @router.post("/hms/masters/doctors")
    def save_doctor(req: DoctorRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "edit" if req.drno else "add")
        try:
            old_v, new_v, act = st.masters_db.save_doctor(req.model_dump())
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsDoctor", act, str(new_v["drno"]), old_v, new_v)
        return new_v

    @router.delete("/hms/masters/doctors/{drno}")
    def delete_doctor(drno: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.masters_db.delete_doctor(drno)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsDoctor", "DELETE", str(drno), old_v, None)
        return {"status": "deleted", "drno": drno}

    @router.get("/hms/masters/doctor-schedules")
    def list_doctor_schedules(request: Request, drno: Optional[int] = None, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.list_doctor_schedules(drno)

    @router.post("/hms/masters/doctor-schedules")
    def save_doctor_schedule(req: DoctorScheduleRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "add")
        try:
            old_v, new_v, act = st.masters_db.save_doctor_schedule(req.model_dump())
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsDoctorSchedule", act, str(new_v["no"]), old_v, new_v)
        return new_v

    @router.delete("/hms/masters/doctor-schedules/{no}")
    def delete_doctor_schedule(no: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.masters_db.delete_doctor_schedule(no)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsDoctorSchedule", "DELETE", str(no), old_v, None)
        return {"status": "deleted", "no": no}

    @router.get("/hms/masters/timemaster")
    def get_timemaster(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.get_timemaster()

    @router.put("/hms/masters/timemaster")
    def update_timemaster(req: TimeMasterRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "edit")
        old_v, new_v = st.masters_db.update_timemaster(halftime=req.halftime, fulltime=req.fulltime)
        _audit(st, user, "HmsTimeMaster", "UPDATE", "1", old_v, new_v)
        return new_v

    @router.get("/hms/masters/staywise-charges")
    def list_staywise_charges(staytype: int, inscomp: int = 0, request: Request = None, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:  # type: ignore[assignment]
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.list_staywise_charges(staytype, inscomp)

    @router.post("/hms/masters/staywise-charges/generate")
    def generate_staywise_charges(req: StaywiseGenerateRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "add")
        try:
            cnt = st.masters_db.generate_staywise_charges(req.staytype, req.inscomp)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsStaywiseCharges", "CREATE", f"{req.staytype}:{req.inscomp}", None, {"generated": cnt})
        return {"generated": cnt}

    @router.put("/hms/masters/staywise-charges")
    def save_staywise_charges(req: StaywiseSaveRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "edit")
        cnt = st.masters_db.save_staywise_charges(req.staytype, req.inscomp, req.items)
        _audit(st, user, "HmsStaywiseCharges", "UPDATE", f"{req.staytype}:{req.inscomp}", None, {"updated": cnt})
        return {"updated": cnt}

    @router.get("/hms/masters/packages")
    def list_packages(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_master", "read")
        return st.masters_db.list_packages()

    @router.post("/hms/masters/packages")
    def save_package(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "edit" if payload.get("charges") else "add")
        try:
            old_v, new_v, act = st.masters_db.save_package(payload)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsPackage", act, str(new_v["charges"]), old_v, new_v)
        return new_v

    @router.delete("/hms/masters/packages/{charges}")
    def delete_package(charges: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.masters_db.delete_package(charges)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "HmsPackage", "DELETE", str(charges), old_v, None)
        return {"status": "deleted", "charges": charges}

    @router.get("/hms/masters/{entity}")
    def list_simple_hms(entity: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_master", "read")
        try:
            return st.masters_db.list_simple_hms(entity)
        except Exception as exc:
            _handle_domain_error(exc)
        return []

    @router.post("/hms/masters/{entity}")
    def save_simple_hms(entity: str, payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        has_id = bool(payload.get("code") or payload.get("no"))
        st = _check_perm(request, user, "hms_master", "edit" if has_id else "add")
        try:
            old_v, new_v, act = st.masters_db.save_simple_hms(entity, payload)
        except Exception as exc:
            _handle_domain_error(exc)
        rec_id = str(new_v.get("code") or new_v.get("no") or new_v.get("city") or new_v.get("occupation") or new_v.get("tpa_name") or "")
        _audit(st, user, f"HmsMaster:{entity}", act, rec_id, old_v, new_v)
        return new_v

    @router.delete("/hms/masters/{entity}/{key}")
    def delete_simple_hms(entity: str, key: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.masters_db.delete_simple_hms(entity, key)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, f"HmsMaster:{entity}", "DELETE", key, old_v, None)
        return {"status": "deleted", "key": key}

    # ------------------------------------------------------------------
    # Pharmacy Master Endpoints (pharm_master)
    # ------------------------------------------------------------------
    @router.get("/pharmacy/masters/ledgers")
    def list_ledgers(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_master", "read")
        return st.masters_db.list_ledgers()

    @router.post("/pharmacy/masters/ledgers")
    def save_ledger(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_master", "edit" if payload.get("acc_code") is not None else "add")
        try:
            old_v, new_v, act = st.masters_db.save_ledger(payload)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "PharmLedger", act, str(new_v["acc_code"]), old_v, new_v)
        return new_v

    @router.delete("/pharmacy/masters/ledgers/{acc_code}")
    def delete_ledger(acc_code: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_master", "delete")
        try:
            old_v = st.masters_db.delete_ledger(acc_code)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "PharmLedger", "DELETE", str(acc_code), old_v, None)
        return {"status": "deleted", "acc_code": acc_code}

    @router.get("/pharmacy/masters/items")
    def list_items(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_master", "read")
        items = st.masters_db.list_items()
        if user["role"] == "Pharmacy Cashier":
            for it in items:
                it["purch_rate"] = None
                it["value"] = None
                it["closingamount"] = None
        return items

    @router.post("/pharmacy/masters/items")
    def save_item(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_master", "edit" if payload.get("no") else "add")
        try:
            old_v, new_v, act = st.masters_db.save_item(payload)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "PharmItemMaster", act, str(new_v["no"]), old_v, new_v)
        return new_v

    @router.delete("/pharmacy/masters/items/{no}")
    def delete_item(no: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_master", "delete")
        try:
            old_v = st.masters_db.delete_item(no)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, "PharmItemMaster", "DELETE", str(no), old_v, None)
        return {"status": "deleted", "no": no}

    @router.get("/pharmacy/masters/{entity}")
    def list_simple_pharmacy(entity: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_master", "read")
        try:
            return st.masters_db.list_simple_pharmacy(entity)
        except Exception as exc:
            _handle_domain_error(exc)
        return []

    @router.post("/pharmacy/masters/{entity}")
    def save_simple_pharmacy(entity: str, payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        has_id = bool(payload.get("no") or payload.get("code"))
        st = _check_perm(request, user, "pharm_master", "edit" if has_id else "add")
        try:
            old_v, new_v, act = st.masters_db.save_simple_pharmacy(entity, payload)
        except Exception as exc:
            _handle_domain_error(exc)
        rec_id = str(
            new_v.get("no")
            or new_v.get("code")
            or new_v.get("unit")
            or new_v.get("location")
            or new_v.get("salesman")
            or new_v.get("subgroup")
            or new_v.get("routmaster")
            or new_v.get("narrration")
            or new_v.get("company")
            or ""
        )
        _audit(st, user, f"PharmMaster:{entity}", act, rec_id, old_v, new_v)
        return new_v

    @router.delete("/pharmacy/masters/{entity}/{key}")
    def delete_simple_pharmacy(entity: str, key: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_master", "delete")
        try:
            old_v = st.masters_db.delete_simple_pharmacy(entity, key)
        except Exception as exc:
            _handle_domain_error(exc)
        _audit(st, user, f"PharmMaster:{entity}", "DELETE", key, old_v, None)
        return {"status": "deleted", "key": key}

    return router
