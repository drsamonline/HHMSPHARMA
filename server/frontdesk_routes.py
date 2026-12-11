"""FastAPI routes for Slice 2: Appointments, OPD/IPD Registration, Primary Investigation, Room Transfer & Tokens."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel


class CaseCounterRequest(BaseModel):
    opd: int
    ind: int
    year: str


class RoomStatusRequest(BaseModel):
    flag: int


class PrimaryInvestigationRequest(BaseModel):
    caseno2: str
    visitno: int
    parameters: List[Dict[str, Any]] = []
    reactions: List[str] = []


class RoomTransferRequest(BaseModel):
    ipdno2: str
    fromdate: str
    staytype: int
    roomno: str


class TokenCallRequest(BaseModel):
    case_row_no: int


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True)


def build_frontdesk_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/hms", tags=["Slice2-FrontDesk"])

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
    # Case Counter & Room Status Alter (admin_settings per RBAC_MATRIX)
    # ------------------------------------------------------------------
    @router.get("/case-counter")
    def get_case_counter(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "read")
        return st.frontdesk_db.get_case_counter()

    @router.put("/case-counter")
    def update_case_counter(req: CaseCounterRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "edit")
        try:
            old_v, new_v = st.frontdesk_db.update_case_counter(opd=req.opd, ind=req.ind, year=req.year)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "CaseCounter", "UPDATE", "1", old_v, new_v)
        return new_v

    @router.put("/room-status/{room}")
    def alter_room_status(room: str, req: RoomStatusRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "admin_settings", "edit")
        try:
            old_v, new_v = st.frontdesk_db.alter_room_status(room=room, flag=req.flag)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "RoomStatusAlter", "UPDATE", room, old_v, new_v)
        return new_v

    # ------------------------------------------------------------------
    # Appointments (hms_case)
    # ------------------------------------------------------------------
    @router.get("/appointments")
    def list_appointments(
        request: Request,
        app_date: Optional[str] = None,
        doctor: Optional[int] = None,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.list_appointments(app_date=app_date, doctor=doctor)

    @router.post("/appointments")
    def save_appointment(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "edit" if payload.get("no") else "add")
        try:
            old_v, new_v, act = st.frontdesk_db.save_appointment(payload)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "Appointment", act, str(new_v["no"]), old_v, new_v)
        return new_v

    @router.delete("/appointments/{no}")
    def delete_appointment(no: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "delete")
        try:
            old_v = st.frontdesk_db.delete_appointment(no)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "Appointment", "DELETE", str(no), old_v, None)
        return {"status": "deleted", "no": no}

    # ------------------------------------------------------------------
    # OPD Registration & Search (hms_case)
    # ------------------------------------------------------------------
    @router.get("/opd-cases")
    def list_opd_cases(
        request: Request,
        search: str = "",
        reg_date: str = "",
        pending_only: bool = False,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.list_opd_cases(search=search, reg_date=reg_date, pending_only=pending_only)

    @router.get("/opd-cases/lookup")
    def lookup_opd_case(caseno2: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "read")
        try:
            return st.frontdesk_db.get_opd_case_history(caseno2)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.post("/opd-cases")
    def save_opd_case(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "edit" if payload.get("no") else "add")
        try:
            old_v, new_v, act = st.frontdesk_db.save_opd_case(payload, actor_uid=user["uid"])
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "OpdRegistration", act, f"{new_v['caseno2']}:{new_v['visitno']}", old_v, new_v)
        return new_v

    @router.delete("/opd-cases")
    def delete_opd_case(
        caseno2: str,
        visitno: Optional[int] = None,
        request: Request = None,  # type: ignore[assignment]
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "delete")
        try:
            old_v = st.frontdesk_db.delete_opd_case(caseno2, visitno)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "OpdRegistration", "DELETE", f"{caseno2}:{visitno or 'ALL'}", old_v, None)
        return {"status": "deleted", "caseno2": caseno2}

    # ------------------------------------------------------------------
    # Primary Investigation & Parameter Master (hms_case / hms_master)
    # ------------------------------------------------------------------
    @router.get("/parameters")
    def list_parameters(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.list_parameters()

    @router.post("/parameters")
    def save_parameter(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "edit" if payload.get("code") else "add")
        try:
            old_v, new_v, act = st.frontdesk_db.save_parameter(
                code=payload.get("code"),
                name=str(payload.get("name", "")),
                values=payload.get("values"),
            )
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "HmsParameterMaster", act, str(new_v["code"]), old_v, new_v)
        return new_v

    @router.delete("/parameters/{code}")
    def delete_parameter(code: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_master", "delete")
        try:
            old_v = st.frontdesk_db.delete_parameter(code)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "HmsParameterMaster", "DELETE", str(code), old_v, None)
        return {"status": "deleted", "code": code}

    @router.get("/opd-investigation")
    def get_primary_investigation(caseno2: str, visitno: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "read")
        try:
            return st.frontdesk_db.get_primary_investigation(caseno2, visitno)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.post("/opd-investigation")
    def save_primary_investigation(
        req: PrimaryInvestigationRequest,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "add")
        try:
            res = st.frontdesk_db.save_primary_investigation(
                caseno2=req.caseno2,
                visitno=req.visitno,
                parameters=req.parameters,
                reactions=req.reactions,
            )
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "PrimaryInvestigation", "UPDATE", f"{req.caseno2}:{req.visitno}", None, res)
        return res

    # ------------------------------------------------------------------
    # IPD Registration & Room Transfer (hms_case)
    # ------------------------------------------------------------------
    @router.get("/ipd-cases/available-rooms")
    def list_available_rooms(
        request: Request,
        stay_type: Optional[int] = None,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.list_available_rooms(stay_type)

    @router.get("/ipd-cases")
    def list_ipd_cases(
        request: Request,
        search: str = "",
        admitted_only: bool = False,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.list_ipd_cases(search=search, admitted_only=admitted_only)

    @router.post("/ipd-cases")
    def save_ipd_case(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "edit" if payload.get("ipdno2") else "add")
        try:
            old_v, new_v, act = st.frontdesk_db.save_ipd_case(payload, actor_uid=user["uid"])
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "IpdRegistration", act, new_v["ipdno2"], old_v, new_v)
        return new_v

    @router.delete("/ipd-cases")
    def delete_ipd_case(ipdno2: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "delete")
        try:
            old_v = st.frontdesk_db.delete_ipd_case(ipdno2)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "IpdRegistration", "DELETE", ipdno2, old_v, None)
        return {"status": "deleted", "ipdno2": ipdno2}

    @router.get("/room-transfers")
    def list_room_transfers(request: Request, ipdno2: Optional[str] = None, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.list_room_transfers(ipdno2)

    @router.post("/room-transfers")
    def transfer_room(req: RoomTransferRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "add")
        try:
            res = st.frontdesk_db.transfer_room(
                ipdno2=req.ipdno2,
                fromdate=req.fromdate,
                staytype=req.staytype,
                roomno=req.roomno,
            )
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "RoomTransfer", "CREATE", f"{req.ipdno2}->{req.roomno}", None, res)
        return res

    # ------------------------------------------------------------------
    # OPD Token Call & Display (hms_case)
    # ------------------------------------------------------------------
    @router.get("/tokens")
    def list_tokens_queue(
        request: Request,
        reg_date: str = "",
        dr_name: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.list_tokens_queue(reg_date=reg_date, dr_name=dr_name)

    @router.post("/tokens/call")
    def call_token(req: TokenCallRequest, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "hms_case", "edit")
        try:
            res = st.frontdesk_db.call_token(case_row_no=req.case_row_no)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "OpdTokenCall", "UPDATE", str(req.case_row_no), None, res)
        return res

    @router.get("/tokens/display")
    def get_token_display(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "hms_case", "read")
        return st.frontdesk_db.get_token_display()

    return router
