"""FastAPI routes for Slice 5B: Hospital OPD/IPD Cash Memos, Deposits & Insurance."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True, default=str)


def build_billing_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Slice5-Hospital-Billing"])

    def _check_perm(request: Request, user: Dict[str, Any], action_type: str) -> Any:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        acc = perms.get("hms_cash", "X")
        if acc == "X":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for module 'hms_cash'")
        if action_type in ("add", "edit", "delete"):
            if acc != "RW":
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Write access denied for module 'hms_cash'")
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
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc).strip("'\"")) from exc
        # For unexpected errors, return a 500 rather than broad 409
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error") from exc

    # ------------------------------------------------------------------
    # Patient context
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/billing/patient-context")
    def patient_context(
        patient_type: str,
        case_no: str,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        try:
            return st.billing_db.patient_context(patient_type, case_no)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        return {}

    # ------------------------------------------------------------------
    # OPD cash memo (hms_cash)
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/billing/opd-cash-memos")
    def list_opd_cash_memos(
        request: Request,
        date_from: str = "",
        date_to: str = "",
        patient: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.billing_db.list_opd_cash_memos(date_from=date_from, date_to=date_to, patient=patient)

    @router.get("/api/v1/hms/billing/opd-cash-memos/{cashmemono}")
    def get_opd_cash_memo(
        cashmemono: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        try:
            return st.billing_db.get_opd_cash_memo(cashmemono)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        return {}

    @router.post("/api/v1/hms/billing/opd-cash-memos")
    def save_opd_cash_memo(
        payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("cashmemono"))
        st = _check_perm(request, user, "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.billing_db.save_opd_cash_memo(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "OpdCashMemo", act, str(new_v["header"]["cashmemono"]), old_v, new_v)
        return new_v

    @router.delete("/api/v1/hms/billing/opd-cash-memos/{cashmemono}")
    def delete_opd_cash_memo(
        cashmemono: int, request: Request, user: Dict[str, Any] = Depends(require_auth)
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old_v = st.billing_db.delete_opd_cash_memo(cashmemono)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "OpdCashMemo", "DELETE", str(cashmemono), old_v, None)
        return {"status": "deleted", "cashmemono": cashmemono}

    # ------------------------------------------------------------------
    # IPD cash memo (hms_cash)
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/billing/ipd-cash-memos")
    def list_ipd_cash_memos(
        request: Request,
        date_from: str = "",
        date_to: str = "",
        patient: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.billing_db.list_ipd_cash_memos(date_from=date_from, date_to=date_to, patient=patient)

    @router.get("/api/v1/hms/billing/ipd-cash-memos/{cashmemono}")
    def get_ipd_cash_memo(
        cashmemono: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        try:
            return st.billing_db.get_ipd_cash_memo(cashmemono)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        return {}

    @router.post("/api/v1/hms/billing/ipd-cash-memos")
    def save_ipd_cash_memo(
        payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("cashmemono"))
        st = _check_perm(request, user, "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.billing_db.save_ipd_cash_memo(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdCashMemo", act, str(new_v["header"]["cashmemono"]), old_v, new_v)
        return new_v

    @router.delete("/api/v1/hms/billing/ipd-cash-memos/{cashmemono}")
    def delete_ipd_cash_memo(
        cashmemono: int, request: Request, user: Dict[str, Any] = Depends(require_auth)
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old_v = st.billing_db.delete_ipd_cash_memo(cashmemono)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdCashMemo", "DELETE", str(cashmemono), old_v, None)
        return {"status": "deleted", "cashmemono": cashmemono}

    # ------------------------------------------------------------------
    # Deposits (hms_cash)
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/billing/deposits/{patient_type}")
    def list_deposits(
        patient_type: str,
        request: Request,
        case_no: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        try:
            return st.billing_db.list_deposits(patient_type, case_no=case_no)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        return []

    @router.get("/api/v1/hms/billing/deposit-balance")
    def deposit_balance(
        patient_type: str,
        case_no: str,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        try:
            return st.billing_db.get_deposit_balance(patient_type, case_no)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        return {}

    @router.post("/api/v1/hms/billing/deposits/{patient_type}")
    def save_deposit(
        patient_type: str,
        payload: Dict[str, Any],
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "add")
        try:
            new_v = st.billing_db.save_deposit(patient_type, payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "Deposit", "CREATE", f"{patient_type.upper()}:{new_v['receiptno']}", None, new_v)
        return new_v

    @router.delete("/api/v1/hms/billing/deposits/{patient_type}/{no}")
    def delete_deposit(
        patient_type: str,
        no: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old_v = st.billing_db.delete_deposit(patient_type, no)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "Deposit", "DELETE", f"{patient_type.upper()}:{old_v.get('receiptno')}", old_v, None)
        return {"status": "deleted", "no": no}

    # ------------------------------------------------------------------
    # Insurance / TPA (hms_cash)
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/billing/ipd-insurance/{ipdno}")
    def list_ipd_insurance(
        ipdno: str,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.billing_db.list_ipd_insurance(ipdno)

    @router.post("/api/v1/hms/billing/ipd-insurance")
    def save_ipd_insurance(
        payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("ipdno") and payload.get("inscomp_code"))
        st = _check_perm(request, user, "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.billing_db.save_ipd_insurance(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdInsurance", act, f"{new_v['ipdno']}:{new_v['inscomp_code']}", old_v, new_v)
        return new_v

    @router.delete("/api/v1/hms/billing/ipd-insurance/{ipdno}/{inscomp_code}")
    def delete_ipd_insurance(
        ipdno: str,
        inscomp_code: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old_v = st.billing_db.delete_ipd_insurance(ipdno, inscomp_code)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "IpdInsurance", "DELETE", f"{ipdno}:{inscomp_code}", old_v, None)
        return {"status": "deleted", "ipdno": ipdno, "inscomp_code": inscomp_code}

    @router.get("/api/v1/hms/billing/insurance-receivables")
    def list_insurance_receivables(
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.billing_db.list_insurance_receivables()

    @router.post("/api/v1/hms/billing/insurance-settle")
    def settle_insurance(
        payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "edit")
        try:
            new_v = st.billing_db.settle_insurance(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "InsuranceSettlement", "UPDATE", str(new_v["header"]["cashmemono"]), None, new_v)
        return new_v

    return router