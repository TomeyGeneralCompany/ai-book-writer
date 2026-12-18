"""Author Style Profiles, Field-Scoped Style Guides, and Deterministic Style Compliance Gate.

Provides:
  1. Built-in default Author Style Profile calibrated from Tomey General Company's
     published works (tomey_owner_default) so books write in the owner's voice by default.
  2. Automatic stylometric extraction (`extract_author_style_from_works`) so buyers or
     collaborators can drop in their own works to build and activate a custom voice profile.
  3. Reusable, Field-Scoped Style Guides (`StyleGuide`) that let the author specify
     EXACTLY which writing fields (`all`, `fiction`, `nonfiction`, or any chosen subset of
     the 32 locked genre modules in `genre_modules.py`) each style guide applies to.
  4. Deterministic Author & Style-Guide Compliance Gate (`evaluate_author_style_gate`)
     that scores every beat (0-100), enforces forbidden/required terms, contraction &
     exclamation ceilings (ignoring quoted dialogue in fiction), POV rules, sentence
     cadence & burstiness, and paragraph density, producing pinpoint repair feedback.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
import statistics
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .genre_modules import BOOK_CATEGORIES, GENRE_MODULES

GENRE_MODULE_BY_ID = {m.id: m for m in GENRE_MODULES}
from .style_gate import count_words, split_paragraphs_and_sentences

DEFAULT_OWNER_PROFILE_ID = "tomey_owner_default"

STYLE_SCOPE_MODES: Tuple[str, ...] = ("all", "nonfiction", "fiction", "fields")
STRUCTURE_MODES: Tuple[str, ...] = ("numbered_paragraphs", "chapters")
PARAGRAPH_NUMBER_FORMATS: Tuple[str, ...] = ("bracket", "plain_dot", "section_sign")

_LEADING_PARA_NUM_RE = re.compile(
    r"^(?:\[\s*\d{1,5}\s*\]|§\s*\d{1,5}\.?|\d{1,5}\.)\s+"
)
_CHAPTER_HEADING_LINE_RE = re.compile(
    r"(?im)^\s*(?:#{1,3}\s*)?chapter\s+(?:\d+|[ivxlcdm]+|one|two|three|four|five|six|seven|eight|nine|ten)\b[^\n]*$"
)


def normalize_structure_mode(val: Optional[str], *, allow_empty: bool = False) -> str:
    raw = str(val or "").strip().lower()
    if not raw:
        return "" if allow_empty else "numbered_paragraphs"
    if raw not in STRUCTURE_MODES:
        raise ValueError(f"Invalid structure_mode '{raw}'. Choose from: {', '.join(STRUCTURE_MODES)}.")
    return raw


def normalize_paragraph_number_format(val: Optional[str], *, allow_empty: bool = False) -> str:
    raw = str(val or "").strip().lower()
    if not raw:
        return "" if allow_empty else "bracket"
    if raw not in PARAGRAPH_NUMBER_FORMATS:
        raise ValueError(
            f"Invalid paragraph_number_format '{raw}'. Choose from: {', '.join(PARAGRAPH_NUMBER_FORMATS)}."
        )
    return raw


def format_paragraph_number(index: int, fmt: str = "bracket") -> str:
    f = normalize_paragraph_number_format(fmt)
    if f == "plain_dot":
        return f"{index}."
    if f == "section_sign":
        return f"§{index}."
    return f"[{index}]"


def strip_leading_paragraph_number(text: str) -> str:
    return _LEADING_PARA_NUM_RE.sub("", (text or "").strip(), count=1).strip()


_WORD_RE = re.compile(r"\b[A-Za-z]+(?:['’][A-Za-z]+)*\b")
_CONTRACTION_RE = re.compile(
    r"\b(?:"
    r"don['’]t|doesn['’]t|didn['’]t|won['’]t|wouldn['’]t|couldn['’]t|shouldn['’]t|"
    r"can['’]t|isn['’]t|aren['’]t|wasn['’]t|weren['’]t|haven['’]t|hasn['’]t|hadn['’]t|"
    r"it['’]s|that['’]s|there['’]s|they['’]re|we['’]re|you['’]re|i['’]m|i['’]ve|i['’]d|i['’]ll|"
    r"he['’]s|she['’]s|let['’]s|what['’]s|who['’]s|where['’]s|ain['’]t"
    r")\b",
    re.IGNORECASE,
)
_FIRST_PERSON_RE = re.compile(r"\b(?:i|me|my|mine|myself|we|us|our|ours|ourselves)\b", re.IGNORECASE)
_SECOND_PERSON_RE = re.compile(r"\b(?:you|your|yours|yourself|yourselves)\b", re.IGNORECASE)
_QUOTED_DIALOGUE_RE = re.compile(r'["“][^"”\n]{1,600}["”]')

DEFAULT_OWNER_VOICE_EXCERPT = (
    "The decisive distinction is therefore not quantitative, as though God were merely a "
    "creature possessing more force than every other creature combined. It is ontological. "
    "The human egoist possesses received being and consequently discovers himself already "
    "under an order he did not establish; God possesses no received being and stands under "
    "no superior tribunal. Clear definitions keep serious argument anchored to reality, "
    "and every institutional claim must be tested against first principles rather than "
    "fashionable slogans."
)

DEFAULT_OWNER_STYLE_DIRECTIVES = (
    "Write in Tomey General Company's authoritative, classical prose voice: direct, "
    "disciplined, and anchored in clear definitions and causal distinctions. Interleave "
    "crisp declarative sentences with balanced periodic clauses using commas, semicolons, "
    "and colons rather than em dashes. Maintain formal diction with virtually zero casual "
    "contractions or exclamation marks in narration. Build substantive, unified paragraphs "
    "that press the argument or scene forward without corporate jargon, academic hedging, "
    "or throat-clearing filler."
)

DEFAULT_OWNER_FORBIDDEN_PHRASES: Tuple[str, ...] = (
    "game-changer",
    "paradigm shift",
    "navigate the complexities",
    "double-edged sword",
    "a testament to",
    "ever-evolving landscape",
    "foster a sense of",
    "unlock the potential",
    "nuanced understanding",
    "shed light on",
)


@dataclass
class AuthorStyleProfile:
    id: str
    name: str
    description: str = ""
    is_builtin: bool = False
    voice_excerpt: str = ""
    style_directives: str = ""
    # Calibrated stylometric targets (None means do not gate that dimension)
    target_avg_sentence_words: float = 21.4
    min_avg_sentence_words: Optional[float] = 10.0
    max_avg_sentence_words: Optional[float] = 34.0
    min_sentence_cv: Optional[float] = None
    min_avg_paragraph_words: Optional[float] = 35.0
    max_avg_paragraph_words: Optional[float] = 320.0
    max_contractions_per_1k: Optional[float] = 4.0
    max_exclamations_per_1k: Optional[float] = 2.0
    forbidden_phrases: List[str] = field(default_factory=list)
    preferred_terms: List[str] = field(default_factory=list)
    structure_mode: str = "numbered_paragraphs"
    paragraph_number_format: str = "bracket"
    paragraph_start_index: int = 1
    source_summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "is_builtin": bool(self.is_builtin),
            "voice_excerpt": self.voice_excerpt,
            "style_directives": self.style_directives,
            "target_avg_sentence_words": self.target_avg_sentence_words,
            "min_avg_sentence_words": self.min_avg_sentence_words,
            "max_avg_sentence_words": self.max_avg_sentence_words,
            "min_sentence_cv": self.min_sentence_cv,
            "min_avg_paragraph_words": self.min_avg_paragraph_words,
            "max_avg_paragraph_words": self.max_avg_paragraph_words,
            "max_contractions_per_1k": self.max_contractions_per_1k,
            "max_exclamations_per_1k": self.max_exclamations_per_1k,
            "forbidden_phrases": list(self.forbidden_phrases),
            "preferred_terms": list(self.preferred_terms),
            "structure_mode": normalize_structure_mode(self.structure_mode),
            "paragraph_number_format": normalize_paragraph_number_format(self.paragraph_number_format),
            "paragraph_start_index": 0 if int(self.paragraph_start_index) == 0 else 1,
            "source_summary": dict(self.source_summary),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AuthorStyleProfile":
        def _opt_float(key: str, default: Optional[float] = None) -> Optional[float]:
            v = data.get(key, default)
            if v is None or v == "":
                return None
            return float(v)

        return cls(
            id=str(data.get("id") or "").strip(),
            name=str(data.get("name") or "").strip(),
            description=str(data.get("description") or "").strip(),
            is_builtin=bool(data.get("is_builtin", False)),
            voice_excerpt=str(data.get("voice_excerpt") or "").strip(),
            style_directives=str(data.get("style_directives") or "").strip(),
            target_avg_sentence_words=float(data.get("target_avg_sentence_words") or 21.4),
            min_avg_sentence_words=_opt_float("min_avg_sentence_words"),
            max_avg_sentence_words=_opt_float("max_avg_sentence_words"),
            min_sentence_cv=_opt_float("min_sentence_cv"),
            min_avg_paragraph_words=_opt_float("min_avg_paragraph_words"),
            max_avg_paragraph_words=_opt_float("max_avg_paragraph_words"),
            max_contractions_per_1k=_opt_float("max_contractions_per_1k"),
            max_exclamations_per_1k=_opt_float("max_exclamations_per_1k"),
            forbidden_phrases=_clean_phrase_list(data.get("forbidden_phrases")),
            preferred_terms=_clean_phrase_list(data.get("preferred_terms")),
            structure_mode=normalize_structure_mode(data.get("structure_mode") or "numbered_paragraphs"),
            paragraph_number_format=normalize_paragraph_number_format(data.get("paragraph_number_format") or "bracket"),
            paragraph_start_index=0 if int(data.get("paragraph_start_index", 1) or 0) == 0 else 1,
            source_summary=dict(data.get("source_summary") or {}),
        )


@dataclass
class StyleGuide:
    id: str
    name: str
    description: str = ""
    enabled: bool = True
    scope_mode: str = "fields"  # "all" | "nonfiction" | "fiction" | "fields"
    applied_fields: List[str] = field(default_factory=list)
    rules_text: str = ""
    forbidden_phrases: List[str] = field(default_factory=list)
    required_terms: List[str] = field(default_factory=list)
    max_contractions_per_1k: Optional[float] = None
    max_exclamations_per_1k: Optional[float] = None
    min_avg_sentence_words: Optional[float] = None
    max_avg_sentence_words: Optional[float] = None
    min_sentence_cv: Optional[float] = None
    min_avg_paragraph_words: Optional[float] = None
    max_avg_paragraph_words: Optional[float] = None
    forbid_first_person: bool = False
    forbid_second_person: bool = False
    structure_mode: Optional[str] = None
    paragraph_number_format: Optional[str] = None
    priority: int = 10

    def matches_field(self, book_category: str, genre_module_id: str) -> bool:
        if not self.enabled:
            return False
        mode = (self.scope_mode or "fields").strip().lower()
        cat = (book_category or "").strip().lower()
        mod_id = (genre_module_id or "").strip().lower()
        if mode == "all":
            return True
        if mode in BOOK_CATEGORIES:
            return cat == mode
        return mod_id in {f.strip().lower() for f in self.applied_fields}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "enabled": bool(self.enabled),
            "scope_mode": self.scope_mode,
            "applied_fields": list(self.applied_fields),
            "rules_text": self.rules_text,
            "forbidden_phrases": list(self.forbidden_phrases),
            "required_terms": list(self.required_terms),
            "max_contractions_per_1k": self.max_contractions_per_1k,
            "max_exclamations_per_1k": self.max_exclamations_per_1k,
            "min_avg_sentence_words": self.min_avg_sentence_words,
            "max_avg_sentence_words": self.max_avg_sentence_words,
            "min_sentence_cv": self.min_sentence_cv,
            "min_avg_paragraph_words": self.min_avg_paragraph_words,
            "max_avg_paragraph_words": self.max_avg_paragraph_words,
            "forbid_first_person": bool(self.forbid_first_person),
            "forbid_second_person": bool(self.forbid_second_person),
            "structure_mode": normalize_structure_mode(self.structure_mode, allow_empty=True) or None,
            "paragraph_number_format": normalize_paragraph_number_format(self.paragraph_number_format, allow_empty=True) or None,
            "priority": int(self.priority),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StyleGuide":
        def _opt_float(key: str) -> Optional[float]:
            v = data.get(key)
            if v is None or v == "":
                return None
            return float(v)

        scope_mode, fields = validate_style_scope(
            data.get("scope_mode", "fields"),
            data.get("applied_fields") or [],
        )
        return cls(
            id=str(data.get("id") or "").strip(),
            name=str(data.get("name") or "").strip(),
            description=str(data.get("description") or "").strip(),
            enabled=bool(data.get("enabled", True)),
            scope_mode=scope_mode,
            applied_fields=fields,
            rules_text=str(data.get("rules_text") or "").strip(),
            forbidden_phrases=_clean_phrase_list(data.get("forbidden_phrases")),
            required_terms=_clean_phrase_list(data.get("required_terms")),
            max_contractions_per_1k=_opt_float("max_contractions_per_1k"),
            max_exclamations_per_1k=_opt_float("max_exclamations_per_1k"),
            min_avg_sentence_words=_opt_float("min_avg_sentence_words"),
            max_avg_sentence_words=_opt_float("max_avg_sentence_words"),
            min_sentence_cv=_opt_float("min_sentence_cv"),
            min_avg_paragraph_words=_opt_float("min_avg_paragraph_words"),
            max_avg_paragraph_words=_opt_float("max_avg_paragraph_words"),
            forbid_first_person=bool(data.get("forbid_first_person", False)),
            forbid_second_person=bool(data.get("forbid_second_person", False)),
            structure_mode=normalize_structure_mode(data.get("structure_mode"), allow_empty=True) or None,
            paragraph_number_format=normalize_paragraph_number_format(data.get("paragraph_number_format"), allow_empty=True) or None,
            priority=int(data.get("priority", 10)),
        )


def _clean_phrase_list(raw: Any) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = re.split(r"[,\n;]+", raw)
    elif isinstance(raw, (list, tuple, set)):
        items = [str(x) for x in raw]
    else:
        return []
    out: List[str] = []
    seen = set()
    for item in items:
        s = item.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def validate_style_scope(scope_mode: str, applied_fields: Sequence[str]) -> Tuple[str, List[str]]:
    """Validate scope_mode and ensure all selected field IDs exist in GENRE_MODULE_BY_ID."""
    mode = str(scope_mode or "fields").strip().lower()
    if mode not in STYLE_SCOPE_MODES:
        raise ValueError(f"Invalid scope_mode '{mode}'. Choose from: {', '.join(STYLE_SCOPE_MODES)}.")
    cleaned: List[str] = []
    seen = set()
    for fid in applied_fields or ():
        key = str(fid or "").strip().lower()
        if not key:
            continue
        if key not in GENRE_MODULE_BY_ID:
            raise ValueError(f"Unknown writing field '{key}'. Select valid module IDs from /api/v1/controller/modules.")
        if key not in seen:
            seen.add(key)
            cleaned.append(key)
    if mode == "fields" and not cleaned:
        raise ValueError("When scope_mode is 'fields', select at least one writing field.")
    return mode, cleaned


def build_default_owner_profile() -> AuthorStyleProfile:
    """Return the built-in Tomey General Company Owner Voice profile calibrated from published works."""
    return AuthorStyleProfile(
        id=DEFAULT_OWNER_PROFILE_ID,
        name="Tomey General Company — Owner Voice (Default)",
        description=(
            "Built-in default author voice calibrated from Tomey General Company's 11 published works "
            "(3,090 sentences analyzed: 21.4-word mean sentence length, 0.66 cadence burstiness, "
            "formal zero-contraction classical diction, balanced semicolon/colon clauses)."
        ),
        is_builtin=True,
        voice_excerpt=DEFAULT_OWNER_VOICE_EXCERPT,
        style_directives=DEFAULT_OWNER_STYLE_DIRECTIVES,
        target_avg_sentence_words=21.4,
        min_avg_sentence_words=10.0,
        max_avg_sentence_words=34.0,
        min_sentence_cv=None,
        min_avg_paragraph_words=35.0,
        max_avg_paragraph_words=320.0,
        max_contractions_per_1k=4.0,
        max_exclamations_per_1k=2.0,
        forbidden_phrases=list(DEFAULT_OWNER_FORBIDDEN_PHRASES),
        preferred_terms=[],
        structure_mode="numbered_paragraphs",
        paragraph_number_format="bracket",
        paragraph_start_index=1,
        source_summary={
            "calibrated_from": "Tomey General Company Published Library (11 works, 3,090 sentences)",
            "baseline_mean_sentence_words": 21.4,
            "baseline_median_sentence_words": 18.0,
            "baseline_sentence_cv": 0.66,
            "baseline_mean_paragraph_words": 180.3,
            "baseline_contractions_per_1k": 0.06,
            "baseline_exclamations_per_1k": 0.04,
            "baseline_semicolons_per_1k": 12.27,
            "baseline_colons_per_1k": 8.26,
        },
    )


def compute_stylometrics(prose: str, *, strip_dialogue_for_register: bool = False) -> Dict[str, Any]:
    """Compute deterministic stylometric metrics for prose or author training samples."""
    body = (prose or "").strip()
    paragraphs = split_paragraphs_and_sentences(body)
    sent_lengths: List[int] = []
    para_lengths: List[int] = []
    for para in paragraphs:
        p_words = 0
        for sent in para:
            wc = len(_WORD_RE.findall(sent))
            if wc > 0:
                sent_lengths.append(wc)
                p_words += wc
        if p_words > 0:
            para_lengths.append(p_words)

    total_words = max(count_words(body), sum(sent_lengths))
    reg_text = _QUOTED_DIALOGUE_RE.sub(" ", body) if strip_dialogue_for_register else body
    reg_words = max(1, len(_WORD_RE.findall(reg_text)))

    mean_sent = statistics.mean(sent_lengths) if sent_lengths else 0.0
    std_sent = statistics.stdev(sent_lengths) if len(sent_lengths) >= 2 else 0.0
    sent_cv = (std_sent / mean_sent) if mean_sent > 0 else 0.0
    mean_para = statistics.mean(para_lengths) if para_lengths else 0.0

    contractions = len(_CONTRACTION_RE.findall(reg_text))
    exclamations = reg_text.count("!")
    first_person = len(_FIRST_PERSON_RE.findall(reg_text))
    second_person = len(_SECOND_PERSON_RE.findall(reg_text))
    semicolons = body.count(";")
    colons = body.count(":")
    questions = body.count("?")

    scale = 1000.0 / float(reg_words)
    full_scale = 1000.0 / float(max(1, total_words))

    return {
        "word_count": total_words,
        "sentence_count": len(sent_lengths),
        "paragraph_count": len(para_lengths),
        "avg_sentence_words": round(mean_sent, 2),
        "sentence_stdev": round(std_sent, 2),
        "sentence_cv": round(sent_cv, 3),
        "avg_paragraph_words": round(mean_para, 1),
        "contractions_count": contractions,
        "contractions_per_1k": round(contractions * scale, 2),
        "exclamations_count": exclamations,
        "exclamations_per_1k": round(exclamations * scale, 2),
        "first_person_count": first_person,
        "first_person_per_1k": round(first_person * scale, 2),
        "second_person_count": second_person,
        "second_person_per_1k": round(second_person * scale, 2),
        "semicolons_per_1k": round(semicolons * full_scale, 2),
        "colons_per_1k": round(colons * full_scale, 2),
        "questions_per_1k": round(questions * full_scale, 2),
    }


def extract_author_style_from_works(
    *,
    profile_id: str,
    name: str,
    works_text: str,
    description: str = "",
    forbidden_phrases: Sequence[str] = (),
    preferred_terms: Sequence[str] = (),
    style_directives: str = "",
) -> AuthorStyleProfile:
    """Analyze a buyer/author's own writing sample(s) and build a calibrated AuthorStyleProfile."""
    clean_text = (works_text or "").strip()
    if count_words(clean_text) < 80:
        raise ValueError("Provide at least 80 words of writing samples to extract a reliable author style profile.")

    metrics = compute_stylometrics(clean_text, strip_dialogue_for_register=False)
    mean_s = max(8.0, min(38.0, float(metrics["avg_sentence_words"] or 18.0)))
    cv = float(metrics["sentence_cv"] or 0.35)
    mean_p = max(40.0, min(280.0, float(metrics["avg_paragraph_words"] or 120.0)))
    contr_rate = float(metrics["contractions_per_1k"])
    excl_rate = float(metrics["exclamations_per_1k"])

    # Derive sensible guard bands around the author's measured cadence
    min_sent = round(max(7.0, mean_s * 0.55), 1)
    max_sent = round(min(44.0, mean_s * 1.55), 1)
    min_cv = round(max(0.08, min(0.35, cv * 0.45)), 2)
    min_para = round(max(25.0, mean_p * 0.35), 1)
    max_para = round(min(420.0, max(200.0, mean_p * 2.2)), 1)
    max_contr = round(max(4.0, contr_rate * 2.0 + 2.0), 1) if contr_rate > 2.0 else 4.0
    max_excl = round(max(2.0, excl_rate * 2.0 + 1.5), 1) if excl_rate > 1.0 else 2.0

    # Pick 1-2 representative prose paragraphs (60-200 words each) as the live voice excerpt
    raw_paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n+", clean_text) if p.strip()]
    picked: List[str] = []
    for p in raw_paras:
        wc = count_words(p)
        if 45 <= wc <= 220:
            picked.append(p)
            if len(picked) >= 2:
                break
    if not picked and raw_paras:
        picked.append(raw_paras[0][:900])
    voice_excerpt = "\n\n".join(picked)[:1800]

    register_note = (
        "formal, contraction-free diction"
        if contr_rate < 2.0
        else ("moderately conversational diction" if contr_rate < 12.0 else "relaxed conversational diction")
    )
    punct_note = (
        "Use balanced semicolons and colons where appropriate."
        if metrics["semicolons_per_1k"] >= 4.0
        else "Keep punctuation clean and direct without em dashes."
    )
    auto_directives = (
        f"Match the author's measured voice ({name}): average ~{mean_s:.1f} words per sentence "
        f"(varied cadence CV ~{cv:.2f}), ~{mean_p:.0f}-word paragraphs, and {register_note}. "
        f"{punct_note}"
    )

    # Detect whether the author writes in numbered paragraphs ([1], §1., 1.) or traditional chapters
    bracket_hits = len(re.findall(r"(?m)^\s*\[\s*\d{1,5}\s*\]\s+", works_text))
    section_hits = len(re.findall(r"(?m)^\s*§\s*\d{1,5}\.?\s+", works_text))
    chapter_hits = len(_CHAPTER_HEADING_LINE_RE.findall(works_text))
    if bracket_hits >= 2:
        detected_structure = "numbered_paragraphs"
        detected_num_fmt = "bracket"
        detected_start = 0 if re.search(r"(?m)^\s*\[\s*0\s*\]\s+", works_text) else 1
    elif section_hits >= 2:
        detected_structure = "numbered_paragraphs"
        detected_num_fmt = "section_sign"
        detected_start = 1
    elif chapter_hits >= 2:
        detected_structure = "chapters"
        detected_num_fmt = "bracket"
        detected_start = 1
    else:
        detected_structure = "numbered_paragraphs"
        detected_num_fmt = "bracket"
        detected_start = 1

    return AuthorStyleProfile(
        structure_mode=detected_structure,
        paragraph_number_format=detected_num_fmt,
        paragraph_start_index=detected_start,
        id=profile_id,
        name=name.strip(),
        description=description.strip() or f"Extracted from {metrics['word_count']} words ({metrics['sentence_count']} sentences) of supplied works.",
        is_builtin=False,
        voice_excerpt=voice_excerpt,
        style_directives=style_directives.strip() or auto_directives,
        target_avg_sentence_words=round(mean_s, 1),
        min_avg_sentence_words=min_sent,
        max_avg_sentence_words=max_sent,
        min_sentence_cv=min_cv,
        min_avg_paragraph_words=min_para,
        max_avg_paragraph_words=max_para,
        max_contractions_per_1k=max_contr,
        max_exclamations_per_1k=max_excl,
        forbidden_phrases=_clean_phrase_list(forbidden_phrases) or list(DEFAULT_OWNER_FORBIDDEN_PHRASES),
        preferred_terms=_clean_phrase_list(preferred_terms),
        source_summary={
            "extracted_words": metrics["word_count"],
            "extracted_sentences": metrics["sentence_count"],
            "extracted_paragraphs": metrics["paragraph_count"],
            "baseline_mean_sentence_words": metrics["avg_sentence_words"],
            "baseline_sentence_cv": metrics["sentence_cv"],
            "baseline_mean_paragraph_words": metrics["avg_paragraph_words"],
            "baseline_contractions_per_1k": metrics["contractions_per_1k"],
            "baseline_exclamations_per_1k": metrics["exclamations_per_1k"],
        },
    )


