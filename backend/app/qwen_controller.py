"""Pure Local Qwen-Only Deterministic Stage-Gated Controller for AI Book Writer.

100% local Qwen via Ollama — zero external cloud LLM APIs or third-party plugins.

Enforced deterministic gates on every generation:
  1. Strict Qwen-Only Model Allowlist (default: qwen3:4b) — blocks any non-Qwen model.
  2. Local-Only Ollama Endpoint Boundary — refuses public cloud hosts by default.
  3. True Sequential Stage-Gate Machine:
       CONCEPT -> OUTLINE -> BEAT_PLAN (150-250 beats) -> BEAT_DRAFT -> EDIT / CONTINUITY
     Jumping ahead of an unpassed stage gate is hard-blocked (STAGE_GATE_LOCKED).
  4. Beat-Level Chunking with Word Floors (700-1000 words/beat) + Strict "No Wrap-Up"
     rule on all non-final beats.
  5. Rolling State Ledger + ~1,500-word Verbatim Prose Anchor injected into every beat.
  6. Deterministic Anti-LLM Style Gate (style_gate.py): fast Python linter that runs
     BEFORE committing any beat, auto-rejecting and regenerating chunks with em dashes,
     discipline signposting, filler openers, narrative bullets, recap endings, or
     word counts below min_words.
  7. Concurrency Semaphore, Sliding-Window RPM, Per-Session Step/Token Budgets,
     Emergency Kill Switch, <think> tag sanitizer, and SQLite-persisted UI configuration.
"""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import ipaddress
import json
import os
import random
import re
import socket
import time
from typing import Any, AsyncGenerator, Deque, Dict, Iterable, List, Optional, Tuple
import urllib.parse

import httpx

from .book_ledger import BookLedgerStore, book_ledger
from .style_gate import StyleGateResult, StyleGateRules, count_words, lint_beat_prose


DEFAULT_QWEN_MODEL = "qwen3:4b"

ALLOWED_QWEN_MODELS: Tuple[str, ...] = (
    "qwen3:4b",
    "qwen3:8b",
    "qwen3:14b",
    "qwen2.5:3b",
    "qwen2.5:7b",
    "qwen2.5:14b",
    "qwen2.5:32b",
)

_QWEN_TAG_RE = re.compile(r"^qwen[0-9.]*(?::[a-zA-Z0-9._-]+)?$")
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)


class ControllerPolicyError(RuntimeError):
    """Raised when a request violates Qwen controller policy, stage gates, or budgets."""

    def __init__(self, message: str, *, code: str = "CONTROLLER_POLICY_BLOCKED"):
        super().__init__(message)
        self.code = code


class QwenBackendError(RuntimeError):
    """Raised when local Ollama Qwen cannot complete a call."""


class BookStage(str, Enum):
    """Strict sequential deterministic stages governing what Qwen may do at any moment."""

    CONCEPT = "concept"
    OUTLINE = "outline"
    BEAT_PLAN = "beat_plan"
    BEAT_DRAFT = "beat_draft"
    EDIT = "edit"
    CONTINUITY = "continuity"
    QUICK_TEST = "quick_test"


STAGE_ORDER: Tuple[BookStage, ...] = (
    BookStage.CONCEPT,
    BookStage.OUTLINE,
    BookStage.BEAT_PLAN,
    BookStage.BEAT_DRAFT,
    BookStage.EDIT,
    BookStage.CONTINUITY,
)

STAGE_PREREQUISITES: Dict[BookStage, Tuple[BookStage, ...]] = {
    BookStage.CONCEPT: (),
    BookStage.OUTLINE: (BookStage.CONCEPT,),
    BookStage.BEAT_PLAN: (BookStage.OUTLINE,),
    BookStage.BEAT_DRAFT: (BookStage.BEAT_PLAN,),
    BookStage.EDIT: (BookStage.BEAT_DRAFT,),
    BookStage.CONTINUITY: (BookStage.BEAT_DRAFT,),
    BookStage.QUICK_TEST: (),
}


@dataclass(frozen=True)
class StageSpec:
    """Hard per-stage limits enforced by the deterministic controller."""

    stage: BookStage
    max_tokens: int
    temperature: float
    max_prompt_chars: int
    require_json: bool
    system_contract: str


STAGE_SPECS: Dict[BookStage, StageSpec] = {
    BookStage.CONCEPT: StageSpec(
        stage=BookStage.CONCEPT,
        max_tokens=1400,
        temperature=0.55,
        max_prompt_chars=16_000,
        require_json=True,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage CONCEPT. "
            "Your ONLY permitted action is producing story concepts as valid JSON with keys: "
            "themes, conflict, character_arcs, hooks. Do NOT write prose chapters or meta-commentary."
        ),
    ),
    BookStage.OUTLINE: StageSpec(
        stage=BookStage.OUTLINE,
        max_tokens=4096,
        temperature=0.60,
        max_prompt_chars=24_000,
        require_json=False,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage OUTLINE. "
            "Your ONLY permitted action is creating a structured chapter-by-chapter book outline "
            "matching the brief and concepts. Do NOT draft full prose chapters."
        ),
    ),
    BookStage.BEAT_PLAN: StageSpec(
        stage=BookStage.BEAT_PLAN,
        max_tokens=3072,
        temperature=0.45,
        max_prompt_chars=28_000,
        require_json=True,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage BEAT_PLAN. "
            "Your ONLY permitted action is decomposing the requested chapter segment into granular "
            "700-1000 word narrative beats returned strictly as JSON: "
            '{"beats": [{"title": "...", "objective": "...", "is_narrative": true}]}.'
        ),
    ),
    BookStage.BEAT_DRAFT: StageSpec(
        stage=BookStage.BEAT_DRAFT,
        max_tokens=2400,
        temperature=0.68,
        max_prompt_chars=40_000,
        require_json=False,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage BEAT_DRAFT. "
            "Write ONLY the single requested beat as continuous literary or expository prose. "
            "STRICT RULES: "
            "1) Meet or exceed the required minimum word floor (700-1000 words). "
            "2) NEVER use em dashes (— or --). Use commas, periods, colons, or parentheses. "
            "3) NEVER use discipline signposting ('from an economic perspective', 'through the lens of', 'as discussed above'). "
            "4) NEVER open any paragraph with LLM filler ('In today's', 'It is worth noting', 'Delving into', 'Notably,', 'Ultimately,', 'Furthermore,'). "
            "5) NEVER use bullet points or numbered lists in narrative prose. "
            "6) On NON-FINAL beats, NEVER wrap up, summarize, or conclude; keep active momentum flowing straight into the next beat. "
            "7) Never contradict the Locked Rolling State Ledger and continue seamlessly from the Verbatim Prose Anchor."
        ),
    ),
    BookStage.EDIT: StageSpec(
        stage=BookStage.EDIT,
        max_tokens=3000,
        temperature=0.35,
        max_prompt_chars=36_000,
        require_json=False,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage EDIT. "
            "Your ONLY permitted action is revising the supplied text under the requested edit mode "
            "while preserving voice, ledger facts, and zero-em-dash anti-LLM style rules."
        ),
    ),
    BookStage.CONTINUITY: StageSpec(
        stage=BookStage.CONTINUITY,
        max_tokens=1600,
        temperature=0.20,
        max_prompt_chars=36_000,
        require_json=True,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage CONTINUITY. "
            "Your ONLY permitted action is auditing supplied beats against the locked state ledger "
            "and returning valid JSON with keys: inconsistencies, suggestions, timeline_issues, "
            "character_issues, confidence_score."
        ),
    ),
    BookStage.QUICK_TEST: StageSpec(
        stage=BookStage.QUICK_TEST,
        max_tokens=1600,
        temperature=0.65,
        max_prompt_chars=12_000,
        require_json=False,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage QUICK_TEST. "
            "Write clear, grounded, continuous prose directly on the given topic meeting the exact word floor. "
            "NEVER use em dashes, bullet lists, discipline signposting, AI filler openers, or assistant preamble."
        ),
    ),
}

