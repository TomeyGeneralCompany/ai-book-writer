"""LOTUS-Parity Controller-Owned Context, Source Coverage, Bounded Evidence Archive & Grounding Gate.

Direct Python port of Tomey General Company's LOTUS mechanisms:
  1. ControllerSourceCoverage  — Frozen multi-document SHA-256 index + exact offset range tracking
  2. BoundedEvidenceArchive    — SHA-256-verified evidence records with strict character/record budgets
  3. BeatContextPacket         — Frozen per-beat context packet so Qwen never holds the book in active memory
  4. Nonfiction Grounding Gate — Deterministic verification of direct quotes & factual figures against evidence
  5. Book Sizing Calculator    — Auto-computes beat count and per-beat word floors from Total Target Word Count
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .genre_modules import GenreModule, format_module_constraints_prompt

RESEARCH_MODES: Tuple[str, ...] = (
    "source_locked",      # Strict nonfiction: requires verified source dossier; rejects ungrounded quotes/figures
    "assisted_research",  # Nonfiction/historical: uses dossier + verifies direct quotes & ledger canon
    "creative_fiction",   # Fiction: canon & timeline locked via ledger; creative invention permitted
)

_STOPWORDS = frozenset({
    "the", "and", "for", "that", "with", "this", "from", "into", "their", "there", "where",
    "which", "while", "about", "after", "before", "under", "over", "between", "through",
    "have", "has", "had", "been", "were", "was", "are", "not", "but", "they", "them",
    "then", "than", "when", "what", "who", "how", "why", "will", "would", "could", "should",
    "also", "more", "most", "some", "such", "only", "very", "just", "each", "other", "both",
    "beat", "chapter", "scene", "section", "part", "book", "write", "draft",
})


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


_QUOTE_TRANSLATE = str.maketrans({
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u201f": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u201b": "'",
    "\u00a0": " ",
    "\u2009": " ",
    "\u200a": " ",
    "\u202f": " ",
})


def _norm_quote_text(text: str) -> str:
    """Normalize smart quotes and whitespace runs for resilient quote matching."""
    translated = (text or "").translate(_QUOTE_TRANSLATE)
    return re.sub(r"\s+", " ", translated).strip()


def locate_verbatim_quote(chunk_text: str, quote: str) -> Optional[Tuple[int, int, str]]:
    """Locate quote inside chunk_text (exact match first, then whitespace/smart-quote normalized span).

    Always returns (start_char, end_char, exact_original_substring_from_chunk) so stored evidence
    remains a byte-for-byte slice of the frozen source document while tolerating LLM whitespace
    and smart-quote normalization.
    """
    if not chunk_text or not quote:
        return None
    raw_q = quote.strip()
    if not raw_q:
        return None
    # 1. Fast path: exact substring match
    idx = chunk_text.find(raw_q)
    if idx != -1:
        return idx, idx + len(raw_q), raw_q

    # 2. Normalized span match (smart quotes + collapsed whitespace) with exact index back-mapping
    norm_q = _norm_quote_text(raw_q)
    if len(norm_q) < 4:
        return None

    norm_chars: List[str] = []
    span_starts: List[int] = []
    span_ends: List[int] = []
    in_ws = False
    for pos, ch in enumerate(chunk_text):
        mapped = ch.translate(_QUOTE_TRANSLATE)
        if mapped.isspace():
            if not norm_chars:
                continue
            if not in_ws:
                norm_chars.append(" ")
                span_starts.append(pos)
                span_ends.append(pos + 1)
                in_ws = True
            else:
                span_ends[-1] = pos + 1
        else:
            norm_chars.append(mapped)
            span_starts.append(pos)
            span_ends.append(pos + 1)
            in_ws = False

    if norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        span_starts.pop()
        span_ends.pop()

    norm_chunk = "".join(norm_chars)
    pos_norm = norm_chunk.find(norm_q)
    if pos_norm == -1:
        return None
    orig_start = span_starts[pos_norm]
    orig_end = span_ends[pos_norm + len(norm_q) - 1]
    return orig_start, orig_end, chunk_text[orig_start:orig_end]


def extract_keywords(text: str, *, max_terms: int = 24) -> List[str]:
    """Extract normalized lowercase content tokens for deterministic beat-scoped retrieval."""
    tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_-]{2,}", (text or "").lower())
    seen: List[str] = []
    seen_set = set()
    for tok in tokens:
        if tok in _STOPWORDS or tok in seen_set:
            continue
        seen.append(tok)
        seen_set.add(tok)
        if len(seen) >= max_terms:
            break
    return seen


def compute_book_sizing(
    total_target_words: int,
    mod: GenreModule,
) -> Tuple[int, int, int, int]:
    """Compute (clamped_total_words, target_beats, min_words, target_words) from Total Target Book Word Count."""
    total = max(2000, min(250_000, int(total_target_words or 150_000)))
    base_target = max(120, min(1000, int(mod.default_target_words)))
    base_min = max(100, min(base_target, int(mod.default_min_words)))

    # Pick ideal beat count clamped to [8, 300]
    raw_beats = round(total / max(150, base_target))
    beats = max(8, min(300, raw_beats))

    # Recompute exact per-beat target & floor so beats * avg_words ~= total_target_words
    per_beat_target = max(120, min(1150, round(total / beats)))
    per_beat_min = max(100, min(1000, int(round(per_beat_target * 0.86))))
    if per_beat_target < per_beat_min:
        per_beat_target = per_beat_min
    return total, beats, per_beat_min, per_beat_target


def default_research_mode_for_module(mod: GenreModule) -> str:
    if mod.category == "fiction":
        return "creative_fiction"
    return "assisted_research"


def normalize_research_mode(mode: Optional[str], mod: GenreModule) -> str:
    m = (mode or "").strip().lower()
    if not m:
        return default_research_mode_for_module(mod)
    if m not in RESEARCH_MODES:
        raise ValueError(f"Unknown research_mode '{mode}'. Allowed: {', '.join(RESEARCH_MODES)}")
    return m


# ----------------------------------------------------------------------
# 1. LOTUS ControllerSourceCoverage Helpers
# ----------------------------------------------------------------------

def merge_ranges(ranges: Sequence[Sequence[int]]) -> List[List[int]]:
    cleaned: List[Tuple[int, int]] = []
    for pair in ranges:
        if len(pair) >= 2:
            a, b = int(pair[0]), int(pair[1])
            if b >= a >= 0:
                cleaned.append((a, b))
    if not cleaned:
        return []
    cleaned.sort(key=lambda x: (x[0], x[1]))
    merged: List[List[int]] = [[cleaned[0][0], cleaned[0][1]]]
    for a, b in cleaned[1:]:
        if a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def first_unread_offset(char_count: int, ranges: Sequence[Sequence[int]]) -> int:
    """LOTUS ControllerSourceCoverage.firstUnreadOffset: survives model context compaction."""
    if char_count <= 0:
        return 0
    cursor = 0
    for a, b in merge_ranges(ranges):
        if a > cursor:
            break
        cursor = max(cursor, b)
    return min(char_count, cursor)


def is_document_complete(char_count: int, ranges: Sequence[Sequence[int]]) -> bool:
    if char_count <= 0:
        return bool(ranges)
    return first_unread_offset(char_count, ranges) >= char_count


def covered_char_count(char_count: int, ranges: Sequence[Sequence[int]]) -> int:
    if char_count <= 0:
        return 0
    total = 0
    for a, b in merge_ranges(ranges):
        total += max(0, min(char_count, b) - max(0, a))
    return min(char_count, total)


def decode_uploaded_source(filename: str, content_b64: str) -> str:
    """Decode an uploaded .txt/.md/.csv/.json/.html or text-extractable .pdf without external deps."""
    raw = base64.b64decode(content_b64.encode("ascii"), validate=False)
    if len(raw) > 8_000_000:
        raise ValueError("Uploaded file exceeds 8 MB limit.")
    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        # Try optional pypdf if installed; otherwise extract printable literal strings cleanly
        try:
            import io
            from pypdf import PdfReader  # type: ignore
            reader = PdfReader(io.BytesIO(raw))
            extracted = "\n\n".join((page.extract_text() or "").strip() for page in reader.pages).strip()
            if extracted:
                return extracted
        except Exception:
            pass
        # Lightweight stdlib PDF text literal fallback for uncompressed text streams
        text_chunks = re.findall(rb"\(([^()\\]{4,400})\)", raw)
        decoded = " ".join(c.decode("latin-1", "ignore") for c in text_chunks)
        cleaned = re.sub(r"\s+", " ", decoded).strip()
        if len(cleaned) >= 40:
            return cleaned
        raise ValueError(
            "This PDF is compressed or scanned. Install 'pypdf' (pip install pypdf) or export it as .txt / .md."
        )
    return raw.decode("utf-8", errors="replace").strip()


# ----------------------------------------------------------------------
# 2. LOTUS Evidence Record SHA-256 Digest & Scoring
# ----------------------------------------------------------------------

def compute_evidence_id(
    *,
    doc_sha256: str,
    start_offset: int,
    end_offset: int,
    category: str,
    claim_summary: str,
    verbatim_quote: str,
) -> str:
    payload = json.dumps(
        {
            "doc_sha256": doc_sha256,
            "start_offset": int(start_offset),
            "end_offset": int(end_offset),
            "category": category.strip().lower(),
            "claim_summary": claim_summary.strip(),
            "verbatim_quote": verbatim_quote.strip(),
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return sha256_text(payload)


def score_relevance(query_tokens: Sequence[str], candidate_text: str) -> int:
    if not query_tokens or not candidate_text:
        return 0
    hay = candidate_text.lower()
    score = 0
    for tok in query_tokens:
        if tok in hay:
            score += 2 if len(tok) >= 6 else 1
    return score


# ----------------------------------------------------------------------
# 3. LOTUS Frozen BeatContextPacket (ControllerReportPacket Equivalent)
# ----------------------------------------------------------------------

_CHARS_PER_TOKEN_SAFE = 3.2


def _estimate_tokens(chars: int) -> int:
    return max(1, int((max(0, chars) + _CHARS_PER_TOKEN_SAFE - 1) // _CHARS_PER_TOKEN_SAFE))


def _trim_lines_to_budget(text: str, max_chars: int) -> str:
    clean = (text or "").strip()
    if max_chars <= 0 or not clean:
        return ""
    if len(clean) <= max_chars:
        return clean
    out: List[str] = []
    used = 0
    for line in clean.splitlines():
        add = len(line) + (1 if out else 0)
        if used + add > max_chars:
            if not out:
                out.append(line[:max_chars].rstrip())
            break
        out.append(line)
        used += add
    return "\n".join(out).strip()


def _trim_prose_anchor_left(prose_anchor: str, max_chars: int) -> Tuple[str, int]:
    """Keep the most recent verbatim suffix of prose_anchor fitting within max_chars."""
    clean = (prose_anchor or "").strip()
    if not clean or max_chars <= 0:
        return "", 0
    if len(clean) <= max_chars:
        return clean, len(re.findall(r"\b[\w'-]+\b", clean))
    tail = clean[-max_chars:]
    # Advance to first clean whitespace/word boundary so we never start mid-word
    m = re.search(r"\s+", tail)
    if m and m.end() < len(tail) - 20:
        tail = tail[m.end():].lstrip()
    wc = len(re.findall(r"\b[\w'-]+\b", tail))
    return tail, wc


@dataclass(frozen=True)
class BeatContextPacket:
    packet_sha256: str
    project_id: str
    book_title: str
    book_category: str
    genre_module_id: str
    genre_module_label: str
    research_mode: str
    total_target_words: int
    beat_index: int
    total_beats: int
    chapter_number: int
    beat_title: str
    beat_objective: str
    min_words: int
    target_words: int
    is_final: bool
    is_narrative: bool
    module_constraints_text: str
    style_guide: str
    voice_sample: str
    chapter_arc_summary: str
    scoped_ledger_text: str
    bounded_evidence_text: str
    evidence_ids: Tuple[str, ...]
    prose_anchor: str
    prose_anchor_words: int
    opening_brief: str
    estimated_prompt_tokens: int = 0
    num_ctx_budget: int = 8192

    def to_dict(self) -> Dict[str, Any]:
        return {
            "packet_sha256": self.packet_sha256,
            "project_id": self.project_id,
            "book_title": self.book_title,
            "book_category": self.book_category,
            "genre_module_id": self.genre_module_id,
            "genre_module_label": self.genre_module_label,
            "research_mode": self.research_mode,
            "total_target_words": self.total_target_words,
            "beat_index": self.beat_index,
            "total_beats": self.total_beats,
            "chapter_number": self.chapter_number,
            "beat_title": self.beat_title,
            "beat_objective": self.beat_objective,
            "min_words": self.min_words,
            "target_words": self.target_words,
            "is_final": self.is_final,
            "is_narrative": self.is_narrative,
            "evidence_count": len(self.evidence_ids),
            "evidence_ids": list(self.evidence_ids),
            "prose_anchor_words": self.prose_anchor_words,
            "scoped_ledger_chars": len(self.scoped_ledger_text),
            "bounded_evidence_chars": len(self.bounded_evidence_text),
            "estimated_prompt_tokens": self.estimated_prompt_tokens,
            "num_ctx_budget": self.num_ctx_budget,
            "chapter_arc_summary": self.chapter_arc_summary,
            "scoped_ledger_preview": self.scoped_ledger_text[:1800],
            "bounded_evidence_preview": self.bounded_evidence_text[:1800],
        }


def build_beat_context_packet(
    *,
    proj: Dict[str, Any],
    beat: Dict[str, Any],
    mod: GenreModule,
    min_words: int,
    target_words: int,
    is_narrative: bool,
    voice_sample: str,
    style_guide_override: Optional[str] = None,
    chapter_arc_summary: str,
    scoped_ledger_text: str,
    evidence_records: Sequence[Dict[str, Any]],
    prose_anchor: str,
    prose_anchor_words: int,
    max_evidence_chars: int = 7500,
    num_ctx: int = 8192,
    output_tokens_reserve: int = 2400,
    system_chars_reserve: int = 1600,
    repair_chars_reserve: int = 1000,
) -> BeatContextPacket:
    """Assemble an immutable, strictly num_ctx-budgeted LOTUS-style context packet for a single beat."""
    module_block = format_module_constraints_prompt(mod)
    research_mode = str(proj.get("research_mode") or default_research_mode_for_module(mod))
    style_guide = str(style_guide_override if style_guide_override is not None else (proj.get("style_guide") or "Grounded, lucid, human-cadenced prose."))
    opening_brief = str(proj.get("brief") or "")

    # Compute strict char budget so system + prompt + repair + output_tokens_reserve NEVER overflows num_ctx.
    eff_num_ctx = max(2048, int(num_ctx or 8192))
    eff_out_reserve = max(512, min(eff_num_ctx // 2, int(output_tokens_reserve or 2400)))
    input_token_budget = max(1024, eff_num_ctx - eff_out_reserve - 256)
    max_user_prompt_chars = max(
        2400,
        int(input_token_budget * _CHARS_PER_TOKEN_SAFE) - int(system_chars_reserve) - int(repair_chars_reserve),
    )

    fixed_overhead = (
        len(str(proj["title"]))
        + len(module_block)
        + len(style_guide)
        + len(str(beat["title"]))
        + len(str(beat["objective"]))
        + 1200  # directives, section headers, beat metadata
    )
    variable_budget = max(1400, max_user_prompt_chars - fixed_overhead)

    # Allocate variable_budget across sections without overflowing Ollama num_ctx.
    arc_cap = min(1600, max(350, int(variable_budget * 0.11)))
    voice_cap = min(1500, max(300, int(variable_budget * 0.09)))
    ledger_cap = min(6500, max(600, int(variable_budget * 0.25)))
    ev_cap = min(max_evidence_chars, max(600, int(variable_budget * 0.27)))

    bounded_arc = _trim_lines_to_budget(chapter_arc_summary, arc_cap)
    bounded_voice = (voice_sample or "").strip()[:voice_cap]
    bounded_ledger = _trim_lines_to_budget(scoped_ledger_text, ledger_cap)

    ev_lines: List[str] = []
    ev_ids: List[str] = []
    chars_used = 0
    for rec in evidence_records:
        eid = str(rec.get("evidence_id") or "")
        doc_name = str(rec.get("doc_filename") or "source")
        cat = str(rec.get("category") or "source_fact")
        claim = str(rec.get("claim_summary") or "").strip()
        quote = str(rec.get("verbatim_quote") or "").strip()
        line = f"- [{eid[:12]} | {doc_name} | {cat}] {claim}"
        if quote:
            line += f' | VERBATIM: "{quote}"'
        if chars_used + len(line) + 1 > ev_cap and ev_lines:
            break
        if len(line) > ev_cap and not ev_lines:
            line = line[:ev_cap].rstrip()
        ev_lines.append(line)
        ev_ids.append(eid)
        chars_used += len(line) + 1

    bounded_ev_text = "\n".join(ev_lines) if ev_lines else "(No archived source evidence records yet.)"

    # Give all remaining variable budget to the verbatim prose anchor (keeps most recent words)
    used_so_far = len(bounded_arc) + len(bounded_voice) + len(bounded_ledger) + len(bounded_ev_text)
    anchor_cap = max(800, variable_budget - used_so_far)
    bounded_anchor, bounded_anchor_wc = _trim_prose_anchor_left(prose_anchor, anchor_cap)
    if not bounded_anchor and prose_anchor:
        bounded_anchor_wc = 0
    elif bounded_anchor and bounded_anchor == (prose_anchor or "").strip() and prose_anchor_words:
        bounded_anchor_wc = int(prose_anchor_words)

    bounded_brief = opening_brief[: max(400, anchor_cap)] if not bounded_anchor else opening_brief[:600]

    canonical = json.dumps(
        {
            "project_id": proj["id"],
            "beat_index": int(beat["beat_index"]),
            "genre_module": mod.id,
            "research_mode": research_mode,
            "min_words": int(min_words),
            "target_words": int(target_words),
            "scoped_ledger": bounded_ledger,
            "evidence_ids": ev_ids,
            "chapter_arc": bounded_arc,
            "anchor_sha": sha256_text(bounded_anchor),
        },
        sort_keys=True,
    )
    pkt_sha = sha256_text(canonical)

    pkt = BeatContextPacket(
        packet_sha256=pkt_sha,
        project_id=str(proj["id"]),
        book_title=str(proj["title"]),
        book_category=mod.category,
        genre_module_id=mod.id,
        genre_module_label=mod.label,
        research_mode=research_mode,
        total_target_words=int(proj.get("total_target_words") or (int(proj.get("target_beats") or 180) * int(target_words))),
        beat_index=int(beat["beat_index"]),
        total_beats=int(proj.get("target_beats") or 180),
        chapter_number=int(beat["chapter_number"]),
        beat_title=str(beat["title"]),
        beat_objective=str(beat["objective"]),
        min_words=int(min_words),
        target_words=int(target_words),
        is_final=bool(beat["is_final"]),
        is_narrative=bool(is_narrative),
        module_constraints_text=module_block,
        style_guide=style_guide,
        voice_sample=bounded_voice,
        chapter_arc_summary=bounded_arc,
        scoped_ledger_text=bounded_ledger,
        bounded_evidence_text=bounded_ev_text,
        evidence_ids=tuple(ev_ids),
        prose_anchor=bounded_anchor,
        prose_anchor_words=int(bounded_anchor_wc),
        opening_brief=bounded_brief,
        estimated_prompt_tokens=0,
        num_ctx_budget=eff_num_ctx,
    )
    rendered_len = len(render_beat_packet_prompt(pkt))
    est_tokens = _estimate_tokens(rendered_len + int(system_chars_reserve))
    return BeatContextPacket(
        **{**pkt.__dict__, "estimated_prompt_tokens": est_tokens}
    )


def render_beat_packet_prompt(packet: BeatContextPacket, *, repair_block: str = "") -> str:
    """Render the exact bounded prompt from a frozen BeatContextPacket."""
    wrapup_directive = (
        "THIS IS THE FINAL BEAT OF THE ENTIRE BOOK: you may deliver an earned conclusion."
        if packet.is_final
        else (
            "STRICT NO WRAP-UP RULE (NON-FINAL BEAT): DO NOT conclude, summarize, recap, or tie up the chapter. "
            "End mid-momentum on a concrete action, detail, or unresolved shift that flows directly into the next beat."
        )
    )
    grounding_directive = ""
    if packet.research_mode == "source_locked":
        grounding_directive = (
            "SOURCE-LOCKED ANTI-HALLUCINATION MANDATE: Every direct quote, historical year, statistic, and named citation "
            "MUST come directly from the SHA-256 VERIFIED EVIDENCE ARCHIVE or LOCKED ROLLING STATE LEDGER below. "
            "NEVER invent quotes, studies, percentages, or statistics not present in the verified dossier."
        )
    elif packet.research_mode == "assisted_research" and packet.book_category == "nonfiction":
        grounding_directive = (
            "NONFICTION ACCURACY MANDATE: Never fabricate direct quotations or invent study citations. "
            "When a verified evidence archive is attached below, any direct quote must match it verbatim."
        )

    parts = [
        f"BOOK TITLE: {packet.book_title} (Target Book Length: ~{packet.total_target_words:,} words | Packet SHA256: {packet.packet_sha256[:12]})",
        packet.module_constraints_text,
        f"STYLE GUIDE: {packet.style_guide}",
        f"BEAT {packet.beat_index} OF {packet.total_beats} (Chapter {packet.chapter_number}): {packet.beat_title}",
        f"BEAT OBJECTIVE: {packet.beat_objective}",
        f"WORD FLOOR: Write AT LEAST {packet.min_words} words (target {packet.min_words}-{packet.target_words} words) of sustained writing.",
        wrapup_directive,
    ]
    if grounding_directive:
        parts.append(grounding_directive)
    if packet.chapter_arc_summary:
        parts.append(f"CONTROLLER CHAPTER ARC TRACKER:\n{packet.chapter_arc_summary}")
    parts.append(f"SCOPED LOCKED ROLLING STATE LEDGER (IMMUTABLE CANON — DO NOT CONTRADICT):\n{packet.scoped_ledger_text}")
    if packet.evidence_ids:
        parts.append(f"SHA-256 VERIFIED EVIDENCE ARCHIVE (BOUNDED TO CURRENT BEAT):\n{packet.bounded_evidence_text}")
    if packet.voice_sample:
        parts.append(f"TARGET HUMAN VOICE SAMPLE (match this natural cadence, not textbook prose):\n{packet.voice_sample}")
    if packet.prose_anchor:
        parts.append(
            f"VERBATIM PRECEDING PROSE ANCHOR (last {packet.prose_anchor_words} words of actual manuscript — match cadence & continue seamlessly):\n"
            f"{packet.prose_anchor}"
        )
    else:
        parts.append(f"OPENING BEAT CONTEXT (Book Brief): {packet.opening_brief}")

    if repair_block:
        parts.append(repair_block)

    if packet.is_narrative:
        parts.append(
            "OUTPUT ONLY THE BEAT PROSE IN CONTINUOUS PARAGRAPHS. "
            "Zero em dashes, zero bullet points or numbered lists, zero discipline signposting, zero filler openers, zero meta-preamble."
        )
    else:
        parts.append(
            "OUTPUT ONLY THE BEAT TEXT DIRECTLY. "
            "Clear instructional prose and structured step lists or checklists are permitted where helpful for procedures. "
            "Zero em dashes, zero discipline signposting, zero filler openers, zero meta-preamble."
        )
    return "\n\n".join(parts)


# ----------------------------------------------------------------------
# 4. LOTUS Independent Nonfiction Grounding & Contradiction Gate
# ----------------------------------------------------------------------

@dataclass
class GroundingViolation:
    code: str
    message: str
    snippet: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "message": self.message, "snippet": self.snippet}


@dataclass
class GroundingReport:
    passed: bool
    research_mode: str
    checked_quotes: int = 0
    checked_figures: int = 0
    violations: List[GroundingViolation] = field(default_factory=list)
    repair_instructions: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "research_mode": self.research_mode,
            "checked_quotes": self.checked_quotes,
            "checked_figures": self.checked_figures,
            "violations": [v.to_dict() for v in self.violations],
            "repair_instructions": self.repair_instructions,
        }


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _figure_in_corpus(figure: str, combined_corpus: str) -> bool:
    """Boundary-aware check for percentages and currency figures so 1% never matches 21% and $5 never matches $500."""
    norm_f = _norm_ws(figure)
    if not norm_f or not combined_corpus:
        return False

    # Case A: Percentage (e.g., 1%, 42.5%)
    if norm_f.endswith("%"):
        num_part = norm_f[:-1].strip()
        pat = rf"(?<![\d.,]){re.escape(num_part)}\s*%(?![\d.,%])"
        return re.search(pat, combined_corpus, flags=re.IGNORECASE) is not None

    # Case B: Currency (e.g., $5, $500, $5,000, $3.4 billion)
    if norm_f.startswith("$"):
        m = re.match(
            r"^\$(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*(million|billion|trillion))?$",
            norm_f,
            flags=re.IGNORECASE,
        )
        if not m:
            pat = rf"(?<![\d.,$]){re.escape(norm_f)}(?![\d.,])"
            return re.search(pat, combined_corpus, flags=re.IGNORECASE) is not None
        raw_num = m.group(1)
        scale = (m.group(2) or "").lower()
        # Allow matching with or without thousands commas for the exact same numeric value
        no_commas = raw_num.replace(",", "")
        candidates = {re.escape(raw_num), re.escape(no_commas)}
        num_alt = "(?:" + "|".join(sorted(candidates)) + ")"
        if scale:
            pat = rf"(?<![\d.,$])\${num_alt}\s*{re.escape(scale)}\b"
        else:
            pat = rf"(?<![\d.,$])\${num_alt}(?![\d.,]|(?:\s*(?:million|billion|trillion)\b))"
        return re.search(pat, combined_corpus, flags=re.IGNORECASE) is not None

    pat = rf"(?<![\d.,]){re.escape(norm_f)}(?![\d.,%])"
    return re.search(pat, combined_corpus, flags=re.IGNORECASE) is not None


_CITATION_GENERIC_WORDS = frozenset({
    "according", "to", "a", "an", "the", "in", "of", "by", "from", "on", "for", "and",
    "study", "report", "survey", "paper", "article", "analysis", "research", "review",
    "published", "released", "conducted", "issued", "authored",
})

_CORPUS_STUDY_INDICATORS = frozenset({
    "study", "report", "survey", "paper", "analysis", "research", "finding", "findings",
    "audit", "review", "journal", "published", "data", "census", "institute", "university",
    "bureau", "committee", "commission", "table", "figure", "percent", "statistics", "dataset",
})


def _citation_in_corpus(ref: str, year: str, combined_corpus: str) -> bool:
    """Verify that the cited year appears near matching attribution context in the corpus."""
    if not year or not combined_corpus:
        return False
    # Extract named attribution tokens (e.g. "harvard", "brookings", "cbo", "treasury") from ref
    ref_tokens = [
        tok for tok in re.findall(r"[a-z]{3,}", (ref or "").lower())
        if tok not in _CITATION_GENERIC_WORDS
    ]
    for match in re.finditer(rf"\b{re.escape(year)}\b", combined_corpus):
        w_start = max(0, match.start() - 160)
        w_end = min(len(combined_corpus), match.end() + 160)
        window = combined_corpus[w_start:w_end]
        if ref_tokens:
            # At least one named attribution token must appear in the corpus near that year
            if any(re.search(rf"\b{re.escape(tok)}\b", window) for tok in ref_tokens):
                return True
        else:
            # Generic "a 2019 study" still requires a research/evidence cue near that year
            if any(re.search(rf"\b{ind}\b", window) for ind in _CORPUS_STUDY_INDICATORS) or "%" in window:
                return True
    return False


def verify_beat_grounding(
    prose: str,
    *,
    book_category: str,
    research_mode: str,
    corpus_texts: Sequence[str],
    evidence_quotes: Sequence[str],
) -> GroundingReport:
    """Deterministic LOTUS review-boundary check guarding nonfiction against invented quotes & ungrounded statistics."""
    if book_category != "nonfiction" or research_mode == "creative_fiction":
        return GroundingReport(passed=True, research_mode=research_mode)

    combined_corpus = _norm_ws(_norm_quote_text("\n".join(list(corpus_texts) + list(evidence_quotes))))
    has_corpus = len(combined_corpus) >= 40
    violations: List[GroundingViolation] = []
    checked_quotes = 0
    checked_figures = 0

    # 1. Direct Quote Verification:
    #    - In source_locked: always require 6+ word quotes to match the verified dossier.
    #    - In assisted_research: only verify quotes when a dossier is actually attached (has_corpus=True),
    #      avoiding false rejections when no source dossier exists.
    should_check_quotes = (research_mode == "source_locked") or has_corpus
    if should_check_quotes:
        raw_quotes = re.findall(r'["\u201c]([^"\u201d\n]{24,360})["\u201d]', prose or "")
        for q in raw_quotes:
            words = q.split()
            if len(words) < 6:
                continue
            checked_quotes += 1
            norm_q = _norm_ws(_norm_quote_text(q))
            if not has_corpus or norm_q not in combined_corpus:
                violations.append(
                    GroundingViolation(
                        code="UNGROUNDED_DIRECT_QUOTE",
                        message=(
                            "Direct quotation does not appear verbatim in the project's SHA-256 verified source dossier. "
                            "Paraphrase without quotation marks or quote strictly from the verified evidence archive."
                        ),
                        snippet=q[:160],
                    )
                )
                if len(violations) >= 3:
                    break

    # 2. Source-Locked Quantitative & Citation Grounding
    if research_mode == "source_locked" and has_corpus:
        # Check explicit percentages & currency figures with strict token boundaries
        figures = re.findall(
            r"(?:(?<![\d.])\d{1,3}(?:\.\d+)?%|\$\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:million|billion|trillion))?)",
            prose or "",
            flags=re.IGNORECASE,
        )
        seen_figs = set()
        for fig in figures:
            norm_f = _norm_ws(fig)
            if norm_f in seen_figs:
                continue
            seen_figs.add(norm_f)
            checked_figures += 1
            if not _figure_in_corpus(fig, combined_corpus):
                violations.append(
                    GroundingViolation(
                        code="UNGROUNDED_STATISTIC",
                        message=(
                            f"Quantitative figure '{fig}' is not present in the source-locked evidence dossier. "
                            "Use only figures verified in the attached sources or describe the trend qualitatively."
                        ),
                        snippet=fig,
                    )
                )
                if len(violations) >= 5:
                    break

        # Check explicit named study/report year attributions ("according to a 2019 Harvard study", "a 2021 report")
        study_refs = re.findall(
            r"(?:according to (?:a|the) \d{4} [a-zA-Z0-9\s-]{3,50}|a \d{4} (?:[a-zA-Z0-9-]+\s+){0,3}(?:study|report|survey|paper))",
            prose or "",
            flags=re.IGNORECASE,
        )
        for ref in study_refs:
            yr_match = re.search(r"\b(1[6-9]\d{2}|20\d{2})\b", ref)
            if yr_match and not _citation_in_corpus(ref, yr_match.group(1), combined_corpus):
                violations.append(
                    GroundingViolation(
                        code="UNGROUNDED_CITATION",
                        message=(
                            f"Cited study/report attribution ({ref.strip()[:80]}) is not substantiated near year "
                            f"{yr_match.group(1)} in the source-locked dossier. Do not invent external studies or dates."
                        ),
                        snippet=ref[:120],
                    )
                )

    passed = len(violations) == 0
    repair = ""
    if not passed:
        bullet_fixes = "\n".join(f"- [{v.code}] {v.message} (Found: {v.snippet})" for v in violations)
        repair = (
            "ANTI-HALLUCINATION GROUNDING GATE REJECTION — REWRITE REQUIRED:\n"
            f"{bullet_fixes}\n"
            "Remove or replace every ungrounded quote, figure, or citation using ONLY the SHA-256 Verified Evidence Archive."
        )
    return GroundingReport(
        passed=passed,
        research_mode=research_mode,
        checked_quotes=checked_quotes,
        checked_figures=checked_figures,
        violations=violations,
        repair_instructions=repair,
    )