@dataclass
class AuthorStyleViolation:
    code: str
    message: str
    snippet: str = ""
    source: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "code": self.code,
            "message": self.message,
            "snippet": self.snippet,
            "source": self.source,
        }


@dataclass
class AuthorStyleGateResult:
    passed: bool
    style_match_score: float
    profile_id: str
    profile_name: str
    applied_guides: List[Dict[str, str]]
    metrics: Dict[str, Any]
    violations: List[AuthorStyleViolation] = field(default_factory=list)
    repair_instructions: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "style_match_score": self.style_match_score,
            "profile_id": self.profile_id,
            "profile_name": self.profile_name,
            "applied_guides": list(self.applied_guides),
            "metrics": dict(self.metrics),
            "violations": [v.to_dict() for v in self.violations],
            "repair_instructions": self.repair_instructions,
        }


def _phrase_pattern(phrase: str) -> re.Pattern[str]:
    esc = re.escape(phrase.strip())
    return re.compile(rf"(?<!\w){esc}(?!\w)", re.IGNORECASE)


def resolve_manuscript_structure(
    *,
    profile: Optional[AuthorStyleProfile],
    matching_guides: Sequence[StyleGuide] = (),
    book_category: str = "nonfiction",
    genre_module_id: str = "",
    project_structure_mode: str = "",
) -> Tuple[str, str, int]:
    """Resolve (structure_mode, paragraph_number_format, paragraph_start_index) from project -> guides -> profile."""
    active = profile or build_default_owner_profile()
    mode = normalize_structure_mode(active.structure_mode)
    fmt = normalize_paragraph_number_format(active.paragraph_number_format)
    start_idx = 0 if int(active.paragraph_start_index) == 0 else 1

    guides = sorted(
        [g for g in matching_guides if g.matches_field(book_category, genre_module_id)],
        key=lambda g: (g.priority, g.name.lower()),
    )
    for g in guides:
        if g.structure_mode:
            mode = normalize_structure_mode(g.structure_mode)
        if g.paragraph_number_format:
            fmt = normalize_paragraph_number_format(g.paragraph_number_format)

    proj_override = normalize_structure_mode(project_structure_mode, allow_empty=True)
    if proj_override:
        mode = proj_override
    return mode, fmt, start_idx


