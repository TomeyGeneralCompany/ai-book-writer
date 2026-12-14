"""Comprehensive tests for Pure Local Qwen Controller, Sequential Stage Gates,
Beat-Level Chunking (150-250 beats + word floors), SQLite Rolling State Ledger +
Verbatim ~1,500-word Prose Anchor, UI Config Persistence, and Anti-LLM Style Gate."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

# Add backend/ to sys.path so `app.*` imports cleanly anywhere
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Lightweight httpx stub ONLY when httpx is absent in minimal test sandboxes
try:
    import httpx  # noqa: F401
except ModuleNotFoundError:
    stub = types.ModuleType("httpx")

    class _DummyResponse:
        def __init__(self, status_code=200, payload=None):
            self.status_code = status_code
            self._payload = payload or {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    class _DummyAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def post(self, *args, **kwargs):
            return _DummyResponse()

        async def get(self, *args, **kwargs):
            return _DummyResponse()

        async def aclose(self):
            return None

    stub.AsyncClient = _DummyAsyncClient
    stub.Response = _DummyResponse
    sys.modules["httpx"] = stub

from app.book_ledger import BookLedgerStore
from app.qwen_controller import (
    BookStage,
    ControllerPolicy,
    ControllerPolicyError,
    QwenBookController,
    validate_endpoint_url,
    validate_qwen_model,
)
from app.style_gate import StyleGateRules, count_words, lint_beat_prose


def _make_clean_prose(word_count: int = 820, seed_phrase: str = "copper ledger") -> str:
    """Generate clean, non-LLM-cliche narrative prose with exact >= word_count words."""
    base_sentences = [
        f"Arthur set the {seed_phrase} beside the rain-streaked window and counted the brass rivets along the spine.",
        "Outside the customs house, salt fog pressed against the brickwork and muffled the harbor bells.",
        "Three clerks worked across the oak table without looking up, trading inkwells whenever a nib ran dry.",
        "Every shipping manifest from the winter crossing carried a second margin written in pale charcoal.",
        "Clara traced the faint numbers with her thumb and noticed that two dates repeated across separate vessels.",
        "She pushed her chair back quietly, lifted the oil lamp higher, and checked the dockmaster's stamp beneath the wax.",
        "Nobody in the northern ward spoke openly about the timber barges, yet the warehouse shutters stayed bolted past noon.",
        "A courier knocked twice at the side alley door, handed over a damp parcel tied in hemp twine, and vanished into the mist.",
        "Arthur untied the cord slowly while the kettle hissed over the grate behind them.",
        "Inside lay a folded harbour chart marked with pencil soundings along the shallow reef near Point Sable.",
    ]
    paragraphs = []
    words_so_far = 0
    idx = 0
    while words_so_far < word_count:
        para_sents = []
        for _ in range(4):
            s = base_sentences[idx % len(base_sentences)]
            para_sents.append(s)
            idx += 1
        para = " ".join(para_sents)
        paragraphs.append(para)
        words_so_far += count_words(para)
    return "\n\n".join(paragraphs)


class FakeOllamaResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class FakeOllamaClient:
    """Deterministic local Ollama mock supporting /api/chat and /api/tags."""

    def __init__(self, chat_responses=None, tags_models=None):
        self.chat_responses = list(chat_responses or [])
        self.tags_models = list(tags_models or [])
        self.chat_calls = []
        self.get_calls = []

    async def post(self, url, json=None, **kwargs):
        self.chat_calls.append({"url": url, "json": json})
        if self.chat_responses:
            content = self.chat_responses.pop(0)
        else:
            content = _make_clean_prose(800)
        return FakeOllamaResponse(
            {
                "message": {"role": "assistant", "content": content},
                "prompt_eval_count": 120,
                "eval_count": 450,
            }
        )

    async def get(self, url, **kwargs):
        self.get_calls.append(url)
        return FakeOllamaResponse({"models": [{"name": m} for m in self.tags_models]})

    async def aclose(self):
        return None


class TestQwenPolicyAndSecurity(unittest.TestCase):
    def test_qwen_only_model_allowlist(self):
        self.assertEqual(validate_qwen_model("qwen3:8b"), "qwen3:8b")
        self.assertEqual(validate_qwen_model("qwen2.5:14b"), "qwen2.5:14b")
        self.assertEqual(validate_qwen_model("qwen2.5:14b-instruct", policy=ControllerPolicy(allow_custom_qwen_tag=True)), "qwen2.5:14b-instruct")
        for forbidden in ("gpt-5", "gpt-4o", "claude-sonnet-4", "gemini-2.5-pro", "llama3:8b"):
            with self.assertRaises(ControllerPolicyError) as ctx:
                validate_qwen_model(forbidden)
            self.assertEqual(ctx.exception.code, "MODEL_NOT_ALLOWED")

    def test_local_only_ollama_endpoint_enforcement(self):
        self.assertEqual(validate_endpoint_url("http://127.0.0.1:11434/"), "http://127.0.0.1:11434")
        self.assertEqual(validate_endpoint_url("http://localhost:11434"), "http://localhost:11434")
        with self.assertRaises(ControllerPolicyError) as ctx:
            validate_endpoint_url("https://api.openai.com/v1")
        self.assertEqual(ctx.exception.code, "REMOTE_HOST_BLOCKED")


class TestAntiLLMStyleGate(unittest.TestCase):
    def test_clean_prose_passes(self):
        prose = _make_clean_prose(810)
        res = lint_beat_prose(prose, rules=StyleGateRules(min_words=750), is_final_beat=False, is_narrative=True)
        self.assertTrue(res.passed, msg=f"Unexpected violations: {res.violations}")
        self.assertGreaterEqual(res.word_count, 750)

    def test_rejects_word_floor_em_dash_signposting_filler_bullets_and_wrapup(self):
        dirty = (
            "In today's fast-paced world, we delve into a complex tapestry.\n\n"
            "From a sociological perspective, this shift matters — deeply and loudly.\n\n"
            "- First bullet crutch in narrative prose.\n"
            "- Second bullet crutch in narrative prose.\n\n"
            "In conclusion, all of these threads show how the journey transformed everyone."
        )
        res = lint_beat_prose(dirty, rules=StyleGateRules(min_words=750), is_final_beat=False, is_narrative=True)
        self.assertFalse(res.passed)
        codes = {v.code for v in res.violations}
        self.assertIn("BELOW_WORD_FLOOR", codes)
        self.assertIn("EM_DASH_BANNED", codes)
        self.assertIn("DISCIPLINE_SIGNPOSTING", codes)
        self.assertIn("BANNED_FILLER_OPENER", codes)
        self.assertIn("BULLET_CRUTCH_IN_NARRATIVE", codes)
        self.assertIn("NONFINAL_WRAPUP_ENDING", codes)
        self.assertTrue(res.repair_instructions.strip())

    def test_final_beat_allows_earned_conclusion(self):
        prose = _make_clean_prose(780) + "\n\nLooking ahead, the harbour bells would echo into the next chapter of their lives."
        res_nonfinal = lint_beat_prose(prose, rules=StyleGateRules(min_words=750), is_final_beat=False)
        res_final = lint_beat_prose(prose, rules=StyleGateRules(min_words=750), is_final_beat=True)
        self.assertFalse(res_nonfinal.passed)
        self.assertIn("NONFINAL_WRAPUP_ENDING", {v.code for v in res_nonfinal.violations})
        self.assertTrue(res_final.passed, msg=f"Final beat unexpectedly failed: {res_final.violations}")


class TestStageGatesLedgerChunkingAndRegen(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "studio_test.db")
        self.ledger = BookLedgerStore(db_path=self.db_path)
        self.controller = QwenBookController(ledger=self.ledger)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_ui_config_persists_in_sqlite_across_restarts(self):
        updated = self.controller.update_config(
            {
                "default_model": "qwen3:14b",
                "target_beats": 210,
                "min_words": 800,
                "prose_anchor_words": 1600,
                "max_beat_retries": 4,
                "enforce_stage_gates": True,
            }
        )
        self.assertEqual(updated["default_model"], "qwen3:14b")
        self.assertEqual(updated["target_beats"], 210)
        self.assertEqual(updated["min_words"], 800)

        # Fresh controller instance reading same SQLite file loads persisted UI config automatically
        reloaded = QwenBookController(ledger=BookLedgerStore(db_path=self.db_path))
        cfg = reloaded.get_config()
        self.assertEqual(cfg["default_model"], "qwen3:14b")
        self.assertEqual(cfg["target_beats"], 210)
        self.assertEqual(cfg["min_words"], 800)
        self.assertEqual(cfg["prose_anchor_words"], 1600)

    def test_ollama_model_discovery_filters_qwen_only(self):
        fake = FakeOllamaClient(tags_models=["qwen3:8b", "llama3:8b", "qwen2.5:14b", "mistral:latest"])
        res = asyncio.run(self.controller.list_local_qwen_models(client=fake))
        self.assertTrue(res["ollama_reachable"])
        self.assertEqual(res["installed_qwen_models"], ["qwen3:8b", "qwen2.5:14b"])

    def test_sequential_stage_gate_blocks_skipping_and_unlocks_in_order(self):
        # Attempting OUTLINE before CONCEPT must hard-fail with STAGE_GATE_LOCKED
        with self.assertRaises(ControllerPolicyError) as ctx:
            self.controller.preflight(stage=BookStage.OUTLINE, prompt="Write outline", session_id="s1")
        self.assertEqual(ctx.exception.code, "STAGE_GATE_LOCKED")

        # Attempting BEAT_DRAFT before BEAT_PLAN must hard-fail
        with self.assertRaises(ControllerPolicyError) as ctx2:
            self.controller.preflight(
                stage=BookStage.BEAT_DRAFT,
                prompt="Draft beat",
                session_id="s1",
                passed_gates=["concept", "outline"],
            )
        self.assertEqual(ctx2.exception.code, "STAGE_GATE_LOCKED")

        # Passing CONCEPT unlocks OUTLINE
        fake = FakeOllamaClient(chat_responses=['{"themes": ["duty"]}'])
        asyncio.run(
            self.controller.generate(
                stage=BookStage.CONCEPT,
                prompt="Develop concept",
                session_id="s1",
                client=fake,
            )
        )
        resolved = self.controller.preflight(stage=BookStage.OUTLINE, prompt="Now outline", session_id="s1")
        self.assertEqual(resolved[0], self.controller.policy.default_model)

    def test_kill_switch_blocks_generation(self):
        self.controller.pause("Emergency test pause")
        with self.assertRaises(ControllerPolicyError) as ctx:
            self.controller.preflight(stage=BookStage.CONCEPT, prompt="Hello", session_id="k1")
        self.assertEqual(ctx.exception.code, "CONTROLLER_PAUSED")
        self.controller.resume()
        self.controller.preflight(stage=BookStage.CONCEPT, prompt="Hello", session_id="k1")

    def test_beat_chunking_rolling_ledger_prose_anchor_and_style_gate_regen(self):
        proj = self.ledger.create_project(
            title="Salt Harbour Chronicle",
            brief="A customs clerk uncovers forged winter timber manifests along the northern coast.",
            style_guide="Spare maritime realism, no em dashes, no summary endings.",
            target_beats=180,
            min_words=750,
            prose_anchor_words=1500,
        )
        pid = proj["id"]

        # Pass CONCEPT & OUTLINE gates in ledger
        self.ledger.mark_gate_passed(pid, BookStage.CONCEPT.value, concept={"themes": ["forgery"]})
        self.ledger.mark_gate_passed(pid, BookStage.OUTLINE.value, outline_text="Chapter 1: Winter Manifests")

        # Lock entries in Rolling State Ledger
        self.ledger.upsert_ledger_entry(
            pid,
            category="definition",
            entry_key="Charcoal Margin",
            entry_value="The second unsealed tonnage column inscribed by smugglers on timber bills.",
            locked=True,
        )
        self.ledger.upsert_ledger_entry(
            pid,
            category="timeline",
            entry_key="Winter Crossing",
            entry_value="Occurred on 14 November before ice sealed Point Sable.",
            locked=True,
        )

        # Generate 180-beat plan via controller
        plan_json = json.dumps(
            {
                "beats": [
                    {
                        "beat_index": i,
                        "chapter_number": ((i - 1) // 9) + 1,
                        "title": f"Beat {i} Scene",
                        "objective": f"Advance the manifest investigation in beat {i}.",
                        "is_narrative": True,
                    }
                    for i in range(1, 181)
                ]
            }
        )
        plan_client = FakeOllamaClient(chat_responses=[plan_json])
        plan_res = asyncio.run(self.controller.generate_beat_plan(pid, target_beats=180, client=plan_client))
        self.assertEqual(plan_res["beats_created"], 180)
        beats = self.ledger.list_beats(pid, limit=300)
        self.assertEqual(len(beats), 180)
        self.assertFalse(beats[0]["is_final"])
        self.assertTrue(beats[-1]["is_final"])

        # Beat 1: Attempt 1 fails Anti-LLM Style Gate (too short + em dash + wrap-up), Attempt 2 passes!
        bad_attempt = (
            "In today's world, Arthur checked the ledger — quickly.\n\n"
            "In conclusion, the mystery was only beginning."
        )
        good_beat_1 = _make_clean_prose(840, seed_phrase="unique_anchor_phrase_beat_one")
        draft_client_1 = FakeOllamaClient(chat_responses=[bad_attempt, good_beat_1])

        res1 = asyncio.run(self.controller.draft_beat_with_gates(pid, 1, client=draft_client_1))
        self.assertTrue(res1["committed"])
        self.assertEqual(res1["attempts"], 2)
        self.assertGreaterEqual(res1["word_count"], 750)
        # Verify repair prompt was sent on retry and locked ledger was injected
        self.assertEqual(len(draft_client_1.chat_calls), 2)
        first_prompt = draft_client_1.chat_calls[0]["json"]["messages"][1]["content"]
        second_prompt = draft_client_1.chat_calls[1]["json"]["messages"][1]["content"]
        self.assertIn("Charcoal Margin", first_prompt)
        self.assertIn("EM_DASH_BANNED", second_prompt)
        self.assertIn("BELOW_WORD_FLOOR", second_prompt)

        # Beat 2: Verify verbatim preceding prose (~1,500-word Prose Anchor, NOT summary) is fed in
        good_beat_2 = _make_clean_prose(860, seed_phrase="harbor_beacon_beat_two")
        draft_client_2 = FakeOllamaClient(chat_responses=[good_beat_2])
        res2 = asyncio.run(self.controller.draft_beat_with_gates(pid, 2, client=draft_client_2))
        self.assertTrue(res2["committed"])
        beat2_prompt = draft_client_2.chat_calls[0]["json"]["messages"][1]["content"]
        self.assertIn("unique_anchor_phrase_beat_one", beat2_prompt)
        self.assertIn("VERBATIM PRECEDING PROSE ANCHOR", beat2_prompt)

        # Verify Rolling Prose Anchor across Beat 1 + Beat 2 caps cleanly around ~1,500 words
        anchor = self.ledger.get_prose_anchor(pid, before_beat_index=3, target_words=1500)
        self.assertIn("harbor_beacon_beat_two", anchor)
        self.assertLessEqual(count_words(anchor), 1650)
        self.assertGreaterEqual(count_words(anchor), 1450)

        # Beat 3: Exhausted retries must NEVER commit dirty prose
        self.controller.update_config({"max_beat_retries": 2})
        always_bad = FakeOllamaClient(chat_responses=[bad_attempt, bad_attempt])
        res3 = asyncio.run(self.controller.draft_beat_with_gates(pid, 3, client=always_bad))
        self.assertFalse(res3["committed"])
        self.assertEqual(res3["attempts"], 2)
        beat3_row = self.ledger.get_beat(pid, 3)
        self.assertEqual(beat3_row["status"], "failed")
        self.assertEqual(beat3_row["prose"], "")


    def test_quick_500_word_topic_smoke_test(self):
        # Attempt 1 is too short and contains an em dash; Attempt 2 writes >= 500 clean words
        too_short = "In today's world, winter icebreakers work hard — really hard."
        clean_540 = _make_clean_prose(540, seed_phrase="lake michigan icebreaker hull")
        fake = FakeOllamaClient(chat_responses=[too_short, clean_540])

        res = asyncio.run(self.controller.quick_test_write(topic=None, min_words=500, client=fake))
        self.assertTrue(res["ok"])
        self.assertTrue(res["passed"])
        self.assertTrue(bool(res["topic"]))
        self.assertEqual(res["attempts"], 2)
        self.assertGreaterEqual(res["word_count"], 500)
        self.assertIn("lake michigan icebreaker hull", res["prose"])

        # Verify kill switch blocks smoke test too
        self.controller.pause("Kill switch check")
        with self.assertRaises(ControllerPolicyError) as ctx:
            asyncio.run(self.controller.quick_test_write(topic="Dry-stone walls", min_words=500, client=fake))
        self.assertEqual(ctx.exception.code, "CONTROLLER_PAUSED")
        self.controller.resume()


if __name__ == "__main__":
    unittest.main()
