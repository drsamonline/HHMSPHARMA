"""FastAPI routes for Slice 4: Pharmacy Batch Stock, OPD/IPD Dispensary, GST Sales & Patient Bill Report."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True)


def build_sales_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Slice4-Pharmacy-Sales-Stock"])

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
    # Batch Stock & Opening Stock (pharm_stock read/write; pharm_dispense read)
    # ------------------------------------------------------------------
    @router.get("/api/v1/pharmacy/batches")
    def list_batches(
        request: Request,
        itemcode: Optional[int] = None,
        only_available: bool = False,
        expiring_before: Optional[str] = None,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        if perms.get("pharm_stock", "X") == "X" and perms.get("pharm_dispense", "X") == "X":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for pharmacy stock")
        redact = user["role"] == "Pharmacy Cashier"
        try:
            return st.sales_db.list_batches(
                itemcode=itemcode,
                only_available=only_available,
                expiring_before=expiring_before,
                redact_purchase_rate=redact,
            )
        except Exception as exc:
            _handle_error(exc)
        return []

    @router.post("/api/v1/pharmacy/opening-stock")
    def add_opening_stock(
        payload: Dict[str, Any],
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_stock", "add")
        allow_adjust = bool(payload.get("allow_adjust", False))
        try:
            res = st.sales_db.add_opening_stock(payload, allow_adjust=allow_adjust)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "OpeningStock", "CREATE", f"{res['itemcode']}:{res['batchno']}", None, res)
        return res

    # ------------------------------------------------------------------
    # Dispensary & GST / Non-GST Patient Sales (pharm_dispense)
    # ------------------------------------------------------------------
    @router.get("/api/v1/pharmacy/dispense/lookup-patient")
    def lookup_patient_order(
        patient_type: str,
        case_no: str,
        request: Request,
        order_date: Optional[str] = None,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_dispense", "read")
        try:
            return st.sales_db.lookup_patient_dispense_order(patient_type=patient_type, case_no=case_no, order_date=order_date)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.get("/api/v1/pharmacy/sales")
    def list_sales(
        request: Request,
        invoice_format: str = "",
        patient_type: str = "",
        case_no: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_dispense", "read")
        return st.sales_db.list_sales_invoices(
            invoice_format=invoice_format,
            patient_type=patient_type,
            case_no=case_no,
        )

    @router.get("/api/v1/pharmacy/sales/{booktype}/{voucherno}")
    def get_sale(
        booktype: str,
        voucherno: int,
        request: Request,
        salesacc_code: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_dispense", "read")
        try:
            return st.sales_db.get_sales_invoice(booktype=booktype, voucherno=voucherno, salesacc_code=salesacc_code)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.post("/api/v1/pharmacy/sales")
    def save_sale(
        payload: Dict[str, Any],
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("voucherno") and int(payload.get("voucherno") or 0) > 0)
        st = _check_perm(request, user, "pharm_dispense", "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.sales_db.save_sales_invoice(payload)
        except Exception as exc:
            _handle_error(exc)
        hd = new_v["header"]
        _audit(st, user, "PharmacySales", act, f"{hd['booktype']}:{hd['voucherno']}", old_v, new_v)
        return new_v

    @router.delete("/api/v1/pharmacy/sales/{booktype}/{voucherno}")
    def delete_sale(
        booktype: str,
        voucherno: int,
        request: Request,
        salesacc_code: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_dispense", "delete")
        try:
            old_v = st.sales_db.delete_sales_invoice(booktype=booktype, voucherno=voucherno, salesacc_code=salesacc_code)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "PharmacySales", "DELETE", f"{booktype.upper()}:{voucherno}", old_v, None)
        return {"status": "deleted", "booktype": booktype.upper(), "voucherno": voucherno}

    # ------------------------------------------------------------------
    # Patient Sales Returns / Credit Notes (pharm_returns)
    # ------------------------------------------------------------------
    @router.get("/api/v1/pharmacy/sales-returns")
    def list_sales_returns(
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_returns", "read")
        return st.sales_db.list_sales_returns()

    @router.get("/api/v1/pharmacy/sales-returns/returnable/{booktype}/{voucherno}")
    def invoice_returnable_lines(
        booktype: str,
        voucherno: int,
        request: Request,
        salesacc_code: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_returns", "read")
        try:
            return st.sales_db.get_invoice_returnable_lines(
                booktype=booktype, voucherno=voucherno, salesacc_code=salesacc_code
            )
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.get("/api/v1/pharmacy/sales-returns/{voucherno}")
    def get_sales_return(
        voucherno: int,
        request: Request,
        salesacc_code: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_returns", "read")
        try:
            return st.sales_db.get_sales_return(voucherno=voucherno, salesacc_code=salesacc_code)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.post("/api/v1/pharmacy/sales-returns")
    def save_sales_return(
        payload: Dict[str, Any],
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("voucherno") and int(payload.get("voucherno") or 0) > 0)
        st = _check_perm(request, user, "pharm_returns", "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.sales_db.save_sales_return(payload)
        except Exception as exc:
            _handle_error(exc)
        hd = new_v["header"]
        _audit(st, user, "SalesReturn", act, f"SR:{hd['voucherno']}", old_v, new_v)
        return new_v

    @router.delete("/api/v1/pharmacy/sales-returns/{voucherno}")
    def delete_sales_return(
        voucherno: int,
        request: Request,
        salesacc_code: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_returns", "delete")
        try:
            old_v = st.sales_db.delete_sales_return(voucherno=voucherno, salesacc_code=salesacc_code)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "SalesReturn", "DELETE", f"SR:{voucherno}", old_v, None)
        return {"status": "deleted", "voucherno": voucherno}

    # ------------------------------------------------------------------
    # HMS -> Pharmacy Read-Only Patient Pharmacy Bill Lookup (w_patient_bill_report)
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/patient-pharmacy-bills")
    def patient_pharmacy_bills(
        case_no: str,
        request: Request,
        patient_type: str = "ALL",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        allowed_modules = ("hms_case", "hms_cash", "hms_prescription", "hms_nursing", "hms_ipd", "hms_reports", "pharm_dispense")
        if all(perms.get(m, "X") == "X" for m in allowed_modules):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for patient pharmacy bill lookup")
        try:
            return st.sales_db.list_patient_pharmacy_bills(patient_type=patient_type, case_no=case_no)
        except Exception as exc:
            _handle_error(exc)
        return {}

    return router