def evaluate_author_style_gate(
    prose: str,
    *,
    profile: Optional[AuthorStyleProfile],
    matching_guides: Sequence[StyleGuide] = (),
    book_category: str = "nonfiction",
    genre_module_id: str = "",
    is_narrative: bool = True,
    project_structure_mode: str = "",
) -> AuthorStyleGateResult:
    """Deterministically enforce the active Author Style Profile and all matching field-scoped Style Guides."""
    active = profile or build_default_owner_profile()
    guides = sorted(
        [g for g in matching_guides if g.matches_field(book_category, genre_module_id)],
        key=lambda g: (g.priority, g.name.lower()),
    )
    is_fiction = (book_category or "").strip().lower() == "fiction"
    metrics = compute_stylometrics(prose, strip_dialogue_for_register=is_fiction)
    body = (prose or "").strip()
    reg_text = _QUOTED_DIALOGUE_RE.sub(" ", body) if is_fiction else body

    # Merge constraints: start from AuthorStyleProfile, override with matching StyleGuides in priority order
    min_sent = active.min_avg_sentence_words
    max_sent = active.max_avg_sentence_words
    min_cv = active.min_sentence_cv
    min_para = active.min_avg_paragraph_words
    max_para = active.max_avg_paragraph_words
    max_contr = active.max_contractions_per_1k
    max_excl = active.max_exclamations_per_1k
    forbid_fp = False
    forbid_sp = False
    forbid_fp_source = ""
    forbid_sp_source = ""

    # In fiction, natural character voice/pacing can have slightly tighter paragraphs unless overridden by a guide
    if is_fiction and min_para is not None:
        min_para = min(min_para, 20.0)

    forbidden_entries: List[Tuple[str, str]] = [(p, active.name) for p in active.forbidden_phrases]
    required_entries: List[Tuple[str, str]] = []

    for g in guides:
        if g.min_avg_sentence_words is not None:
            min_sent = g.min_avg_sentence_words
        if g.max_avg_sentence_words is not None:
            max_sent = g.max_avg_sentence_words
        if g.min_sentence_cv is not None:
            min_cv = g.min_sentence_cv
        if g.min_avg_paragraph_words is not None:
            min_para = g.min_avg_paragraph_words
        if g.max_avg_paragraph_words is not None:
            max_para = g.max_avg_paragraph_words
        if g.max_contractions_per_1k is not None:
            max_contr = g.max_contractions_per_1k
        if g.max_exclamations_per_1k is not None:
            max_excl = g.max_exclamations_per_1k
        if g.forbid_first_person:
            forbid_fp = True
            forbid_fp_source = g.name
        if g.forbid_second_person:
            forbid_sp = True
            forbid_sp_source = g.name
        for p in g.forbidden_phrases:
            forbidden_entries.append((p, g.name))
        for r in g.required_terms:
            required_entries.append((r, g.name))

    violations: List[AuthorStyleViolation] = []
    seen_forbidden = set()

    # 1. Forbidden phrases (profile + matching field guides)
    for phrase, src_name in forbidden_entries:
        low = phrase.lower()
        if low in seen_forbidden:
            continue
        m = _phrase_pattern(phrase).search(body)
        if m:
            seen_forbidden.add(low)
            start = max(0, m.start() - 25)
            end = min(len(body), m.end() + 25)
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_FORBIDDEN_PHRASE",
                    message=f"Forbidden phrase '{phrase}' violates '{src_name}'. Replace with direct, original wording.",
                    snippet=body[start:end].replace("\n", " "),
                    source=src_name,
                )
            )

    # 2. Required terms (if any matching field guide specifies mandatory terms)
    for term, src_name in required_entries:
        if not _phrase_pattern(term).search(body):
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_MISSING_REQUIRED_TERM",
                    message=f"Required term '{term}' from style guide '{src_name}' is missing from this passage.",
                    snippet=term,
                    source=src_name,
                )
            )

    # 3. Formal contraction ceiling (narration only for fiction)
    if max_contr is not None and metrics["word_count"] >= 40 and metrics["contractions_per_1k"] > max_contr:
        m_c = _CONTRACTION_RE.search(reg_text)
        violations.append(
            AuthorStyleViolation(
                code="STYLE_CONTRACTIONS_EXCESS",
                message=(
                    f"Contraction rate is {metrics['contractions_per_1k']:.1f}/1k words "
                    f"(limit {max_contr:.1f}/1k for '{active.name}'). Expand contractions into full formal words."
                ),
                snippet=(m_c.group(0) if m_c else f"{metrics['contractions_count']} contractions"),
                source=active.name,
            )
        )

    # 4. Exclamation discipline (narration only for fiction)
    if max_excl is not None and metrics["word_count"] >= 40 and metrics["exclamations_per_1k"] > max_excl:
        violations.append(
            AuthorStyleViolation(
                code="STYLE_EXCLAMATIONS_EXCESS",
                message=(
                    f"Exclamation rate is {metrics['exclamations_per_1k']:.1f}/1k words "
                    f"(limit {max_excl:.1f}/1k). Replace exclamation marks with disciplined declarative sentences."
                ),
                snippet=f"{metrics['exclamations_count']} exclamation(s)",
                source=active.name,
            )
        )

    # 5. POV restrictions from matching field guides (narration only for fiction)
    if forbid_fp and metrics["first_person_count"] > 0:
        m_fp = _FIRST_PERSON_RE.search(reg_text)
        violations.append(
            AuthorStyleViolation(
                code="STYLE_FIRST_PERSON_FORBIDDEN",
                message=f"First-person pronoun '{m_fp.group(0) if m_fp else 'I/we'}' is forbidden by field style guide '{forbid_fp_source}'. Rewrite in third-person.",
                snippet=m_fp.group(0) if m_fp else "",
                source=forbid_fp_source,
            )
        )
    if forbid_sp and metrics["second_person_count"] > 0:
        m_sp = _SECOND_PERSON_RE.search(reg_text)
        violations.append(
            AuthorStyleViolation(
                code="STYLE_SECOND_PERSON_FORBIDDEN",
                message=f"Second-person address '{m_sp.group(0) if m_sp else 'you/your'}' is forbidden by field style guide '{forbid_sp_source}'.",
                snippet=m_sp.group(0) if m_sp else "",
                source=forbid_sp_source,
            )
        )

    # 6. Sentence length cadence band & burstiness (only checked when passage has >= 6 sentences)
    if metrics["sentence_count"] >= 6:
        avg_s = metrics["avg_sentence_words"]
        if min_sent is not None and avg_s < min_sent:
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_SENTENCE_CADENCE_OUT_OF_BAND",
                    message=(
                        f"Average sentence length ({avg_s:.1f} words) is too choppy for '{active.name}' "
                        f"(minimum {min_sent:.1f}, target ~{active.target_avg_sentence_words:.1f}). Combine choppy clauses into balanced sentences."
                    ),
                    snippet=f"avg={avg_s:.1f}w",
                    source=active.name,
                )
            )
        elif max_sent is not None and avg_s > max_sent:
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_SENTENCE_CADENCE_OUT_OF_BAND",
                    message=(
                        f"Average sentence length ({avg_s:.1f} words) is overly bloated for '{active.name}' "
                        f"(maximum {max_sent:.1f}, target ~{active.target_avg_sentence_words:.1f}). Interleave crisp short declarative sentences."
                    ),
                    snippet=f"avg={avg_s:.1f}w",
                    source=active.name,
                )
            )
        if min_cv is not None and metrics["sentence_cv"] < min_cv:
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_MONOTONE_CADENCE",
                    message=(
                        f"Sentence length rhythm is too uniform (CV={metrics['sentence_cv']:.2f}, minimum {min_cv:.2f}). "
                        "Vary rhythm by mixing short punchy sentences with longer periodic clauses."
                    ),
                    snippet=f"cv={metrics['sentence_cv']:.2f}",
                    source=active.name,
                )
            )

    # 7. Paragraph density (only checked when passage is narrative and has >= 2 paragraphs)
    if is_narrative and metrics["paragraph_count"] >= 2:
        avg_p = metrics["avg_paragraph_words"]
        if min_para is not None and avg_p < min_para:
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_PARAGRAPH_DENSITY_OUT_OF_BAND",
                    message=(
                        f"Paragraphs are too fragmented (avg {avg_p:.0f} words, minimum {min_para:.0f}). "
                        "Develop unified, substantive prose paragraphs."
                    ),
                    snippet=f"avg_para={avg_p:.0f}w",
                    source=active.name,
                )
            )
        elif max_para is not None and avg_p > max_para:
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_PARAGRAPH_DENSITY_OUT_OF_BAND",
                    message=(
                        f"Paragraphs are overly dense walls of text (avg {avg_p:.0f} words, maximum {max_para:.0f}). "
                        "Break at natural argumentative or scene transitions."
                    ),
                    snippet=f"avg_para={avg_p:.0f}w",
                    source=active.name,
                )
            )

    # Enforce numbered-paragraph structure (no artificial Chapter headings inside prose)
    eff_structure, _, _ = resolve_manuscript_structure(
        profile=active,
        matching_guides=guides,
        book_category=book_category,
        genre_module_id=genre_module_id,
        project_structure_mode=project_structure_mode,
    )
    if eff_structure == "numbered_paragraphs":
        chap_hit = _CHAPTER_HEADING_LINE_RE.search(prose or "")
        if chap_hit:
            violations.append(
                AuthorStyleViolation(
                    code="STYLE_CHAPTER_HEADING_FORBIDDEN",
                    message=(
                        "This book uses continuous numbered paragraphs (not chapters). "
                        f"Remove the chapter heading '{chap_hit.group(0).strip()}' and write continuous prose paragraphs."
                    ),
                    snippet=chap_hit.group(0).strip()[:120],
                    source=active.name,
                )
            )

    # Compute 0-100 style match score
    score = 100.0
    if metrics["sentence_count"] >= 4 and active.target_avg_sentence_words > 0:
        sent_delta = abs(metrics["avg_sentence_words"] - active.target_avg_sentence_words) / active.target_avg_sentence_words
        score -= min(20.0, sent_delta * 28.0)
    score -= min(65.0, len(violations) * 18.0)
    score = round(max(0.0, min(100.0, score)), 1)

    passed = len(violations) == 0
    repair_lines: List[str] = []
    if not passed:
        repair_lines.append(
            f"AUTHOR STYLE & FIELD STYLE-GUIDE GATE REJECTION (Profile: '{active.name}', Score: {score}/100). FIX EVERY STYLE VIOLATION:"
        )
        for v in violations:
            repair_lines.append(f"- [{v.code}] ({v.source}) {v.message}")

    return AuthorStyleGateResult(
        passed=passed,
        style_match_score=score,
        profile_id=active.id,
        profile_name=active.name,
        applied_guides=[{"id": g.id, "name": g.name, "scope_mode": g.scope_mode} for g in guides],
        metrics=metrics,
        violations=violations,
        repair_instructions="\n".join(repair_lines),
    )


