"""Deterministic Anti-LLM Style Gate & Word-Floor Linter for Beat-Level Book Generation.

Runs synchronously in pure Python on EVERY generated beat BEFORE the controller allows
the beat to commit to the draft. Rejects any chunk that slips in:
  1. Word count below the configured min_words floor (default 700 words; range 700-1000)
  2. Em dashes (Unicode U+2014 '—', spaced en-dash ' – ', or ASCII '--' / '---' crutches)
  3. Discipline signposting ('from an economic perspective', 'through the lens of', etc.)
  4. Banned LLM filler openers ('In today's', 'It is worth noting', 'Delving into', etc.)
  5. Bullet or numbered list crutches inside narrative prose sections
  6. Recap / wrap-up endings on any non-final beat ('In conclusion', 'To summarize', etc.)
  7. Raw <think> tags or assistant preamble ('Sure, here is...', 'Certainly!')
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List


_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")

_EM_DASH_RE = re.compile(r"\u2014|\s\u2013\s|(?<!-)-{2,3}(?!-)")

_BULLET_LINE_RE = re.compile(r"^\s*(?:[-*•●▪▸]\s+|\d+[.)]\s+)", re.MULTILINE)

_META_CHATTER_RE = re.compile(
    r"(?:<think>|</think>|^\s*(?:sure[,!]|certainly[,!]|of course[,!]|here(?:'s| is)\s+(?:beat|chapter|the\s+next)))",
    re.IGNORECASE | re.MULTILINE,
)

DISCIPLINE_SIGNPOST_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bfrom\s+(?:an?|the)\s+(?:economic|historical|psychological|sociological|philosophical|political|anthropological|scientific|evolutionary|cultural|cognitive|biological|macroeconomic|institutional)\s+(?:perspective|standpoint|viewpoint|lens|angle|framework)\b",
        r"\b(?:economically|historically|psychologically|sociologically|philosophically|politically|anthropologically)\s+speaking\b",
        r"\bthrough\s+the\s+lens\s+of\b",
        r"\bin\s+the\s+realm\s+of\b",
        r"\bas\s+an?\s+interdisciplinary\b",
        r"\bin\s+this\s+(?:chapter|section|beat|essay|segment)\s+we\s+(?:will|shall|explore|examine|discuss|analyze)\b",
        r"\bas\s+(?:we\s+have\s+seen|discussed\s+(?:above|earlier|previously)|noted\s+(?:above|earlier))\b",
        r"\blet\s+us\s+now\s+(?:turn\s+to|examine|explore|consider)\b",
        r"\bmoving\s+forward,\s+we\b",
    )
)

BANNED_FILLER_OPENERS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"^in\s+today['’]s\b",
        r"^in\s+an\s+era\s+(?:of|where)\b",
        r"^in\s+a\s+world\s+(?:where|of)\b",
        r"^it\s+is\s+(?:worth|important|essential|crucial|interesting)\s+(?:noting|to\s+note)\b",
        r"^it['’]s\s+(?:worth|important|crucial)\s+(?:noting|to\s+note)\b",
        r"^(?:let['’]s\s+)?delv(?:e|ing)\s+into\b",
        r"^(?:notably|interestingly|importantly|crucially|ultimately|furthermore|moreover|additionally|indeed|remarkably|significantly),\s",
        r"^needless\s+to\s+say\b",
        r"^at\s+its\s+core,\b",
        r"^when\s+it\s+comes\s+to\b",
        r"^picture\s+this:",
        r"^imagine\s+a\s+world\b",
        r"^throughout\s+(?:human\s+)?history,\b",
    )
)

NONFINAL_WRAPUP_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bin\s+conclusion\b",
        r"\bto\s+(?:summarize|sum\s+up|conclude|wrap\s+up)\b",
        r"\bin\s+(?:summary|closing|short|the\s+end)\b",
        r"\ball\s+in\s+all\b",
        r"\bas\s+we\s+(?:can\s+see|have\s+seen)\b",
        r"\b(?:ultimately|clearly|thus|therefore),?\s+(?:this|these|it)\s+(?:shows|demonstrates|proves|illustrates|highlights|underscores)\b",
        r"\bwith\s+(?:that|all\s+of\s+this)\s+in\s+mind\b",
        r"\btaking\s+all\s+of\s+this\s+into\s+account\b",
        r"\bonly\s+time\s+(?:will|would)\s+tell\b",
        r"\band\s+so\s+(?:begins|began|the\s+journey)\b",
        r"\blittle\s+did\s+(?:he|she|they)\s+know\b",
        r"\bthe\s+stage\s+(?:was|is|had\s+been)\s+set\b",
        r"\blooking\s+ahead\b",
        r"\bwhat\s+happens\s+next\s+will\b",
    )
)


@dataclass
class StyleGateRules:
    """Configurable switches for the Deterministic Anti-LLM Style Gate."""

    min_words: int = 700
    max_words: int = 1200
    ban_em_dashes: bool = True
    ban_discipline_signposting: bool = True
    ban_filler_openers: bool = True
    ban_narrative_bullets: bool = True
    ban_nonfinal_wrapup: bool = True


@dataclass
class StyleViolation:
    code: str
    message: str
    snippet: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {"code": self.code, "message": self.message, "snippet": self.snippet}


@dataclass
class StyleGateResult:
    passed: bool
    word_count: int
    min_words: int
    violations: List[StyleViolation] = field(default_factory=list)
    repair_instructions: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "word_count": self.word_count,
            "min_words": self.min_words,
            "violation_count": len(self.violations),
            "violations": [v.to_dict() for v in self.violations],
            "repair_instructions": self.repair_instructions,
        }


def count_words(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def lint_beat_prose(
    text: str,
    *,
    rules: StyleGateRules | None = None,
    is_final_beat: bool = False,
    is_narrative: bool = True,
) -> StyleGateResult:
    """Run all deterministic Anti-LLM Style Gate & Word-Floor checks on a candidate beat."""
    cfg = rules or StyleGateRules()
    body = str(text or "").strip()
    words = count_words(body)
    violations: List[StyleViolation] = []

    # 0. Raw <think> / assistant preamble leak
    m_meta = _META_CHATTER_RE.search(body)
    if m_meta:
        violations.append(
            StyleViolation(
                code="ASSISTANT_META_LEAK",
                message="Output contains raw <think> tags or assistant meta-chatter preamble.",
                snippet=m_meta.group(0)[:80],
            )
        )

    # 1. Word-count floor
    if words < cfg.min_words:
        violations.append(
            StyleViolation(
                code="BELOW_WORD_FLOOR",
                message=f"Beat has {words} words, below required minimum floor of {cfg.min_words} words.",
                snippet=f"{words}/{cfg.min_words} words",
            )
        )

    # 2. Em-dash ban
    if cfg.ban_em_dashes:
        m_em = _EM_DASH_RE.search(body)
        if m_em:
            start = max(0, m_em.start() - 25)
            end = min(len(body), m_em.end() + 25)
            violations.append(
                StyleViolation(
                    code="EM_DASH_BANNED",
                    message="Em dashes ('—', ' – ', or '--') are banned. Use commas, periods, colons, or parentheses.",
                    snippet=body[start:end].replace("\n", " "),
                )
            )

    # 3. Discipline signposting ban
    if cfg.ban_discipline_signposting:
        for pat in DISCIPLINE_SIGNPOST_PATTERNS:
            m_sig = pat.search(body)
            if m_sig:
                violations.append(
                    StyleViolation(
                        code="DISCIPLINE_SIGNPOSTING",
                        message=f"Banned discipline/meta signposting detected: '{m_sig.group(0)}'.",
                        snippet=m_sig.group(0)[:80],
                    )
                )
                break

    # 4. Banned filler openers (check opening of every paragraph)
    if cfg.ban_filler_openers:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        for para in paragraphs:
            # Ignore pure markdown heading lines
            if para.startswith("#"):
                continue
            for pat in BANNED_FILLER_OPENERS:
                m_open = pat.search(para)
                if m_open:
                    violations.append(
                        StyleViolation(
                            code="BANNED_FILLER_OPENER",
                            message=f"Paragraph opens with banned LLM filler phrase: '{m_open.group(0)}'.",
                            snippet=para[:90],
                        )
                    )
                    break
            if any(v.code == "BANNED_FILLER_OPENER" for v in violations):
                break

    # 5. Bullet / numbered list crutches inside narrative sections
    if cfg.ban_narrative_bullets and is_narrative:
        m_bul = _BULLET_LINE_RE.search(body)
        if m_bul:
            line_end = body.find("\n", m_bul.start())
            snippet = body[m_bul.start() : (line_end if line_end != -1 else m_bul.start() + 80)].strip()
            violations.append(
                StyleViolation(
                    code="BULLET_CRUTCH_IN_NARRATIVE",
                    message="Bullet points or numbered lists are banned in narrative prose beats. Write continuous paragraphs.",
                    snippet=snippet[:80],
                )
            )

    # 6. Strict "no wrap-up" / recap ending ban on ALL non-final beats
    if cfg.ban_nonfinal_wrapup and not is_final_beat:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        tail_block = "\n".join(paragraphs[-2:]) if len(paragraphs) >= 2 else body[-600:]
        for pat in NONFINAL_WRAPUP_PATTERNS:
            m_wrap = pat.search(tail_block)
            if m_wrap:
                violations.append(
                    StyleViolation(
                        code="NONFINAL_WRAPUP_ENDING",
                        message=(
                            f"Non-final beat ended with banned recap/wrap-up phrase '{m_wrap.group(0)}'. "
                            "Stay inside the ongoing action/argument and leave momentum open for the next beat."
                        ),
                        snippet=m_wrap.group(0)[:80],
                    )
                )
                break

    passed = len(violations) == 0
    repair_lines = []
    if not passed:
        repair_lines.append("PREVIOUS DRAFT WAS REJECTED BY THE DETERMINISTIC STYLE GATE. FIX EVERY VIOLATION:")
        for v in violations:
            repair_lines.append(f"- [{v.code}] {v.message}")
        repair_lines.append(
            f"Rewrite the entire beat cleanly with AT LEAST {cfg.min_words} words of continuous prose, "
            "zero em dashes, zero bullet lists, zero filler openers, zero discipline signposting, "
            "and NO concluding summary or wrap-up."
        )

    return StyleGateResult(
        passed=passed,
        word_count=words,
        min_words=cfg.min_words,
        violations=violations,
        repair_instructions="\n".join(repair_lines),
    )