QUICK_TEST_TOPICS: Tuple[str, ...] = (
    "How winter icebreakers keep Great Lakes shipping lanes open through February",
    "How nineteenth-century Fresnel lenses kept lighthouse beams visible through coastal fog",
    "The craft of building dry-stone farm walls that stand for a century without mortar",
    "How small-town grain elevators shaped branch railroads across the upper Midwest",
    "Why split white-cedar roof shingles outlast pine in wet northern lakeshore climates",
    "How hand-forged cast-iron skillets build a polymer patina over decades of heat",
    "How logging river drives moved white pine down Michigan rivers during the spring thaw",
    "Why traditional hand-cut mortise and tenon timber frames stay tight without metal bolts",
)


@dataclass
class ControllerPolicy:
    """UI-configurable guardrails enforced by the pure local Qwen controller."""

    default_model: str = DEFAULT_QWEN_MODEL
    ollama_url: str = "http://127.0.0.1:11434"
    max_concurrent: int = 1
    max_rpm: int = 20
    max_steps_per_session: int = 350
    max_session_tokens: int = 500_000
    request_timeout_s: float = 180.0
    strip_think_tags: bool = True
    allow_custom_qwen_tag: bool = False
    allow_remote_host: bool = False
    paused: bool = False
    # Stage-gating + Beat-Level Chunking + Prose Anchor + Anti-LLM Style Gate
    enforce_stage_gates: bool = True
    target_beats: int = 180
    min_words: int = 750
    target_words: int = 850
    max_words: int = 1000
    prose_anchor_words: int = 1500
    max_beat_retries: int = 3
    ban_em_dashes: bool = True
    ban_discipline_signposting: bool = True
    ban_filler_openers: bool = True
    ban_narrative_bullets: bool = True
    ban_nonfinal_wrapup: bool = True
    allowed_stages: Tuple[BookStage, ...] = (*STAGE_ORDER, BookStage.QUICK_TEST)

    @classmethod
    def from_dict(cls, cfg: Dict[str, Any]) -> "ControllerPolicy":
        return cls(
            default_model=str(cfg.get("default_model") or DEFAULT_QWEN_MODEL).strip(),
            ollama_url=str(cfg.get("ollama_url") or "http://127.0.0.1:11434").strip().rstrip("/"),
            max_concurrent=max(1, min(4, int(cfg.get("max_concurrent") or 1))),
            max_rpm=max(1, min(120, int(cfg.get("max_rpm") or 20))),
            max_steps_per_session=max(1, min(1000, int(cfg.get("max_steps_per_session") or 350))),
            max_session_tokens=max(5000, min(5_000_000, int(cfg.get("max_session_tokens") or 500_000))),
            request_timeout_s=max(10.0, min(900.0, float(cfg.get("request_timeout_s") or 180.0))),
            strip_think_tags=bool(cfg.get("strip_think_tags", True)),
            allow_custom_qwen_tag=bool(cfg.get("allow_custom_qwen_tag", False)),
            allow_remote_host=bool(cfg.get("allow_remote_host", False)),
            paused=bool(cfg.get("paused", False)),
            enforce_stage_gates=bool(cfg.get("enforce_stage_gates", True)),
            target_beats=max(150, min(250, int(cfg.get("target_beats") or 180))),
            min_words=max(700, min(1000, int(cfg.get("min_words") or 750))),
            target_words=max(700, min(1000, int(cfg.get("target_words") or 850))),
            max_words=max(700, min(1500, int(cfg.get("max_words") or 1000))),
            prose_anchor_words=max(500, min(3000, int(cfg.get("prose_anchor_words") or 1500))),
            max_beat_retries=max(1, min(8, int(cfg.get("max_beat_retries") or 3))),
            ban_em_dashes=bool(cfg.get("ban_em_dashes", True)),
            ban_discipline_signposting=bool(cfg.get("ban_discipline_signposting", True)),
            ban_filler_openers=bool(cfg.get("ban_filler_openers", True)),
            ban_narrative_bullets=bool(cfg.get("ban_narrative_bullets", True)),
            ban_nonfinal_wrapup=bool(cfg.get("ban_nonfinal_wrapup", True)),
        )

    def to_config_dict(self) -> Dict[str, Any]:
        return {
            "default_model": self.default_model,
            "ollama_url": self.ollama_url,
            "max_concurrent": self.max_concurrent,
            "max_rpm": self.max_rpm,
            "max_steps_per_session": self.max_steps_per_session,
            "max_session_tokens": self.max_session_tokens,
            "request_timeout_s": self.request_timeout_s,
            "strip_think_tags": self.strip_think_tags,
            "allow_custom_qwen_tag": self.allow_custom_qwen_tag,
            "allow_remote_host": self.allow_remote_host,
            "paused": self.paused,
            "enforce_stage_gates": self.enforce_stage_gates,
            "target_beats": self.target_beats,
            "min_words": self.min_words,
            "target_words": self.target_words,
            "max_words": self.max_words,
            "prose_anchor_words": self.prose_anchor_words,
            "max_beat_retries": self.max_beat_retries,
            "ban_em_dashes": self.ban_em_dashes,
            "ban_discipline_signposting": self.ban_discipline_signposting,
            "ban_filler_openers": self.ban_filler_openers,
            "ban_narrative_bullets": self.ban_narrative_bullets,
            "ban_nonfinal_wrapup": self.ban_nonfinal_wrapup,
        }

    def style_rules(self, *, min_words_override: Optional[int] = None) -> StyleGateRules:
        mw = max(700, min(1000, int(min_words_override))) if min_words_override else self.min_words
        return StyleGateRules(
            min_words=mw,
            max_words=max(mw + 200, self.max_words),
            ban_em_dashes=self.ban_em_dashes,
            ban_discipline_signposting=self.ban_discipline_signposting,
            ban_filler_openers=self.ban_filler_openers,
            ban_narrative_bullets=self.ban_narrative_bullets,
            ban_nonfinal_wrapup=self.ban_nonfinal_wrapup,
        )


