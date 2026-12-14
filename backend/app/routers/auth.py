"""Local-only authentication router (zero external OAuth / cloud API plugins)."""

from typing import Dict

from fastapi import APIRouter, Response

from ..security import create_access_token

router = APIRouter(tags=["auth"])


@router.get("/status")
async def auth_status() -> Dict[str, object]:
    """Return local-only mode status (no external OAuth providers)."""
    return {
        "mode": "local_only",
        "authenticated": True,
        "provider": "local_qwen",
        "message": "Local Qwen Book Studio runs directly without third-party OAuth plugins.",
    }


@router.get("/verify")
async def verify_session() -> Dict[str, object]:
    """Always verify local single-user studio session."""
    return {"authenticated": True, "user_id": "local-author", "mode": "local_only"}


@router.post("/local-session")
async def create_local_session(response: Response) -> Dict[str, object]:
    """Issue a local JWT session cookie if needed by legacy endpoints."""
    token = create_access_token(
        {"user_id": "local-author", "project_id": "00000000-0000-0000-0000-000000000000", "role": "author"}
    )
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax", path="/")
    return {"ok": True, "user_id": "local-author", "access_token": token}
