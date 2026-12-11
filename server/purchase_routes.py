"""FastAPI routes for Slice 5A: Pharmacy Purchase Orders, Purchases (GRN) & Purchase Returns."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True, default=str)


def build_purchase_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Slice5-Pharmacy-Purchasing"])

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
    # Purchase Orders (pharm_purchase)
    # ------------------------------------------------------------------
    @router.get("/api/v1/pharmacy/purchase-orders")
    def list_purchase_orders(
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_purchase", "read")
        return st.purchase_db.list_purchase_orders()

    @router.get("/api/v1/pharmacy/purchase-orders/due")
    def purchase_order_due(
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_purchase", "read")
        return st.purchase_db.purchase_order_due_register()

    @router.get("/api/v1/pharmacy/purchase-orders/{ono}")
    def get_purchase_order(
        ono: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_purchase", "read")
        try:
            return st.purchase_db.get_purchase_order(ono)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.post("/api/v1/pharmacy/purchase-orders")
    def save_purchase_order(
        payload: Dict[str, Any],
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("ono"))
        st = _check_perm(request, user, "pharm_purchase", "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.purchase_db.save_purchase_order(payload)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "PurchaseOrder", act, str(new_v["header"]["ono"]), old_v, new_v)
        return new_v

    @router.delete("/api/v1/pharmacy/purchase-orders/{ono}")
    def delete_purchase_order(
        ono: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_purchase", "delete")
        try:
            old_v = st.purchase_db.delete_purchase_order(ono)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "PurchaseOrder", "DELETE", str(ono), old_v, None)
        return {"status": "deleted", "ono": ono}

    # ------------------------------------------------------------------
    # Purchases / GRN (pharm_purchase)
    # ------------------------------------------------------------------
    @router.get("/api/v1/pharmacy/purchases")
    def list_purchases(
        request: Request,
        booktype: str = "",
        billno: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_purchase", "read")
        return st.purchase_db.list_purchases(booktype=booktype, billno=billno)

    @router.get("/api/v1/pharmacy/purchases/{booktype}/{voucherno}")
    def get_purchase(
        booktype: str,
        voucherno: int,
        request: Request,
        purchacc_code: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_purchase", "read")
        try:
            return st.purchase_db.get_purchase(booktype=booktype, voucherno=voucherno, purchacc_code=purchacc_code)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.post("/api/v1/pharmacy/purchases")
    def save_purchase(
        payload: Dict[str, Any],
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("voucherno") and int(payload.get("voucherno") or 0) > 0)
        st = _check_perm(request, user, "pharm_purchase", "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.purchase_db.save_purchase(payload)
        except Exception as exc:
            _handle_error(exc)
        hd = new_v["header"]
        _audit(st, user, "Purchase", act, f"{hd['booktype']}:{hd['voucherno']}", old_v, new_v)
        return new_v

    @router.delete("/api/v1/pharmacy/purchases/{booktype}/{voucherno}")
    def delete_purchase(
        booktype: str,
        voucherno: int,
        request: Request,
        purchacc_code: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_purchase", "delete")
        try:
            old_v = st.purchase_db.delete_purchase(booktype=booktype, voucherno=voucherno, purchacc_code=purchacc_code)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "Purchase", "DELETE", f"{booktype.upper()}:{voucherno}", old_v, None)
        return {"status": "deleted", "booktype": booktype.upper(), "voucherno": voucherno}

    # ------------------------------------------------------------------
    # Purchase Returns / Debit Notes (pharm_returns)
    # ------------------------------------------------------------------
    @router.get("/api/v1/pharmacy/purchase-returns")
    def list_purchase_returns(
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "pharm_returns", "read")
        return st.purchase_db.list_purchase_returns()

    @router.get("/api/v1/pharmacy/purchase-returns/{voucherno}")
    def get_purchase_return(
        voucherno: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_returns", "read")
        try:
            return st.purchase_db.get_purchase_return(voucherno)
        except Exception as exc:
            _handle_error(exc)
        return {}

    @router.post("/api/v1/pharmacy/purchase-returns")
    def save_purchase_return(
        payload: Dict[str, Any],
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        is_edit = bool(payload.get("voucherno") and int(payload.get("voucherno") or 0) > 0)
        st = _check_perm(request, user, "pharm_returns", "edit" if is_edit else "add")
        try:
            old_v, new_v, act = st.purchase_db.save_purchase_return(payload)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "PurchaseReturn", act, f"PR:{new_v['header']['voucherno']}", old_v, new_v)
        return new_v

    @router.delete("/api/v1/pharmacy/purchase-returns/{voucherno}")
    def delete_purchase_return(
        voucherno: int,
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "pharm_returns", "delete")
        try:
            old_v = st.purchase_db.delete_purchase_return(voucherno)
        except Exception as exc:
            _handle_error(exc)
        _audit(st, user, "PurchaseReturn", "DELETE", f"PR:{voucherno}", old_v, None)
        return {"status": "deleted", "voucherno": voucherno}

    return router
