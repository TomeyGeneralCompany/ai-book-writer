"""REST API for Author Style Profiles, Field-Scoped Style Guides, and Live Style Gate Evaluation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..book_ledger import book_ledger
from ..editorial_rails import PUBLIC_REFUSAL_MESSAGE, check_editorial_input
from ..genre_modules import DEFAULT_BOOK_CATEGORY, DEFAULT_GENRE_MODULE, get_module_catalog, resolve_genre_module
from ..lotus_context import decode_uploaded_source
from ..qwen_controller import qwen_controller
from ..style_profiles import (
    AuthorStyleProfile,
    DEFAULT_OWNER_PROFILE_ID,
    STYLE_SCOPE_MODES,
    StyleGuide,
    evaluate_author_style_gate,
    extract_author_style_from_works,
    render_style_directives_block,
    validate_style_scope,
)

router = APIRouter(prefix="/style", tags=["style"])


class UpsertStyleProfileRequest(BaseModel):
    id: str = Field(default="", max_length=80)
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=1200)
    voice_excerpt: str = Field(default="", max_length=3000)
    style_directives: str = Field(default="", max_length=4000)
    target_avg_sentence_words: float = Field(default=21.4, ge=6.0, le=50.0)
    min_avg_sentence_words: Optional[float] = Field(default=10.0, ge=5.0, le=45.0)
    max_avg_sentence_words: Optional[float] = Field(default=34.0, ge=10.0, le=60.0)
    min_sentence_cv: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    min_avg_paragraph_words: Optional[float] = Field(default=35.0, ge=10.0, le=300.0)
    max_avg_paragraph_words: Optional[float] = Field(default=320.0, ge=60.0, le=800.0)
    max_contractions_per_1k: Optional[float] = Field(default=4.0, ge=0.0, le=100.0)
    max_exclamations_per_1k: Optional[float] = Field(default=2.0, ge=0.0, le=100.0)
    forbidden_phrases: List[str] = Field(default_factory=list)
    preferred_terms: List[str] = Field(default_factory=list)
    structure_mode: str = Field(default="numbered_paragraphs", max_length=32)
    paragraph_number_format: str = Field(default="bracket", max_length=24)
    paragraph_start_index: int = Field(default=1, ge=0, le=1)
    activate: bool = False


class ExtractStyleProfileRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=1200)
    works_text: str = Field(default="", max_length=2_000_000)
    filename: str = Field(default="", max_length=180)
    content_b64: str = Field(default="", max_length=4_000_000)
    style_directives: str = Field(default="", max_length=4000)
    forbidden_phrases: List[str] = Field(default_factory=list)
    preferred_terms: List[str] = Field(default_factory=list)
    activate: bool = True


class UpsertStyleGuideRequest(BaseModel):
    id: str = Field(default="", max_length=80)
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=1200)
    enabled: bool = True
    scope_mode: str = Field(default="fields", max_length=24)
    applied_fields: List[str] = Field(default_factory=list)
    rules_text: str = Field(default="", max_length=12000)
    forbidden_phrases: List[str] = Field(default_factory=list)
    required_terms: List[str] = Field(default_factory=list)
    max_contractions_per_1k: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    max_exclamations_per_1k: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    min_avg_sentence_words: Optional[float] = Field(default=None, ge=5.0, le=45.0)
    max_avg_sentence_words: Optional[float] = Field(default=None, ge=10.0, le=60.0)
    min_sentence_cv: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    min_avg_paragraph_words: Optional[float] = Field(default=None, ge=10.0, le=300.0)
    max_avg_paragraph_words: Optional[float] = Field(default=None, ge=60.0, le=800.0)
    forbid_first_person: bool = False
    forbid_second_person: bool = False
    structure_mode: Optional[str] = Field(default=None, max_length=32)
    paragraph_number_format: Optional[str] = Field(default=None, max_length=24)
    priority: int = Field(default=10, ge=0, le=1000)


class UploadStyleGuideRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    filename: str = Field(..., min_length=1, max_length=180)
    content_b64: str = Field(..., min_length=1, max_length=4_000_000)
    description: str = Field(default="", max_length=1200)
    scope_mode: str = Field(default="fields", max_length=24)
    applied_fields: List[str] = Field(default_factory=list)
    forbidden_phrases: List[str] = Field(default_factory=list)
    required_terms: List[str] = Field(default_factory=list)
    forbid_first_person: bool = False
    forbid_second_person: bool = False
    priority: int = Field(default=10, ge=0, le=1000)


class EvaluateStyleRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=60000)
    book_category: str = Field(default=DEFAULT_BOOK_CATEGORY, max_length=40)
    genre_module: str = Field(default=DEFAULT_GENRE_MODULE, max_length=80)
    profile_id: Optional[str] = Field(default=None, max_length=80)
    is_narrative: bool = True


@router.get("/profiles")
async def get_style_profiles() -> Dict[str, Any]:
    cfg = qwen_controller.get_config()
    return {
        "ok": True,
        "default_owner_profile_id": DEFAULT_OWNER_PROFILE_ID,
        "active_style_profile_id": cfg.get("active_style_profile_id") or DEFAULT_OWNER_PROFILE_ID,
        "enforce_author_style_gate": bool(cfg.get("enforce_author_style_gate", True)),
        "profiles": book_ledger.list_style_profiles(),
    }


@router.post("/profiles")
async def save_style_profile(req: UpsertStyleProfileRequest) -> Dict[str, Any]:
    ed = check_editorial_input(req.name, req.description, req.voice_excerpt, req.style_directives)
    if not ed.passed:
        raise HTTPException(status_code=422, detail=ed.public_message or PUBLIC_REFUSAL_MESSAGE)
    prof = AuthorStyleProfile.from_dict(req.model_dump(exclude={"activate"}))
    try:
        saved = book_ledger.upsert_style_profile(prof)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if req.activate:
        qwen_controller.update_config({"active_style_profile_id": saved["id"]})
        saved["is_active"] = True
    return {"ok": True, "profile": saved}


@router.post("/profiles/extract")
async def extract_style_profile(req: ExtractStyleProfileRequest) -> Dict[str, Any]:
    combined = (req.works_text or "").strip()
    if req.content_b64:
        try:
            decoded = decode_uploaded_source(req.filename or "works.txt", req.content_b64)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        combined = f"{combined}\n\n{decoded}".strip() if combined else decoded

    ed = check_editorial_input(req.name, req.description, req.style_directives, combined[:4000])
    if not ed.passed:
        raise HTTPException(status_code=422, detail=ed.public_message or PUBLIC_REFUSAL_MESSAGE)
    try:
        prof = extract_author_style_from_works(
            profile_id="",
            name=req.name,
            works_text=combined,
            description=req.description,
            forbidden_phrases=req.forbidden_phrases,
            preferred_terms=req.preferred_terms,
            style_directives=req.style_directives,
        )
        saved = book_ledger.upsert_style_profile(prof)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if req.activate:
        qwen_controller.update_config({"active_style_profile_id": saved["id"]})
        saved["is_active"] = True
    return {"ok": True, "profile": saved}


@router.post("/profiles/{profile_id}/activate")
async def activate_style_profile(profile_id: str) -> Dict[str, Any]:
    prof = book_ledger.get_style_profile(profile_id)
    if not prof:
        raise HTTPException(status_code=404, detail="Author style profile not found")
    cfg = qwen_controller.update_config({"active_style_profile_id": prof.id})
    return {"ok": True, "active_style_profile_id": cfg["active_style_profile_id"], "profile": prof.to_dict()}


@router.delete("/profiles/{profile_id}")
async def remove_style_profile(profile_id: str) -> Dict[str, Any]:
    try:
        deleted = book_ledger.delete_style_profile(profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not deleted:
        raise HTTPException(status_code=404, detail="Author style profile not found")
    cfg = qwen_controller.get_config()
    return {"ok": True, "active_style_profile_id": cfg.get("active_style_profile_id", DEFAULT_OWNER_PROFILE_ID)}


@router.get("/guides")
async def get_style_guides() -> Dict[str, Any]:
    return {
        "ok": True,
        "scope_modes": list(STYLE_SCOPE_MODES),
        "guides": book_ledger.list_style_guides(),
        "fields": {
            "nonfiction": get_module_catalog()["nonfiction"],
            "fiction": get_module_catalog()["fiction"],
        },
    }


@router.post("/guides")
async def save_style_guide(req: UpsertStyleGuideRequest) -> Dict[str, Any]:
    ed = check_editorial_input(req.name, req.description, req.rules_text)
    if not ed.passed:
        raise HTTPException(status_code=422, detail=ed.public_message or PUBLIC_REFUSAL_MESSAGE)
    try:
        validate_style_scope(req.scope_mode, req.applied_fields)
        guide = StyleGuide.from_dict(req.model_dump())
        saved = book_ledger.upsert_style_guide(guide)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "guide": saved}


@router.post("/guides/upload")
async def upload_style_guide(req: UploadStyleGuideRequest) -> Dict[str, Any]:
    try:
        rules_text = decode_uploaded_source(req.filename, req.content_b64)
        validate_style_scope(req.scope_mode, req.applied_fields)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    ed = check_editorial_input(req.name, req.description, rules_text[:4000])
    if not ed.passed:
        raise HTTPException(status_code=422, detail=ed.public_message or PUBLIC_REFUSAL_MESSAGE)
    guide = StyleGuide.from_dict(
        {
            "name": req.name,
            "description": req.description or f"Uploaded from {req.filename}",
            "enabled": True,
            "scope_mode": req.scope_mode,
            "applied_fields": req.applied_fields,
            "rules_text": rules_text[:12000],
            "forbidden_phrases": req.forbidden_phrases,
            "required_terms": req.required_terms,
            "forbid_first_person": req.forbid_first_person,
            "forbid_second_person": req.forbid_second_person,
            "priority": req.priority,
        }
    )
    saved = book_ledger.upsert_style_guide(guide)
    return {"ok": True, "guide": saved}


@router.delete("/guides/{guide_id}")
async def remove_style_guide(guide_id: str) -> Dict[str, Any]:
    deleted = book_ledger.delete_style_guide(guide_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Style guide not found")
    return {"ok": True}


@router.post("/evaluate")
async def evaluate_style(req: EvaluateStyleRequest) -> Dict[str, Any]:
    try:
        mod = resolve_genre_module(req.book_category, req.genre_module, strict=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    profile = (
        book_ledger.get_style_profile(req.profile_id)
        if req.profile_id
        else book_ledger.get_active_style_profile(None)
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Author style profile not found")
    guides = book_ledger.get_matching_style_guides(mod.category, mod.id, enabled_only=True)
    res = evaluate_author_style_gate(
        req.text,
        profile=profile,
        matching_guides=guides,
        book_category=mod.category,
        genre_module_id=mod.id,
        is_narrative=req.is_narrative and mod.is_narrative_default,
    )
    preview_block = render_style_directives_block(
        profile=profile,
        matching_guides=guides,
        book_category=mod.category,
        genre_module_id=mod.id,
    )
    return {
        "ok": True,
        "field": {"category": mod.category, "id": mod.id, "label": mod.label},
        "result": res.to_dict(),
        "prompt_directives_preview": preview_block,
    }
