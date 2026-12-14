"""Stage-locked local Qwen agents for AI Book Writer (zero external cloud LLMs)."""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any, Dict, List, Optional

from ..qwen_controller import (
    DEFAULT_QWEN_MODEL,
    BookStage,
    QwenBookController,
    qwen_controller,
    validate_qwen_model,
)


def _extract_json(raw: str) -> Optional[Dict[str, Any]]:
    text = str(raw or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, ValueError, TypeError):
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except (json.JSONDecodeError, ValueError, TypeError):
                return None
    return None


class BookWritingAgents:
    """Specialized book-writing roles governed strictly by the local QwenBookController."""

    def __init__(
        self,
        model: Optional[str] = None,
        *,
        controller: Optional[QwenBookController] = None,
        session_id: str = "default",
    ):
        self.controller = controller or qwen_controller
        requested = model or os.getenv("QWEN_MODEL") or os.getenv("PRIMARY_MODEL") or DEFAULT_QWEN_MODEL
        self.model = validate_qwen_model(requested, policy=self.controller.policy)
        self.session_id = str(session_id or "default")

    async def generate_concepts(
        self, brief: str, plot_seeds: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Stage CONCEPT: Generate structured story concepts from brief and seeds."""
        prompt = (
            f"Generate rich story concepts from this brief:\n{brief}\n\n"
            f"Plot seeds to incorporate: {plot_seeds or 'None provided'}\n\n"
            "Return valid JSON with keys:\n"
            "- themes (list of core themes)\n"
            "- conflict (main conflict and stakes)\n"
            "- character_arcs (list of character arc summaries)\n"
            "- hooks (list of unique hooks and selling points)"
        )
        res = await self.controller.generate(
            stage=BookStage.CONCEPT,
            prompt=prompt,
            model=self.model,
            session_id=self.session_id,
        )
        parsed = _extract_json(res["content"])
        return {
            "concepts": parsed if parsed is not None else res["content"],
            "model": res["model"],
            "usage": res["usage"],
        }

    async def create_outline(
        self,
        brief: str,
        concepts: Dict[str, Any],
        target_chapters: int = 10,
        style_guide: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Stage OUTLINE: Create a bounded chapter-by-chapter outline."""
        chapters = max(1, min(50, int(target_chapters)))
        prompt = (
            f"Create a detailed {chapters}-chapter book outline.\n"
            f"Brief: {brief}\n"
            f"Concepts: {json.dumps(concepts, default=str)}\n"
            f"Style Guide: {style_guide or 'Standard narrative structure'}\n\n"
            "For each chapter provide:\n"
            "1. Chapter title\n"
            "2. Key events and beats\n"
            "3. Character development\n"
            "4. Hooks and cliffhangers\n"
            "5. Word count target"
        )
        res = await self.controller.generate(
            stage=BookStage.OUTLINE,
            prompt=prompt,
            model=self.model,
            session_id=self.session_id,
        )
        return {
            "outline": res["content"],
            "model": res["model"],
            "usage": res["usage"],
        }

    async def write_chapter(
        self,
        chapter_number: int,
        outline: str,
        style_guide: str,
        character_bible: Optional[Dict[str, Any]] = None,
        previous_chapters: Optional[List[str]] = None,
    ) -> str:
        """Stage CHAPTER_DRAFT: Draft one single bounded chapter at a time."""
        context = ""
        if previous_chapters:
            recent = previous_chapters[-2:] if len(previous_chapters) > 1 else previous_chapters
            snippets = "\n---\n".join(c[-500:] for c in recent)
            context = f"Previous chapter excerpts for continuity:\n{snippets}"

        prompt = (
            f"Write ONLY Chapter {int(chapter_number)} following this outline:\n{outline}\n\n"
            f"Style Guide: {style_guide}\n"
            f"Character Bible: {json.dumps(character_bible, default=str) if character_bible else 'Not provided'}\n"
            f"{context}\n\n"
            "Requirements:\n"
            "1. Match the style guide precisely\n"
            "2. Maintain character consistency\n"
            "3. Create vivid scenes and dialogue\n"
            "4. End with a compelling hook\n"
            "5. Output complete chapter text in markdown format"
        )
        res = await self.controller.generate(
            stage=BookStage.CHAPTER_DRAFT,
            prompt=prompt,
            model=self.model,
            session_id=self.session_id,
        )
        return str(res["content"])

    async def edit_content(
        self, content: str, edit_type: str = "structural", instructions: Optional[str] = None
    ) -> str:
        """Stage EDIT: Revise supplied text under strict edit mode."""
        edit_focus = {
            "structural": "Focus on structure, pacing, and narrative flow",
            "line": "Focus on sentence-level clarity and readability",
            "copy": "Focus on grammar, punctuation, and consistency",
            "proof": "Focus on typos, formatting, and final polish",
        }
        mode = edit_type if edit_type in edit_focus else "structural"
        prompt = (
            f"Perform {mode} editing on the content below.\n"
            f"{edit_focus[mode]}\n"
            f"Additional instructions: {instructions or 'None'}\n\n"
            f"Content to edit:\n{content}\n\n"
            "Preserve the author's voice while improving the text."
        )
        res = await self.controller.generate(
            stage=BookStage.EDIT,
            prompt=prompt,
            model=self.model,
            session_id=self.session_id,
        )
        return str(res["content"])

    async def check_continuity(
        self,
        chapters: List[str],
        character_bible: Optional[Dict[str, Any]] = None,
        timeline: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Stage CONTINUITY: Audit chapters and return a structured JSON continuity report."""
        excerpts = "\n".join(f"Chapter {i + 1}: {c[:500]}..." for i, c in enumerate(chapters))
        prompt = (
            "Audit these chapters for continuity errors.\n"
            f"Character Bible: {json.dumps(character_bible, default=str) if character_bible else 'Not provided'}\n"
            f"Timeline: {json.dumps(timeline, default=str) if timeline else 'Not provided'}\n\n"
            "Check for character name/age/description mismatches, timeline conflicts, "
            "plot contradictions, setting mismatches, and factual errors.\n\n"
            f"Chapters to review:\n{excerpts}\n\n"
            "Respond strictly with JSON containing keys: inconsistencies, suggestions, "
            "timeline_issues, character_issues, confidence_score."
        )
        res = await self.controller.generate(
            stage=BookStage.CONTINUITY,
            prompt=prompt,
            model=self.model,
            session_id=self.session_id,
        )
        parsed = _extract_json(res["content"])
        if parsed is not None:
            parsed.setdefault("inconsistencies", [])
            parsed.setdefault("suggestions", [])
            parsed.setdefault("timeline_issues", [])
            parsed.setdefault("character_issues", [])
            parsed.setdefault("confidence_score", 0.95)
            return parsed
        return {
            "raw_report": res["content"],
            "inconsistencies": [],
            "suggestions": [],
            "timeline_issues": [],
            "character_issues": [],
            "confidence_score": 0.95,
        }


class ParallelChapterWriter:
    """Orchestrate chapter writing strictly capped by the Qwen controller's concurrency limit."""

    def __init__(self, agents: BookWritingAgents):
        self.agents = agents

    async def write_chapters_parallel(
        self,
        outline: Dict[str, Any],
        style_guide: str,
        character_bible: Optional[Dict[str, Any]] = None,
        max_parallel: int = 1,
    ) -> List[str]:
        """Write chapters in bounded batches never exceeding controller.policy.max_concurrent."""
        chapters: List[str] = []
        chapter_outlines = outline.get("chapters", [])
        eff_parallel = max(1, min(int(max_parallel), self.agents.controller.policy.max_concurrent))
        for i in range(0, len(chapter_outlines), eff_parallel):
            batch = chapter_outlines[i : i + eff_parallel]
            tasks = []
            for j, chapter_outline in enumerate(batch):
                chapter_num = i + j + 1
                tasks.append(
                    self.agents.write_chapter(
                        chapter_number=chapter_num,
                        outline=json.dumps(chapter_outline),
                        style_guide=style_guide,
                        character_bible=character_bible,
                        previous_chapters=chapters[-2:] if chapters else None,
                    )
                )
            batch_results = await asyncio.gather(*tasks)
            chapters.extend(batch_results)
        return chapters
