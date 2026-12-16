"""Deterministic Anti-LLM Style Gate, Word-Floor Linter & WALT Qwen3 Meta-Preamble Guard.

Runs synchronously in pure Python on EVERY generated beat BEFORE the controller allows
a pending draft to move from `pending_prose` into committed `prose`. Rejects any chunk
that slips in:
  1. Word count below the configured min_words floor (default 750; 700-1000 for beats, 500 for smoke tests)
  2. Em dashes (Unicode U+2014 '—', spaced en-dash ' – ', or ASCII '--' / '---' crutches)
  3. Discipline signposting ('from an economic perspective', 'through the lens of', etc.)
  4. Banned LLM filler openers ('In today's', 'It is worth noting', 'Delving into', etc.)
  5. Bullet or numbered list crutches inside narrative prose sections
  6. Recap / wrap-up endings on any non-final beat ('In conclusion', 'To summarize', etc.)
  7. Raw <think> / ChatML tags or WALT-style Qwen3 meta-preamble / rule-restatement leaks
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional

_WORD_RE = re.compile(r"\b[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*\b")

# 1. Em-dash / spaced en-dash / double-hyphen crutch
_EM_DASH_RE = re.compile(r"—|(?<=\s)–(?=\s)|(?<!-)---?(?!-)")

# 2. Discipline signposting clichés
_DISCIPLINE_SIGNPOST_RE = re.compile(
    r"\b(?:"
    r"from\s+(?:a|an)\s+[a-z-]+\s+(?:perspective|standpoint|lens|viewpoint|angle)"
    r"|through\s+the\s+(?:lens|prism|framework)\s+of"
    r"|in\s+(?:the\s+)?(?:realm|field|context|domain|sphere)\s+of\s+[a-z-]+"
    r"|(?:economically|sociologically|psychologically|philosophically|historically|politically)\s+speaking"
    r"|as\s+(?:we\s+)?(?:discussed|noted|explored|examined|saw)\s+(?:earlier|above|previously)"
    r"|in\s+this\s+(?:section|chapter|beat|passage),?\s+we\s+(?:will|shall|are\s+going\s+to)"
    r")\b",
    re.IGNORECASE,
)

# 3. Banned LLM filler openers (checked at start of text & start of every paragraph)
_FILLER_OPENER_RE = re.compile(
    r"^(?:"
    r"in\s+today['’]s\s+(?:world|society|era|age|landscape|fast-paced)"
    r"|in\s+an\s+era\s+(?:of|where)"
    r"|it\s+is\s+(?:worth\s+noting|important\s+to\s+note|crucial\s+to\s+understand|essential\s+to\s+recognize)\s+that"
    r"|needless\s+to\s+say"
    r"|delving\s+into|let['’]s\s+delve|to\s+delve\s+into"
    r"|at\s+its\s+core,|at\s+the\s+end\s+of\s+the\s+day,"
    r"|furthermore,|moreover,|additionally,|notably,|importantly,|ultimately,|interestingly,"
    r"|when\s+it\s+comes\s+to\b"
    r"|the\s+tapestry\s+of\b|a\s+rich\s+tapestry\b"
    r")",
    re.IGNORECASE,
)

# 4. Bullet / numbered list crutches inside narrative sections
_BULLET_LINE_RE = re.compile(r"^\s*(?:[-*•▪◦]|\d+[.)])\s+\S+", re.MULTILINE)

# 5. Recap / wrap-up endings forbidden on ALL non-final beats
_WRAPUP_ENDING_RE = re.compile(
    r"\b(?:"
    r"in\s+conclusion"
    r"|to\s+conclude"
    r"|to\s+summarize|in\s+summary|in\s+sum\b"
    r"|to\s+wrap\s+up|wrapping\s+up"
    r"|all\s+in\s+all"
    r"|in\s+the\s+final\s+analysis"
    r"|looking\s+back\s+on\s+everything"
    r"|looking\s+ahead,\s+.*?(?:next\s+chapter|future\s+would)"
    r"|as\s+we\s+have\s+seen\s+(?:throughout|in\s+this)"
    r"|this\s+(?:chapter|beat|scene|section)\s+(?:has\s+shown|demonstrates|illustrates|highlights)"
    r"|only\s+time\s+would\s+tell"
    r"|the\s+stage\s+was\s+(?:now\s+)?set\s+for"
    r"|a\s+new\s+chapter\s+was\s+(?:about\s+to\s+begin|beginning)"
    r"|little\s+did\s+(?:he|she|they)\s+know\s+what\s+(?:lay|awaited)\s+ahead"
    r")\b",
    re.IGNORECASE,
)

# 6. Raw reasoning tags & ChatML control tokens (ported from WALT qwen_controller.py)
_SPECIAL_MODEL_TAG_RE = re.compile(
    r"</?think\b[^>]*>|<\|/?(?:im_start|im_end|endoftext|think)\|>",
    re.IGNORECASE,
)
_META_TAG_RE = re.compile(
    r"<think\b|</think>|<\|im_start\|>|<\|im_end\|>|^\s*(?:sure[,!]|certainly[,!]|here\s+is\s+(?:the|your)\s+(?:beat|chapter|draft|essay))",
    re.IGNORECASE,
)

# 7. WALT-style Qwen3 chain-of-thought / rule-restatement meta-preamble guard
_META_PREAMBLE_STARTS = (
    "okay",
    "ok,",
    "ok.",
    "let's",
    "let me",
    "we are writing",
    "we are given",
    "the user wants",
    "the task is",
    "the paragraph must",
    "the beat must",
    "i need to",
    "i should",
    "i will",
    "first,",
    "to write",
    "here is",
    "here's",
    "sure,",
    "sure.",
    "certainly",
    "draft:",
    "paragraph:",
    "beat:",
)

_META_PREAMBLE_MARKERS = (
    "the user wants",
    "the paragraph must",
    "the beat must",
    "controller-selected",
    "from the controller",
    "aiming for about",
    "minimum word floor",
    "anti-llm style gate",
    "rolling state ledger",
    "verbatim prose anchor",
)


def strip_reasoning_tags(text: str, *, keep_after_unmatched_close: bool = True) -> str:
    """Remove paired <think>...</think> blocks, stray </think>/<think> tags, and ChatML tokens."""
    cleaned = re.sub(r"<think\b[^>]*>.*?</think>", "", str(text or ""), flags=re.DOTALL | re.IGNORECASE)
    if keep_after_unmatched_close:
        close_match = re.search(r"</think\b[^>]*>", cleaned, flags=re.IGNORECASE)
        if close_match:
            after = cleaned[close_match.end():].strip()
            if after:
                cleaned = after
    cleaned = re.sub(r"<think\b[^>]*>.*", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = _SPECIAL_MODEL_TAG_RE.sub("", cleaned)
    return cleaned.strip()


_SOFT_PREAMBLE_STARTS = (
    "okay",
    "ok,",
    "ok.",
    "let's",
    "let me",
    "i need to",
    "i should",
    "i will",
    "first,",
    "to write",
)
_HARD_PREAMBLE_STARTS = tuple(s for s in _META_PREAMBLE_STARTS if s not in _SOFT_PREAMBLE_STARTS)
_META_INSTRUCTION_NOUNS = (
    "beat",
    "chapter",
    "word",
    "prose",
    "prompt",
    "outline",
    "paragraph",
    "section",
    "style gate",
    "controller",
    "ledger",
)


def is_meta_preamble(text: str) -> bool:
    """Detect Qwen3 chain-of-thought or controller rule restatement leaked into output."""
    body = str(text or "").strip()
    if not body:
        return True
    first_para = body.split("\n\n", 1)[0].strip().lower()
    if any(first_para.startswith(prefix) for prefix in _HARD_PREAMBLE_STARTS):
        return True
    if any(first_para.startswith(prefix) for prefix in _SOFT_PREAMBLE_STARTS):
        if not first_para.startswith(('"', "'", "“", "‘")) and any(noun in first_para for noun in _META_INSTRUCTION_NOUNS):
            return True
    low = body.lower()
    if any(marker in low for marker in _META_PREAMBLE_MARKERS):
        return True
    return False


@dataclass
class StyleGateRules:
    """Configurable switches for the Deterministic Anti-LLM Style Gate."""

    min_words: int = 750
    max_words: int = 1200
    ban_em_dashes: bool = True
    ban_discipline_signposting: bool = True
    ban_filler_openers: bool = True
    ban_narrative_bullets: bool = True
    ban_nonfinal_wrapup: bool = True
    ban_meta_preamble: bool = True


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


def _pinpoint_repair_instruction(v: StyleViolation, *, words: int, min_words: int) -> str:
    """Build a concrete, snippet-targeted fix instruction for a single style violation."""
    snip = (v.snippet or "").strip()
    if v.code == "BELOW_WORD_FLOOR":
        shortfall = max(1, min_words - words)
        expand_by = max(40, shortfall + 25)
        return (
            f"You wrote {words} words, {shortfall} short of {min_words}; "
            f"expand the final paragraph by at least {expand_by} words."
        )
    if v.code == "EM_DASH_BANNED" and snip:
        return (
            f"Replace the em dash in \"{snip}\" with a comma, colon, or period "
            "(and replace any other em dashes in the draft)."
        )
    if v.code == "BANNED_FILLER_OPENER" and snip:
        return (
            f"Rewrite the banned filler opener in \"{snip}\" to start directly "
            "in-scene or with a concrete claim."
        )
    if v.code == "DISCIPLINE_SIGNPOSTING" and snip:
        return (
            f"Delete the signposting phrase \"{snip}\" and state the concrete point directly."
        )
    if v.code == "NONFINAL_WRAPUP_ENDING" and snip:
        return (
            f"Rewrite the wrap-up phrase \"{snip}\" near the end so the passage keeps "
            "forward momentum into the next beat."
        )
    if v.code == "BULLET_CRUTCH_IN_NARRATIVE" and snip:
        return (
            f"Convert the bullet/numbered line \"{snip}\" (and any other list lines) "
            "into continuous prose paragraphs."
        )
    if v.code == "QWEN_META_PREAMBLE" and snip:
        return (
            f"Delete the meta-preamble opening \"{snip}\" and begin directly inside the prose."
        )
    if v.code == "ASSISTANT_META_LEAK" and snip:
        return (
            f"Remove the raw meta/tag text \"{snip}\" completely and output clean prose only."
        )
    return f"{v.message} (snippet: \"{snip}\")" if snip else v.message


def lint_beat_prose(
    text: str,
    *,
    rules: Optional[StyleGateRules] = None,
    is_final_beat: bool = False,
    is_narrative: bool = True,
) -> StyleGateResult:
    """Deterministically lint a beat before committing it to the manuscript."""
    cfg = rules or StyleGateRules()
    body = (text or "").strip()
    words = count_words(body)
    violations: List[StyleViolation] = []

    # 0. Raw <think> / ChatML token leak
    m_meta = _META_TAG_RE.search(body)
    if m_meta:
        violations.append(
            StyleViolation(
                code="ASSISTANT_META_LEAK",
                message="Output contains raw <think>/ChatML tags or assistant meta-chatter preamble.",
                snippet=m_meta.group(0)[:80],
            )
        )

    # 0b. WALT-style Qwen3 rule-restatement / chain-of-thought preamble guard
    if cfg.ban_meta_preamble and is_meta_preamble(body):
        violations.append(
            StyleViolation(
                code="QWEN_META_PREAMBLE",
                message="Output leaks Qwen3 meta-preamble or restates controller instructions instead of writing direct prose.",
                snippet=body[:90],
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
                    message="Em dashes (—, spaced –, or --) are banned. Rewrite with commas, periods, colons, or parentheses.",
                    snippet=body[start:end].replace("\n", " "),
                )
            )

    # 3. Discipline signposting ban
    if cfg.ban_discipline_signposting:
        m_sig = _DISCIPLINE_SIGNPOST_RE.search(body)
        if m_sig:
            violations.append(
                StyleViolation(
                    code="DISCIPLINE_SIGNPOSTING",
                    message="Discipline signposting / meta-framing phrase detected; state the concrete point directly.",
                    snippet=m_sig.group(0)[:80],
                )
            )

    # 4. Banned LLM filler openers (checked on every paragraph)
    if cfg.ban_filler_openers:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", body) if p.strip()]
        for para in paragraphs:
            m_fill = _FILLER_OPENER_RE.search(para)
            if m_fill:
                violations.append(
                    StyleViolation(
                        code="BANNED_FILLER_OPENER",
                        message=f"Paragraph opens with banned LLM filler '{m_fill.group(0)}'. Start directly in-scene or with a concrete claim.",
                        snippet=para[:90],
                    )
                )
                break

    # 5. Bullet / numbered list crutches inside narrative sections
    if cfg.ban_narrative_bullets and is_narrative:
        bullets = _BULLET_LINE_RE.findall(body)
        if bullets:
            violations.append(
                StyleViolation(
                    code="BULLET_CRUTCH_IN_NARRATIVE",
                    message=f"Found {len(bullets)} bullet/numbered list line(s) in a narrative beat. Write continuous prose paragraphs only.",
                    snippet=bullets[0].strip()[:80],
                )
            )

    # 6. Strict NO WRAP-UP / recap ending rule on ALL non-final beats
    if cfg.ban_nonfinal_wrapup and not is_final_beat:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", body) if p.strip()]
        tail_window = "\n".join(paragraphs[-2:]) if paragraphs else body
        m_wrap = _WRAPUP_ENDING_RE.search(tail_window)
        if m_wrap:
            violations.append(
                StyleViolation(
                    code="NONFINAL_WRAPUP_ENDING",
                    message="Non-final beat contains a concluding summary or wrap-up cliché. Maintain forward momentum into the next beat.",
                    snippet=m_wrap.group(0)[:80],
                )
            )

    passed = len(violations) == 0
    repair_lines: List[str] = []
    if not passed:
        repair_lines.append("PREVIOUS DRAFT WAS REJECTED BY THE DETERMINISTIC REVIEW GATE. FIX EVERY VIOLATION:")
        for v in violations:
            repair_lines.append(f"- [{v.code}] {_pinpoint_repair_instruction(v, words=words, min_words=cfg.min_words)}")
        repair_lines.append(
            f"Ensure the finished passage has AT LEAST {cfg.min_words} words of continuous prose, "
            "zero em dashes, zero bullet lists, zero filler openers, zero discipline signposting, "
            "zero meta-preamble, and NO concluding summary or wrap-up."
        )

    return StyleGateResult(
        passed=passed,
        word_count=words,
        min_words=cfg.min_words,
        violations=violations,
        repair_instructions="\n".join(repair_lines),
    )


_ECHO_STOPWORDS = frozenset({
    "the", "and", "that", "this", "with", "from", "into", "unto", "upon",
    "have", "has", "had", "were", "was", "are", "been", "being", "will",
    "would", "could", "should", "shall", "might", "must", "can", "did",
    "does", "doing", "done", "for", "not", "but", "yet", "nor", "than",
    "then", "when", "where", "which", "who", "whom", "whose", "what",
    "why", "how", "there", "their", "theirs", "them", "they", "these",
    "those", "your", "yours", "ours", "his", "hers", "its", "her", "him",
    "she", "you", "one", "two", "some", "any", "all", "more", "most",
    "very", "just", "only", "also", "even", "still", "back", "over",
    "under", "through", "about", "after", "before", "between", "while",
    "because", "since", "until", "though", "although", "like", "such",
})

_SENTENCE_SPLIT_RE = re.compile(
    r"(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)(?<!\bProf)"
    r"(?:(?<=[.!?])|(?<=[.!?][\"”’')]))\s+(?=[A-Z“\"‘'(])"
)


def split_paragraphs_and_sentences(text: str) -> List[List[str]]:
    """Split prose into paragraphs, and each paragraph into sentences."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", (text or "").strip()) if p.strip()]
    result: List[List[str]] = []
    for para in paragraphs:
        collapsed = re.sub(r"\s+", " ", para).strip()
        sents = [s.strip() for s in _SENTENCE_SPLIT_RE.split(collapsed) if s.strip()]
        if sents:
            result.append(sents)
    return result


def reconstruct_paragraphs(paragraphs: List[List[str]]) -> str:
    """Reassemble paragraph/sentence lists back into clean double-newline prose."""
    return "\n\n".join(" ".join(s.strip() for s in para if s.strip()) for para in paragraphs if para)


def find_sentence_lexical_echoes(sentence: str) -> List[str]:
    """Detect awkward same-sentence content-word repetitions (e.g. 'pull ... pull')."""
    words = [w.lower().strip("’'-") for w in _WORD_RE.findall(sentence or "")]
    counts: Dict[str, int] = {}
    for w in words:
        if len(w) < 4 or w in _ECHO_STOPWORDS or w.isdigit():
            continue
        counts[w] = counts.get(w, 0) + 1
    return sorted(w for w, c in counts.items() if c >= 2)
