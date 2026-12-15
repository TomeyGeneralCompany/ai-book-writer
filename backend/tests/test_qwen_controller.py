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

if __name__ == "__main__":
    unittest.main()