@dataclass
class SessionBudgetState:
    """Tracks per-session steps, tokens, and passed stage gates."""

    steps_used: int = 0
    tokens_used: int = 0
    passed_gates: List[str] = field(default_factory=list)
    last_stage: str = ""
    updated_at: float = field(default_factory=time.time)


def strip_think_tags(text: str) -> str:
    """Remove Qwen3 <think>...</think> blocks cleanly without altering book prose."""
    if not text:
        return ""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    if "<think>" in cleaned.lower() and "</think>" not in cleaned.lower():
        idx = cleaned.lower().find("<think>")
        cleaned = cleaned[:idx]
    return cleaned.strip()


def validate_qwen_model(model: Optional[str], *, policy: Optional[ControllerPolicy] = None) -> str:
    """Enforce strict Qwen-only model allowlist — blocks non-Qwen models."""
    eff_policy = policy or ControllerPolicy()
    candidate = (model or eff_policy.default_model or DEFAULT_QWEN_MODEL).strip()
    low = candidate.lower()
    if low.startswith("ollama/"):
        candidate = candidate.split("/", 1)[1].strip()
        low = candidate.lower()
    if candidate in ALLOWED_QWEN_MODELS:
        return candidate
    if eff_policy.allow_custom_qwen_tag and _QWEN_TAG_RE.match(low):
        return candidate
    raise ControllerPolicyError(
        f"Model '{candidate}' is blocked by the Qwen controller. "
        f"Allowed local Qwen models: {', '.join(ALLOWED_QWEN_MODELS)}.",
        code="MODEL_NOT_ALLOWED",
    )


