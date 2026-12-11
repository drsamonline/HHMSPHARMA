"""FastAPI routes for Slice 6C: Hospital Staff Payroll."""

import json
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status


def _to_json_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False, sort_keys=True, default=str)


def build_payroll_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Slice6-Payroll"])

    def _check_perm(request: Request, user: Dict[str, Any], action_type: str) -> Any:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        acc = perms.get("hms_payroll", "X")
        if acc == "X":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for module 'hms_payroll'")
        if action_type in ("add", "edit", "delete"):
            if acc != "RW":
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Write access denied for module 'hms_payroll'")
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
    # Designations
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/payroll/designations")
    def list_designations(request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.payroll_db.list_designations()

    @router.post("/api/v1/hms/payroll/designations")
    def save_designation(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "add" if not payload.get("no") else "edit")
        try:
            res = st.payroll_db.save_designation(payload)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "PayrollDesignation", "CREATE" if not payload.get("no") else "UPDATE", str(res["no"]), None, res)
        return res

    @router.delete("/api/v1/hms/payroll/designations/{no}")
    def delete_designation(no: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old = st.payroll_db.delete_designation(no)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "PayrollDesignation", "DELETE", str(no), old, None)
        return {"status": "deleted", "no": no}

    # ------------------------------------------------------------------
    # Employees
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/payroll/employees")
    def list_employees(request: Request, active_only: bool = False, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        return st.payroll_db.list_employees(active_only=active_only)

    @router.post("/api/v1/hms/payroll/employees")
    def save_employee(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "add" if not payload.get("empno") else "edit")
        try:
            res = st.payroll_db.save_employee(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "PayrollEmployee", "CREATE" if not payload.get("empno") else "UPDATE", str(res["empno"]), None, res)
        return res

    @router.delete("/api/v1/hms/payroll/employees/{empno}")
    def delete_employee(empno: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old = st.payroll_db.delete_employee(empno)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "PayrollEmployee", "DELETE", str(empno), old, None)
        return {"status": "deleted", "empno": empno}

    # ------------------------------------------------------------------
    # Attendance
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/payroll/attendance")
    def list_attendance(month: str, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        try:
            return st.payroll_db.list_attendance(month)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)

    @router.post("/api/v1/hms/payroll/attendance")
    def save_attendance(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "edit")
        try:
            res = st.payroll_db.save_attendance(payload, actor_uid=user["uid"])
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "PayrollAttendance", "UPDATE", f"{res['empno']}:{res['month']}", None, res)
        return res

    # ------------------------------------------------------------------
    # Salary
    # ------------------------------------------------------------------
    @router.get("/api/v1/hms/payroll/salary")
    def list_salary(
        request: Request,
        month: str = "",
        department: str = "",
        empno: int = 0,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> List[Dict[str, Any]]:
        st = _check_perm(request, user, "read")
        try:
            return st.payroll_db.list_salary(month=month, department=department, empno=empno)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)

    @router.post("/api/v1/hms/payroll/salary/generate")
    def generate_salary(payload: Dict[str, Any], request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "add")
        try:
            rows = st.payroll_db.generate_salary(
                str(payload.get("month") or ""),
                mode=str(payload.get("mode") or "BANK"),
                paid_date=str(payload.get("paid_date") or ""),
                actor_uid=user["uid"],
            )
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "PayrollSalary", "GENERATE", str(payload.get("month") or ""), None, {"rows": len(rows)})
        return {"month": rows[0]["month"] if rows else "", "row_count": len(rows), "rows": rows}

    @router.delete("/api/v1/hms/payroll/salary/{salary_id}")
    def delete_salary(salary_id: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "delete")
        try:
            old = st.payroll_db.delete_salary(salary_id)
        except Exception as exc:  # noqa: BLE001
            _handle_error(exc)
        _audit(st, user, "PayrollSalary", "DELETE", str(salary_id), old, None)
        return {"status": "deleted", "id": salary_id}

    @router.get("/api/v1/hms/payroll/payslip/{salary_id}")
    def payslip(salary_id: int, request: Request, user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        st = _check_perm(request, user, "read")
        rows = [r for r in st.payroll_db.list_salary() if int(r["id"]) == int(salary_id)]
        if not rows:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salary row not found")
        salary = rows[0]
        employee = st.payroll_db.get_employee(int(salary["empno"])) or {}
        _audit(st, user, "PayrollSalary", "PAYSLIP", str(salary_id), None, {"month": salary["month"]})
        return {
            "salary": salary,
            "employee": employee,
            "company": st.main_db.get_active_company() or {},
        }

    return router
