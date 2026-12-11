"""FastAPI routes for Slice 7: Accounting — vouchers, ledgers and books."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True, default=str)


def build_accounts_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Slice7-Accounting"])

    def _check_perm(request: Request, user: Dict[str, Any], action_type: str) -> Any:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        acc = perms.get("pharm_accounts", "X")
        if acc == "X":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for module 'pharm_accounts'")
        if action_type in ("add", "edit", "delete"):
            if acc != "RW":
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Write access denied for module 'pharm_accounts'")
            if user["role"] != "System Administrator":
                crud = st.main_db.get_user_crud(user["username"])
                if action_type == "add" and not crud["can_add"]:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Add permission denied")
                if action_type == "edit" and not crud["can_edit"]:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Edit permission denied")
                if action_type == "delete" and not crud["can_delete"]:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Delete permission denied")
        return st

    def _audit(st: Any, user: Dict[str, Any], action: str, record_id: str, old_val: Any, new_val: Any) -> None:
        st.audit_db.log(
            user_id=user["uid"],
            username=user["username"],
            role=user["role"],
            module="AccountsVoucher",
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

    @router.get("/api/v1/hms/accounts/ledgers")
    def list_ledgers(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.accounts_db.list_ledgers()

    @router.get("/api/v1/hms/accounts/vouchers")
    def list_vouchers(
        request: Request,
        date_from: str = "",
        date_to: str = "",
        vtype: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        try:
            return st.accounts_db.list_vouchers(date_from=date_from, date_to=date_to, vtype=vtype)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)

    @router.get("/api/v1/hms/accounts/vouchers/{vno}")
    def get_voucher(vno: int, request: Request, vtype: str = "JOURNAL", user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        try:
            return st.accounts_db.get_voucher(vno, vtype.strip().upper())
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)

    @router.post("/api/v1/hms/accounts/vouchers")
    def save_voucher(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        is_edit = bool(payload.get("vno"))
        st = _check_perm(request, user, "edit" if is_edit else "add")
        old = None
        try:
            if is_edit:
                old = st.accounts_db.get_voucher(int(payload["vno"]))
            res = st.accounts_db.save_voucher(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "UPDATE" if is_edit else "CREATE", f"{res['vtype']}:{res['vno']}", old, res)
        return res

    @router.post("/api/v1/hms/accounts/vouchers/{vno}/reverse")
    def reverse_voucher(
        vno: int,
        request: Request,
        payload: Optional[Dict[str, Any]] = None,
        vtype: str = "JOURNAL",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        # Reversing posts a new voucher (add) and marks the original (edit).
        st = _check_perm(request, user, "add")
        _check_perm(request, user, "edit")
        body = payload or {}
        try:
            old = st.accounts_db.get_voucher(vno, vtype.strip().upper())
            res = st.accounts_db.reverse_voucher(
                vno,
                vtype,
                date_str=str(body.get("date") or ""),
                narration=str(body.get("narration") or ""),
                actor_uid=user["uid"],
            )
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        marker = dict(old)
        marker["reversed_by"] = res["vno"]
        _audit(st, user, "UPDATE", f"{old['vtype']}:{vno}", old, marker)
        _audit(st, user, "CREATE", f"{res['vtype']}:{res['vno']}", None, res)
        return res

    @router.delete("/api/v1/hms/accounts/vouchers/{vno}")
    def delete_voucher(vno: int, request: Request, vtype: str = "JOURNAL", user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old = st.accounts_db.delete_voucher(vno, vtype.strip().upper())
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "DELETE", f"{vtype.strip().upper()}:{vno}", old, None)
        return {"status": "deleted", "vno": vno, "vtype": vtype.strip().upper()}

    @router.get("/api/v1/hms/accounts/ledger-balances")
    def ledger_balances(
        request: Request,
        date_from: str = "",
        date_to: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        try:
            return st.accounts_db.ledger_balances(date_from=date_from, date_to=date_to)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)

    @router.get("/api/v1/hms/accounts/ledger-statement/{acc_code}")
    def ledger_statement(
        acc_code: int,
        request: Request,
        date_from: str = "",
        date_to: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        try:
            rows = st.accounts_db.ledger_statement(acc_code, date_from=date_from, date_to=date_to)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        ledger = next((l for l in st.accounts_db.list_ledgers() if int(l["acc_code"]) == acc_code), None)
        if ledger is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ledger account not found")
        opening = st.accounts_db.ledger_opening(acc_code, date_from=date_from)
        closing = opening
        for row in rows:
            closing += float(row["debit"] or 0.0) - float(row["credit"] or 0.0)
            row["balance"] = round(closing, 2)
        return {"ledger": ledger, "opening": opening, "rows": rows, "closing": round(closing, 2)}

    return router