def validate_endpoint_url(url: str, *, allow_remote: bool = False) -> str:
    """Enforce local-only Ollama endpoint boundary (loopback or private LAN/Docker host)."""
    parsed = urllib.parse.urlsplit((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ControllerPolicyError(f"Invalid Ollama endpoint URL: {url!r}", code="INVALID_ENDPOINT")
    host = parsed.hostname.lower()
    if allow_remote:
        return url.rstrip("/")
    local_aliases = {"localhost", "127.0.0.1", "::1", "host.docker.internal", "ollama"}
    if host in local_aliases:
        return url.rstrip("/")
    try:
        addrs = [ipaddress.ip_address(info[4][0]) for info in socket.getaddrinfo(host, parsed.port or 80)]
    except OSError as exc:
        raise ControllerPolicyError(
            f"Cannot resolve local Ollama host '{host}'. Configure Ollama URL in the Web UI.",
            code="ENDPOINT_UNRESOLVABLE",
        ) from exc
    if not addrs or any(not (a.is_loopback or a.is_private) for a in addrs):
        raise ControllerPolicyError(
            f"Refusing non-local host '{host}'. Only local Qwen/Ollama endpoints are allowed.",
            code="REMOTE_HOST_BLOCKED",
        )
    return url.rstrip("/")


class QwenBookController:
    """Central deterministic stage-gated controller governing every local Qwen call."""

    def __init__(
        self,
        policy: Optional[ControllerPolicy] = None,
        *,
        ledger: Optional[BookLedgerStore] = None,
    ):
        self.ledger = ledger or book_ledger
        if policy is not None:
            self.policy = policy
        else:
            cfg = self.ledger.load_controller_config()
            # Optional initial env overrides if user explicitly set them in Docker/container
            if os.getenv("QWEN_MODEL"):
                cfg["default_model"] = os.getenv("QWEN_MODEL")
            if os.getenv("QWEN_OLLAMA_URL") or os.getenv("OLLAMA_URL"):
                cfg["ollama_url"] = os.getenv("QWEN_OLLAMA_URL") or os.getenv("OLLAMA_URL")
            self.policy = ControllerPolicy.from_dict(cfg)
        self._semaphore = asyncio.Semaphore(self.policy.max_concurrent)
        self._rpm_timestamps: Deque[float] = deque()
        self._sessions: Dict[str, SessionBudgetState] = {}
        self._audit_log: Deque[Dict[str, Any]] = deque(maxlen=250)
        self._active_calls: int = 0
        self._paused: bool = bool(self.policy.paused)

    # ------------------------------------------------------------------
    # Live UI Configuration & Model Discovery (Zero Terminal Needed)
    # ------------------------------------------------------------------

    def get_config(self) -> Dict[str, Any]:
        return self.policy.to_config_dict()

    def update_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Validate, persist to SQLite, and live-apply controller settings from the Web UI."""
        merged = dict(self.policy.to_config_dict())
        merged.update(updates or {})
        candidate_policy = ControllerPolicy.from_dict(merged)
        # Validate model allowlist & local Ollama endpoint BEFORE saving
        candidate_policy.default_model = validate_qwen_model(
            candidate_policy.default_model, policy=candidate_policy
        )
        candidate_policy.ollama_url = validate_endpoint_url(
            candidate_policy.ollama_url, allow_remote=candidate_policy.allow_remote_host
        )
        saved = self.ledger.save_controller_config(candidate_policy.to_config_dict())
        prev_conc = self.policy.max_concurrent
        self.policy = ControllerPolicy.from_dict(saved)
        self._paused = bool(self.policy.paused)
        if self.policy.max_concurrent != prev_conc:
            self._semaphore = asyncio.Semaphore(self.policy.max_concurrent)
        self._record_audit(
            session_id="system",
            stage="config",
            model=self.policy.default_model,
            status="updated",
            reason=f"Updated controller config via UI (model={self.policy.default_model}, min_words={self.policy.min_words}, beats={self.policy.target_beats})",
        )
        return self.policy.to_config_dict()

    async def list_local_qwen_models(self, *, client: Optional[httpx.AsyncClient] = None) -> Dict[str, Any]:
        """Query local Ollama /api/tags and return installed Qwen models + allowlist."""
        endpoint = validate_endpoint_url(
            self.policy.ollama_url, allow_remote=self.policy.allow_remote_host
        )
        installed: List[str] = []
        reachable = False
        error_msg = ""
        owns = client is None
        cli = client or httpx.AsyncClient(timeout=4.0)
        try:
            resp = await cli.get(f"{endpoint}/api/tags")
            resp.raise_for_status()
            reachable = True
            for item in (resp.json().get("models") or []):
                name = str((item or {}).get("name") or "").strip()
                if name and name.lower().startswith("qwen"):
                    installed.append(name)
        except Exception as exc:
            error_msg = str(exc)
        finally:
            if owns:
                await cli.aclose()

        combined = list(dict.fromkeys(installed + list(ALLOWED_QWEN_MODELS)))
        return {
            "ollama_url": endpoint,
            "ollama_reachable": reachable,
            "installed_qwen_models": installed,
            "allowed_models": combined,
            "default_model": self.policy.default_model,
            "error": error_msg or None,
        }

    # ------------------------------------------------------------------
    # Kill Switch & Introspection
    # ------------------------------------------------------------------

    def pause(self, reason: str = "Manual controller pause") -> Dict[str, Any]:
        self._paused = True
        self.policy.paused = True
        self.ledger.save_controller_config({"paused": True})
        self._record_audit(
            session_id="system",
            stage="controller",
            model=self.policy.default_model,
            status="paused",
            reason=reason,
        )
        return self.status()

    def resume(self) -> Dict[str, Any]:
        self._paused = False
        self.policy.paused = False
        self.ledger.save_controller_config({"paused": False})
        self._record_audit(
            session_id="system",
            stage="controller",
            model=self.policy.default_model,
            status="resumed",
            reason="Controller resumed",
        )
        return self.status()

    def status(self) -> Dict[str, Any]:
        now = time.time()
        self._prune_rpm(now)
        return {
            "provider": "local_qwen_ollama",
            "default_model": self.policy.default_model,
            "allowed_models": list(ALLOWED_QWEN_MODELS),
            "ollama_url": self.policy.ollama_url,
            "paused": self._paused,
            "active_calls": self._active_calls,
            "stage_order": [s.value for s in STAGE_ORDER],
            "stage_prerequisites": {k.value: [p.value for p in v] for k, v in STAGE_PREREQUISITES.items()},
            "config": self.policy.to_config_dict(),
            "limits": {
                "max_concurrent": self.policy.max_concurrent,
                "max_rpm": self.policy.max_rpm,
                "rpm_used_last_60s": len(self._rpm_timestamps),
                "max_steps_per_session": self.policy.max_steps_per_session,
                "max_session_tokens": self.policy.max_session_tokens,
                "request_timeout_s": self.policy.request_timeout_s,
                "strip_think_tags": self.policy.strip_think_tags,
            },
            "active_sessions": len(self._sessions),
            "recent_audit": list(self._audit_log)[-25:],
        }

    def get_session_state(self, session_id: str) -> SessionBudgetState:
        sid = str(session_id or "default")
        if sid not in self._sessions:
            self._sessions[sid] = SessionBudgetState()
        return self._sessions[sid]

    def mark_session_gate_passed(self, session_id: str, stage: BookStage) -> None:
        sess = self.get_session_state(session_id)
        if stage.value not in sess.passed_gates:
            sess.passed_gates.append(stage.value)

    def _prune_rpm(self, now: float) -> None:
        cutoff = now - 60.0
        while self._rpm_timestamps and self._rpm_timestamps[0] < cutoff:
            self._rpm_timestamps.popleft()

    def _record_audit(
        self,
        *,
        session_id: str,
        stage: str,
        model: str,
        status: str,
        prompt_chars: int = 0,
        completion_tokens: int = 0,
        duration_ms: int = 0,
        reason: str = "",
    ) -> None:
        self._audit_log.append(
            {
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "session_id": str(session_id or "default")[:64],
                "stage": stage,
                "model": model,
                "status": status,
                "prompt_chars": int(prompt_chars),
                "completion_tokens": int(completion_tokens),
                "duration_ms": int(duration_ms),
                "reason": reason[:280],
            }
        )

    # ------------------------------------------------------------------
    # Preflight Deterministic Stage-Gate & Policy Gatekeeper
    # ------------------------------------------------------------------

    def preflight(
        self,
        *,
        stage: BookStage,
        prompt: str,
        model: Optional[str] = None,
        session_id: str = "default",
        passed_gates: Optional[Iterable[str]] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> Tuple[str, StageSpec, int, float, str]:
        """Enforce kill switch, Qwen allowlist, sequential stage prerequisites, prompt caps, RPM & budgets."""
        if self._paused:
            self._record_audit(
                session_id=session_id,
                stage=stage.value,
                model=str(model or self.policy.default_model),
                status="blocked",
                reason="Controller kill-switch is paused",
            )
            raise ControllerPolicyError(
                "Qwen controller is PAUSED. Resume it from the Web UI before generating.",
                code="CONTROLLER_PAUSED",
            )

        if stage not in self.policy.allowed_stages:
            raise ControllerPolicyError(
                f"Stage '{stage.value}' is disabled in controller policy.",
                code="STAGE_DISABLED",
            )

        resolved_model = validate_qwen_model(model, policy=self.policy)
        spec = STAGE_SPECS[stage]
        sess = self.get_session_state(session_id)

        # TRUE SEQUENTIAL STAGE-GATE ENFORCEMENT
        if self.policy.enforce_stage_gates:
            known_passed = set(sess.passed_gates)
            if passed_gates is not None:
                known_passed.update(str(g) for g in passed_gates)
            missing = [req.value for req in STAGE_PREREQUISITES.get(stage, ()) if req.value not in known_passed]
            if missing:
                msg = (
                    f"Stage gate LOCKED: cannot enter '{stage.value}' until prerequisite gate(s) pass: "
                    f"{', '.join(missing)}."
                )
                self._record_audit(
                    session_id=session_id,
                    stage=stage.value,
                    model=resolved_model,
                    status="gate_locked",
                    reason=msg,
                )
                raise ControllerPolicyError(msg, code="STAGE_GATE_LOCKED")

        clean_prompt = str(prompt or "").strip()
        if not clean_prompt:
            raise ControllerPolicyError("Prompt cannot be empty.", code="EMPTY_PROMPT")
        if len(clean_prompt) > spec.max_prompt_chars:
            self._record_audit(
                session_id=session_id,
                stage=stage.value,
                model=resolved_model,
                status="blocked",
                prompt_chars=len(clean_prompt),
                reason=f"Prompt length {len(clean_prompt)} exceeds {stage.value} cap {spec.max_prompt_chars}",
            )
            raise ControllerPolicyError(
                f"Prompt length ({len(clean_prompt)} chars) exceeds {stage.value} cap ({spec.max_prompt_chars} chars).",
                code="PROMPT_TOO_LARGE",
            )

        now = time.time()
        self._prune_rpm(now)
        if len(self._rpm_timestamps) >= self.policy.max_rpm:
            self._record_audit(
                session_id=session_id,
                stage=stage.value,
                model=resolved_model,
                status="blocked",
                reason=f"RPM cap ({self.policy.max_rpm}/min) reached",
            )
            raise ControllerPolicyError(
                f"Qwen controller rate limit reached ({self.policy.max_rpm} requests/minute).",
                code="RATE_LIMIT_EXCEEDED",
            )

        if sess.steps_used >= self.policy.max_steps_per_session:
            raise ControllerPolicyError(
                f"Session step limit reached ({self.policy.max_steps_per_session} steps).",
                code="SESSION_STEP_LIMIT",
            )
        if sess.tokens_used >= self.policy.max_session_tokens:
            raise ControllerPolicyError(
                f"Session token limit reached ({self.policy.max_session_tokens} tokens).",
                code="SESSION_TOKEN_LIMIT",
            )

        eff_max_tokens = max(64, min(int(max_tokens or spec.max_tokens), spec.max_tokens))
        eff_max_tokens = min(eff_max_tokens, max(64, self.policy.max_session_tokens - sess.tokens_used))
        eff_temp = spec.temperature if temperature is None else max(0.0, min(1.0, float(temperature)))
        eff_temp = min(eff_temp, round(spec.temperature + 0.15, 2))

        endpoint = validate_endpoint_url(
            self.policy.ollama_url, allow_remote=self.policy.allow_remote_host
        )

        self._rpm_timestamps.append(now)
        sess.steps_used += 1
        sess.last_stage = stage.value
        sess.updated_at = now
        return resolved_model, spec, eff_max_tokens, eff_temp, endpoint

    # ------------------------------------------------------------------
    # Pure Local Ollama Qwen Generation (Non-Streaming)
    # ------------------------------------------------------------------

    async def generate(
        self,
        *,
        stage: BookStage,
        prompt: str,
        model: Optional[str] = None,
        session_id: str = "default",
        passed_gates: Optional[Iterable[str]] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        extra_system: str = "",
        auto_pass_gate: bool = True,
        client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Run one bounded, stage-locked local Qwen (Ollama) completion."""
        resolved_model, spec, eff_max_tokens, eff_temp, endpoint = self.preflight(
            stage=stage,
            prompt=prompt,
            model=model,
            session_id=session_id,
            passed_gates=passed_gates,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        system_msg = spec.system_contract
        if extra_system.strip():
            system_msg = f"{system_msg}\n\n{extra_system.strip()}"

        t0 = time.perf_counter()
        async with self._semaphore:
            self._active_calls += 1
            owns = client is None
            cli = client or httpx.AsyncClient(timeout=self.policy.request_timeout_s)
            try:
                payload: Dict[str, Any] = {
                    "model": resolved_model,
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                    "options": {
                        "num_predict": eff_max_tokens,
                        "temperature": eff_temp,
                    },
                }
                if spec.require_json:
                    payload["format"] = "json"
                resp = await cli.post(f"{endpoint}/api/chat", json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = str((data.get("message") or {}).get("content") or "")
                prompt_tok = int(data.get("prompt_eval_count") or max(1, len(prompt) // 4))
                comp_tok = int(data.get("eval_count") or max(1, len(text) // 4))
            except Exception as exc:
                dur_ms = int((time.perf_counter() - t0) * 1000)
                self._record_audit(
                    session_id=session_id,
                    stage=stage.value,
                    model=resolved_model,
                    status="error",
                    prompt_chars=len(prompt),
                    duration_ms=dur_ms,
                    reason=str(exc),
                )
                raise QwenBackendError(f"Local Ollama Qwen call failed ({resolved_model}): {exc}") from exc
            finally:
                self._active_calls = max(0, self._active_calls - 1)
                if owns:
                    await cli.aclose()

        if self.policy.strip_think_tags:
            text = strip_think_tags(text)

        sess = self.get_session_state(session_id)
        sess.tokens_used += int(prompt_tok) + int(comp_tok)
        if auto_pass_gate and stage.value not in sess.passed_gates:
            sess.passed_gates.append(stage.value)
        dur_ms = int((time.perf_counter() - t0) * 1000)
        self._record_audit(
            session_id=session_id,
            stage=stage.value,
            model=resolved_model,
            status="ok",
            prompt_chars=len(prompt),
            completion_tokens=comp_tok,
            duration_ms=dur_ms,
        )
        return {
            "content": text,
            "model": resolved_model,
            "stage": stage.value,
            "usage": {
                "prompt_tokens": int(prompt_tok),
                "completion_tokens": int(comp_tok),
                "total_tokens": int(prompt_tok) + int(comp_tok),
            },
            "duration_ms": dur_ms,
        }

    # ------------------------------------------------------------------
    # Pure Local Ollama Qwen Streaming (SSE)
    # ------------------------------------------------------------------

    async def stream_generate(
        self,
        *,
        stage: BookStage,
        prompt: str,
        model: Optional[str] = None,
        session_id: str = "default",
        passed_gates: Optional[Iterable[str]] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        extra_system: str = "",
        client: Optional[httpx.AsyncClient] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream tokens from local Ollama Qwen under strict stage, concurrency & token limits."""
        resolved_model, spec, eff_max_tokens, eff_temp, endpoint = self.preflight(
            stage=stage,
            prompt=prompt,
            model=model,
            session_id=session_id,
            passed_gates=passed_gates,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        system_msg = spec.system_contract
        if extra_system.strip():
            system_msg = f"{system_msg}\n\n{extra_system.strip()}"

        t0 = time.perf_counter()
        prompt_tokens = max(1, len(prompt) // 4)
        completion_tokens = 0
        in_think = False
        think_buf = ""

        async with self._semaphore:
            self._active_calls += 1
            owns = client is None
            cli = client or httpx.AsyncClient(timeout=self.policy.request_timeout_s)
            try:
                payload = {
                    "model": resolved_model,
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": True,
                    "options": {
                        "num_predict": eff_max_tokens,
                        "temperature": eff_temp,
                    },
                }
                async with cli.stream("POST", f"{endpoint}/api/chat", json=payload) as resp:
                    resp.raise_for_status()
                    async for raw_line in resp.aiter_lines():
                        line = raw_line.strip()
                        if not line:
                            continue
                        chunk = json.loads(line)
                        token = str((chunk.get("message") or {}).get("content") or "")
                        if token:
                            completion_tokens += 1
                            if completion_tokens > eff_max_tokens:
                                break
                            out_tok, in_think, think_buf = self._filter_stream_token(
                                token, in_think, think_buf
                            )
                            if out_tok:
                                yield {"content": out_tok, "done": False}
                        if chunk.get("done"):
                            prompt_tokens = int(chunk.get("prompt_eval_count") or prompt_tokens)
                            completion_tokens = int(chunk.get("eval_count") or completion_tokens)
                            break
            except Exception as exc:
                dur_ms = int((time.perf_counter() - t0) * 1000)
                self._record_audit(
                    session_id=session_id,
                    stage=stage.value,
                    model=resolved_model,
                    status="error",
                    prompt_chars=len(prompt),
                    completion_tokens=completion_tokens,
                    duration_ms=dur_ms,
                    reason=str(exc),
                )
                raise QwenBackendError(f"Local Ollama Qwen stream failed ({resolved_model}): {exc}") from exc
            finally:
                self._active_calls = max(0, self._active_calls - 1)
                if owns:
                    await cli.aclose()

        sess = self.get_session_state(session_id)
        sess.tokens_used += int(prompt_tokens) + int(completion_tokens)
        if stage.value not in sess.passed_gates:
            sess.passed_gates.append(stage.value)
        dur_ms = int((time.perf_counter() - t0) * 1000)
        self._record_audit(
            session_id=session_id,
            stage=stage.value,
            model=resolved_model,
            status="ok",
            prompt_chars=len(prompt),
            completion_tokens=completion_tokens,
            duration_ms=dur_ms,
        )
        yield {
            "content": "",
            "done": True,
            "model": resolved_model,
            "usage": {
                "prompt_tokens": int(prompt_tokens),
                "completion_tokens": int(completion_tokens),
                "total_tokens": int(prompt_tokens) + int(completion_tokens),
            },
        }

    def _filter_stream_token(
        self, token: str, in_think: bool, buf: str
    ) -> Tuple[str, bool, str]:
        if not self.policy.strip_think_tags:
            return token, False, ""
        combined = buf + token
        if in_think:
            end_idx = combined.lower().find("</think>")
            if end_idx == -1:
                return "", True, combined[-16:]
            after = combined[end_idx + len("</think>") :].lstrip()
            return after, False, ""
        start_idx = combined.lower().find("<think>")
        if start_idx != -1:
            before = combined[:start_idx]
            rest = combined[start_idx + len("<think>") :]
            end_idx = rest.lower().find("</think>")
            if end_idx != -1:
                return before + rest[end_idx + len("</think>") :].lstrip(), False, ""
            return before, True, rest[-16:]
        for k in range(1, min(7, len(combined) + 1)):
            if "<think>".startswith(combined[-k:].lower()):
                return combined[:-k], False, combined[-k:]
        return combined, False, ""

    # ------------------------------------------------------------------
    # Beat-Level Chunking (150-250 Beats) + Gated Beat Drafting Loop
    # ------------------------------------------------------------------

    async def generate_beat_plan(
        self,
        project_id: str,
        *,
        target_beats: Optional[int] = None,
        model: Optional[str] = None,
        client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Stage BEAT_PLAN: Decompose book into 150-250 granular beats (700-1000 words each)."""
        proj = self.ledger.get_project(project_id)
        if not proj:
            raise ValueError(f"Book project '{project_id}' not found.")

        total_beats = max(150, min(250, int(target_beats or proj.get("target_beats") or self.policy.target_beats)))
        # Partition into 15-25 chapters (~10 beats per chapter) so local Qwen generates crisp, non-truncated beats
        beats_per_batch = 15
        num_batches = (total_beats + beats_per_batch - 1) // beats_per_batch
        all_beats: List[Dict[str, Any]] = []

        for b_idx in range(num_batches):
            need = min(beats_per_batch, total_beats - len(all_beats))
            start_num = len(all_beats) + 1
            end_num = start_num + need - 1
            chapter_num = b_idx + 1
            prompt = (
                f"Book Title: {proj['title']}\n"
                f"Brief: {proj['brief']}\n"
                f"Outline Excerpt:\n{(proj.get('outline_text') or '')[:3500]}\n\n"
                f"Generate EXACTLY {need} sequential narrative beats (Beats {start_num} to {end_num} of {total_beats}, "
                f"Section/Chapter {chapter_num}). Each beat will be drafted as 700-1000 words of sustained prose "
                "with NO wrap-up until the final beat of the book.\n"
                'Return strictly JSON: {"beats": [{"title": "...", "objective": "...", "is_narrative": true}]}'
            )
            res = await self.generate(
                stage=BookStage.BEAT_PLAN,
                prompt=prompt,
                model=model,
                session_id=project_id,
                passed_gates=proj["passed_gates"],
                auto_pass_gate=False,
                client=client,
            )
            parsed_beats: List[Dict[str, Any]] = []
            try:
                data = json.loads(res["content"])
                raw_list = data.get("beats") if isinstance(data, dict) else (data if isinstance(data, list) else [])
                for item in raw_list:
                    if isinstance(item, dict) and item.get("objective"):
                        parsed_beats.append(
                            {
                                "chapter_number": chapter_num,
                                "title": str(item.get("title") or f"Beat {start_num + len(parsed_beats)}"),
                                "objective": str(item.get("objective") or ""),
                                "is_narrative": bool(item.get("is_narrative", True)),
                            }
                        )
            except (json.JSONDecodeError, ValueError, TypeError):
                parsed_beats = []

            # Deterministically pad to exact requested beat count if Qwen returned fewer items in a batch
            while len(parsed_beats) < need:
                n = start_num + len(parsed_beats)
                parsed_beats.append(
                    {
                        "chapter_number": chapter_num,
                        "title": f"Section {chapter_num} — Beat {n}",
                        "objective": (
                            f"Advance Section {chapter_num} of '{proj['title']}' continuously from Beat {max(1, n - 1)} "
                            "with concrete scenes, causal development, and sustained prose (no summary or wrap-up)."
                        ),
                        "is_narrative": True,
                    }
                )
            all_beats.extend(parsed_beats[:need])

        saved = self.ledger.save_beat_plan(project_id, all_beats[:total_beats])
        self.mark_session_gate_passed(project_id, BookStage.BEAT_PLAN)
        self.ledger.mark_gate_passed(project_id, BookStage.BEAT_PLAN.value)
        return {
            "ok": True,
            "project_id": project_id,
            "beats_created": len(saved),
            "target_beats": total_beats,
            "beats": saved[:30],
        }

    async def draft_beat_with_gates(
        self,
        project_id: str,
        beat_index: int,
        *,
        model: Optional[str] = None,
        client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Stage BEAT_DRAFT: Draft one beat with Rolling State Ledger + ~1,500-word Prose Anchor
        + Deterministic Anti-LLM Style Gate & Word-Floor Auto-Reject/Regenerate Loop.
        """
        proj = self.ledger.get_project(project_id)
        if not proj:
            raise ValueError(f"Book project '{project_id}' not found.")
        beat = self.ledger.get_beat(project_id, beat_index)
        if not beat:
            raise ValueError(f"Beat {beat_index} not found for project '{project_id}'.")

        min_words = max(700, min(1000, int(proj.get("min_words") or self.policy.min_words)))
        target_words = max(min_words, min(1000, int(proj.get("target_words") or self.policy.target_words)))
        anchor_words_cap = max(500, min(3000, int(proj.get("prose_anchor_words") or self.policy.prose_anchor_words)))

        # 1. Rolling State Ledger + Verbatim Prose Anchor (actual preceding prose, NOT a summary)
        ledger_block = self.ledger.render_locked_ledger_prompt(project_id)
        prose_anchor = self.ledger.get_prose_anchor(
            project_id, before_beat_index=beat_index, target_words=anchor_words_cap
        )
        anchor_wc = count_words(prose_anchor)

        is_final = bool(beat["is_final"])
        is_narrative = bool(beat["is_narrative"])
        wrapup_rule = (
            "THIS IS THE FINAL BEAT OF THE BOOK: bring the narrative/argument to a grounded, earned resolution."
            if is_final
            else (
                "STRICT NO WRAP-UP RULE (NON-FINAL BEAT): DO NOT conclude, summarize, recap, or deliver "
                "takeaway morals. End mid-momentum so the next beat picks up seamlessly."
            )
        )

        base_prompt = (
            f"BOOK: {proj['title']}\n"
            f"STYLE GUIDE: {proj.get('style_guide') or 'Direct, concrete, human-cadenced prose.'}\n"
            f"BEAT {beat_index} OF {proj.get('beats_total') or self.policy.target_beats} "
            f"(Chapter {beat['chapter_number']}): {beat['title']}\n"
            f"BEAT OBJECTIVE: {beat['objective']}\n"
            f"WORD REQUIREMENT: Write between {min_words} and {target_words + 150} words "
            f"(HARD MINIMUM FLOOR: {min_words} words).\n"
            f"{wrapup_rule}\n\n"
            f"{ledger_block}\n\n"
            + (
                f"VERBATIM PRECEDING PROSE ANCHOR (LAST {anchor_wc} WORDS — CONTINUE DIRECTLY IN THIS EXACT CADENCE):\n"
                f"{prose_anchor}\n\n"
                if prose_anchor
                else "OPENING BEAT: Establish immediate grounded prose cadence from the first sentence.\n\n"
            )
            + "Write ONLY the prose for this beat now."
        )

        style_rules = self.policy.style_rules(min_words_override=min_words)
        max_retries = max(1, int(self.policy.max_beat_retries))
        last_lint: Optional[StyleGateResult] = None
        last_text = ""
        history: List[Dict[str, Any]] = []
        repair_block = ""

        for attempt in range(1, max_retries + 1):
            attempt_prompt = base_prompt if not repair_block else f"{base_prompt}\n\n{repair_block}"
            res = await self.generate(
                stage=BookStage.BEAT_DRAFT,
                prompt=attempt_prompt,
                model=model,
                session_id=project_id,
                passed_gates=proj["passed_gates"],
                auto_pass_gate=False,
                client=client,
            )
            last_text = res["content"]
            lint_res = lint_beat_prose(
                last_text,
                rules=style_rules,
                is_final_beat=is_final,
                is_narrative=is_narrative,
            )
            last_lint = lint_res
            history.append({"attempt": attempt, **lint_res.to_dict()})

            if lint_res.passed:
                committed_beat = self.ledger.commit_beat(
                    project_id,
                    beat_index,
                    prose=last_text,
                    attempts=attempt,
                    lint_report=lint_res.to_dict(),
                )
                self.mark_session_gate_passed(project_id, BookStage.BEAT_DRAFT)
                self.ledger.mark_gate_passed(project_id, BookStage.BEAT_DRAFT.value)
                self._record_audit(
                    session_id=project_id,
                    stage=BookStage.BEAT_DRAFT.value,
                    model=res["model"],
                    status="gate_passed",
                    completion_tokens=lint_res.word_count,
                    reason=f"Beat {beat_index} passed Style Gate & word floor ({lint_res.word_count}w) on attempt {attempt}",
                )
                return {
                    "ok": True,
                    "committed": True,
                    "beat_index": beat_index,
                    "word_count": lint_res.word_count,
                    "beat": committed_beat,
                    "attempts": attempt,
                    "anchor_words_used": anchor_wc,
                    "lint_report": lint_res.to_dict(),
                    "attempt_history": history,
                }

            # Gate REJECTED — log exact violations and auto-regenerate with deterministic repair prompt
            codes = ", ".join(v.code for v in lint_res.violations)
            self._record_audit(
                session_id=project_id,
                stage=BookStage.BEAT_DRAFT.value,
                model=res["model"],
                status="style_gate_rejected",
                completion_tokens=lint_res.word_count,
                reason=f"Beat {beat_index} attempt {attempt}/{max_retries} REJECTED: {codes}",
            )
            repair_block = lint_res.repair_instructions

        # All retries rejected — NEVER commit dirty prose to the draft!
        failed_report = last_lint.to_dict() if last_lint else {"passed": False, "violations": []}
        failed_beat = self.ledger.record_beat_failure(
            project_id, beat_index, attempts=max_retries, lint_report=failed_report
        )
        return {
            "ok": False,
            "committed": False,
            "beat_index": beat_index,
            "word_count": int(failed_report.get("word_count", 0)),
            "beat": failed_beat,
            "attempts": max_retries,
            "anchor_words_used": anchor_wc,
            "lint_report": failed_report,
            "attempt_history": history,
            "error": (
                f"Beat {beat_index} rejected by Deterministic Anti-LLM Style Gate after {max_retries} attempt(s): "
                + ", ".join(v["code"] for v in failed_report.get("violations", []))
            ),
        }


    async def quick_test_write(
        self,
        *,
        topic: Optional[str] = None,
        min_words: int = 500,
        model: Optional[str] = None,
        client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Standalone ~500-word topic smoke test gated by the local Qwen controller & Anti-LLM Style Gate."""
        chosen_topic = (topic or "").strip() or random.choice(QUICK_TEST_TOPICS)
        floor = max(200, min(1200, int(min_words or 500)))
        target_upper = floor + 150
        rules = StyleGateRules(
            min_words=floor,
            max_words=floor + 400,
            ban_em_dashes=self.policy.ban_em_dashes,
            ban_discipline_signposting=self.policy.ban_discipline_signposting,
            ban_filler_openers=self.policy.ban_filler_openers,
            ban_narrative_bullets=self.policy.ban_narrative_bullets,
            ban_nonfinal_wrapup=False,
        )

        max_retries = max(1, min(6, int(self.policy.max_beat_retries)))
        repair_block = ""
        history: List[Dict[str, Any]] = []
        last_prose = ""
        last_lint = None
        used_model = model or self.policy.default_model

        for attempt in range(1, max_retries + 1):
            prompt = (
                f"TOPIC: {chosen_topic}\n"
                f"LENGTH REQUIREMENT: Write at least {floor} words (aim for {floor}-{target_upper} words) "
                "of continuous, concrete, human-cadenced prose in full paragraphs.\n"
                "HARD RULES: Zero em dashes (no — or --), zero bullet or numbered lists, "
                "zero discipline signposting, zero AI filler openers, and no assistant preamble or <think> tags.\n"
            )
            if repair_block:
                prompt += f"\n{repair_block}\n"
            prompt += "\nBegin the essay directly:"

            res = await self.generate(
                stage=BookStage.QUICK_TEST,
                prompt=prompt,
                model=model,
                session_id="quick-test",
                max_tokens=max(1200, int(target_upper * 2.2)),
                client=client,
            )
            used_model = res["model"]
            prose = res["content"].strip()
            last_prose = prose
            lint_res = lint_beat_prose(
                prose,
                rules=rules,
                is_final_beat=True,
                is_narrative=True,
            )
            last_lint = lint_res
            history.append(
                {
                    "attempt": attempt,
                    "word_count": lint_res.word_count,
                    "passed": lint_res.passed,
                    "violations": [v.code for v in lint_res.violations],
                }
            )
            if lint_res.passed:
                self._record_audit(
                    session_id="quick-test",
                    stage=BookStage.QUICK_TEST.value,
                    model=used_model,
                    status="gate_passed",
                    completion_tokens=lint_res.word_count,
                    reason=f"Quick test ({floor}w floor) passed Style Gate ({lint_res.word_count}w) on attempt {attempt}",
                )
                return {
                    "ok": True,
                    "passed": True,
                    "topic": chosen_topic,
                    "model": used_model,
                    "min_words": floor,
                    "word_count": lint_res.word_count,
                    "attempts": attempt,
                    "prose": prose,
                    "lint_report": lint_res.to_dict(),
                    "attempt_history": history,
                }
            repair_block = lint_res.repair_instructions

        failed_report = last_lint.to_dict() if last_lint else {"passed": False, "violations": []}
        return {
            "ok": False,
            "passed": False,
            "topic": chosen_topic,
            "model": used_model,
            "min_words": floor,
            "word_count": int(failed_report.get("word_count", 0)),
            "attempts": max_retries,
            "prose": last_prose,
            "lint_report": failed_report,
            "attempt_history": history,
            "error": (
                f"Quick test rejected by Anti-LLM Style Gate after {max_retries} attempt(s): "
                + ", ".join(v["code"] for v in failed_report.get("violations", []))
            ),
        }


# Shared process-wide controller singleton (auto-loads SQLite UI config on startup!)
qwen_controller = QwenBookController()