def render_style_directives_block(
    *,
    profile: Optional[AuthorStyleProfile],
    matching_guides: Sequence[StyleGuide] = (),
    book_category: str = "nonfiction",
    genre_module_id: str = "",
    project_style_guide: str = "",
    project_structure_mode: str = "",
) -> str:
    """Render the active Author Style Profile and all matching field-scoped Style Guides for prompt injection."""
    active = profile or build_default_owner_profile()
    guides = sorted(
        [g for g in matching_guides if g.matches_field(book_category, genre_module_id)],
        key=lambda g: (g.priority, g.name.lower()),
    )
    parts: List[str] = [
        f"AUTHOR STYLE PROFILE (ACTIVE): {active.name}",
    ]
    if active.style_directives:
        parts.append(f"Voice Directives: {active.style_directives}")
    cadence_bits = [f"target ~{active.target_avg_sentence_words:.0f} words/sentence"]
    if active.max_contractions_per_1k is not None and active.max_contractions_per_1k <= 4.0:
        cadence_bits.append("avoid casual contractions in narration")
    if active.max_exclamations_per_1k is not None and active.max_exclamations_per_1k <= 2.0:
        cadence_bits.append("avoid exclamation marks")
    parts.append("Measured Cadence Targets: " + "; ".join(cadence_bits) + ".")
    eff_structure, eff_num_fmt, eff_start = resolve_manuscript_structure(
        profile=active,
        matching_guides=guides,
        book_category=book_category,
        genre_module_id=genre_module_id,
        project_structure_mode=project_structure_mode,
    )
    if eff_structure == "numbered_paragraphs":
        sample_nums = ", ".join(format_paragraph_number(eff_start + i, eff_num_fmt) for i in range(3))
        parts.append(
            f"MANUSCRIPT STRUCTURE: NUMBERED PARAGRAPHS ({sample_nums} ...). "
            "Do NOT write 'Chapter 1', 'Chapter 2', or chapter headings. "
            "Write continuous, substantial, self-contained paragraphs; paragraph numbers are assigned sequentially across the entire work on export."
        )
    else:
        parts.append("MANUSCRIPT STRUCTURE: CHAPTERED BOOK. Organize narrative progression across chapters cleanly.")

    if active.forbidden_phrases:
        parts.append("Banned Phrases (Profile): " + ", ".join(active.forbidden_phrases[:15]))
    if active.preferred_terms:
        parts.append("Preferred Vocabulary: " + ", ".join(active.preferred_terms[:15]))

    for g in guides:
        scope_desc = (
            "All Fields"
            if g.scope_mode == "all"
            else (
                f"All {g.scope_mode.title()}"
                if g.scope_mode in BOOK_CATEGORIES
                else ", ".join(GENRE_MODULE_BY_ID[f].label for f in g.applied_fields if f in GENRE_MODULE_BY_ID)
            )
        )
        g_lines = [f"FIELD STYLE GUIDE [{g.name}] (Applies to: {scope_desc}):"]
        if g.rules_text:
            g_lines.append(g.rules_text)
        extra: List[str] = []
        if g.forbidden_phrases:
            extra.append("NEVER use: " + ", ".join(g.forbidden_phrases[:15]))
        if g.required_terms:
            extra.append("Include terms: " + ", ".join(g.required_terms[:10]))
        if g.forbid_first_person:
            extra.append("Third-person narration only (no I/me/my/we/our)")
        if g.forbid_second_person:
            extra.append("No second-person address (no you/your)")
        if extra:
            g_lines.append("Hard Gate Rules: " + "; ".join(extra) + ".")
        parts.append("\n".join(g_lines))

    if (project_style_guide or "").strip():
        parts.append(f"BOOK-SPECIFIC STYLE NOTES:\n{project_style_guide.strip()}")

    return "\n\n".join(parts).strip()
