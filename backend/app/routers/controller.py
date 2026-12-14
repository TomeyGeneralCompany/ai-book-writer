"""UI-Configurable Qwen Controller, Kill-Switch & 500-Word Smoke Test Endpoints."""

from typing import Any, Dict, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..qwen_controller import QUICK_TEST_TOPICS, qwen_controller

router = APIRouter(prefix="/controller", tags=["controller"])


class QuickTestRequest(BaseModel):
    topic: Optional[str] = Field(default=None, max_length=400)
    min_words: int = Field(default=500, ge=200, le=1200)
    model: Optional[str] = None


@router.get("/status")
async def get_controller_status() -> Dict[str, Any]:
    """Return active Qwen allowlist, stage gates, live limits, UI config, and recent audit trail."""
    return qwen_controller.status()


@router.get("/config")
async def get_controller_config() -> Dict[str, Any]:
    """Return persisted UI-editable Qwen controller, beat-chunking, and Anti-LLM Style Gate config."""
    return {"ok": True, "config": qwen_controller.get_config()}


@router.post("/config")
async def save_controller_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validate, persist to SQLite, and live-apply Qwen controller & gate settings from the UI."""
    updated = qwen_controller.update_config(payload or {})
    return {"ok": True, "config": updated, "status": qwen_controller.status()}


@router.get("/models")
async def list_local_models() -> Dict[str, Any]:
    """Discover installed local Qwen models from Ollama (/api/tags) for the UI dropdown."""
    return await qwen_controller.list_local_qwen_models()


@router.get("/quick-test/topics")
async def list_quick_test_topics() -> Dict[str, Any]:
    """Return curated random smoke-test topics for the 500-word Qwen UI test."""
    return {"ok": True, "topics": list(QUICK_TEST_TOPICS)}


@router.post("/quick-test")
async def run_quick_test(req: QuickTestRequest | None = None) -> Dict[str, Any]:
    """Run a standalone ~500-word topic smoke test through local Qwen + Anti-LLM Style Gate."""
    body = req or QuickTestRequest()
    return await qwen_controller.quick_test_write(
        topic=body.topic,
        min_words=body.min_words,
        model=body.model,
    )


@router.post("/pause")
async def pause_controller() -> Dict[str, Any]:
    """Engage emergency kill-switch to halt all local Qwen inference immediately."""
    return qwen_controller.pause(reason="Paused from Web UI")


@router.post("/resume")
async def resume_controller() -> Dict[str, Any]:
    """Release emergency kill-switch and resume local Qwen inference."""
    return qwen_controller.resume()
