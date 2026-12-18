"""Book Studio REST API: Chunked READ, Sequential Stage Gates, 150-250 Beats,
Rolling State Ledger, ~1,500-word Prose Anchor, Gated EDIT, CONTINUITY & Autopilot."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from ..book_ledger import LEDGER_CATEGORIES, book_ledger
from ..editorial_rails import PUBLIC_REFUSAL_MESSAGE, check_editorial_input
from ..genre_modules import DEFAULT_BOOK_CATEGORY, DEFAULT_GENRE_MODULE, resolve_genre_module
from ..lotus_context import (
    compute_book_sizing,
    decode_uploaded_source,
    normalize_research_mode,
    render_beat_packet_prompt,
)
from ..qwen_controller import qwen_controller
from ..style_gate import count_words, lint_beat_prose
from ..pdf_export import render_manuscript_pdf
from ..style_profiles import evaluate_author_style_gate, resolve_manuscript_structure

router = APIRouter(prefix="/books", tags=["books"])


class CreateBookRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    brief: str = Field(..., min_length=10, max_length=16000)
    style_guide: str = Field(default="", max_length=6000)
    voice_sample: str = Field(default="", max_length=3000)
    style_profile_id: str = Field(default="", max_length=80)
    structure_mode: str = Field(default="", max_length=32)
    author_name: str = Field(default="Isaiz James Tomey", max_length=160)
    book_category: str = Field(default=DEFAULT_BOOK_CATEGORY, max_length=40)
    genre_module: str = Field(default=DEFAULT_GENRE_MODULE, max_length=80)
    research_mode: Optional[str] = Field(default=None, max_length=40)
    total_target_words: Optional[int] = Field(default=None, ge=2000, le=250000)
    source_text: str = Field(default="", max_length=2_000_000)
    target_beats: Optional[int] = Field(default=None, ge=8, le=300)
    min_words: Optional[int] = Field(default=None, ge=100, le=1000)
    target_words: Optional[int] = Field(default=None, ge=100, le=1200)
    prose_anchor_words: Optional[int] = Field(default=None, ge=500, le=3000)


class AddSourceDocRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=160)
    content_text: str = Field(..., min_length=1, max_length=2_000_000)


class UploadSourceDocRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=160)
    content_b64: str = Field(..., min_length=1, max_length=4_000_000)


class UpdateSourceRequest(BaseModel):
    source_text: Optional[str] = Field(default=None, max_length=2_000_000)
    brief: Optional[str] = Field(default=None, max_length=16000)
    style_guide: Optional[str] = Field(default=None, max_length=6000)


class UpdateVoiceRequest(BaseModel):
    voice_sample: str = Field(default="", max_length=3000)


class UpdateStyleProfileRequest(BaseModel):
    style_profile_id: str = Field(default="", max_length=80)


class UpdateStructureRequest(BaseModel):
    structure_mode: Optional[str] = Field(default=None, max_length=32)
    author_name: Optional[str] = Field(default=None, max_length=160)


class QuickLaunchSourceItem(BaseModel):
    filename: str = Field(..., min_length=1, max_length=160)
    content_text: str = Field(default="", max_length=2_000_000)
    content_b64: str = Field(default="", max_length=4_000_000)


class QuickLaunchBookRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=240)
    brief: str = Field(..., min_length=8, max_length=16000)
    author_name: str = Field(default="Isaiz James Tomey", max_length=160)
    book_category: str = Field(default=DEFAULT_BOOK_CATEGORY, max_length=40)
    genre_module: str = Field(default=DEFAULT_GENRE_MODULE, max_length=80)
    total_target_words: int = Field(default=30000, ge=2000, le=250000)
    structure_mode: str = Field(default="", max_length=32)
    style_profile_id: str = Field(default="", max_length=80)
    style_guide: str = Field(default="", max_length=6000)
    research_mode: Optional[str] = Field(default=None, max_length=40)
    sources: List[QuickLaunchSourceItem] = Field(default_factory=list)
    start_autopilot: bool = True
    auto_approve_stages: bool = True
    model: Optional[str] = None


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
    ed_check = check_editorial_input(req.title, req.brief, req.style_guide, req.voice_sample)
    if not ed_check.passed:
        raise HTTPException(status_code=422, detail=ed_check.public_message or PUBLIC_REFUSAL_MESSAGE)
    cfg = qwen_controller.get_config()
    try:
        mod = resolve_genre_module(req.book_category, req.genre_module, strict=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    research_mode = normalize_research_mode(req.research_mode, mod)
    if req.total_target_words is not None:
        clamped_total, calc_beats, calc_min, calc_target = compute_book_sizing(req.total_target_words, mod)
        final_beats = req.target_beats or calc_beats
        final_min = req.min_words or calc_min
        final_target = req.target_words or calc_target
        final_total = clamped_total
    else:
        final_beats = req.target_beats or mod.default_target_beats or cfg["target_beats"]
        final_min = req.min_words or mod.default_min_words or cfg["min_words"]
        final_target = req.target_words or mod.default_target_words or cfg["target_words"]
        final_total = final_beats * final_target

    proj = book_ledger.create_project(
        title=req.title,
        brief=req.brief,
        style_guide=req.style_guide,
        voice_sample=req.voice_sample,
        style_profile_id=req.style_profile_id,
        structure_mode=req.structure_mode,
        author_name=req.author_name,
        book_category=mod.category,
        genre_module=mod.id,
        research_mode=research_mode,
        total_target_words=final_total,
        source_text=req.source_text,
        target_beats=final_beats,
        min_words=final_min,
        target_words=final_target,
        prose_anchor_words=req.prose_anchor_words or cfg["prose_anchor_words"],
    )
    return {"ok": True, "project": proj}


@router.post("/quick-launch")
async def quick_launch_book(req: QuickLaunchBookRequest) -> Dict[str, Any]:
    """Start Setup Wizard ('Go Wild') atomic book creation + source attach + hands-free Autopilot launch."""
    ed_check = check_editorial_input(req.title, req.brief, req.style_guide)
    if not ed_check.passed:
        raise HTTPException(status_code=422, detail=ed_check.public_message or PUBLIC_REFUSAL_MESSAGE)
    cfg = qwen_controller.get_config()
    try:
        mod = resolve_genre_module(req.book_category, req.genre_module, strict=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    rmode = normalize_research_mode(req.research_mode, mod)
    clamped_total, calc_beats, calc_min, calc_target = compute_book_sizing(req.total_target_words, mod)
    try:
        proj = book_ledger.create_project(
            title=req.title,
            brief=req.brief,
            style_guide=req.style_guide,
            style_profile_id=req.style_profile_id,
            structure_mode=req.structure_mode,
            author_name=req.author_name,
            book_category=mod.category,
            genre_module=mod.id,
            research_mode=rmode,
            total_target_words=clamped_total,
            target_beats=calc_beats,
            min_words=calc_min,
            target_words=calc_target,
            prose_anchor_words=cfg["prose_anchor_words"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    attached_sources = []
    for src_item in req.sources[:12]:
        txt = (src_item.content_text or "").strip()
        if src_item.content_b64:
            try:
                decoded = decode_uploaded_source(src_item.filename, src_item.content_b64)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            txt = f"{txt}\n\n{decoded}".strip() if txt else decoded
        if txt:
            ed_src = check_editorial_input(src_item.filename, txt[:4000])
            if not ed_src.passed:
                raise HTTPException(status_code=422, detail=ed_src.public_message or PUBLIC_REFUSAL_MESSAGE)
            doc = book_ledger.add_source_document(
                proj["id"],
                filename=src_item.filename,
                content_text=txt,
                revoke_gates=False,
            )
            attached_sources.append(doc)

    autopilot_info = None
    if req.start_autopilot:
        try:
            autopilot_info = qwen_controller.start_autopilot(
                proj["id"],
                model=req.model,
                auto_approve_stages=req.auto_approve_stages,
            )
        except ControllerPolicyError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    prof = book_ledger.get_active_style_profile(proj["id"])
    guides = book_ledger.get_matching_style_guides(mod.category, mod.id, enabled_only=True)
    smode, nfmt, sidx = resolve_manuscript_structure(
        profile=prof,
        matching_guides=guides,
        book_category=mod.category,
        genre_module_id=mod.id,
        project_structure_mode=proj.get("structure_mode") or "",
    )
    return {
        "ok": True,
        "project": book_ledger.get_project(proj["id"]),
        "attached_sources_count": len(attached_sources),
        "manuscript_structure": {
            "structure_mode": smode,
            "paragraph_number_format": nfmt,
            "paragraph_start_index": sidx,
        },
        "active_style_profile": prof.to_dict(),
        "matching_style_guides": [g.to_dict() for g in guides],
        "autopilot": autopilot_info,
    }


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
    source_coverage = book_ledger.get_source_coverage_status(project_id)
    source_documents = book_ledger.list_source_documents(project_id, include_content=False)
    evidence_archive = book_ledger.list_evidence_records(project_id, limit=120)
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
        "source_coverage": source_coverage,
        "source_documents": source_documents,
        "evidence_archive": evidence_archive,
        "autopilot": qwen_controller.autopilot_status(project_id),
        "active_style_profile": (active_prof := book_ledger.get_active_style_profile(project_id)).to_dict(),
        "manuscript_structure": (
            lambda _res: {
                "structure_mode": _res[0],
                "paragraph_number_format": _res[1],
                "paragraph_start_index": _res[2],
            }
        )(
            resolve_manuscript_structure(
                profile=active_prof,
                matching_guides=book_ledger.get_matching_style_guides(
                    proj["book_category"], proj["genre_module"], enabled_only=True
                ),
                book_category=proj["book_category"],
                genre_module_id=proj["genre_module"],
                project_structure_mode=proj.get("structure_mode") or "",
            )
        ),
        "matching_style_guides": [
            g.to_dict()
            for g in book_ledger.get_matching_style_guides(
                proj["book_category"], proj["genre_module"], enabled_only=True
            )
        ],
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
    ed_check = check_editorial_input(req.voice_sample or "")
    if not ed_check.passed:
        raise HTTPException(status_code=422, detail=ed_check.public_message or PUBLIC_REFUSAL_MESSAGE)
    try:
        proj = book_ledger.update_project_voice(project_id, req.voice_sample)
    except ValueError:
        raise HTTPException(status_code=404, detail="Book project not found")
    return {"ok": True, "project": proj}


@router.post("/{project_id}/style-profile")
async def update_book_style_profile(project_id: str, req: UpdateStyleProfileRequest) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    try:
        updated = book_ledger.update_project_style_profile(project_id, req.style_profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "ok": True,
        "project": updated,
        "active_style_profile": book_ledger.get_active_style_profile(project_id).to_dict(),
    }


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
    ed_check = check_editorial_input(req.brief or "", req.style_guide or "")
    if not ed_check.passed:
        raise HTTPException(status_code=422, detail=ed_check.public_message or PUBLIC_REFUSAL_MESSAGE)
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
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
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
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    return {"ok": True, "autopilot": qwen_controller.autopilot_status(project_id)}


@router.post("/{project_id}/autopilot/start")
async def start_autopilot(project_id: str, req: StageRunRequest | None = None) -> Dict[str, Any]:
    body = req or StageRunRequest()
    return {"ok": True, "autopilot": qwen_controller.start_autopilot(project_id, model=body.model)}


@router.post("/{project_id}/autopilot/stop")
async def stop_autopilot(project_id: str) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    return {"ok": True, "autopilot": qwen_controller.stop_autopilot(project_id)}


@router.get("/{project_id}/ledger")
async def list_ledger(project_id: str) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    return {"ok": True, "entries": book_ledger.list_ledger_entries(project_id)}


@router.post("/{project_id}/ledger")
async def add_ledger_entry(project_id: str, req: LedgerEntryRequest) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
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
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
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
    cat = proj["book_category"] if proj else DEFAULT_BOOK_CATEGORY
    mod_id = proj["genre_module"] if proj else DEFAULT_GENRE_MODULE
    prof = book_ledger.get_active_style_profile(project_id if proj else None)
    guides = book_ledger.get_matching_style_guides(cat, mod_id, enabled_only=True)
    style_res = evaluate_author_style_gate(
        req.text,
        profile=prof,
        matching_guides=guides,
        book_category=cat,
        genre_module_id=mod_id,
        is_narrative=req.is_narrative,
    )
    return {"ok": True, "lint": res.to_dict(), "author_style": style_res.to_dict()}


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


@router.get("/{project_id}/export.pdf")
async def export_book_pdf(project_id: str) -> Response:
    ms = book_ledger.assemble_manuscript(project_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Book project not found")
    pdf_bytes = render_manuscript_pdf(ms)
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in ms["title"]).strip("_")[:80] or "book"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
    )


@router.post("/{project_id}/structure")
async def set_book_structure(project_id: str, req: UpdateStructureRequest) -> Dict[str, Any]:
    try:
        proj = book_ledger.update_project_structure(
            project_id,
            structure_mode=req.structure_mode,
            author_name=req.author_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "project": proj}


@router.post("/{project_id}/polish")
async def polish_book_manuscript(project_id: str) -> Dict[str, Any]:
    try:
        return qwen_controller.run_manuscript_polish_and_citations(project_id)
    except ControllerPolicyError as exc:
        code = 404 if exc.code == "PROJECT_NOT_FOUND" else 400
        raise HTTPException(status_code=code, detail=str(exc))


@router.get("/{project_id}/sources")
async def list_book_sources(project_id: str) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    return {
        "ok": True,
        "coverage": book_ledger.get_source_coverage_status(project_id),
        "documents": book_ledger.list_source_documents(project_id, include_content=False),
        "evidence": book_ledger.list_evidence_records(project_id, limit=200),
    }


@router.post("/{project_id}/sources")
async def add_book_source(project_id: str, req: AddSourceDocRequest) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    try:
        doc = book_ledger.add_source_document(
            project_id,
            filename=req.filename,
            content_text=req.content_text,
            revoke_gates=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "ok": True,
        "document": doc,
        "coverage": book_ledger.get_source_coverage_status(project_id),
        "project": book_ledger.get_project(project_id),
    }


@router.post("/{project_id}/sources/upload")
async def upload_book_source(project_id: str, req: UploadSourceDocRequest) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    try:
        decoded_text = decode_uploaded_source(req.filename, req.content_b64)
        doc = book_ledger.add_source_document(
            project_id,
            filename=req.filename,
            content_text=decoded_text,
            revoke_gates=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "ok": True,
        "document": doc,
        "coverage": book_ledger.get_source_coverage_status(project_id),
        "project": book_ledger.get_project(project_id),
    }


@router.delete("/{project_id}/sources/{doc_id}")
async def delete_book_source(project_id: str, doc_id: str) -> Dict[str, Any]:
    if not book_ledger.get_project(project_id):
        raise HTTPException(status_code=404, detail="Book project not found")
    deleted = book_ledger.delete_source_document(project_id, doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Source document not found")
    return {
        "ok": True,
        "deleted": True,
        "coverage": book_ledger.get_source_coverage_status(project_id),
        "project": book_ledger.get_project(project_id),
    }


@router.get("/{project_id}/beats/{beat_index}/packet")
async def inspect_beat_packet(project_id: str, beat_index: int) -> Dict[str, Any]:
    packet = qwen_controller.build_beat_packet(project_id, beat_index)
    rendered = render_beat_packet_prompt(packet)
    return {
        "ok": True,
        "packet": packet.to_dict(),
        "prompt_chars": len(rendered),
        "prompt_preview": rendered[:3200],
    }
