"""FastAPI routes for Slice 6D: Hospital Internal Inventory."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True, default=str)


def build_inventory_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Slice6-Inventory"])

    def _check_perm(request: Request, user: Dict[str, Any], action_type: str) -> Any:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        acc = perms.get("hms_inventory", "X")
        if acc == "X":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for module 'hms_inventory'")
        if action_type in ("add", "edit", "delete"):
            if acc != "RW":
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Write access denied for module 'hms_inventory'")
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
    # Sites
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/inventory/sites")
    def list_sites(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.inventory_db.list_sites()

    @router.post("/api/v1/hms/inventory/sites")
    def save_site(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "add" if not payload.get("sitecode") else "edit")
        try:
            res = st.inventory_db.save_site(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "InvSite", "CREATE" if not payload.get("sitecode") else "UPDATE", str(res["sitecode"]), None, res)
        return res

    @router.delete("/api/v1/hms/inventory/sites/{sitecode}")
    def delete_site(sitecode: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old = st.inventory_db.delete_site(sitecode)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "InvSite", "DELETE", str(sitecode), old, None)
        return {"status": "deleted", "sitecode": sitecode}

    # ------------------------------------------------------------------
    # Items
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/inventory/items")
    def list_items(request: Request, active_only: bool = False, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.inventory_db.list_items(active_only=active_only)

    @router.post("/api/v1/hms/inventory/items")
    def save_item(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "add" if not payload.get("itemcode") else "edit")
        try:
            res = st.inventory_db.save_item(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "InvItem", "CREATE" if not payload.get("itemcode") else "UPDATE", str(res["itemcode"]), None, res)
        return res

    @router.delete("/api/v1/hms/inventory/items/{itemcode}")
    def delete_item(itemcode: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old = st.inventory_db.delete_item(itemcode)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "InvItem", "DELETE", str(itemcode), old, None)
        return {"status": "deleted", "itemcode": itemcode}

    # ------------------------------------------------------------------
    # Inward, Issue, Transactions, Stock
    # ------------------------------------------------------------------
    @router.post("/api/v1/hms/inventory/inward")
    def save_inward(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "add")
        try:
            res = st.inventory_db.save_inward(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "InvInward", "CREATE", str(res["voucherno"]), None, {"voucherno": res["voucherno"], "total": res["total"]})
        return res

    @router.post("/api/v1/hms/inventory/issue")
    def save_issue(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "add")
        try:
            res = st.inventory_db.save_issue(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "InvIssue", "CREATE", str(res["voucherno"]), None, {"voucherno": res["voucherno"], "total": res["total"]})
        return res

    @router.get("/api/v1/hms/inventory/transactions")
    def list_transactions(
        request: Request,
        txn_type: str = "",
        date_from: str = "",
        date_to: str = "",
        sitecode: int = 0,
        itemcode: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        try:
            return st.inventory_db.list_transactions(
                txn_type=txn_type, date_from=date_from, date_to=date_to, sitecode=sitecode, itemcode=itemcode
            )
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)

    @router.get("/api/v1/hms/inventory/stock")
    def stock(request: Request, sitecode: int = 0, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        return {
            "rows": st.inventory_db.stock_summary(sitecode=sitecode),
            "item_totals": st.inventory_db.item_totals(),
        }

    return router
