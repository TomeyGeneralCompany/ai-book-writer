"""Book Studio REST API: Stage Gates, Beat-Level Chunking (150-250 beats),
Rolling State Ledger, Verbatim ~1,500-word Prose Anchor & Anti-LLM Style Gate.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ..book_ledger import LEDGER_CATEGORIES, book_ledger
from ..qwen_controller import BookStage, qwen_controller
from ..style_gate import count_words, lint_beat_prose

router = APIRouter(prefix="/books", tags=["books"])


class CreateBookRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    brief: str = Field(..., min_length=10, max_length=12000)
    style_guide: str = Field(default="", max_length=6000)
    genre: str = Field(default="", max_length=80)
    target_beats: Optional[int] = Field(default=None, ge=150, le=250)
    min_words: Optional[int] = Field(default=None, ge=700, le=1000)
    target_words: Optional[int] = Field(default=None, ge=700, le=1000)
    prose_anchor_words: Optional[int] = Field(default=None, ge=500, le=3000)


class StageRunRequest(BaseModel):
    model: Optional[str] = None
    target_beats: Optional[int] = Field(default=None, ge=150, le=250)
    plot_seeds: Optional[List[str]] = None


class DraftBatchRequest(BaseModel):
    model: Optional[str] = None
    count: int = Field(default=1, ge=1, le=5)


class LedgerEntryRequest(BaseModel):
    category: str = Field(default="definition")
    entry_key: str = Field(..., min_length=1, max_length=160)
    entry_value: str = Field(..., min_length=1, max_length=1200)
    depends_on: str = Field(default="", max_length=240)
    introduced_at_beat: int = Field(default=0, ge=0, le=500)
    locked: bool = True


class StyleLintRequest(BaseModel):
    text: str
    is_final_beat: bool = False
    is_narrative: bool = True
    min_words: Optional[int] = Field(default=None, ge=700, le=1000)


@router.get("")
async def list_books() -> Dict[str, Any]:
    return {"ok": True, "projects": book_ledger.list_projects()}


@router.post("")
async def create_book(req: CreateBookRequest) -> Dict[str, Any]:
    cfg = qwen_controller.get_config()
    proj = book_ledger.create_project(
        title=req.title,
        brief=req.brief,
        style_guide=req.style_guide,
        genre=req.genre,
        target_beats=req.target_beats or cfg["target_beats"],
        min_words=req.min_words or cfg["min_words"],
        target_words=req.target_words or cfg["target_words"],
        prose_anchor_words=req.prose_anchor_words or cfg["prose_anchor_words"],
    )
    return {"ok": True, "project": proj}


@router.get("/{project_id}")
async def get_book(project_id: str) -> Dict[str, Any]:
    proj = book_ledger.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book project not found")
    beats = book_ledger.list_beats(project_id, limit=300)
    ledger = book_ledger.list_ledger_entries(project_id)
    next_beat = book_ledger.next_pending_beat(project_id)
    anchor_preview = ""
    if next_beat:
        anchor_preview = book_ledger.get_prose_anchor(
            project_id,
            before_beat_index=next_beat["beat_index"],
            target_words=proj["prose_anchor_words"],
        )
    return {
        "ok": True,
        "project": proj,
        "beats": beats,
        "ledger": ledger,
        "ledger_categories": list(LEDGER_CATEGORIES),
        "next_pending_beat": next_beat,
        "prose_anchor_preview": anchor_preview,
        "prose_anchor_word_count": count_words(anchor_preview),
    }


@router.post("/{project_id}/stage/concept")
async def run_concept_stage(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    proj = book_ledger.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Book project not found")
    body = req or StageRunRequest()
    prompt = (
        f"Book Title: {proj['title']}\nBrief: {proj['brief']}\n"
        f"Genre: {proj.get('genre') or 'General'}\n"
        f"Plot seeds: {body.plot_seeds or 'None'}\n"
        "Return valid JSON with keys: themes, conflict, character_arcs, hooks."
    )
    res = await qwen_controller.generate(
        stage=BookStage.CONCEPT,
        prompt=prompt,
        model=body.model,
        session_id=project_id,
        passed_gates=proj["passed_gates"],
    )
    try:
        parsed = json.loads(res["content"])
        concept = parsed if isinstance(parsed, dict) else {"raw": res["content"]}
    except (json.JSONDecodeError, ValueError):
        concept = {"raw": res["content"]}
    updated = book_ledger.mark_gate_passed(project_id, BookStage.CONCEPT.value, concept=concept)
    return {"ok": True, "stage": BookStage.CONCEPT.value, "concept": concept, "project": updated}


@router.post("/{project_id}/stage/outline")
async def run_outline_stage(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    proj = book_ledger.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Book project not found")
    body = req or StageRunRequest()
    prompt = (
        f"Create a deep chapter-by-chapter structural outline for '{proj['title']}'.\n"
        f"Brief: {proj['brief']}\n"
        f"Concepts: {json.dumps(proj.get('concept') or {}, default=str)}\n"
        f"Style Guide: {proj.get('style_guide') or 'Grounded, human-cadenced prose.'}\n"
        f"This book will be expanded into {proj['target_beats']} granular beats (700-1000 words each)."
    )
    res = await qwen_controller.generate(
        stage=BookStage.OUTLINE,
        prompt=prompt,
        model=body.model,
        session_id=project_id,
        passed_gates=proj["passed_gates"],
    )
    updated = book_ledger.mark_gate_passed(project_id, BookStage.OUTLINE.value, outline_text=res["content"])
    return {"ok": True, "stage": BookStage.OUTLINE.value, "outline": res["content"], "project": updated}


@router.post("/{project_id}/stage/beat-plan")
async def run_beat_plan_stage(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.generate_beat_plan(
        project_id, target_beats=body.target_beats, model=body.model
    )


@router.post("/{project_id}/beats/{beat_index}/draft")
async def draft_single_beat(project_id: str, beat_index: int, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.draft_beat_with_gates(project_id, beat_index, model=body.model)


@router.post("/{project_id}/beats/draft-next")
async def draft_next_beats(project_id: str, req: DraftBatchRequest | None = None) -> Dict[str, Any]:
    body = req or DraftBatchRequest()
    results = []
    for _ in range(body.count):
        nxt = book_ledger.next_pending_beat(project_id)
        if not nxt:
            break
        res = await qwen_controller.draft_beat_with_gates(project_id, nxt["beat_index"], model=body.model)
        results.append(res)
        if not res.get("committed"):
            break
    return {"ok": all(r.get("committed") for r in results) if results else True, "drafted": results}


@router.get("/{project_id}/ledger")
async def list_ledger(project_id: str) -> Dict[str, Any]:
    return {"ok": True, "entries": book_ledger.list_ledger_entries(project_id)}


@router.post("/{project_id}/ledger")
async def add_ledger_entry(project_id: str, req: LedgerEntryRequest) -> Dict[str, Any]:
    entry = book_ledger.upsert_ledger_entry(
        project_id,
        category=req.category,
        entry_key=req.entry_key,
        entry_value=req.entry_value,
        depends_on=req.depends_on,
        introduced_at_beat=req.introduced_at_beat,
        locked=req.locked,
    )
    return {"ok": True, "entry": entry}


@router.delete("/{project_id}/ledger/{entry_id}")
async def remove_ledger_entry(project_id: str, entry_id: str) -> Dict[str, Any]:
    deleted = book_ledger.delete_ledger_entry(project_id, entry_id)
    return {"ok": deleted}


@router.post("/{project_id}/style-lint")
async def test_style_lint(project_id: str, req: StyleLintRequest) -> Dict[str, Any]:
    proj = book_ledger.get_project(project_id)
    mw = req.min_words or (proj["min_words"] if proj else qwen_controller.policy.min_words)
    rules = qwen_controller.policy.style_rules(min_words_override=mw)
    res = lint_beat_prose(
        req.text,
        rules=rules,
        is_final_beat=req.is_final_beat,
        is_narrative=req.is_narrative,
    )
    return {"ok": True, "lint": res.to_dict()}


@router.get("/{project_id}/export")
async def export_book_markdown(project_id: str) -> PlainTextResponse:
    md = book_ledger.export_manuscript(project_id)
    if not md:
        raise HTTPException(status_code=404, detail="Book project not found")
    return PlainTextResponse(md, media_type="text/markdown; charset=utf-8")
