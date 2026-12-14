"""Controller inspection and kill-switch endpoints for local Qwen governance."""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from ..qwen_controller import qwen_controller
from ..security import TokenData, get_current_user

router = APIRouter(prefix="/controller", tags=["controller"])


@router.get("/status")
async def get_controller_status() -> Dict[str, Any]:
    """Return active Qwen model allowlist, stage caps, rate/budget usage, and recent audit trail."""
    return qwen_controller.status()


@router.post("/pause")
async def pause_controller(user: TokenData = Depends(get_current_user)) -> Dict[str, Any]:
    """Engage emergency kill-switch to halt all local Qwen inference immediately."""
    return qwen_controller.pause(reason=f"Paused by user {user.user_id}")


@router.post("/resume")
async def resume_controller(user: TokenData = Depends(get_current_user)) -> Dict[str, Any]:
    """Release emergency kill-switch and resume local Qwen inference."""
    return qwen_controller.resume()
