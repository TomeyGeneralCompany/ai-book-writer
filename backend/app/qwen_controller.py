"""Deterministic Qwen-Only Controller for AI Book Writer.

Replaces all third-party cloud LLM SDKs (OpenAI, Anthropic, Gemini, LiteLLM, CrewAI)
with a strict, local-first Qwen inference engine governed by a deterministic controller:

1. Model Allowlist: Only Qwen family models (default: qwen3:4b) are permitted.
   Any request targeting GPT, Claude, Gemini, or arbitrary non-Qwen models is blocked.
2. Local-Only Network Boundary: Inference endpoints must resolve to loopback or
   private LAN/Docker hosts (Ollama or local OpenAI-compatible server) unless
   QWEN_ALLOW_REMOTE_HOST=1 is explicitly set.
3. Deterministic Stage-Gating: Every generation must declare an explicit BookStage
   (CONCEPT -> OUTLINE -> CHAPTER_DRAFT -> EDIT -> CONTINUITY). Each stage enforces
   hard caps on max_tokens, temperature, prompt length, and output contract.
4. Concurrency, Rate & Budget Caps:
   - Single-flight / bounded concurrency semaphore (QWEN_MAX_CONCURRENT, default 1)
   - Sliding-window RPM limiter (QWEN_MAX_RPM, default 20)
   - Per-session step cap (QWEN_MAX_STEPS_PER_SESSION, default 50)
   - Per-session token budget (QWEN_MAX_SESSION_TOKENS, default 120000)
5. Runtime Kill Switch: pause() / resume() or QWEN_CONTROLLER_PAUSED=1 halts all
   inference immediately without restarting the server.
6. Output Sanitizer: Strips Qwen3 <think>...</think> reasoning blocks cleanly from
   book prose and JSON responses when QWEN_STRIP_THINK_TAGS=1 (default).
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
import re
import socket
import time
from typing import Any, AsyncGenerator, Deque, Dict, List, Optional, Tuple
import urllib.parse

import httpx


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
    """Raised when the local Qwen runtime (Ollama / local server) cannot complete a call."""


class BookStage(str, Enum):
    """Strict deterministic stages governing what Qwen may do at any moment."""

    CONCEPT = "concept"
    OUTLINE = "outline"
    CHAPTER_DRAFT = "chapter_draft"
    EDIT = "edit"
    CONTINUITY = "continuity"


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
            "themes, conflict, character_arcs, hooks. Do NOT write chapters, execute tools, "
            "browse URLs, or emit instructions outside this JSON contract."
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
            "matching the requested chapter count and brief. Do NOT draft full chapters, invoke "
            "tools, or deviate from the outline format."
        ),
    ),
    BookStage.CHAPTER_DRAFT: StageSpec(
        stage=BookStage.CHAPTER_DRAFT,
        max_tokens=4096,
        temperature=0.70,
        max_prompt_chars=32_000,
        require_json=False,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage CHAPTER_DRAFT. "
            "Your ONLY permitted action is drafting the single requested chapter in clean markdown "
            "prose following the provided outline, style guide, and character bible. Do NOT skip "
            "ahead to other chapters or output meta-commentary."
        ),
    ),
    BookStage.EDIT: StageSpec(
        stage=BookStage.EDIT,
        max_tokens=4096,
        temperature=0.35,
        max_prompt_chars=32_000,
        require_json=False,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage EDIT. "
            "Your ONLY permitted action is revising the supplied text under the requested edit "
            "mode (structural, line, copy, or proof) while preserving the author's voice. "
            "Do NOT invent unrelated plotlines or emit tool calls."
        ),
    ),
    BookStage.CONTINUITY: StageSpec(
        stage=BookStage.CONTINUITY,
        max_tokens=1600,
        temperature=0.20,
        max_prompt_chars=32_000,
        require_json=True,
        system_contract=(
            "You are operating inside a deterministic Book Writer controller at stage CONTINUITY. "
            "Your ONLY permitted action is auditing the supplied chapters and returning valid JSON "
            "with keys: inconsistencies, suggestions, timeline_issues, character_issues, "
            "confidence_score (0.0 to 1.0). Do NOT rewrite the book."
        ),
    ),
}


def _env_int(name: str, default: int, lo: int, hi: int) -> int:
    try:
        val = int(str(os.getenv(name, default)).strip())
    except (ValueError, TypeError):
        val = default
    return max(lo, min(hi, val))


def _env_float(name: str, default: float, lo: float, hi: float) -> float:
    try:
        val = float(str(os.getenv(name, default)).strip())
    except (ValueError, TypeError):
        val = default
    return max(lo, min(hi, val))


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


@dataclass
class ControllerPolicy:
    """Runtime guardrails enforced by the Qwen controller."""

    default_model: str = DEFAULT_QWEN_MODEL
    ollama_url: str = "http://127.0.0.1:11434"
    openai_compat_url: str = ""
    max_concurrent: int = 1
    max_rpm: int = 20
    max_steps_per_session: int = 50
    max_session_tokens: int = 120_000
    request_timeout_s: float = 180.0
    strip_think_tags: bool = True
    allow_custom_qwen_tag: bool = False
    allow_remote_host: bool = False
    paused: bool = False
    allowed_stages: Tuple[BookStage, ...] = (
        BookStage.CONCEPT,
        BookStage.OUTLINE,
        BookStage.CHAPTER_DRAFT,
        BookStage.EDIT,
        BookStage.CONTINUITY,
    )

    @classmethod
    def from_env(cls) -> "ControllerPolicy":
        raw_model = (
            os.getenv("QWEN_MODEL")
            or os.getenv("PRIMARY_MODEL")
            or os.getenv("OLLAMA_MODEL")
            or DEFAULT_QWEN_MODEL
        ).strip()
        return cls(
            default_model=raw_model or DEFAULT_QWEN_MODEL,
            ollama_url=(os.getenv("QWEN_OLLAMA_URL") or os.getenv("OLLAMA_URL") or "http://127.0.0.1:11434").strip().rstrip("/"),
            openai_compat_url=(os.getenv("QWEN_OPENAI_BASE_URL") or "").strip().rstrip("/"),
            max_concurrent=_env_int("QWEN_MAX_CONCURRENT", 1, 1, 4),
            max_rpm=_env_int("QWEN_MAX_RPM", 20, 1, 120),
            max_steps_per_session=_env_int("QWEN_MAX_STEPS_PER_SESSION", 50, 1, 500),
            max_session_tokens=_env_int("QWEN_MAX_SESSION_TOKENS", 120_000, 1000, 5_000_000),
            request_timeout_s=_env_float("QWEN_REQUEST_TIMEOUT_S", 180.0, 5.0, 900.0),
            strip_think_tags=_env_bool("QWEN_STRIP_THINK_TAGS", True),
            allow_custom_qwen_tag=_env_bool("QWEN_ALLOW_CUSTOM_TAG", False),
            allow_remote_host=_env_bool("QWEN_ALLOW_REMOTE_HOST", False),
            paused=_env_bool("QWEN_CONTROLLER_PAUSED", False),
        )


@dataclass
class SessionBudgetState:
    """Tracks per-session steps, tokens, and completed stages."""

    steps_used: int = 0
    tokens_used: int = 0
    completed_stages: List[str] = field(default_factory=list)
    last_stage: str = ""
    updated_at: float = field(default_factory=time.time)


def strip_think_tags(text: str) -> str:
    """Remove Qwen3 <think>...</think> blocks cleanly without altering book prose."""
    if not text:
        return ""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    # Handle an unclosed <think> prefix during partial outputs
    if "<think>" in cleaned.lower() and "</think>" not in cleaned.lower():
        idx = cleaned.lower().find("<think>")
        cleaned = cleaned[:idx]
    return cleaned.strip()


def validate_qwen_model(model: Optional[str], *, policy: ControllerPolicy) -> str:
    """Enforce strict Qwen-only model allowlist — blocks GPT/Claude/Gemini/arbitrary models."""
    candidate = (model or policy.default_model or DEFAULT_QWEN_MODEL).strip()
    low = candidate.lower()
    if low.startswith("ollama/"):
        candidate = candidate.split("/", 1)[1].strip()
        low = candidate.lower()
    if candidate in ALLOWED_QWEN_MODELS:
        return candidate
    if policy.allow_custom_qwen_tag and _QWEN_TAG_RE.match(low):
        return candidate
    raise ControllerPolicyError(
        f"Model '{candidate}' is blocked by the Qwen controller. "
        f"Allowed local Qwen models: {', '.join(ALLOWED_QWEN_MODELS)}.",
        code="MODEL_NOT_ALLOWED",
    )


def validate_endpoint_url(url: str, *, allow_remote: bool = False) -> str:
    """Enforce local-only inference boundary (loopback or private LAN/Docker host)."""
    parsed = urllib.parse.urlsplit((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ControllerPolicyError(f"Invalid Qwen endpoint URL: {url!r}", code="INVALID_ENDPOINT")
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
            f"Cannot resolve local Qwen host '{host}'. Set QWEN_OLLAMA_URL to a local Ollama instance.",
            code="ENDPOINT_UNRESOLVABLE",
        ) from exc
    if not addrs or any(not (a.is_loopback or a.is_private) for a in addrs):
        raise ControllerPolicyError(
            f"Refusing non-local Qwen endpoint '{host}'. Set QWEN_ALLOW_REMOTE_HOST=1 to override.",
            code="REMOTE_HOST_BLOCKED",
        )
    return url.rstrip("/")


class QwenBookController:
    """Central deterministic controller governing every Qwen call in the book writer."""

    def __init__(self, policy: Optional[ControllerPolicy] = None):
        self.policy = policy or ControllerPolicy.from_env()
        self._semaphore = asyncio.Semaphore(self.policy.max_concurrent)
        self._rpm_timestamps: Deque[float] = deque()
        self._sessions: Dict[str, SessionBudgetState] = {}
        self._audit_log: Deque[Dict[str, Any]] = deque(maxlen=200)
        self._active_calls: int = 0
        self._paused: bool = bool(self.policy.paused)

    # ------------------------------------------------------------------
    # Kill Switch & Introspection
    # ------------------------------------------------------------------

    def pause(self, reason: str = "Manual controller pause") -> Dict[str, Any]:
        self._paused = True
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
            "provider": "local_qwen",
            "default_model": self.policy.default_model,
            "allowed_models": list(ALLOWED_QWEN_MODELS),
            "ollama_url": self.policy.ollama_url,
            "openai_compat_url": self.policy.openai_compat_url or None,
            "paused": self._paused or _env_bool("QWEN_CONTROLLER_PAUSED", False),
            "active_calls": self._active_calls,
            "limits": {
                "max_concurrent": self.policy.max_concurrent,
                "max_rpm": self.policy.max_rpm,
                "rpm_used_last_60s": len(self._rpm_timestamps),
                "max_steps_per_session": self.policy.max_steps_per_session,
                "max_session_tokens": self.policy.max_session_tokens,
                "request_timeout_s": self.policy.request_timeout_s,
                "strip_think_tags": self.policy.strip_think_tags,
            },
            "allowed_stages": [s.value for s in self.policy.allowed_stages],
            "active_sessions": len(self._sessions),
            "recent_audit": list(self._audit_log)[-20:],
        }

    def get_session_state(self, session_id: str) -> SessionBudgetState:
        sid = str(session_id or "default")
        if sid not in self._sessions:
            self._sessions[sid] = SessionBudgetState()
        return self._sessions[sid]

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
                "reason": reason[:240],
            }
        )

    # ------------------------------------------------------------------
    # Preflight Deterministic Gatekeeper
    # ------------------------------------------------------------------

    def preflight(
        self,
        *,
        stage: BookStage,
        prompt: str,
        model: Optional[str] = None,
        session_id: str = "default",
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> Tuple[str, StageSpec, int, float, str]:
        """Validate kill-switch, model allowlist, stage permissions, prompt caps, RPM & budgets."""
        if self._paused or _env_bool("QWEN_CONTROLLER_PAUSED", False):
            self._record_audit(
                session_id=session_id,
                stage=stage.value,
                model=str(model or self.policy.default_model),
                status="blocked",
                reason="Controller kill-switch is paused",
            )
            raise ControllerPolicyError(
                "Qwen controller is currently PAUSED. Resume the controller before generating.",
                code="CONTROLLER_PAUSED",
            )

        if stage not in self.policy.allowed_stages:
            self._record_audit(
                session_id=session_id,
                stage=stage.value,
                model=str(model or self.policy.default_model),
                status="blocked",
                reason=f"Stage {stage.value} is disabled by policy",
            )
            raise ControllerPolicyError(
                f"Stage '{stage.value}' is not enabled in the current controller policy.",
                code="STAGE_DISABLED",
            )

        resolved_model = validate_qwen_model(model, policy=self.policy)
        spec = STAGE_SPECS[stage]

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
                reason=f"Prompt length {len(clean_prompt)} exceeds stage cap {spec.max_prompt_chars}",
            )
            raise ControllerPolicyError(
                f"Prompt length ({len(clean_prompt)} chars) exceeds {stage.value} cap ({spec.max_prompt_chars} chars).",
                code="PROMPT_TOO_LARGE",
            )

        # Sliding-window RPM cap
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

        # Per-session step & token budgets
        sess = self.get_session_state(session_id)
        if sess.steps_used >= self.policy.max_steps_per_session:
            self._record_audit(
                session_id=session_id,
                stage=stage.value,
                model=resolved_model,
                status="blocked",
                reason=f"Session step budget exhausted ({sess.steps_used}/{self.policy.max_steps_per_session})",
            )
            raise ControllerPolicyError(
                f"Session step limit reached ({self.policy.max_steps_per_session} steps).",
                code="SESSION_STEP_LIMIT",
            )
        if sess.tokens_used >= self.policy.max_session_tokens:
            self._record_audit(
                session_id=session_id,
                stage=stage.value,
                model=resolved_model,
                status="blocked",
                reason=f"Session token budget exhausted ({sess.tokens_used}/{self.policy.max_session_tokens})",
            )
            raise ControllerPolicyError(
                f"Session token limit reached ({self.policy.max_session_tokens} tokens).",
                code="SESSION_TOKEN_LIMIT",
            )

        # Clamp max_tokens and temperature strictly within the stage's ceiling
        eff_max_tokens = min(int(max_tokens or spec.max_tokens), spec.max_tokens)
        eff_max_tokens = max(64, eff_max_tokens)
        remaining_budget = max(64, self.policy.max_session_tokens - sess.tokens_used)
        eff_max_tokens = min(eff_max_tokens, remaining_budget)

        eff_temp = spec.temperature if temperature is None else max(0.0, min(1.0, float(temperature)))
        # Never allow temperature to drift wildly above stage spec
        eff_temp = min(eff_temp, round(spec.temperature + 0.15, 2))

        endpoint = validate_endpoint_url(
            self.policy.openai_compat_url or self.policy.ollama_url,
            allow_remote=self.policy.allow_remote_host,
        )

        # Reserve RPM slot and step count immediately
        self._rpm_timestamps.append(now)
        sess.steps_used += 1
        sess.last_stage = stage.value
        sess.updated_at = now
        return resolved_model, spec, eff_max_tokens, eff_temp, endpoint

    # ------------------------------------------------------------------
    # Controlled Non-Streaming Generation
    # ------------------------------------------------------------------

    async def generate(
        self,
        *,
        stage: BookStage,
        prompt: str,
        model: Optional[str] = None,
        session_id: str = "default",
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        extra_system: str = "",
        client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Run one bounded, stage-locked Qwen completion."""
        resolved_model, spec, eff_max_tokens, eff_temp, endpoint = self.preflight(
            stage=stage,
            prompt=prompt,
            model=model,
            session_id=session_id,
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
                if self.policy.openai_compat_url:
                    text, prompt_tok, comp_tok = await self._call_openai_compat(
                        cli,
                        endpoint=endpoint,
                        model=resolved_model,
                        system_msg=system_msg,
                        prompt=prompt,
                        max_tokens=eff_max_tokens,
                        temperature=eff_temp,
                    )
                else:
                    text, prompt_tok, comp_tok = await self._call_ollama(
                        cli,
                        endpoint=endpoint,
                        model=resolved_model,
                        system_msg=system_msg,
                        prompt=prompt,
                        max_tokens=eff_max_tokens,
                        temperature=eff_temp,
                        require_json=spec.require_json,
                    )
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
                raise QwenBackendError(f"Local Qwen call failed ({resolved_model}): {exc}") from exc
            finally:
                self._active_calls = max(0, self._active_calls - 1)
                if owns:
                    await cli.aclose()

        if self.policy.strip_think_tags:
            text = strip_think_tags(text)

        sess = self.get_session_state(session_id)
        sess.tokens_used += int(prompt_tok) + int(comp_tok)
        if stage.value not in sess.completed_stages:
            sess.completed_stages.append(stage.value)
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
    # Controlled Token Streaming (SSE-ready)
    # ------------------------------------------------------------------

    async def stream_generate(
        self,
        *,
        stage: BookStage,
        prompt: str,
        model: Optional[str] = None,
        session_id: str = "default",
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        extra_system: str = "",
        client: Optional[httpx.AsyncClient] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream tokens from local Qwen under strict stage, concurrency & token limits."""
        resolved_model, spec, eff_max_tokens, eff_temp, endpoint = self.preflight(
            stage=stage,
            prompt=prompt,
            model=model,
            session_id=session_id,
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
                if self.policy.openai_compat_url:
                    url = f"{endpoint}/v1/chat/completions"
                    payload: Dict[str, Any] = {
                        "model": resolved_model,
                        "messages": [
                            {"role": "system", "content": system_msg},
                            {"role": "user", "content": prompt},
                        ],
                        "max_tokens": eff_max_tokens,
                        "temperature": eff_temp,
                        "stream": True,
                    }
                    async with cli.stream("POST", url, json=payload) as resp:
                        resp.raise_for_status()
                        async for raw_line in resp.aiter_lines():
                            line = raw_line.strip()
                            if not line or not line.startswith("data:"):
                                continue
                            data_str = line[5:].strip()
                            if data_str == "[DONE]":
                                break
                            chunk = json.loads(data_str)
                            delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                            token = str(delta.get("content") or "")
                            if not token:
                                continue
                            completion_tokens += 1
                            if completion_tokens > eff_max_tokens:
                                break
                            out_tok, in_think, think_buf = self._filter_stream_token(
                                token, in_think, think_buf
                            )
                            if out_tok:
                                yield {"content": out_tok, "done": False}
                else:
                    url = f"{endpoint}/api/chat"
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
                    async with cli.stream("POST", url, json=payload) as resp:
                        resp.raise_for_status()
                        async for raw_line in resp.aiter_lines():
                            line = raw_line.strip()
                            if not line:
                                continue
                            chunk = json.loads(line)
                            msg = chunk.get("message") or {}
                            token = str(msg.get("content") or "")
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
                raise QwenBackendError(f"Local Qwen stream failed ({resolved_model}): {exc}") from exc
            finally:
                self._active_calls = max(0, self._active_calls - 1)
                if owns:
                    await cli.aclose()

        sess = self.get_session_state(session_id)
        sess.tokens_used += int(prompt_tokens) + int(completion_tokens)
        if stage.value not in sess.completed_stages:
            sess.completed_stages.append(stage.value)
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
        """Strip <think>...</think> tags incrementally during streaming."""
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
        # Hold partial "<thi" prefix safely at chunk boundaries
        for k in range(1, min(7, len(combined) + 1)):
            if "<think>".startswith(combined[-k:].lower()):
                return combined[:-k], False, combined[-k:]
        return combined, False, ""

    # ------------------------------------------------------------------
    # Low-Level Local Transport Helpers
    # ------------------------------------------------------------------

    async def _call_ollama(
        self,
        client: httpx.AsyncClient,
        *,
        endpoint: str,
        model: str,
        system_msg: str,
        prompt: str,
        max_tokens: int,
        temperature: float,
        require_json: bool = False,
    ) -> Tuple[str, int, int]:
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": temperature,
            },
        }
        if require_json:
            payload["format"] = "json"
        resp = await client.post(f"{endpoint}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()
        text = str((data.get("message") or {}).get("content") or "")
        prompt_tok = int(data.get("prompt_eval_count") or max(1, len(prompt) // 4))
        comp_tok = int(data.get("eval_count") or max(1, len(text) // 4))
        return text, prompt_tok, comp_tok

    async def _call_openai_compat(
        self,
        client: httpx.AsyncClient,
        *,
        endpoint: str,
        model: str,
        system_msg: str,
        prompt: str,
        max_tokens: int,
        temperature: float,
    ) -> Tuple[str, int, int]:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        resp = await client.post(f"{endpoint}/v1/chat/completions", json=payload)
        resp.raise_for_status()
        data = resp.json()
        text = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "")
        usage = data.get("usage") or {}
        prompt_tok = int(usage.get("prompt_tokens") or max(1, len(prompt) // 4))
        comp_tok = int(usage.get("completion_tokens") or max(1, len(text) // 4))
        return text, prompt_tok, comp_tok


# Shared process-wide controller singleton
qwen_controller = QwenBookController()
