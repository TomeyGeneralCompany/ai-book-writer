"""UI-Configurable Qwen Controller, Kill-Switch, Gate Receipts & 500-Word Smoke Test Endpoints."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..book_ledger import book_ledger
from ..genre_modules import get_module_catalog
from ..qwen_controller import QUICK_TEST_TOPICS, qwen_controller

router = APIRouter(prefix="/controller", tags=["controller"])


class QuickTestRequest(BaseModel):
    topic: Optional[str] = Field(default=None, max_length=400)
    min_words: int = Field(default=500, ge=200, le=1200)
    book_category: Optional[str] = Field(default=None, max_length=40)
    genre_module: Optional[str] = Field(default=None, max_length=80)
    model: Optional[str] = None


@router.get("/status")
async def get_controller_status() -> Dict[str, Any]:
    return qwen_controller.status()


@router.get("/config")
async def get_controller_config() -> Dict[str, Any]:
    return {"ok": True, "config": qwen_controller.get_config()}


@router.post("/config")
async def save_controller_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    updated = qwen_controller.update_config(payload or {})
    return {"ok": True, "config": updated, "status": qwen_controller.status()}


@router.get("/models")
async def list_local_models() -> Dict[str, Any]:
    return await qwen_controller.list_local_qwen_models()


@router.get("/modules")
async def list_writing_modules() -> Dict[str, Any]:
    return {
        "ok": True,
        **get_module_catalog(),
        "research_modes": [
            {
                "id": "source_locked",
                "label": "Source-Locked Nonfiction",
                "description": "Requires attached source documents; deterministic grounding gate blocks unverified quotes, figures, and citations.",
            },
            {
                "id": "assisted_research",
                "label": "Assisted Research",
                "description": "Uses attached research dossier & SHA-256 evidence archive; verifies direct quotes while allowing explanatory synthesis.",
            },
            {
                "id": "creative_fiction",
                "label": "Creative / Fiction",
                "description": "Canon, characters, and timeline locked via Rolling State Ledger; creative invention permitted.",
            },
        ],
    }


@router.get("/events")
async def list_gate_events(project_id: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
    return {"ok": True, "events": book_ledger.list_events(project_id=project_id, limit=limit)}


@router.get("/quick-test/topics")
async def list_quick_test_topics() -> Dict[str, Any]:
    return {"ok": True, "topics": list(QUICK_TEST_TOPICS)}


@router.post("/quick-test")
async def run_quick_test(req: QuickTestRequest | None = None) -> Dict[str, Any]:
    body = req or QuickTestRequest()
    try:
        return await qwen_controller.quick_test_write(
            topic=body.topic,
            min_words=body.min_words,
            book_category=body.book_category,
            genre_module=body.genre_module,
            model=body.model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/pause")
async def pause_controller() -> Dict[str, Any]:
    return qwen_controller.pause(reason="Paused from Web UI")


@router.post("/resume")
async def resume_controller() -> Dict[str, Any]:
    return qwen_controller.resume()
