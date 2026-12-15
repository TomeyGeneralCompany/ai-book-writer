"""Book Studio REST API: Chunked READ, Sequential Stage Gates, 150-250 Beats,
Rolling State Ledger, ~1,500-word Prose Anchor, Gated EDIT, CONTINUITY & Autopilot."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from ..book_ledger import LEDGER_CATEGORIES, book_ledger
from ..genre_modules import DEFAULT_BOOK_CATEGORY, DEFAULT_GENRE_MODULE, resolve_genre_module
from ..qwen_controller import qwen_controller
from ..style_gate import count_words, lint_beat_prose

router = APIRouter(prefix="/books", tags=["books"])


class CreateBookRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    brief: str = Field(..., min_length=10, max_length=16000)
    style_guide: str = Field(default="", max_length=6000)
    voice_sample: str = Field(default="", max_length=3000)
    book_category: str = Field(default=DEFAULT_BOOK_CATEGORY, max_length=40)
    genre_module: str = Field(default=DEFAULT_GENRE_MODULE, max_length=80)
    source_text: str = Field(default="", max_length=2_000_000)
    target_beats: Optional[int] = Field(default=None, ge=8, le=300)
    min_words: Optional[int] = Field(default=None, ge=100, le=1000)
    target_words: Optional[int] = Field(default=None, ge=100, le=1200)
    prose_anchor_words: Optional[int] = Field(default=None, ge=500, le=3000)


class UpdateSourceRequest(BaseModel):
    source_text: Optional[str] = Field(default=None, max_length=2_000_000)
    brief: Optional[str] = Field(default=None, max_length=16000)
    style_guide: Optional[str] = Field(default=None, max_length=6000)


class UpdateVoiceRequest(BaseModel):
    voice_sample: str = Field(default="", max_length=3000)


class UpdateModuleRequest(BaseModel):
    book_category: str = Field(..., max_length=40)
    genre_module: str = Field(..., max_length=80)


class ManualBeatUpdateRequest(BaseModel):
    prose: Optional[str] = Field(default=None, max_length=30000)
    reset_to_pending: bool = False


class StageRunRequest(BaseModel):
    model: Optional[str] = None
    target_beats: Optional[int] = Field(default=None, ge=8, le=300)
    max_chunks: Optional[int] = Field(default=None, ge=1, le=64)
    plot_seeds: Optional[List[str]] = None


class EditBeatRequest(BaseModel):
    instructions: str = Field(
        default="Tighten sentence rhythm and concrete specificity while preserving word count and canon.",
        max_length=2000,
    )
    model: Optional[str] = None


class DraftBatchRequest(BaseModel):
    model: Optional[str] = None
    count: int = Field(default=1, ge=1, le=5)


class LedgerEntryRequest(BaseModel):
    category: str = Field(default="definition")
    entry_key: str = Field(..., min_length=1, max_length=160)
    entry_value: str = Field(..., min_length=1, max_length=1200)
    source_quote: str = Field(default="", max_length=400)
    depends_on: str = Field(default="", max_length=240)
    introduced_at_beat: int = Field(default=0, ge=0, le=500)
    locked: bool = True


class StyleLintRequest(BaseModel):
    text: str
    is_final_beat: bool = False
    is_narrative: bool = True
    min_words: Optional[int] = Field(default=None, ge=100, le=1200)


@router.get("")
async def list_books() -> Dict[str, Any]:
    return {"ok": True, "projects": book_ledger.list_projects()}


@router.post("")
async def create_book(req: CreateBookRequest) -> Dict[str, Any]:
    cfg = qwen_controller.get_config()
    try:
        mod = resolve_genre_module(req.book_category, req.genre_module, strict=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    proj = book_ledger.create_project(
        title=req.title,
        brief=req.brief,
        style_guide=req.style_guide,
        voice_sample=req.voice_sample,
        book_category=mod.category,
        genre_module=mod.id,
        source_text=req.source_text,
        target_beats=req.target_beats or mod.default_target_beats or cfg["target_beats"],
        min_words=req.min_words or mod.default_min_words or cfg["min_words"],
        target_words=req.target_words or mod.default_target_words or cfg["target_words"],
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
    events = book_ledger.list_events(project_id=project_id, limit=30)
    next_beat = book_ledger.next_pending_beat(project_id)
    anchor_preview = ""
    if next_beat:
        anchor_preview = book_ledger.get_prose_anchor(
            project_id,
            before_beat_index=next_beat["beat_index"],
            target_words=proj["prose_anchor_words"],
        )
    elif beats:
        anchor_preview = book_ledger.get_prose_anchor(
            project_id,
            before_beat_index=beats[-1]["beat_index"] + 1,
            target_words=proj["prose_anchor_words"],
        )
    return {
        "ok": True,
        "project": proj,
        "beats": beats,
        "ledger": ledger,
        "events": events,
        "ledger_categories": list(LEDGER_CATEGORIES),
        "next_pending_beat": next_beat,
        "prose_anchor_preview": anchor_preview,
        "prose_anchor_word_count": count_words(anchor_preview),
        "autopilot": qwen_controller.autopilot_status(project_id),
    }



@router.delete("/{project_id}")
async def delete_book(project_id: str) -> Dict[str, Any]:
    qwen_controller.stop_autopilot(project_id)
    deleted = book_ledger.delete_project(project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Book project not found")
    return {"ok": True, "deleted": True}


@router.post("/{project_id}/voice")
async def update_book_voice(project_id: str, req: UpdateVoiceRequest) -> Dict[str, Any]:
    try:
        proj = book_ledger.update_project_voice(project_id, req.voice_sample)
    except ValueError:
        raise HTTPException(status_code=404, detail="Book project not found")
    return {"ok": True, "project": proj}


@router.post("/{project_id}/module")
async def update_book_module(project_id: str, req: UpdateModuleRequest) -> Dict[str, Any]:
    try:
        proj = book_ledger.update_project_module(
            project_id,
            book_category=req.book_category,
            genre_module=req.genre_module,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "Unknown project_id" in msg else 400
        raise HTTPException(status_code=code, detail=msg)
    return {"ok": True, "project": proj}


@router.put("/{project_id}/beats/{beat_index}")
async def manual_update_beat(project_id: str, beat_index: int, req: ManualBeatUpdateRequest) -> Dict[str, Any]:
    try:
        beat = book_ledger.manual_update_beat(
            project_id,
            beat_index,
            prose=req.prose,
            reset_to_pending=req.reset_to_pending,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"ok": True, "beat": beat}


@router.post("/{project_id}/source")
async def update_book_source(project_id: str, req: UpdateSourceRequest) -> Dict[str, Any]:
    try:
        proj = book_ledger.update_project_source(
            project_id,
            source_text=req.source_text,
            brief=req.brief,
            style_guide=req.style_guide,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"ok": True, "project": proj}


@router.post("/{project_id}/stage/read")
async def run_read_stage(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.read_source_chunks(
        project_id, max_chunks=body.max_chunks, model=body.model
    )


@router.post("/{project_id}/stage/concept")
async def run_concept_stage(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.run_concept_gate(
        project_id, plot_seeds=body.plot_seeds, model=body.model
    )


@router.post("/{project_id}/stage/outline")
async def run_outline_stage(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.run_outline_gate(project_id, model=body.model)


@router.post("/{project_id}/stage/beat-plan")
async def run_beat_plan_stage(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.generate_beat_plan(
        project_id, target_beats=body.target_beats, model=body.model
    )


@router.post("/{project_id}/stage/{stage_name}/approve")
async def approve_stage_gate(project_id: str, stage_name: str) -> Dict[str, Any]:
    try:
        proj = book_ledger.approve_gate(project_id, stage_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"ok": True, "project": proj}


@router.post("/{project_id}/beats/{beat_index}/draft")
async def draft_single_beat(project_id: str, beat_index: int, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.draft_beat_with_gates(project_id, beat_index, model=body.model)


@router.post("/{project_id}/beats/{beat_index}/edit")
async def edit_single_beat(project_id: str, beat_index: int, req: EditBeatRequest | None = None) -> Dict[str, Any]:
    body = req or EditBeatRequest()
    return await qwen_controller.edit_beat_with_gates(
        project_id, beat_index, instructions=body.instructions, model=body.model
    )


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


@router.post("/{project_id}/continuity")
async def run_continuity(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return await qwen_controller.run_continuity_audit(project_id, model=body.model)


@router.get("/{project_id}/autopilot")
async def get_autopilot(project_id: str) -> Dict[str, Any]:
    return {"ok": True, "autopilot": qwen_controller.autopilot_status(project_id)}


@router.post("/{project_id}/autopilot/start")
async def start_autopilot(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return {"ok": True, "autopilot": qwen_controller.start_autopilot(project_id, model=body.model)}


@router.post("/{project_id}/autopilot/stop")
async def stop_autopilot(project_id: str) -> Dict[str, Any]:
    return {"ok": True, "autopilot": qwen_controller.stop_autopilot(project_id)}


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
        source_quote=req.source_quote,
        depends_on=req.depends_on,
        introduced_at_beat=req.introduced_at_beat,
        locked=req.locked,
    )
    return {"ok": True, "entry": entry}


@router.delete("/{project_id}/ledger/{entry_id}")
async def remove_ledger_entry(project_id: str, entry_id: str) -> Dict[str, Any]:
    return {"ok": book_ledger.delete_ledger_entry(project_id, entry_id)}


@router.post("/{project_id}/style-lint")
async def test_style_lint(project_id: str, req: StyleLintRequest) -> Dict[str, Any]:
    proj = book_ledger.get_project(project_id)
    mw = req.min_words or (proj["min_words"] if proj else qwen_controller.policy.min_words)
    rules = qwen_controller.policy.style_rules()
    rules.min_words = mw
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


@router.get("/{project_id}/export.html")
async def export_book_html(project_id: str) -> HTMLResponse:
    doc = book_ledger.export_manuscript_html(project_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Book project not found")
    return HTMLResponse(doc)
