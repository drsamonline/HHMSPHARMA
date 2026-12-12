"""Licence routes: read the state, activate a key, list seats in use.

Only a System Administrator can activate a key. Every other user can read the
status, because the client needs it to draw the evaluation banner.
"""

from typing import Any, Callable, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from shared.licence import LicenceError


class ActivateRequest(BaseModel):
    """A licence key pasted by the administrator."""

    key: str = Field(min_length=10, max_length=4000)


def build_licence_router(
    require_auth: Callable[..., Dict[str, Any]],
    require_admin: Callable[..., Dict[str, Any]],
) -> APIRouter:
    """Build the licence router."""
    router = APIRouter(tags=["Licence"])

    def _store(request: Request) -> Any:
        return request.app.state.licence_store

    @router.get("/api/v1/licence/status")
    def licence_status(request: Request, current_user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        """Return the licence state of this installation."""
        return _store(request).status()

    @router.post("/api/v1/licence/activate")
    def licence_activate(
        req: ActivateRequest,
        request: Request,
        current_user: Dict[str, Any] = Depends(require_admin),
    ) -> Dict[str, Any]:
        """Verify a key against this machine, store it and log the change."""
        store = _store(request)
        try:
            licence = store.activate(req.key)
        except LicenceError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

        st = request.app.state.server_state
        st.audit_db.log(
            user_id=current_user["uid"],
            username=current_user["username"],
            role=current_user["role"],
            module="Admin",
            action="LICENCE_ACTIVATED",
            record_id=licence.licence_id or "unknown",
            old_value=None,
            new_value=f"{licence.licensee} · tier {licence.tier} · "
            f"expires {licence.expires.isoformat() if licence.expires else 'never'}",
            client_ip=current_user.get("client_ip", ""),
        )
        return store.status()

    return router
