"""FastAPI routes for Slice 3: OPD Prescription, Nursing/Indent, IPD Care, OT, Discharge, Certificates, Lab & Radiology."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel


class GenericConflictRequest(BaseModel):
    genericname: str
    congenericname: str


class MedicineReactionRequest(BaseModel):
    mcode: int
    reaction: str = ""
    congeneric: str


class ConflictCheckRequest(BaseModel):
    caseno2: str
    medicine_names: List[str]


class IpdParamRequest(BaseModel):
    ipd_parameter: str


class IpdDiagRequest(BaseModel):
    ipdno: str
    diag_date: str
    diagnosis: str


class LabTestMasterRequest(BaseModel):
    name: str
    amount: float = 0.0
    department: str = "HEMATOLOGY"


class LabReportResultRequest(BaseModel):
    entryno: int
    department: str
    panel_name: str
    items: List[Dict[str, Any]]


class RadiologyRegionRequest(BaseModel):
    department: str
    region: str
    size: str = ""
    rate: float = 0.0


class PrintAuditRequest(BaseModel):
    module: str
    record_id: str
    summary: str = ""


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True)


def build_clinical_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/hms", tags=["Slice3-Clinical-Diagnostics"])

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

    def _handle_error(exc: Exception) -> None:
        """Convert specific Python exceptions to appropriate HTTP exceptions."""
        if isinstance(exc, ValueError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if isinstance(exc, KeyError):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        # For unexpected errors, return a 500 rather than broad 409
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error") from exc

    # ------------------------------------------------------------------
    # Medicine Master, Drug Conflicts & OPD Consultation (hms_prescription)
    # ------------------------------------------------------------------
    @router.get("/medicines")
    def list_medicines(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_prescription", "read")
        return st.clinical_db.list_medicines()

    @router.post("/medicines")
    def save_medicine(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_prescription", "edit" if payload.get("mcode") else "add")
        try:
            old_v, new_v, act = st.clinical_db.save_medicine(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "HmsMedicineMaster", act, str(new_v["mcode"]), old_v, new_v)
        return new_v

    @router.post("/medicine-conflicts")
    def add_generic_conflict(req: GenericConflictRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_prescription", "add")
        try:
            res = st.clinical_db.add_generic_conflict(req.genericname, req.congenericname)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "MedicineConflict", "CREATE", str(res["no"]), None, res)
        return res

    @router.post("/medicine-reactions")
    def add_medicine_reaction(req: MedicineReactionRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_prescription", "add")
        res = st.clinical_db.add_medicine_reaction(req.mcode, req.reaction, req.congeneric)
        _audit(st, user, "MedicineReaction", "CREATE", str(res["no"]), None, res)
        return res

    @router.post("/prescription/check-conflicts")
    def check_conflicts(req: ConflictCheckRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_prescription", "read")
        warnings = st.clinical_db.check_prescription_conflicts(caseno2=req.caseno2, medicine_names=req.medicine_names)
        return {"warnings": warnings}

    @router.get("/prescription")
    def get_consultation(caseno2: str, visitno: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_prescription", "read")
        try:
            return st.clinical_db.get_opd_consultation(caseno2, visitno)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        return {}

    @router.post("/prescription")
    def save_consultation(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_prescription", "add")
        try:
            res = st.clinical_db.save_opd_consultation(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "OpdPrescription", "UPDATE", f"{payload.get('caseno2')}:{payload.get('visitno', 1)}", None, res)
        return res

    # ------------------------------------------------------------------
    # Nursing Observation, Schedule & IPD Medicine Indent (hms_nursing)
    # ------------------------------------------------------------------
    @router.get("/nursing/pharmacy-items-for-indent")
    def list_pharmacy_items_for_indent(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_nursing", "read")
        return [{"no": i["no"], "item_name": i["item_name"], "packing": i["packing"], "mrp": i["mrp"]} for i in st.masters_db.list_items()]

    @router.get("/nursing/parameters")
    def list_ipd_params(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_nursing", "read")
        return st.clinical_db.list_ipd_parameters()

    @router.post("/nursing/parameters")
    def save_ipd_param(req: IpdParamRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_nursing", "add")
        try:
            res = st.clinical_db.save_ipd_parameter(req.ipd_parameter)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdObsParameter", "CREATE", str(res["no"]), None, res)
        return res

    @router.get("/nursing/observations")
    def list_observations(caseno: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_nursing", "read")
        return st.clinical_db.list_observations(caseno)

    @router.post("/nursing/observations")
    def save_observation(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_nursing", "add")
        try:
            res = st.clinical_db.save_observation(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "NursingObservation", "CREATE", str(res["id"]), None, res)
        return res

    @router.get("/nursing/schedules")
    def list_ipd_schedules(ipdno: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_nursing", "read")
        return st.clinical_db.list_ipd_schedules(ipdno)

    @router.post("/nursing/schedules")
    def save_ipd_schedule(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_nursing", "add")
        try:
            res = st.clinical_db.save_ipd_schedule(payload, actor_username=user["username"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdSchedule", "CREATE", str(res["no"]), None, res)
        return res

    @router.get("/nursing/indents")
    def list_indents(
        request: Request,
        ipdno: Optional[str] = None,
        indent_date: Optional[str] = None,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_nursing", "read")
        return st.clinical_db.list_ipd_medicine_indents(ipdno=ipdno, indent_date=indent_date)

    @router.post("/nursing/indents")
    def save_indent(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_nursing", "add")
        try:
            res = st.clinical_db.save_ipd_medicine_indent(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdMedicineIndent", "CREATE", str(res["id"]), None, res)
        return res

    @router.delete("/nursing/indents/{indent_id}")
    def delete_indent(indent_id: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_nursing", "delete")
        try:
            old_v = st.clinical_db.delete_ipd_medicine_indent(indent_id)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdMedicineIndent", "DELETE", str(indent_id), old_v, None)
        return {"status": "deleted", "id": indent_id}

    # ------------------------------------------------------------------
    # IPD Daily Charge / Treatment & Diagnosis (hms_ipd)
    # ------------------------------------------------------------------
    @router.get("/ipd/treatments")
    def list_ipd_treatments(ipdno: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_ipd", "read")
        return st.clinical_db.list_ipd_treatments(ipdno)

    @router.post("/ipd/treatments")
    def save_ipd_treatment(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_ipd", "edit" if payload.get("no") else "add")
        try:
            old_v, new_v, act = st.clinical_db.save_ipd_treatment(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdDailyTreatment", act, str(new_v["no"]), old_v, new_v)
        return new_v

    @router.delete("/ipd/treatments/{no}")
    def delete_ipd_treatment(no: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_ipd", "delete")
        try:
            old_v = st.clinical_db.delete_ipd_treatment(no)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdDailyTreatment", "DELETE", str(no), old_v, None)
        return {"status": "deleted", "no": no}

    @router.get("/ipd/diagnoses")
    def list_ipd_diagnoses(ipdno: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_ipd", "read")
        return st.clinical_db.list_ipd_diagnoses(ipdno)

    @router.post("/ipd/diagnoses")
    def save_ipd_diagnosis(req: IpdDiagRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_ipd", "add")
        try:
            res = st.clinical_db.save_ipd_diagnosis(ipdno=req.ipdno, diag_date=req.diag_date, diagnosis=req.diagnosis)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdDiagnosis", "CREATE", req.ipdno, None, res)
        return res

    # ------------------------------------------------------------------
    # OT Schedule & Operation Entry (hms_operation)
    # ------------------------------------------------------------------
    @router.get("/ot/schedules")
    def list_ot_schedules(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_operation", "read")
        return st.clinical_db.list_ot_schedules()

    @router.post("/ot/schedules")
    def save_ot_schedule(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_operation", "edit" if payload.get("no") else "add")
        try:
            old_v, new_v, act = st.clinical_db.save_ot_schedule(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "OtSchedule", act, str(new_v["no"]), old_v, new_v)
        return new_v

    @router.get("/ot/operations")
    def list_operations(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_operation", "read")
        return st.clinical_db.list_operations()

    @router.post("/ot/operations")
    def save_operation(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_operation", "edit" if payload.get("no") else "add")
        try:
            old_v, new_v, act = st.clinical_db.save_operation(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "OperationEntry", act, str(new_v["no"]), old_v, new_v)
        return new_v

    # ------------------------------------------------------------------
    # Discharge Summary & Certificates (hms_discharge)
    # ------------------------------------------------------------------
    @router.get("/discharge")
    def get_discharge(ipdno: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_discharge", "read")
        try:
            return st.clinical_db.get_discharge_summary(ipdno)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        return {}

    @router.post("/discharge")
    def save_discharge(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_discharge", "add")
        try:
            res = st.clinical_db.save_discharge_summary(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "DischargeSummary", "UPDATE", str(payload.get("ipdno")), None, res)
        return res

    @router.get("/certificates")
    def list_certificates(request: Request, status_filter: str = "", user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_discharge", "read")
        return st.clinical_db.list_certificates(status_filter)

    @router.post("/certificates")
    def save_certificate(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_discharge", "edit" if payload.get("srno") else "add")
        try:
            old_v, new_v, act = st.clinical_db.save_certificate(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "MedicalCertificate", act, str(new_v["srno"]), old_v, new_v)
        return new_v

    # ------------------------------------------------------------------
    # Pathology Laboratory (hms_lab)
    # ------------------------------------------------------------------
    @router.get("/lab/tests")
    def list_lab_tests(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_lab", "read")
        return st.clinical_db.list_lab_tests()

    @router.post("/lab/tests")
    def save_lab_test(req: LabTestMasterRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_lab", "add")
        try:
            res = st.clinical_db.save_lab_test(name=req.name, amount=req.amount, department=req.department)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "LabTestMaster", "UPDATE", res["name"], None, res)
        return res

    @router.get("/lab/entries")
    def list_lab_entries(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_lab", "read")
        return st.clinical_db.list_lab_entries()

    @router.post("/lab/entries")
    def save_lab_entry(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_lab", "edit" if payload.get("entryno") else "add")
        try:
            old_v, new_v, act = st.clinical_db.save_lab_entry(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "LabEntry", act, str(new_v["entryno"]), old_v, new_v)
        return new_v

    @router.delete("/lab/entries/{entryno}")
    def delete_lab_entry(entryno: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_lab", "delete")
        try:
            old_v = st.clinical_db.delete_lab_entry(entryno)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "LabEntry", "DELETE", str(entryno), old_v, None)
        return {"status": "deleted", "entryno": entryno}

    @router.post("/lab/reports")
    def save_lab_report(req: LabReportResultRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_lab", "add")
        try:
            res = st.clinical_db.save_lab_report_results(
                entryno=req.entryno,
                department=req.department,
                panel_name=req.panel_name,
                items=req.items,
            )
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "LabReportResult", "UPDATE", f"{req.entryno}:{req.panel_name}", None, res)
        return res

    # ------------------------------------------------------------------
    # Radiology: X-Ray & Sonography (hms_radiology)
    # ------------------------------------------------------------------
    @router.get("/radiology/regions")
    def list_radiology_regions(request: Request, department: str = "", user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_radiology", "read")
        return st.clinical_db.list_radiology_regions(department)

    @router.post("/radiology/regions")
    def save_radiology_region(req: RadiologyRegionRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_radiology", "add")
        try:
            res = st.clinical_db.save_radiology_region(department=req.department, region=req.region, size=req.size, rate=req.rate)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "RadiologyRegion", "UPDATE", f"{res['department']}:{res['region']}", None, res)
        return res

    @router.get("/radiology/entries")
    def list_radiology_entries(request: Request, department: str = "", user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_radiology", "read")
        return st.clinical_db.list_radiology_entries(department)

    @router.post("/radiology/entries")
    def save_radiology_entry(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_radiology", "edit" if payload.get("entryno") else "add")
        try:
            old_v, new_v, act = st.clinical_db.save_radiology_entry(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "RadiologyEntry", act, str(new_v["entryno"]), old_v, new_v)
        return new_v

    @router.delete("/radiology/entries/{entryno}")
    def delete_radiology_entry(entryno: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_radiology", "delete")
        try:
            old_v = st.clinical_db.delete_radiology_entry(entryno)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "RadiologyEntry", "DELETE", str(entryno), old_v, None)
        return {"status": "deleted", "entryno": entryno}

    @router.post("/audit-print")
    def log_print_action(req: PrintAuditRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, str]:
        st = request.app.state.server_state
        _audit(st, user, req.module, "PRINT", req.record_id, None, req.summary)
        return {"status": "logged"}

    return router