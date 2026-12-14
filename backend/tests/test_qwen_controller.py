"""Unit tests for the Local Qwen-Only Deterministic Controller & Book Agents."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
import types
import unittest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Allow tests to run even in minimal stdlib-only environments without httpx installed
if "httpx" not in sys.modules:
    try:
        import httpx  # noqa: F401
    except ImportError:
        _h = types.ModuleType("httpx")
        class _AsyncClient:
            def __init__(self, *a, **kw): pass
            async def aclose(self): pass
        _h.AsyncClient = _AsyncClient
        sys.modules["httpx"] = _h

from app.qwen_controller import (
    ALLOWED_QWEN_MODELS,
    DEFAULT_QWEN_MODEL,
    BookStage,
    ControllerPolicy,
    ControllerPolicyError,
    QwenBookController,
    strip_think_tags,
    validate_endpoint_url,
    validate_qwen_model,
)
from app.agents.agents import BookWritingAgents, ParallelChapterWriter
from app.pricing import calculate_cost_usd, estimate_book_cost


class _FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class _FakeStreamCtx:
    def __init__(self, lines):
        self._lines = lines

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def raise_for_status(self):
        return None

    async def aiter_lines(self):
        for ln in self._lines:
            yield ln


class _FakeAsyncClient:
    def __init__(self, *, reply_text: str = '{"themes": ["freedom"], "conflict": "man vs machine"}', stream_lines=None, delay: float = 0.0):
        self.reply_text = reply_text
        self.stream_lines = stream_lines or []
        self.delay = delay
        self.calls = []
        self.in_flight = 0
        self.max_in_flight = 0

    async def post(self, url, json=None):
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        self.calls.append((url, json))
        try:
            if self.delay > 0:
                await asyncio.sleep(self.delay)
            return _FakeResponse({
                "message": {"content": self.reply_text},
                "prompt_eval_count": 40,
                "eval_count": 30,
            })
        finally:
            self.in_flight -= 1

    def stream(self, method, url, json=None):
        self.calls.append((url, json))
        return _FakeStreamCtx(self.stream_lines)

    async def aclose(self):
        return None


class TestQwenControllerGuardrails(unittest.TestCase):
    def test_qwen_only_model_allowlist_blocks_cloud_llms(self):
        policy = ControllerPolicy()
        self.assertEqual(validate_qwen_model(None, policy=policy), DEFAULT_QWEN_MODEL)
        self.assertEqual(validate_qwen_model("qwen3:8b", policy=policy), "qwen3:8b")
        self.assertEqual(validate_qwen_model("ollama/qwen2.5:7b", policy=policy), "qwen2.5:7b")

        for blocked in ("gpt-5", "gpt-4", "claude-sonnet-4-20250514", "gemini-2.5-pro", "llama3:8b"):
            with self.assertRaises(ControllerPolicyError) as ctx:
                validate_qwen_model(blocked, policy=policy)
            self.assertEqual(ctx.exception.code, "MODEL_NOT_ALLOWED")

    def test_local_endpoint_enforcement_blocks_public_hosts(self):
        self.assertEqual(validate_endpoint_url("http://127.0.0.1:11434/"), "http://127.0.0.1:11434")
        self.assertEqual(validate_endpoint_url("http://localhost:11434"), "http://localhost:11434")
        self.assertEqual(validate_endpoint_url("http://host.docker.internal:11434"), "http://host.docker.internal:11434")
        with self.assertRaises(ControllerPolicyError):
            validate_endpoint_url("https://api.openai.com")

    def test_strip_think_tags(self):
        raw = "<think>Internal chain of thought about plot</think>\n# Chapter 1\nThe rain fell."
        self.assertEqual(strip_think_tags(raw), "# Chapter 1\nThe rain fell.")

    def test_kill_switch_pause_and_resume(self):
        ctrl = QwenBookController(ControllerPolicy())
        ctrl.pause("Maintenance stop")
        with self.assertRaises(ControllerPolicyError) as ctx:
            ctrl.preflight(stage=BookStage.CONCEPT, prompt="A frontier western novel")
        self.assertEqual(ctx.exception.code, "CONTROLLER_PAUSED")

        ctrl.resume()
        model, spec, max_tok, temp, _ep = ctrl.preflight(stage=BookStage.CONCEPT, prompt="A frontier western novel")
        self.assertEqual(model, DEFAULT_QWEN_MODEL)
        self.assertLessEqual(max_tok, spec.max_tokens)
        self.assertAlmostEqual(temp, spec.temperature)

    def test_stage_prompt_cap_rate_limit_and_session_step_budget(self):
        policy = ControllerPolicy(max_rpm=2, max_steps_per_session=2, max_session_tokens=5000)
        ctrl = QwenBookController(policy)

        # Oversized prompt blocked
        with self.assertRaises(ControllerPolicyError) as ctx:
            ctrl.preflight(stage=BookStage.CONCEPT, prompt="x" * 20000)
        self.assertEqual(ctx.exception.code, "PROMPT_TOO_LARGE")

        # Disabled stage blocked
        policy_narrow = ControllerPolicy(allowed_stages=(BookStage.CONCEPT,))
        ctrl_narrow = QwenBookController(policy_narrow)
        with self.assertRaises(ControllerPolicyError) as ctx2:
            ctrl_narrow.preflight(stage=BookStage.CHAPTER_DRAFT, prompt="Write chapter 1")
        self.assertEqual(ctx2.exception.code, "STAGE_DISABLED")

        # Session step limit enforced
        ctrl.preflight(stage=BookStage.CONCEPT, prompt="brief 1", session_id="s1")
        ctrl.preflight(stage=BookStage.OUTLINE, prompt="brief 2", session_id="s1")
        with self.assertRaises(ControllerPolicyError) as ctx3:
            ctrl.preflight(stage=BookStage.CHAPTER_DRAFT, prompt="brief 3", session_id="s1")
        self.assertIn(ctx3.exception.code, ("RATE_LIMIT_EXCEEDED", "SESSION_STEP_LIMIT"))

    def test_generate_strips_think_and_enforces_single_flight_concurrency(self):
        async def _run():
            ctrl = QwenBookController(ControllerPolicy(max_concurrent=1, max_rpm=10))
            fake_cli = _FakeAsyncClient(
                reply_text="<think>planning...</think># Chapter 1\nClear prose.",
                delay=0.03,
            )
            r1, r2 = await asyncio.gather(
                ctrl.generate(stage=BookStage.CHAPTER_DRAFT, prompt="Write ch1", session_id="s_conc", client=fake_cli),
                ctrl.generate(stage=BookStage.CHAPTER_DRAFT, prompt="Write ch2", session_id="s_conc", client=fake_cli),
            )
            self.assertEqual(r1["content"], "# Chapter 1\nClear prose.")
            self.assertEqual(fake_cli.max_in_flight, 1)
            self.assertEqual(ctrl.get_session_state("s_conc").steps_used, 2)
            self.assertEqual(ctrl.get_session_state("s_conc").tokens_used, 140)
            # Confirm system contract locked to CHAPTER_DRAFT
            sent_payload = fake_cli.calls[0][1]
            self.assertEqual(sent_payload["model"], DEFAULT_QWEN_MODEL)
            self.assertIn("CHAPTER_DRAFT", sent_payload["messages"][0]["content"])

        asyncio.run(_run())

    def test_stream_generate_strips_incremental_think_tags(self):
        async def _run():
            ctrl = QwenBookController(ControllerPolicy(strip_think_tags=True))
            lines = [
                json.dumps({"message": {"content": "<thi"}, "done": False}),
                json.dumps({"message": {"content": "nk>secret thoughts</think>"}, "done": False}),
                json.dumps({"message": {"content": "## Chapter 1"}, "done": False}),
                json.dumps({"message": {"content": ": Dawn"}, "done": False}),
                json.dumps({"done": True, "prompt_eval_count": 25, "eval_count": 12}),
            ]
            fake_cli = _FakeAsyncClient(stream_lines=lines)
            out = []
            usage = None
            async for chunk in ctrl.stream_generate(
                stage=BookStage.OUTLINE, prompt="Outline a 3-chapter thriller", session_id="s_stream", client=fake_cli
            ):
                if chunk.get("content"):
                    out.append(chunk["content"])
                if chunk.get("done"):
                    usage = chunk.get("usage")
            self.assertEqual("".join(out), "## Chapter 1: Dawn")
            self.assertIsNotNone(usage)
            self.assertEqual(usage["completion_tokens"], 12)

        asyncio.run(_run())

    def test_book_writing_agents_and_parallel_writer_use_qwen_controller(self):
        async def _run():
            ctrl = QwenBookController(ControllerPolicy(max_concurrent=1))
            fake_cli = _FakeAsyncClient(reply_text='{"themes": ["grit"], "conflict": "survival"}')

            # Monkeypatch controller.generate to inject fake client
            orig_gen = ctrl.generate
            async def _wrapped_gen(**kw):
                kw["client"] = fake_cli
                return await orig_gen(**kw)
            ctrl.generate = _wrapped_gen  # type: ignore[method-assign]

            agents = BookWritingAgents(model="qwen3:4b", controller=ctrl, session_id="book1")
            concepts = await agents.generate_concepts("A Michigan homestead winter survival story")
            self.assertEqual(concepts["model"], "qwen3:4b")
            self.assertEqual(concepts["concepts"]["themes"], ["grit"])

            # Non-Qwen model rejected at agent construction time
            with self.assertRaises(ControllerPolicyError):
                BookWritingAgents(model="gpt-5", controller=ctrl)

            writer = ParallelChapterWriter(agents)
            chapters = await writer.write_chapters_parallel(
                {"chapters": [{"title": "Ch 1"}, {"title": "Ch 2"}]},
                style_guide="Crisp",
                max_parallel=4,  # Capped automatically to controller max_concurrent=1
            )
            self.assertEqual(len(chapters), 2)
            self.assertEqual(fake_cli.max_in_flight, 1)

        asyncio.run(_run())

    def test_local_qwen_pricing_is_zero_usd(self):
        for m in ALLOWED_QWEN_MODELS:
            self.assertEqual(calculate_cost_usd(m, 2000, 4000), 0.0)
        est = estimate_book_cost("qwen3:4b", target_chapters=10)
        self.assertEqual(est["estimated_usd"], 0.0)


if __name__ == "__main__":
    unittest.main()
