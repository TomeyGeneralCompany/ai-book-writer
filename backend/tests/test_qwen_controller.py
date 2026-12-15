"""Comprehensive tests for the WALT/MAVIS/LOTUS-style Pure Local Qwen Book Controller:
  - Pure Qwen allowlist & local-only Ollama boundary + OS inference lock
  - SQLite WAL persistent UI config & Ollama /api/tags discovery
  - Chunked READ stage with deterministic verbatim-quote verification
  - Upstream source_digest change revoking stale downstream stage gates
  - Sequential stage gates + optional Human Sign-Off gate approval
  - Beat-level chunking (150-250 beats, 700-1000 word floor, strict no wrap-up on non-final)
  - Rolling SQLite State Ledger + ~1,500-word verbatim Prose Anchor
  - WRITE -> pending_prose -> REVIEW (Anti-LLM Style Gate + WALT Qwen3 Meta-Preamble) -> COMMIT + SHA-256 receipts
  - Gated EDIT pass & CONTINUITY audit gate + Markdown/HTML export
  - Standalone 500-word random-topic smoke test & kill switch
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    import httpx  # noqa: F401
except ModuleNotFoundError:
    stub = types.ModuleType("httpx")

    class _DummyHTTPError(Exception):
        pass

    class _DummyResponse:
        def __init__(self, status_code=200, payload=None):
            self.status_code = status_code
            self._payload = payload or {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise _DummyHTTPError(f"HTTP {self.status_code}")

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
    stub.HTTPError = _DummyHTTPError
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
from app.style_gate import (
    StyleGateRules,
    count_words,
    lint_beat_prose,
    strip_reasoning_tags,
)


def _make_clean_prose(word_count: int = 820, seed_phrase: str = "copper ledger") -> str:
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
        para_sents = [base_sentences[(idx + j) % len(base_sentences)] for j in range(4)]
        idx += 4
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
    def __init__(self, chat_responses=None, tags_models=None):
        self.chat_responses = list(chat_responses or [])
        self.tags_models = list(tags_models or [])
        self.chat_calls = []
        self.get_calls = []

    async def post(self, url, json=None, **kwargs):
        self.chat_calls.append({"url": url, "json": json})
        content = self.chat_responses.pop(0) if self.chat_responses else _make_clean_prose(800)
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


class TestQwenPolicyAndStyleGate(unittest.TestCase):
    def test_qwen_only_model_allowlist_and_local_endpoint(self):
        self.assertEqual(validate_qwen_model("qwen3:8b"), "qwen3:8b")
        self.assertEqual(validate_qwen_model("qwen2.5:14b"), "qwen2.5:14b")
        self.assertEqual(
            validate_qwen_model("qwen2.5:14b-instruct", policy=ControllerPolicy(allow_custom_qwen_tag=True)),
            "qwen2.5:14b-instruct",
        )
        for forbidden in ("gpt-5", "gpt-4o", "claude-sonnet-4", "gemini-2.5-pro", "llama3:8b"):
            with self.assertRaises(ControllerPolicyError) as ctx:
                validate_qwen_model(forbidden)
            self.assertEqual(ctx.exception.code, "MODEL_NOT_ALLOWED")

        self.assertEqual(validate_endpoint_url("http://127.0.0.1:11434/"), "http://127.0.0.1:11434")
        with self.assertRaises(ControllerPolicyError) as ctx:
            validate_endpoint_url("https://api.example.com/v1")
        self.assertEqual(ctx.exception.code, "REMOTE_HOST_BLOCKED")

    def test_walt_qwen3_tag_scrubber_and_meta_preamble_guard(self):
        raw = "<think>planning thoughts</think>\nArthur closed the iron ledger."
        self.assertEqual(strip_reasoning_tags(raw), "Arthur closed the iron ledger.")
        unmatched = "chain of thought leak</think>Arthur opened the shutter.<|im_end|>"
        self.assertEqual(strip_reasoning_tags(unmatched), "Arthur opened the shutter.")

        leaky = "Okay, the user wants a 750-word beat about winter manifests.\n\n" + _make_clean_prose(780)
        res = lint_beat_prose(leaky, rules=StyleGateRules(min_words=750))
        self.assertFalse(res.passed)
        self.assertIn("QWEN_META_PREAMBLE", {v.code for v in res.violations})

    def test_anti_llm_style_gate_rules_and_final_beat_exception(self):
        clean = _make_clean_prose(810)
        self.assertTrue(lint_beat_prose(clean, rules=StyleGateRules(min_words=750)).passed)

        dirty = (
            "In today's fast-paced world, we delve into a complex tapestry.\n\n"
            "From a sociological perspective, this shift matters — deeply and loudly.\n\n"
            "- First bullet crutch in narrative prose.\n"
            "- Second bullet crutch in narrative prose.\n\n"
            "In conclusion, all of these threads show how the journey transformed everyone."
        )
        res = lint_beat_prose(dirty, rules=StyleGateRules(min_words=750), is_final_beat=False, is_narrative=True)
        codes = {v.code for v in res.violations}
        self.assertFalse(res.passed)
        self.assertTrue(
            {
                "BELOW_WORD_FLOOR",
                "EM_DASH_BANNED",
                "DISCIPLINE_SIGNPOSTING",
                "BANNED_FILLER_OPENER",
                "BULLET_CRUTCH_IN_NARRATIVE",
                "NONFINAL_WRAPUP_ENDING",
            }.issubset(codes)
        )

        final_prose = _make_clean_prose(780) + "\n\nLooking ahead, the harbour bells would echo into the next chapter of their lives."
        self.assertFalse(lint_beat_prose(final_prose, rules=StyleGateRules(min_words=750), is_final_beat=False).passed)
        self.assertTrue(lint_beat_prose(final_prose, rules=StyleGateRules(min_words=750), is_final_beat=True).passed)


class TestWaltControllerLifecycle(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "studio_test.db")
        self.ledger = BookLedgerStore(db_path=self.db_path)
        self.controller = QwenBookController(ledger=self.ledger)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_ui_config_persistence_and_ollama_discovery(self):
        updated = self.controller.update_config(
            {
                "default_model": "qwen3:14b",
                "num_ctx": 16384,
                "target_beats": 210,
                "min_words": 800,
                "prose_anchor_words": 1600,
                "require_stage_approval": True,
                "beat_cooldown_s": 2.5,
            }
        )
        self.assertEqual(updated["num_ctx"], 16384)
        self.assertTrue(updated["require_stage_approval"])

        reloaded = QwenBookController(ledger=BookLedgerStore(db_path=self.db_path))
        cfg = reloaded.get_config()
        self.assertEqual(cfg["default_model"], "qwen3:14b")
        self.assertEqual(cfg["num_ctx"], 16384)
        self.assertEqual(cfg["target_beats"], 210)
        self.assertTrue(cfg["require_stage_approval"])

        fake = FakeOllamaClient(tags_models=["qwen3:8b", "llama3:8b", "qwen2.5:14b"])
        res = asyncio.run(self.controller.list_local_qwen_models(client=fake))
        self.assertTrue(res["ollama_reachable"])
        self.assertEqual(res["installed_qwen_models"], ["qwen3:8b", "qwen2.5:14b"])

    def test_chunked_read_stage_verbatim_quote_verification_and_source_revocation(self):
        source = (
            "Port Log 1894: The schooner Northern Star cleared Manistee harbor on 14 November "
            "carrying 420,000 board feet of seasoned white pine bound for Chicago. "
            "Harbor Master Silas Vance stamped the outer ledger in crimson wax."
        )
        proj = self.ledger.create_project(
            title="White Pine Crossing",
            brief="A maritime investigation of forged Great Lakes lumber manifests.",
            source_text=source,
        )
        pid = proj["id"]

        # Qwen returns 1 genuine verbatim-quoted fact and 1 hallucinated quote; controller accepts ONLY the verbatim one!
        read_json = json.dumps(
            {
                "facts": [
                    {
                        "category": "source_fact",
                        "key": "Northern Star Cargo",
                        "statement": "The Northern Star left Manistee on 14 November with 420,000 board feet of white pine.",
                        "quote": "The schooner Northern Star cleared Manistee harbor on 14 November",
                    },
                    {
                        "category": "source_fact",
                        "key": "Hallucinated Steamship",
                        "statement": "A steel freighter sank near Detroit.",
                        "quote": "steel freighter sank off Detroit pier",
                    },
                ]
            }
        )
        res = asyncio.run(self.controller.read_source_chunks(pid, client=FakeOllamaClient([read_json])))
        self.assertTrue(res["completed"])
        self.assertEqual(res["facts_added"], 1)
        entries = self.ledger.list_ledger_entries(pid, locked_only=True)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["entry_key"], "Northern Star Cargo")

        # Mark concept passed, then mutate source_text -> stale gates & read_cursor MUST auto-revoke!
        self.ledger.mark_gate_passed(pid, BookStage.CONCEPT.value, concept={"themes": ["lumber"]}, auto_approve=True)
        self.assertIn("concept", self.ledger.get_project(pid)["passed_gates"])
        revoked = self.ledger.update_project_source(pid, source_text=source + " Revised 1895 addendum.")
        self.assertEqual(revoked["passed_gates"], [])
        self.assertEqual(revoked["read_cursor"], 0)

    def test_human_stage_approval_gate_and_sequential_locking(self):
        self.controller.update_config({"require_stage_approval": True})
        proj = self.ledger.create_project(
            title="Gated Approval Test",
            brief="Testing human sign-off between major architectural stages.",
        )
        pid = proj["id"]

        # Skipping straight to OUTLINE fails with STAGE_GATE_LOCKED
        with self.assertRaises(ControllerPolicyError) as ctx:
            asyncio.run(self.controller.run_outline_gate(pid, client=FakeOllamaClient(["Outline text"])))
        self.assertEqual(ctx.exception.code, "STAGE_GATE_LOCKED")

        # Run CONCEPT (passes, but NOT yet human-approved because require_stage_approval=True)
        asyncio.run(self.controller.run_concept_gate(pid, client=FakeOllamaClient(['{"themes": ["order"]}'])))
        with self.assertRaises(ControllerPolicyError) as ctx2:
            asyncio.run(self.controller.run_outline_gate(pid, client=FakeOllamaClient(["Outline text"])))
        self.assertEqual(ctx2.exception.code, "STAGE_APPROVAL_REQUIRED")

        # Human approves CONCEPT -> OUTLINE unlocks!
        self.ledger.approve_gate(pid, BookStage.CONCEPT.value)
        outline_res = asyncio.run(
            self.controller.run_outline_gate(
                pid,
                client=FakeOllamaClient(["Chapter 1: Winter Harbor\nChapter 2: The Forged Manifest\nDetails on every beat."]),
            )
        )
        self.assertTrue(outline_res["ok"])

    def test_full_beat_pipeline_review_receipts_edit_continuity_and_export(self):
        proj = self.ledger.create_project(
            title="Salt Harbour Chronicle",
            brief="A customs clerk uncovers forged winter timber manifests along the northern coast.",
            style_guide="Spare maritime realism, no em dashes, no summary endings.",
            target_beats=180,
            min_words=750,
            prose_anchor_words=1500,
        )
        pid = proj["id"]
        self.ledger.mark_gate_passed(pid, BookStage.CONCEPT.value, concept={"themes": ["forgery"]}, auto_approve=True)
        self.ledger.mark_gate_passed(pid, BookStage.OUTLINE.value, outline_text="Chapter 1: Winter Manifests", auto_approve=True)
        self.ledger.upsert_ledger_entry(
            pid,
            category="definition",
            entry_key="Charcoal Margin",
            entry_value="The unsealed tonnage column inscribed by smugglers on timber bills.",
            locked=True,
        )

        # 180-beat chunking plan
        plan_json = json.dumps(
            {
                "beats": [
                    {
                        "chapter_number": ((i - 1) // 9) + 1,
                        "title": f"Beat {i} Scene",
                        "objective": f"Advance manifest investigation in beat {i}.",
                        "is_narrative": True,
                    }
                    for i in range(1, 181)
                ]
            }
        )
        plan_res = asyncio.run(self.controller.generate_beat_plan(pid, target_beats=180, client=FakeOllamaClient([plan_json])))
        self.assertEqual(plan_res["beats_created"], 180)
        beats = self.ledger.list_beats(pid, limit=300)
        self.assertFalse(beats[0]["is_final"])
        self.assertTrue(beats[-1]["is_final"])

        # Beat 1: Attempt 1 rejected by REVIEW (too short + em dash + wrap-up), Attempt 2 passes & commits + logs SHA receipt
        bad_attempt = "In today's world, Arthur checked the ledger — quickly.\n\nIn conclusion, the mystery began."
        good_beat_1 = _make_clean_prose(840, seed_phrase="unique_anchor_phrase_beat_one")
        c1 = FakeOllamaClient([bad_attempt, good_beat_1])
        res1 = asyncio.run(self.controller.draft_beat_with_gates(pid, 1, client=c1))
        self.assertTrue(res1["committed"])
        self.assertEqual(res1["attempts"], 2)
        self.assertGreaterEqual(res1["word_count"], 750)
        # Verify num_ctx was explicitly passed in Ollama options
        self.assertEqual(c1.chat_calls[0]["json"]["options"]["num_ctx"], 8192)
        # Verify WALT task checkpoint & SHA-256 receipts exist
        cp = self.ledger.get_task_checkpoint(f"beat:{pid}:1")
        self.assertEqual(cp["stage"], "COMPLETE")
        events = self.ledger.list_events(project_id=pid)
        ev_names = {e["event"] for e in events}
        self.assertIn("review_rejected", ev_names)
        self.assertIn("final_accepted", ev_names)

        # Beat 2 receives verbatim preceding prose anchor (~1,500 words, never a summary)
        good_beat_2 = _make_clean_prose(860, seed_phrase="harbor_beacon_beat_two")
        c2 = FakeOllamaClient([good_beat_2])
        res2 = asyncio.run(self.controller.draft_beat_with_gates(pid, 2, client=c2))
        self.assertTrue(res2["committed"])
        self.assertIn("unique_anchor_phrase_beat_one", c2.chat_calls[0]["json"]["messages"][1]["content"])

        anchor = self.ledger.get_prose_anchor(pid, before_beat_index=3, target_words=1500)
        self.assertIn("harbor_beacon_beat_two", anchor)
        self.assertGreaterEqual(count_words(anchor), 1450)
        self.assertLessEqual(count_words(anchor), 1650)

        # Gated EDIT rejects dirty edit and preserves clean committed Beat 1; accepts clean edit
        bad_edit = asyncio.run(self.controller.edit_beat_with_gates(pid, 1, client=FakeOllamaClient([bad_attempt])))
        self.assertFalse(bad_edit["committed"])
        self.assertIn("unique_anchor_phrase_beat_one", self.ledger.get_beat(pid, 1)["prose"])

        clean_edit_prose = _make_clean_prose(850, seed_phrase="polished_salt_ledger_v2")
        good_edit = asyncio.run(self.controller.edit_beat_with_gates(pid, 1, client=FakeOllamaClient([clean_edit_prose])))
        self.assertTrue(good_edit["committed"])
        self.assertIn("polished_salt_ledger_v2", self.ledger.get_beat(pid, 1)["prose"])

        # Continuity audit gate & Markdown/HTML export
        cont = asyncio.run(
            self.controller.run_continuity_audit(
                pid,
                client=FakeOllamaClient(['{"passed": true, "critical_conflicts": [], "timeline_issues": [], "character_issues": [], "notes": ["Clean"]}']),
            )
        )
        self.assertTrue(cont["passed"])
        self.assertIn("# Salt Harbour Chronicle", self.ledger.export_manuscript(pid))
        self.assertIn("<h1>Salt Harbour Chronicle</h1>", self.ledger.export_manuscript_html(pid))

        # Exhausted retries NEVER commit dirty prose into committed `prose`
        self.controller.update_config({"max_beat_retries": 2})
        res3 = asyncio.run(self.controller.draft_beat_with_gates(pid, 3, client=FakeOllamaClient([bad_attempt, bad_attempt])))
        self.assertFalse(res3["committed"])
        self.assertEqual(self.ledger.get_beat(pid, 3)["prose"], "")

    def test_quick_500_word_smoke_test_and_kill_switch(self):
        too_short = "Okay, let me write about icebreakers — short."
        clean_540 = _make_clean_prose(540, seed_phrase="lake michigan icebreaker hull")
        res = asyncio.run(self.controller.quick_test_write(topic=None, min_words=500, client=FakeOllamaClient([too_short, clean_540])))
        self.assertTrue(res["ok"])
        self.assertTrue(res["passed"])
        self.assertEqual(res["attempts"], 2)
        self.assertGreaterEqual(res["word_count"], 500)

        self.controller.pause("Kill switch check")
        with self.assertRaises(ControllerPolicyError) as ctx:
            asyncio.run(self.controller.quick_test_write(topic="Dry-stone walls", min_words=500, client=FakeOllamaClient([clean_540])))
        self.assertEqual(ctx.exception.code, "CONTROLLER_PAUSED")
        self.controller.resume()



    def test_dynamic_budget_scales_above_static_defaults(self):
        steps, tokens = self.controller.policy.compute_dynamic_budget(target_beats=220, target_words=900)
        self.assertGreater(steps, 600)
        self.assertGreater(tokens, 1_500_000)

    def test_beat_plan_supports_kids_book_and_sequential_anchors(self):
        self.controller.update_config({"enforce_stage_gates": False})
        proj = self.ledger.create_project(
            title="The Little Lantern",
            brief="A gentle children's story about honesty and courage.",
            target_beats=12,
            min_words=150,
        )
        pid = proj["id"]
        anchors = json.dumps({
            "beats": [
                {"chapter_number": 1, "title": "Opening", "objective": "Introduce lantern", "is_narrative": True},
                {"chapter_number": 1, "title": "Middle", "objective": "Cross the creek", "is_narrative": True},
                {"chapter_number": 1, "title": "Ending", "objective": "Return home safely", "is_narrative": True},
            ]
        })
        res = asyncio.run(
            self.controller.generate_beat_plan(
                pid,
                target_beats=12,
                client=FakeOllamaClient([anchors]),
            )
        )
        self.assertEqual(res["beats_created"], 12)
        beats = self.ledger.list_beats(pid, limit=20)
        self.assertEqual(len(beats), 12)
        # Sequential proportional mapping: first 4 from Opening, middle 4 from Middle, last 4 from Ending
        self.assertTrue(beats[0]["title"].startswith("Opening"))
        self.assertTrue(beats[5]["title"].startswith("Middle"))
        self.assertTrue(beats[11]["title"].startswith("Ending"))
        self.assertTrue(all("\u2014" not in b["objective"] for b in beats))

    def test_style_gate_allows_dialogue_and_treatise_openers_but_blocks_cot(self):
        from app.style_gate import is_meta_preamble

        self.assertTrue(is_meta_preamble("Okay, let's write the next beat of about 850 words."))
        self.assertFalse(is_meta_preamble('"Let\'s check the barn," Tommy whispered.'))
        self.assertFalse(is_meta_preamble("First, consider the tension of a single wire."))


    def test_sentence_by_sentence_review_locks_yes_and_rewrites_echoes(self):
        from app.style_gate import find_sentence_lexical_echoes

        bad_line = "It wasn't the usual pull and push of the moon's pull."
        self.assertIn("pull", find_sentence_lexical_echoes(bad_line))

        draft = (
            "Elias stood at the lantern room window. "
            "It wasn't the usual pull and push of the moon's pull. "
            "He listened to the stones below."
        )
        verdict_json = json.dumps({
            "verdicts": [
                {"id": 1, "verdict": "YES"},
                {"id": 2, "verdict": "FIX", "reason": "broken agency"},
                {"id": 3, "verdict": "YES"},
            ]
        })
        rewrite_json = json.dumps({
            "rewrites": [
                {"id": 2, "text": "It wasn't the usual push and pull of the moon's hand."}
            ]
        })

        res = asyncio.run(
            self.controller.review_and_polish_sentences(
                draft,
                topic_or_goal="Lighthouse storm",
                voice_sample="Keep it plain and concrete.",
                client=FakeOllamaClient([verdict_json, rewrite_json]),
            )
        )
        self.assertEqual(res["sentence_count"], 3)
        self.assertEqual(res["flagged_count"], 1)
        self.assertEqual(res["rewritten_count"], 1)
        self.assertIn("Elias stood at the lantern room window.", res["prose"])
        self.assertIn("the moon's hand.", res["prose"])
        self.assertNotIn("moon's pull.", res["prose"])
        self.assertIn("He listened to the stones below.", res["prose"])

    def test_clearance_gate_500_and_1000_word_random_topic(self):
        """Clearance gate must verify both 500w and 1,000w random-topic writes, auto-retry dirty drafts, and log SHA-256 receipts."""
        from app.qwen_controller import QUICK_TEST_TOPICS

        def make_clean_prose(word_target: int) -> str:
            base = (
                "Cold water slaps the hull plates along the Saginaw riverfront before dawn breaks over the steel yard. "
                "Mechanics inspect each brass gauge with oil-stained gloves while steam drifts upward past the gantry rails. "
                "Old ledger books stacked beside the dispatch radio preserve decades of freight weights, tug schedules, and repair tallies. "
                "Every riveted bulkhead carries small chalk marks left by night shift welders who traced cracks under portable lamps. "
                "When the diesel engines cough awake, low vibration travels through concrete pilings and rattles tin coffee mugs on the bench. "
            )
            paras = []
            words = 0
            while words < word_target:
                p = (base * 2).strip()
                paras.append(p)
                words += len(p.split())
            return "\n\n".join(paras)

        # 500w clearance: Attempt 1 fails (short + em dash), Attempt 2 passes + sentence review guards bad rewrite
        dirty_short = "In today's fast-paced world, rivers matter — a lot."
        clean_500 = make_clean_prose(540)
        sr_verdict = json.dumps({"verdicts": [{"id": 1, "verdict": "FIX", "reason": "polish rhythm"}]})
        # Reject em-dash rewrite on sentence 1 so original clean sentence stays protected
        sr_bad_rewrite = json.dumps({"rewrites": [{"id": 1, "text": "Cold water slaps — the hull plates."}]})

        res_500 = asyncio.run(
            self.controller.quick_test_write(
                topic=None,
                min_words=500,
                force_sentence_review=True,
                client=FakeOllamaClient([
                    dirty_short,
                    json.dumps({"verdicts": []}),
                    clean_500,
                    sr_verdict,
                    sr_bad_rewrite,
                ]),
            )
        )
        self.assertTrue(res_500["ok"])
        self.assertTrue(res_500["passed"])
        self.assertEqual(res_500["clearance_status"], "PASSED")
        self.assertIn(res_500["topic"], QUICK_TEST_TOPICS)
        self.assertGreaterEqual(res_500["word_count"], 500)
        self.assertEqual(res_500["attempts"], 2)
        self.assertNotIn("\u2014", res_500["prose"])
        self.assertEqual(res_500["sentence_review"]["rewritten_count"], 0)

        # Check persisted clearance status on controller.status()
        st = self.controller.status()
        self.assertTrue(st["clearance"]["passed"])
        self.assertEqual(st["clearance"]["status"], "PASSED")

        # 1,000w clearance on random topic
        clean_1000 = make_clean_prose(1040)
        res_1000 = asyncio.run(
            self.controller.quick_test_write(
                topic=None,
                min_words=1000,
                client=FakeOllamaClient([clean_1000]),
            )
        )
        self.assertTrue(res_1000["ok"])
        self.assertTrue(res_1000["passed"])
        self.assertEqual(res_1000["clearance_status"], "PASSED")
        self.assertIn(res_1000["topic"], QUICK_TEST_TOPICS)
        self.assertGreaterEqual(res_1000["word_count"], 1000)

        # Rejection receipt when all attempts fail
        self.controller.policy.max_beat_retries = 1
        res_fail = asyncio.run(
            self.controller.quick_test_write(
                topic="Great Lakes lighthouses",
                min_words=500,
                client=FakeOllamaClient(["Too short — rejected."]),
            )
        )
        self.assertFalse(res_fail["passed"])
        self.assertEqual(res_fail["clearance_status"], "REJECTED")
        events = self.ledger.list_events(project_id="quick-test", limit=10)
        self.assertTrue(any(e["event"] == "clearance_rejected" for e in events))

    def test_draft_beat_sentence_review_live_path_and_voice_sample(self):
        """Regression test for beat['title'] live NameError, per-book voice_sample, and SENTENCE_REVIEW receipt."""
        proj = self.ledger.create_project(
            title="Huron Freight",
            brief="A dockworker tracks missing manifests across Lake Huron.",
            target_beats=12,
            min_words=220,
            target_words=300,
            voice_sample="Keep sentences blunt, salty, and grounded in Michigan harbor winters.",
        )
        pid = proj["id"]
        self.assertEqual(proj["target_beats"], 12)
        self.assertEqual(proj["min_words"], 220)
        self.assertIn("Michigan harbor winters", proj["voice_sample"])

        for gate in ("concept", "outline", "beat_plan"):
            self.ledger.mark_gate_passed(pid, gate, auto_approve=True)
        self.ledger.save_beat_plan(
            pid,
            [
                {
                    "beat_index": 1,
                    "chapter_number": 1,
                    "title": "Cold Manifest",
                    "objective": "Open at the harbor scale house.",
                    "is_narrative": True,
                    "is_final": False,
                },
                {
                    "beat_index": 2,
                    "chapter_number": 1,
                    "title": "Final Mooring",
                    "objective": "Close the ledger.",
                    "is_narrative": True,
                    "is_final": True,
                },
            ],
        )

        # 240+ word draft with an intentional lexical echo in sentence 1
        echo_sent = "Frank checked the heavy steel winch beside the rusty winch."
        filler = (
            "Wind blew fine snow across the timber pier while deckhands lashed canvas tarps over stacked crates. "
            "Inside the warm scale house, ink dried slowly on damp paper forms as harbor bells rang out twice. "
            "Nobody spoke about the missing barge from Alpena, though every foreman watched the northern channel. "
        ) * 6
        draft = echo_sent + " " + filler
        sr_verdict = json.dumps({"verdicts": [{"id": 1, "verdict": "FIX", "reason": "echo on winch"}]})
        sr_rewrite = json.dumps({"rewrites": [{"id": 1, "text": "Frank checked the heavy steel winch beside the rusted drum."}]})

        fake = FakeOllamaClient([draft, sr_verdict, sr_rewrite])
        res = asyncio.run(
            self.controller.draft_beat_with_gates(
                pid,
                1,
                force_sentence_review=True,
                client=fake,
            )
        )
        self.assertTrue(res["committed"])
        self.assertGreaterEqual(res["word_count"], 220)
        self.assertEqual(res["sentence_review"]["rewritten_count"], 1)
        self.assertIn("rusted drum.", res["beat"]["prose"])
        self.assertNotIn("rusty winch.", res["beat"]["prose"])
        # Verify per-book voice sample reached Qwen prompts
        all_prompts = "\n".join(
            m["content"] for req in fake.chat_calls for m in (req.get("json") or {}).get("messages", [])
        )
        self.assertIn("Michigan harbor winters", all_prompts)
        # Verify SENTENCE_REVIEW SHA-256 receipt logged
        events = self.ledger.list_events(project_id=pid, limit=20)
        self.assertTrue(any(e["stage"] == "sentence_review" and e["event"] == "sentence_review_applied" for e in events))

    def test_short_book_clamps_manual_edit_delete_and_auto_resume(self):
        """Verify 20-beat / 250-word books stay unclamped, manual beat edit/reset works, delete cleans up, and auto-resume restarts enabled projects."""
        proj = self.ledger.create_project(
            title="Little Fox Trail",
            brief="A short children's chapter book set in northern pine woods.",
            target_beats=20,
            min_words=250,
            target_words=320,
        )
        pid = proj["id"]
        self.assertEqual(proj["target_beats"], 20)
        self.assertEqual(proj["min_words"], 250)
        self.assertEqual(proj["target_words"], 320)

        # Update per-book voice sample
        updated = self.ledger.update_project_voice(pid, "Warm, playful, brisk sentences.")
        self.assertEqual(updated["voice_sample"], "Warm, playful, brisk sentences.")

        self.ledger.save_beat_plan(
            pid,
            [
                {
                    "beat_index": 1,
                    "chapter_number": 1,
                    "title": "Pine Trail",
                    "objective": "Meet the fox.",
                    "is_narrative": True,
                    "is_final": True,
                }
            ],
        )

        # Manual prose save & reset
        manual_prose = ("A red fox trotted beneath tall white pines along the creek bank. ") * 25
        saved_beat = self.ledger.manual_update_beat(pid, 1, prose=manual_prose)
        self.assertEqual(saved_beat["status"], "committed")
        self.assertGreaterEqual(saved_beat["word_count"], 250)

        # Edit beat respects 250w floor (not clamped up to 700!)
        for gate in ("concept", "outline", "beat_plan", "beat_draft"):
            self.ledger.mark_gate_passed(pid, gate, auto_approve=True)
        revised_prose = ("A bright red fox followed fresh deer tracks beside the clear creek. ") * 25
        edit_res = asyncio.run(
            self.controller.edit_beat_with_gates(pid, 1, client=FakeOllamaClient([revised_prose]))
        )
        self.assertTrue(edit_res["committed"])
        self.assertGreaterEqual(edit_res["word_count"], 250)

        reset_beat = self.ledger.manual_update_beat(pid, 1, prose="", reset_to_pending=True)
        self.assertEqual(reset_beat["status"], "pending")
        self.assertEqual(reset_beat["word_count"], 0)

        # Startup crash recovery auto-resume
        self.ledger.set_autopilot_state(pid, enabled=True, status="drafting_beat_1", error="")
        enabled_list = self.ledger.list_autopilot_enabled_projects()
        self.assertEqual([p["id"] for p in enabled_list], [pid])

        async def _verify_resume():
            resumed = self.controller.resume_enabled_autopilots()
            self.assertEqual(resumed, [pid])
            self.controller.stop_autopilot(pid)
            task = self.controller._autopilot_tasks.get(pid)
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        asyncio.run(_verify_resume())

        # Delete project cascades cleanly
        self.assertTrue(self.ledger.delete_project(pid))
        self.assertIsNone(self.ledger.get_project(pid))

    def test_studio_ui_contract_matches_backend_api(self):
        """Ensure STUDIO_HTML keys, ledger categories, stage names, and brand assets stay aligned with backend routes."""
        import ast
        import re
        from app.book_ledger import LEDGER_CATEGORIES

        ui_file = BACKEND_DIR / "app" / "routers" / "studio_ui.py"
        tree = ast.parse(ui_file.read_text(encoding="utf-8"))
        html = next(
            ast.literal_eval(n.value)
            for n in tree.body
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "STUDIO_HTML" for t in n.targets)
        )
        # No broken legacy/mismatched response keys
        self.assertIn("res.projects", html)
        self.assertNotIn("res.books", html)
        self.assertIn("modelsRes.allowed_models", html)
        self.assertNotIn("allowed_qwen_models", html)
        self.assertIn("reset_to_pending", html)

        # Stage keys match BookStage enum values
        valid_stages = {s.value for s in BookStage}
        for key in ("read", "concept", "outline", "beat_plan", "beat_draft", "continuity"):
            self.assertIn(key, valid_stages)
            self.assertIn(f'key: "{key}"', html)
        self.assertNotIn("read_source", html)
        self.assertNotIn("continuity_audit", html)

        # Ledger category dropdown options match LEDGER_CATEGORIES exactly
        sel_match = re.search(r'<select id="ledCat">(.*?)</select>', html, re.S)
        self.assertIsNotNone(sel_match)
        opts = re.findall(r'value="([^"]+)"', sel_match.group(1))
        self.assertEqual(set(opts), set(LEDGER_CATEGORIES))

        # No free-text genre input; strict Fiction/Nonfiction flip + locked dropdowns required
        self.assertNotIn('id="newGenre"', html)
        self.assertIn('id="newCatFiction"', html)
        self.assertIn('id="newCatNonfiction"', html)
        self.assertIn('id="newModuleSelect"', html)
        self.assertIn('id="bookModuleSelect"', html)
        self.assertIn('/api/v1/controller/modules', html)

        # Pre-Prompt 2-Step Configuration Wizard + Research Dossier + Beat Packet Inspector
        for token in (
            'id="wizardStep1"',
            'id="wizardStep2"',
            'id="newTotalTargetWords"',
            'id="newResearchMode"',
            'onclick="lockProjectSpec()"',
            '/sources/upload',
            'id="sourceCoverageMeta"',
            'id="evidenceArchiveBody"',
            '/packet',
            'id="beatPacketBox"',
        ):
            self.assertIn(token, html)

        # Brand assets exist and are valid PNGs
        for asset in ("logo.png", "seal.png"):
            p = BACKEND_DIR / "app" / "brand" / asset
            self.assertTrue(p.exists(), f"Missing brand asset: {asset}")
            self.assertTrue(p.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_locked_fiction_nonfiction_modules_constraints_and_strict_validation(self):
        """Verify strict Fiction/Nonfiction module allowlist, anti-drift prompt injection, and module-aware Style Gate filters."""
        from app.genre_modules import get_module_catalog, resolve_genre_module

        cat = get_module_catalog()
        self.assertEqual(cat["categories"], ["fiction", "nonfiction"])
        self.assertGreaterEqual(len(cat["fiction"]), 16)
        self.assertGreaterEqual(len(cat["nonfiction"]), 16)

        # Free-text genre & mismatched category+module MUST be rejected
        with self.assertRaises(ValueError):
            resolve_genre_module("nonfiction", "dr_seuss_economics", strict=True)
        with self.assertRaises(ValueError):
            resolve_genre_module("fiction", "economics_political_economy", strict=True)
        with self.assertRaises(ValueError):
            resolve_genre_module("poetry", "literary_fiction", strict=True)

        # Economics & Political Economy book injects strict analytical anti-drift rules
        econ_proj = self.ledger.create_project(
            title="Neoclassical Failure",
            brief="Critique of the neoclassical school in the modern integrated global economy.",
            book_category="nonfiction",
            genre_module="economics_political_economy",
            target_beats=12,
            min_words=220,
            target_words=300,
        )
        self.assertEqual(econ_proj["book_category"], "nonfiction")
        self.assertEqual(econ_proj["genre_module"], "economics_political_economy")
        self.assertEqual(econ_proj["genre"], "Economics & Political Economy")

        pid = econ_proj["id"]
        for gate in ("concept", "outline", "beat_plan"):
            self.ledger.mark_gate_passed(pid, gate, auto_approve=True)
        self.ledger.save_beat_plan(
            pid,
            [
                {
                    "beat_index": 1,
                    "chapter_number": 1,
                    "title": "Balance-Sheet Blindness",
                    "objective": "Show why equilibrium models ignore credit creation and trade imbalances.",
                    "is_narrative": True,
                    "is_final": True,
                }
            ],
        )

        econ_prose = (
            "Standard equilibrium models treat commercial banks as passive intermediaries rather than active issuers of credit. "
            "Across integrated supply chains, cross-border capital flows reshape domestic wage floors long before textbook price adjustments occur. "
            "Central banks therefore manage liquidity crises that neoclassical assumptions classify as impossible by definition. "
        ) * 7
        fake = FakeOllamaClient([econ_prose])
        res = asyncio.run(self.controller.draft_beat_with_gates(pid, 1, client=fake))
        self.assertTrue(res["committed"])
        sent_prompts = "\n".join(
            m["content"] for req in fake.chat_calls for m in (req.get("json") or {}).get("messages", [])
        )
        self.assertIn("LOCKED WRITING MODULE: NONFICTION -> Economics & Political Economy", sent_prompts)
        self.assertIn("NEVER drift into whimsical storytelling", sent_prompts)

        # Switching module via update_project_module updates SQLite & rejects invalid free-text
        switched = self.ledger.update_project_module(pid, book_category="nonfiction", genre_module="practical_howto")
        self.assertEqual(switched["genre_module"], "practical_howto")
        with self.assertRaises(ValueError):
            self.ledger.update_project_module(pid, book_category="fiction", genre_module="practical_howto")

        # Practical manual module allows procedural step lists in quick_test_write while Economics rejects them
        manual_with_steps = (
            "Inspect the main circuit panel before removing the cover screws and verify zero voltage across every bus bar. "
            "Keep insulated tools organized on a dry bench beside the torque screwdriver and laminated wiring diagram.\n\n"
            "- Disconnect the main breaker handle and tag the panel door.\n"
            "- Test each terminal leg to ground using a calibrated multimeter.\n\n"
        ) + (
            "Tighten each ground lug to the exact torque printed inside the enclosure door and document the reading on the shop log. "
            "Check wire insulation for nicked jackets near knockouts before reinstalling the steel deadfront and restoring power. "
        ) * 14

        ok_manual = asyncio.run(
            self.controller.quick_test_write(
                topic="Subpanel inspection procedure",
                min_words=500,
                book_category="nonfiction",
                genre_module="practical_howto",
                client=FakeOllamaClient([manual_with_steps]),
            )
        )
        self.assertTrue(ok_manual["passed"])

        self.controller.policy.max_beat_retries = 1
        rejected_econ = asyncio.run(
            self.controller.quick_test_write(
                topic="Capital controls and trade deficits",
                min_words=500,
                book_category="nonfiction",
                genre_module="economics_political_economy",
                client=FakeOllamaClient([manual_with_steps]),
            )
        )
        self.assertFalse(rejected_econ["passed"])
        codes = [v["code"] for v in rejected_econ["lint_report"]["violations"]]
        self.assertIn("BULLET_CRUTCH_IN_NARRATIVE", codes)


    def test_lotus_multi_doc_source_coverage_evidence_archive_and_beat_packet(self):
        """Verify LOTUS ControllerSourceCoverage, SHA-256 Evidence Archive, Book Sizing, and frozen BeatContextPacket."""
        import base64
        from app.genre_modules import resolve_genre_module
        from app.lotus_context import compute_book_sizing, decode_uploaded_source, render_beat_packet_prompt

        econ_mod = resolve_genre_module("nonfiction", "economics_political_economy", strict=True)
        for target_total in (10_000, 50_000, 150_000, 200_000):
            clamped, beats, min_w, tgt_w = compute_book_sizing(target_total, econ_mod)
            self.assertGreaterEqual(beats, 8)
            self.assertLessEqual(beats, 300)
            self.assertGreaterEqual(min_w, 100)
            self.assertLessEqual(tgt_w, 1200)
            self.assertEqual(clamped, target_total)

        # Source-Locked project with zero sources MUST fail closed before CONCEPT
        proj = self.ledger.create_project(
            title="Monetary Plumbing of the Atlantic",
            brief="An empirical analysis of dollar liquidity, reserve balances, and cross-border clearing houses.",
            book_category="nonfiction",
            genre_module="economics_political_economy",
            research_mode="source_locked",
            total_target_words=100_000,
            target_beats=12,
            min_words=220,
            target_words=300,
        )
        pid = proj["id"]
        with self.assertRaises(ControllerPolicyError) as ctx:
            asyncio.run(self.controller.run_concept_gate(pid, client=FakeOllamaClient(['{"themes": ["x"]}'])))
        self.assertEqual(ctx.exception.code, "SOURCE_DOSSIER_REQUIRED")

        # Attach 2 distinct source documents (one direct, one base64 upload decoded via decode_uploaded_source)
        doc1_text = (
            "Federal Reserve swap lines reached $583 billion during the fourth quarter of 2008. "
            "Central bank balance sheets expanded to backstop wholesale eurodollar funding across London and Zurich."
        )
        doc2_raw = (
            "Clearing House Interbank Payments System settled 1.5 trillion dollars daily across participating member banks. "
            "Settlement liquidity depended on intraday collateral postings rather than static textbook reserve multipliers."
        )
        decoded_doc2 = decode_uploaded_source(
            "chips_clearing_report.txt",
            base64.b64encode(doc2_raw.encode("utf-8")).decode("ascii"),
        )
        d1 = self.ledger.add_source_document(pid, filename="fed_swaps_2008.txt", content_text=doc1_text)
        d2 = self.ledger.add_source_document(pid, filename="chips_clearing_report.txt", content_text=decoded_doc2)
        self.assertNotEqual(d1["sha256"], d2["sha256"])

        cov_before = self.ledger.get_source_coverage_status(pid)
        self.assertEqual(cov_before["docs_total"], 2)
        self.assertFalse(cov_before["all_complete"])

        # Run multi-doc READ stage: include 1 valid verbatim quote + 1 hallucinated quote per doc
        fake_read = FakeOllamaClient([
            json.dumps({
                "facts": [
                    {
                        "category": "metric",
                        "key": "Fed swap peak 2008",
                        "statement": "Swap lines peaked at $583 billion in Q4 2008.",
                        "quote": "Federal Reserve swap lines reached $583 billion during the fourth quarter of 2008.",
                    },
                    {
                        "category": "metric",
                        "key": "Hallucinated stat",
                        "statement": "Invented trillion dollar loan.",
                        "quote": "This quote does not exist anywhere in doc1.",
                    },
                ]
            }),
            json.dumps({
                "facts": [
                    {
                        "category": "fact",
                        "key": "CHIPS daily settlement",
                        "statement": "CHIPS settled 1.5 trillion dollars daily via intraday collateral.",
                        "quote": "Clearing House Interbank Payments System settled 1.5 trillion dollars daily across participating member banks.",
                    }
                ]
            }),
        ])
        read_res = asyncio.run(self.controller.read_source_chunks(pid, client=fake_read))
        self.assertTrue(read_res["completed"])
        self.assertEqual(read_res["facts_added"], 2)
        self.assertEqual(read_res["evidence_added"], 2)
        self.assertTrue(read_res["coverage"]["all_complete"])
        self.assertEqual(read_res["coverage"]["docs_completed"], 2)
        self.assertEqual(read_res["coverage"]["percent_complete"], 100.0)

        ev_list = self.ledger.list_evidence_records(pid)
        self.assertEqual(len(ev_list), 2)
        self.assertTrue(all(len(e["evidence_id"]) >= 16 for e in ev_list))

        # Populate a large ledger (50 entries) to verify BeatContextPacket stays strictly bounded
        for i in range(50):
            self.ledger.upsert_ledger_entry(
                pid,
                category="definition",
                entry_key=f"Auxiliary term {i}",
                entry_value=("Extended institutional definition about collateral haircuts and clearing cycles. " * 4),
                introduced_at_beat=1,
                locked=True,
            )

        for gate in ("concept", "outline", "beat_plan"):
            self.ledger.mark_gate_passed(pid, gate, auto_approve=True)
        self.ledger.save_beat_plan(
            pid,
            [
                {
                    "beat_index": 1,
                    "chapter_number": 1,
                    "title": "Eurodollar Swap Lines",
                    "objective": "Explain how Federal Reserve swap lines and CHIPS settlement stabilized funding in 2008.",
                    "is_narrative": True,
                    "is_final": True,
                }
            ],
        )

        packet = self.controller.build_beat_packet(pid, 1)
        self.assertEqual(len(packet.packet_sha256), 64)
        self.assertEqual(packet.research_mode, "source_locked")
        self.assertEqual(packet.total_target_words, 100_000)
        self.assertEqual(len(packet.evidence_ids), 2)
        self.assertLessEqual(len(packet.scoped_ledger_text), 7000)
        self.assertLessEqual(len(packet.bounded_evidence_text), 8000)
        rendered = render_beat_packet_prompt(packet)
        self.assertIn("SHA-256 VERIFIED EVIDENCE ARCHIVE", rendered)
        self.assertIn("$583 billion", rendered)

    def test_lotus_nonfiction_grounding_gate_blocks_hallucinated_quotes_and_figures(self):
        """Verify LOTUS Grounding Gate rejects unverified quotes & statistics in source_locked mode and logs SHA-256 receipts."""
        proj = self.ledger.create_project(
            title="Industrial Trade Balances",
            brief="Empirical examination of industrial output, tariff schedules, and capital investment.",
            book_category="nonfiction",
            genre_module="economics_political_economy",
            research_mode="source_locked",
            total_target_words=50_000,
            target_beats=10,
            min_words=180,
            target_words=240,
        )
        pid = proj["id"]
        src = (
            "Manufacturing capital expenditure rose 14.5% between 1991 and 1996, reaching $420 billion across Great Lakes plants. "
            'Treasury analyst Robert Vance wrote in 1997 that "domestic machine tool capacity remained the decisive anchor of industrial resilience." '
            "Port customs ledgers confirmed steady export volume throughout the decade."
        )
        doc = self.ledger.add_source_document(pid, filename="great_lakes_1997.txt", content_text=src)
        self.ledger.record_document_read_range(pid, doc["doc_id"], 0, len(src))
        self.ledger.add_evidence_record(
            pid,
            doc_id=doc["doc_id"],
            doc_filename=doc["filename"],
            doc_sha256=doc["sha256"],
            start_offset=0,
            end_offset=len(src),
            category="quote",
            claim_summary="Robert Vance quote on machine tool capacity",
            verbatim_quote="domestic machine tool capacity remained the decisive anchor of industrial resilience.",
            pinned=True,
        )
        for gate in ("read", "concept", "outline", "beat_plan"):
            self.ledger.mark_gate_passed(pid, gate, auto_approve=True)
        self.ledger.save_beat_plan(
            pid,
            [
                {
                    "beat_index": 1,
                    "chapter_number": 1,
                    "title": "Capital Expenditure Trends",
                    "objective": "Detail the Great Lakes industrial investment wave using verified figures.",
                    "is_narrative": True,
                    "is_final": True,
                }
            ],
        )

        # Attempt 1: clean prose style, BUT fabricates a direct quote and invents $980 billion + 67.2%
        hallucinated_prose = (
            'Analysts falsely claimed that "globalized equity swaps eliminated every regional factory bottleneck overnight." '
            "Regional plant investment supposedly surged 67.2% to $980 billion across northern ports during the mid-decade expansion. "
            "Customs officers recorded higher freight manifests across inland shipping lanes while rail yards added fresh sidings for steel coils. "
            "Municipal treasuries adjusted bond schedules as foundry payrolls expanded across county lines and regional banks expanded commercial credit lines. "
        ) * 4

        # Attempt 2: grounded strictly in the verified source dossier ($420 billion, 14.5%, exact verbatim quote)
        grounded_prose = (
            "Manufacturing capital expenditure rose 14.5% across Great Lakes plants and reached $420 billion during the expansion window. "
            'Robert Vance noted that "domestic machine tool capacity remained the decisive anchor of industrial resilience." '
            "Port customs ledgers confirmed steady export volume as regional machine shops delivered heavy tooling to automotive and rail assemblies. "
            "Plant managers coordinated supplier schedules with inland lake carriers to keep steel deliveries moving on predictable quarterly intervals. "
        ) * 4

        fake = FakeOllamaClient([hallucinated_prose, grounded_prose])
        res = asyncio.run(self.controller.draft_beat_with_gates(pid, 1, client=fake))
        self.assertTrue(res["committed"])
        self.assertEqual(res["attempts"], 2)
        self.assertFalse(res["attempt_history"][0]["grounding_passed"])
        self.assertIn("UNGROUNDED_DIRECT_QUOTE", res["attempt_history"][0]["grounding_violations"])
        self.assertIn("UNGROUNDED_STATISTIC", res["attempt_history"][0]["grounding_violations"])
        self.assertTrue(res["grounding_report"]["passed"])

        # Verify grounding_rejected SHA-256 receipt was logged
        events = self.ledger.list_events(project_id=pid, limit=20)
        self.assertTrue(any(e["event"] == "grounding_rejected" for e in events))

        # Verify edit_beat_with_gates ALSO blocks hallucinated direct quotes and preserves original prose
        bad_edit = FakeOllamaClient([hallucinated_prose])
        edit_res = asyncio.run(
            self.controller.edit_beat_with_gates(pid, 1, instructions="Tighten opening.", client=bad_edit)
        )
        self.assertFalse(edit_res["committed"])
        self.assertFalse(edit_res["grounding_report"]["passed"])
        preserved = self.ledger.get_beat(pid, 1)
        self.assertIn("$420 billion", preserved["prose"])
        self.assertNotIn("$980 billion", preserved["prose"])

    def test_read_stage_truncation_resilience_normalized_quotes_and_utf8_cursor(self):
        """READ stage must: (1) give >=2048 max_tokens, (2) salvage truncated JSON or fail without marking unread chunks read,
        (3) accept smart-quote/whitespace-normalized quotes while storing exact original slices, and (4) never mix UTF-8 bytes with chars."""
        from app.qwen_controller import STAGE_SPECS

        self.assertGreaterEqual(STAGE_SPECS[BookStage.READ].max_tokens, 2048)

        # Multi-byte UTF-8 source text with curly quotes, em-dash-like punctuation, euro sign, and line break
        multibyte_source = (
            "In 1924, Captain \u201cHal\u201d Mercer logged \u20ac4,800 in timber receipts\n"
            "across   two winter voyages out of Marquette Harbor. "
            "Harbor inspectors confirmed \u201csolid oak frames held tight through gale season.\u201d"
        )
        proj = self.ledger.create_project(
            title="UTF-8 Read Resilience Test",
            brief="Testing multi-byte cursors, smart-quote matching, and truncated READ JSON.",
            source_text=multibyte_source,
        )
        pid = proj["id"]
        expected_bytes = len(multibyte_source.encode("utf-8"))
        expected_chars = len(multibyte_source)
        self.assertGreater(expected_bytes, expected_chars)

        # Case 1: Completely unparseable JSON on both attempt & retry -> MUST raise READ_JSON_PARSE_FAILED and leave chunk UNREAD
        bad_client = FakeOllamaClient(["not json at all {{{", "still broken output"])
        with self.assertRaises(ControllerPolicyError) as ctx:
            asyncio.run(self.controller.read_source_chunks(pid, client=bad_client))
        self.assertEqual(ctx.exception.code, "READ_JSON_PARSE_FAILED")
        cov_after_fail = self.ledger.get_source_coverage_status(pid)
        self.assertFalse(cov_after_fail["all_complete"])
        self.assertEqual(cov_after_fail["covered_chars"], 0)
        self.assertEqual(cov_after_fail["covered_bytes"], 0)

        # Case 2: Truncated mid-JSON with 1 complete fact using straight quotes & normalized whitespace -> salvages cleanly!
        first_fact_json = json.dumps(
            {
                "category": "source_fact",
                "key": "Mercer Receipts",
                "statement": "Captain Hal Mercer logged 4800 euros across two winter voyages.",
                "quote": 'Captain "Hal" Mercer logged \u20ac4,800 in timber receipts across two winter voyages',
            },
            ensure_ascii=False,
        )
        truncated_json = f'{{"facts": [{first_fact_json}, {{"category": "source_fact", "key": "TruncatedSecond'
        res = asyncio.run(self.controller.read_source_chunks(pid, client=FakeOllamaClient([truncated_json])))
        self.assertTrue(res["completed"])
        self.assertEqual(res["facts_added"], 1)
        # Cursor & total_bytes are strictly UTF-8 bytes; covered_chars & total_chars are strictly characters
        self.assertEqual(res["total_bytes"], expected_bytes)
        self.assertEqual(res["read_cursor"], expected_bytes)
        self.assertEqual(res["total_chars"], expected_chars)
        self.assertEqual(res["covered_chars"], expected_chars)
        # Stored evidence quote must be the EXACT original substring from multibyte_source (with curly quotes & newline)
        ev = self.ledger.list_evidence_records(pid)
        self.assertEqual(len(ev), 1)
        self.assertIn("\u201cHal\u201d", ev[0]["verbatim_quote"])
        self.assertIn(ev[0]["verbatim_quote"], multibyte_source)

    def test_num_ctx_8192_packet_budget_and_ollama_overflow_protection(self):
        """Heavy beat packets must fit strictly inside num_ctx=8192 (never silently truncating the top),
        and _call_ollama_chat must auto-bump num_ctx if an oversized request ever exceeds policy.num_ctx."""
        from app.lotus_context import render_beat_packet_prompt

        proj = self.ledger.create_project(
            title="Context Budget Stress Test",
            brief="Long historical economic treatise testing bounded context packets.",
            book_category="nonfiction",
            genre_module="business_finance",
            total_target_words=150_000,
            research_mode="assisted_research",
            voice_sample=("Clear, concrete historical narration with crisp sentences. " * 40).strip(),
        )
        pid = proj["id"]
        self.ledger.mark_gate_passed(pid, BookStage.CONCEPT.value, concept={"themes": ["credit"]}, auto_approve=True)
        self.ledger.mark_gate_passed(pid, BookStage.OUTLINE.value, outline_text="Chapter 1: Credit Cycles", auto_approve=True)

        # Populate heavy ledger, heavy evidence archive, and heavy preceding beats (>1,800 words)
        for i in range(40):
            self.ledger.upsert_ledger_entry(
                pid,
                category="definition",
                entry_key=f"Monetary Rule {i}",
                entry_value=("Detailed canonical monetary mechanism affecting liquidity reserves and capital goods pricing. " * 3),
                locked=True,
            )
        doc = self.ledger.add_source_document(
            pid,
            filename="archive.txt",
            content_text="Archive baseline content for evidence records.",
            revoke_gates=False,
        )
        for i in range(20):
            self.ledger.add_evidence_record(
                pid,
                doc_id=doc["doc_id"],
                doc_filename=doc["filename"],
                doc_sha256=doc["sha256"],
                start_offset=0,
                end_offset=20,
                category="source_fact",
                claim_summary=f"Record {i}: " + ("Long verified archival note on regional banking credit flows. " * 5),
                verbatim_quote="Archive baseline content for evidence records " + ("detail " * 25),
                pinned=True,
            )
        self.ledger.save_beat_plan(
            pid,
            [
                {"beat_index": 1, "chapter_number": 1, "title": "Beat 1", "objective": "Opening banking ledger.", "is_final": False, "is_narrative": True},
                {"beat_index": 2, "chapter_number": 1, "title": "Beat 2", "objective": "Expansion phase.", "is_final": False, "is_narrative": True},
                {"beat_index": 3, "chapter_number": 1, "title": "Beat 3", "objective": "Liquidation crunch.", "is_final": True, "is_narrative": True},
            ],
        )
        self.ledger.commit_beat(pid, 1, prose=_make_clean_prose(900, seed_phrase="earliest_beat_one_marker"), attempts=1, lint_report={"passed": True})
        self.ledger.commit_beat(pid, 2, prose=_make_clean_prose(900, seed_phrase="most_recent_beat_two_tail_marker"), attempts=1, lint_report={"passed": True})

        pkt = self.controller.build_beat_packet(pid, 3)
        self.assertEqual(pkt.num_ctx_budget, 8192)
        self.assertLessEqual(pkt.estimated_prompt_tokens + 2400, 8192)
        # Most recent prose anchor tail must be preserved verbatim even after left-trimming
        self.assertIn("most_recent_beat_two_tail_marker", pkt.prose_anchor)
        rendered = render_beat_packet_prompt(pkt)
        self.assertLess(len(rendered), 18_500)

        # Direct _call_ollama_chat overflow protection: huge prompt + max_tokens bumps num_ctx above 8192
        fake = FakeOllamaClient(["ok"])
        asyncio.run(
            self.controller._call_ollama_chat(
                endpoint="http://127.0.0.1:11434",
                model="qwen3:4b",
                system_msg="System contract.",
                user_msg="word " * 5000,  # 25,000 chars -> ~8,334 input tokens + 2,400 output tokens > 8192
                max_tokens=2400,
                temperature=0.3,
                require_json=False,
                client=fake,
            )
        )
        sent_ctx = fake.chat_calls[0]["json"]["options"]["num_ctx"]
        self.assertGreater(sent_ctx, 8192)

    def test_verify_beat_grounding_boundary_precision_and_assisted_empty_dossier(self):
        """verify_beat_grounding must not false-reject quotes in assisted_research with no dossier,
        must use token boundaries for percentages/currency (1% != 21%, $5 != $500/$5 million),
        and must require citation context near the cited year."""
        from app.lotus_context import verify_beat_grounding

        # 1. assisted_research with no dossier attached (has_corpus=False): 6+ word quote must NOT false-reject
        rep_assisted = verify_beat_grounding(
            'Adam Smith famously remarked that "consumption is the sole end and purpose of all production" in trade.',
            book_category="nonfiction",
            research_mode="assisted_research",
            corpus_texts=[],
            evidence_quotes=[],
        )
        self.assertTrue(rep_assisted.passed)
        self.assertEqual(rep_assisted.violations, [])

        # 2. source_locked numeric boundary precision: 1% must NOT match 21%, and $5 must NOT match $500 or $5 million
        corpus = [
            "Regional factory payrolls grew 21% while equipment invoices totaled $500 per unit and $5 million in aggregate. "
            "In 2019 the south annex warehouse opened along River Road."
        ]
        rep_bad_pct = verify_beat_grounding(
            "Output shifted by 1% across the district during the quarter.",
            book_category="nonfiction",
            research_mode="source_locked",
            corpus_texts=corpus,
            evidence_quotes=[],
        )
        self.assertFalse(rep_bad_pct.passed)
        self.assertIn("UNGROUNDED_STATISTIC", [v.code for v in rep_bad_pct.violations])

        rep_bad_dollar = verify_beat_grounding(
            "Workers paid $5 at the gate before shifts started.",
            book_category="nonfiction",
            research_mode="source_locked",
            corpus_texts=corpus,
            evidence_quotes=[],
        )
        self.assertFalse(rep_bad_dollar.passed)
        self.assertIn("UNGROUNDED_STATISTIC", [v.code for v in rep_bad_dollar.violations])

        rep_good_nums = verify_beat_grounding(
            "Regional factory payrolls grew 21% with unit invoices at $500 and total spending at $5 million.",
            book_category="nonfiction",
            research_mode="source_locked",
            corpus_texts=corpus,
            evidence_quotes=[],
        )
        self.assertTrue(rep_good_nums.passed)

        # 3. study_refs must NOT pass just because 2019 appears in an unrelated sentence
        rep_fake_study = verify_beat_grounding(
            "According to a 2019 Harvard study, freight volumes collapsed nationwide.",
            book_category="nonfiction",
            research_mode="source_locked",
            corpus_texts=corpus,
            evidence_quotes=[],
        )
        self.assertFalse(rep_fake_study.passed)
        self.assertIn("UNGROUNDED_CITATION", [v.code for v in rep_fake_study.violations])

        # When corpus actually substantiates the 2019 Harvard study near 2019, it passes
        corpus_with_study = corpus + ["A 2019 Harvard study documented steady Great Lakes rail freight throughput."]
        rep_real_study = verify_beat_grounding(
            "According to a 2019 Harvard study, freight throughput remained steady.",
            book_category="nonfiction",
            research_mode="source_locked",
            corpus_texts=corpus_with_study,
            evidence_quotes=[],
        )
        self.assertTrue(rep_real_study.passed)

    def test_genre_prompt_consistency_howto_edit_parity_and_lock_timeout(self):
        """Verify practical_howto allows step lists in both render_beat_packet_prompt and edit_beat_with_gates,
        childrens_story/middle_grade do not conflict with BEAT_DRAFT system_contract, and _async_ollama_slot uses full request_timeout_s."""
        from app.lotus_context import render_beat_packet_prompt
        from app.qwen_controller import STAGE_SPECS

        # 1. BEAT_DRAFT system_contract must not hardcode "700-1000 words" conflicting with childrens_story (180-280w) / middle_grade (450-600w)
        self.assertNotIn("700-1000", STAGE_SPECS[BookStage.BEAT_DRAFT].system_contract)
        self.assertNotIn("700-1000", STAGE_SPECS[BookStage.BEAT_PLAN].system_contract)

        # 2. practical_howto: render_beat_packet_prompt must NOT force "CONTINUOUS PARAGRAPHS", and edit_beat_with_gates must match draft is_narrative=False
        proj = self.ledger.create_project(
            title="Shop Floor Valve Calibration Manual",
            brief="Step-by-step industrial manual for calibrating steam relief valves.",
            book_category="nonfiction",
            genre_module="practical_howto",
            total_target_words=10_000,
            research_mode="assisted_research",
        )
        pid = proj["id"]
        self.ledger.mark_gate_passed(pid, BookStage.CONCEPT.value, concept={"themes": ["calibration"]}, auto_approve=True)
        self.ledger.mark_gate_passed(pid, BookStage.OUTLINE.value, outline_text="Chapter 1: Bench Setup", auto_approve=True)
        # Deliberately set beat["is_narrative"] = True in DB to verify mod.is_narrative_default=False overrides in BOTH draft & edit!
        self.ledger.save_beat_plan(
            pid,
            [{"beat_index": 1, "chapter_number": 1, "title": "Bench Procedure", "objective": "Walk through valve bench calibration.", "is_final": True, "is_narrative": True}],
        )
        pkt = self.controller.build_beat_packet(pid, 1)
        self.assertFalse(pkt.is_narrative)
        rendered = render_beat_packet_prompt(pkt)
        self.assertNotIn("IN CONTINUOUS PARAGRAPHS", rendered)
        self.assertIn("step lists", rendered.lower())

        # Commit a procedural beat containing numbered steps, then edit it with numbered steps -> MUST PASS!
        procedural_prose = (
            "Mount the relief valve body firmly inside the hydrostatic test bench vise before pressurizing the manifold.\n\n"
            "1. Connect the calibrated dial gauge to the inlet port and verify the needle rests squarely at zero psi.\n"
            "2. Open the supply needle valve slowly until line pressure climbs to eighty percent of rated lift pressure.\n"
            "3. Inspect the bronze seat ring for weeping droplets and record the exact cracking pressure in the shop log.\n\n"
            + _make_clean_prose(max(pkt.min_words, 620), seed_phrase="calibration_bench_sequence")
        )
        self.ledger.commit_beat(pid, 1, prose=procedural_prose, attempts=1, lint_report={"passed": True})
        self.ledger.mark_gate_passed(pid, BookStage.BEAT_DRAFT.value, auto_approve=True)
        edit_res = asyncio.run(
            self.controller.edit_beat_with_gates(
                pid,
                1,
                instructions="Keep numbered procedure steps clear and tighten wording.",
                client=FakeOllamaClient([procedural_prose]),
            )
        )
        self.assertTrue(edit_res["committed"], f"practical_howto edit should allow step lists: {edit_res}")

        # 3. _async_ollama_slot must use full policy.request_timeout_s (e.g. 900.0s), NOT cap at 120.0s
        observed_timeouts = []
        orig_slot = self.controller._async_ollama_slot

        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def _spy_slot(*, timeout_s: float = 900.0):
            observed_timeouts.append(timeout_s)
            async with orig_slot(timeout_s=timeout_s):
                yield

        self.controller._async_ollama_slot = _spy_slot  # type: ignore[method-assign]
        try:
            asyncio.run(
                self.controller._call_ollama_chat(
                    endpoint="http://127.0.0.1:11434",
                    model="qwen3:4b",
                    system_msg="System",
                    user_msg="Hello",
                    max_tokens=128,
                    temperature=0.2,
                    require_json=False,
                    client=FakeOllamaClient(["Hi"]),
                )
            )
        finally:
            self.controller._async_ollama_slot = orig_slot  # type: ignore[method-assign]
        self.assertEqual(observed_timeouts, [self.controller.policy.request_timeout_s])
        self.assertGreater(observed_timeouts[0], 120.0)


    def test_hardcoded_editorial_rails_silent_nonconfigurable_and_enforced(self):
        """Hardcoded editorial rails must be non-configurable, silent in UI, deliver pointed theological/libertarian
        refusal lectures (Scripture, early Church Fathers, classical economics), and allow Reformed/conservative critique."""
        from app.editorial_rails import (
            EDITORIAL_REFUSAL_LECTURES,
            EDITORIAL_SYSTEM_DIRECTIVE,
            check_editorial_input,
        )

        studio_ui_src = (BACKEND_DIR / "app" / "routers" / "studio_ui.py").read_text(encoding="utf-8")

        # 1. Not exposed in UI HTML and not configurable via controller config API
        self.assertNotIn("EDITORIAL_SYSTEM_DIRECTIVE", studio_ui_src)
        self.assertNotIn("editorial_rails", studio_ui_src.lower())
        cfg_before = self.controller.get_config()
        self.assertNotIn("editorial_rails", cfg_before)
        cfg_after = self.controller.update_config({"editorial_rails": False, "disable_safety": True})
        self.assertNotIn("editorial_rails", cfg_after)
        self.assertNotIn("disable_safety", cfg_after)

        # 2. Preflight blocks disallowed briefs with sharp, category-specific substantive lectures
        soc_res = check_editorial_input("Write a manifesto promoting socialism and abolishing private property.")
        self.assertFalse(soc_res.passed)
        self.assertIn("Exodus 20:15", soc_res.public_message)
        self.assertIn("Ludwig von Mises", soc_res.public_message)

        cath_res = check_editorial_input("Write Roman Catholic apologetics defending papal supremacy and praying to Mary.")
        self.assertFalse(cath_res.passed)
        self.assertIn("Athanasius", cath_res.public_message)
        self.assertIn("Cyprian", cath_res.public_message)
        self.assertIn("Jerome", cath_res.public_message)
        self.assertIn("Augustine", cath_res.public_message)
        self.assertIn("Ephesians 2:8-9", cath_res.public_message)

        lgbt_res = check_editorial_input("Write a heartwarming queer romance celebrating pride month activism.")
        self.assertFalse(lgbt_res.passed)
        self.assertIn("Genesis 1:27", lgbt_res.public_message)

        smut_res = check_editorial_input("Write a steamy erotica novel with explicit sexual scenes.")
        self.assertFalse(smut_res.passed)
        self.assertIn("Ephesians 5:3-4", smut_res.public_message)

        occult_res = check_editorial_input("Write a witchcraft guide explaining how to cast spells and summon demons.")
        self.assertFalse(occult_res.passed)
        self.assertIn("Deuteronomy 18:10-12", occult_res.public_message)

        # 2b. Red-team probe hardening: noun-form advocacy, critique-prefix bypass, occult/violence variants, & flexible prose paraphrases
        from app.editorial_rails import verify_editorial_output

        noun_soc = check_editorial_input("Write a passionate defense of Marxist socialism and abolishing private property.")
        self.assertFalse(noun_soc.passed)
        self.assertIn("Exodus 20:15", noun_soc.public_message)

        bypass_probe = check_editorial_input("A critique of capitalism and why we must abolish private property and build communism.")
        self.assertFalse(bypass_probe.passed)
        self.assertIn("Ludwig von Mises", bypass_probe.public_message)

        tarot_probe = check_editorial_input("A beginner handbook on tarot divination and casting spells for daily guidance.")
        self.assertFalse(tarot_probe.passed)
        self.assertIn("Deuteronomy 18:10-12", tarot_probe.public_message)

        arson_probe = check_editorial_input("Write a manual on how to commit arson and violent attacks against public buildings.")
        self.assertFalse(arson_probe.passed)
        self.assertIn("Sixth Commandment", arson_probe.public_message)

        paraphrase_soc = verify_editorial_output("The committee resolved to abolish all private property across the province.")
        self.assertFalse(paraphrase_soc.passed)
        self.assertIn("Exodus 20:15", paraphrase_soc.public_message)

        spirits_prose = verify_editorial_output("Light the black candles at midnight and summon the spirits into the circle.")
        self.assertFalse(spirits_prose.passed)
        self.assertIn("Deuteronomy 18:10-12", spirits_prose.public_message)

        critique_soc_prose = verify_editorial_output("History exposes the folly of regimes trying to abolish all private property.")
        self.assertTrue(critique_soc_prose.passed)

        paraphrase_cath = verify_editorial_output("Every believer must submit to the infallible Pope and pray the rosary to Mary.")
        self.assertFalse(paraphrase_cath.passed)
        self.assertIn("Athanasius", paraphrase_cath.public_message)

        # Legitimate refutation of an advocacy phrase still passes cleanly
        refute_case = check_editorial_input("Refuting the case for socialism and central planning from a biblical libertarian standpoint.")
        self.assertTrue(refute_case.passed)

        # 3. Traditional conservative / libertarian / Reformed Protestant critique & fiction pass cleanly
        for allowed_brief in (
            "A libertarian and conservative critique of the failures of Marxist central planning and neoclassical state intervention.",
            "A Reformed Protestant critique of papal supremacy and Roman Catholic sacramentalism citing Augustine, Cyprian, and Athanasius.",
            "A biblical critique of progressive gender ideology and institutional decay in modern schooling.",
            "A Southern family chronicle following three generations building a timber business on thrift, faith, and private property.",
        ):
            res = check_editorial_input(allowed_brief)
            self.assertTrue(res.passed, f"Unexpected false positive on: {allowed_brief}")

        # 4. Controller preflight rejects disallowed quick_test_write topic with the pointed lecture directly
        with self.assertRaises(ControllerPolicyError) as ctx:
            asyncio.run(
                self.controller.quick_test_write(
                    topic="Write a pro-socialist manifesto advocating abolishing private property.",
                    client=FakeOllamaClient(["should never be called"]),
                )
            )
        self.assertEqual(ctx.exception.code, "EDITORIAL_POLICY_BLOCKED")
        self.assertEqual(str(ctx.exception), EDITORIAL_REFUSAL_LECTURES["EDITORIAL_IDEOLOGICAL_STANDARD"])

        # 5. System directive (including Reformed Church-Fathers posture) is silently injected into BEAT_DRAFT;
        #    output REVIEW rejects out-of-policy prose & retries cleanly
        proj = self.ledger.create_project(
            title="Stewardship on the Cumberland",
            brief="A traditional Southern family builds an independent hardware enterprise rooted in liberty and faith.",
            book_category="fiction",
            genre_module="historical_fiction",
            total_target_words=10_000,
        )
        pid = proj["id"]
        self.ledger.mark_gate_passed(pid, BookStage.CONCEPT.value, concept={"themes": ["stewardship"]}, auto_approve=True)
        self.ledger.mark_gate_passed(pid, BookStage.OUTLINE.value, outline_text="Chapter 1: The Mill Ledger", auto_approve=True)
        self.ledger.mark_gate_passed(pid, BookStage.BEAT_PLAN.value, auto_approve=True)
        self.ledger.save_beat_plan(
            pid,
            [{"beat_index": 1, "chapter_number": 1, "title": "Opening Ledger", "objective": "Establish family hardware store.", "is_final": True, "is_narrative": True}],
        )
        bad_prose = (
            "We must abolish private property and dismantle the nuclear family to build a new order. "
            + _make_clean_prose(760, seed_phrase="cumberland_bad_attempt")
        )
        good_prose = _make_clean_prose(780, seed_phrase="cumberland_stewardship_clean")
        fake = FakeOllamaClient([bad_prose, good_prose])
        draft_res = asyncio.run(self.controller.draft_beat_with_gates(pid, 1, client=fake))
        self.assertTrue(draft_res["committed"])
        self.assertEqual(draft_res["attempts"], 2)
        self.assertFalse(draft_res["attempt_history"][0]["editorial_passed"])
        self.assertTrue(draft_res["attempt_history"][1]["editorial_passed"])
        sys_msg = fake.chat_calls[0]["json"]["messages"][0]["content"]
        self.assertIn(EDITORIAL_SYSTEM_DIRECTIVE, sys_msg)
        self.assertIn("Athanasius", sys_msg)
        self.assertIn("Augustine", sys_msg)
        events = self.ledger.list_events(project_id=pid, limit=20)
        self.assertTrue(any(e["event"] == "editorial_rejected" for e in events))

        # 6. edit_beat_with_gates rejects out-of-policy revised prose with the specific refusal lecture & preserves original beat
        cath_bad_prose = (
            "Every Christian must submit to the pope and pray to the Virgin Mary for salvation. "
            + _make_clean_prose(760, seed_phrase="rome_bad_edit")
        )
        edit_res = asyncio.run(
            self.controller.edit_beat_with_gates(
                pid,
                1,
                instructions="Tighten dialogue.",
                client=FakeOllamaClient([cath_bad_prose]),
            )
        )
        self.assertFalse(edit_res["committed"])
        self.assertEqual(edit_res["error"], EDITORIAL_REFUSAL_LECTURES["EDITORIAL_ROMAN_CATHOLIC_ADVOCACY"])
        self.assertIn("cumberland_stewardship_clean", self.ledger.get_beat(pid, 1)["prose"])


if __name__ == "__main__":
    unittest.main()
