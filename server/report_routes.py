"""FastAPI read-only routes for hospital, billing and pharmacy reports."""

import json
from typing import Any, Callable, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from server.report_db import to_csv

READ_FLAGS = ("R", "RW")


def _to_json_str(value: Any) -> str:
    return json.dumps(value, default=str)


def build_reports_router(require_auth: Callable[..., Dict[str, Any]]) -> APIRouter:
    router = APIRouter(tags=["Slice6-Reports"])

    def _check_read(request: Request, user: Dict[str, Any], permission: str) -> Any:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        if perms.get(permission, "X") not in READ_FLAGS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied for module '{permission}'",
            )
        return st

    def _audit(st: Any, user: Dict[str, Any], action: str, report: str, detail: Dict[str, Any]) -> None:
        st.audit_db.log(
            user_id=user["uid"],
            username=user["username"],
            role=user["role"],
            module="Report",
            action=action,
            record_id=report,
            old_value=None,
            new_value=_to_json_str(detail),
            client_ip=user["client_ip"],
        )

    def _run(request: Request, user: Dict[str, Any], report_name: str, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        st = request.app.state.server_state
        try:
            meta = st.report_db.report_meta(report_name)
        except KeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Unknown report: {report_name}",
            ) from exc
        _check_read(request, user, meta["permission"])
        try:
            return st.report_db.run(
                report_name,
                date_from=date_from,
                date_to=date_to,
                doctor=doctor,
                department=department,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    @router.get("/api/v1/reports/catalog")
    def report_catalog(
        request: Request,
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        st = request.app.state.server_state
        perms = st.main_db.get_effective_permissions(user["uid"], user["role"])
        catalog = [
            item
            for item in st.report_db.catalog()
            if perms.get(item["permission"], "X") in READ_FLAGS
        ]
        return {"reports": catalog}

    @router.get("/api/v1/reports/{report_name}")
    def run_report(
        report_name: str,
        request: Request,
        date_from: str = "",
        date_to: str = "",
        doctor: str = "",
        department: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Dict[str, Any]:
        result = _run(request, user, report_name, date_from, date_to, doctor, department)
        st = request.app.state.server_state
        _audit(st, user, "RUN", report_name, {"filters": result["filters"], "row_count": result["row_count"]})
        return result

    @router.get("/api/v1/reports/{report_name}/export")
    def export_report(
        report_name: str,
        request: Request,
        date_from: str = "",
        date_to: str = "",
        doctor: str = "",
        department: str = "",
        user: Dict[str, Any] = Depends(require_auth),
    ) -> Response:
        result = _run(request, user, report_name, date_from, date_to, doctor, department)
        st = request.app.state.server_state
        _audit(
            st,
            user,
            "EXPORT",
            report_name,
            {"filters": result["filters"], "row_count": result["row_count"], "format": "csv"},
        )
        body = ("\ufeff" + to_csv(result)).encode("utf-8")
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{report_name}.csv"'},
        )

    return router
