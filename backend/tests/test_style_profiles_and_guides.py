"""Comprehensive tests for Owner Default Style Profile, Custom Author Style Extraction,
Field-Scoped Style Guides (all 32 fields), and Deterministic Style Gate Enforcement."""
from __future__ import annotations

import asyncio
import base64
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.book_ledger import BookLedgerStore, book_ledger  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.qwen_controller import QwenBookController, qwen_controller  # noqa: E402
from backend.app.routers.studio_ui import STUDIO_HTML  # noqa: E402
from backend.app.style_profiles import (  # noqa: E402
    DEFAULT_OWNER_PROFILE_ID,
    StyleGuide,
    build_default_owner_profile,
    compute_stylometrics,
    evaluate_author_style_gate,
    extract_author_style_from_works,
    validate_style_scope,
)


def _owner_style_prose(word_target: int = 560, extra: str = "") -> str:
    """Formal, high-authority, contraction-free institutional prose matching owner cadence."""
    sentences = [
        "Every monetary institution rests upon disciplined credit accounting rather than speculative proclamations from distant ministries.",
        "When commercial banks expand fiduciary media beyond genuine domestic savings, relative prices distort across capital-intensive sectors long before retail indexes register strain.",
        "Sound constitutional order requires clear jurisdiction.",
        "Historical ledgers from nineteenth-century clearinghouses demonstrate that redeemability restrained reckless balance-sheet expansion far more reliably than discretionary committees ever managed.",
        "Legislators who mistake nominal liquidity for real productive capital invariably discover that depleted inventories cannot be conjured by statutory decree.",
        "Durable prosperity therefore grows out of settled property rights, sober stewardship, and enforceable contracts administered without favoritism.",
        "Each covenantal obligation binds magistrate and merchant alike.",
        "Because economic calculation depends upon unhampered market prices, centralized allocation blinds planners to the true scarcity of raw timber, skilled labor, and long-horizon tooling.",
    ]
    out = []
    words = 0
    idx = 0
    while words < word_target:
        s = sentences[idx % len(sentences)]
        out.append(s)
        words += len(s.split())
        idx += 1
        if idx % 4 == 0:
            out.append("\n\n")
    if extra:
        out.append("\n\n" + extra)
    return " ".join(out).replace(" \n\n ", "\n\n").strip()


def _buyer_casual_works() -> str:
    """Distinct short-sentence, conversational buyer corpus (>=120 words) for extraction testing."""
    return (
        "You can fix an old tractor with patience and a decent set of wrenches. "
        "I don't trust glossy brochures when iron tells the real story. "
        "Start at the fuel bowl. Check the sediment screen first! "
        "Most folks tear apart the carburetor before they even look for rusted tank flakes. "
        "That's a waste of a Saturday afternoon. "
        "Drain the line into a glass jar, wipe the brass fitting clean, and watch the flow.\n\n"
        "Next, test the magneto spark against a bare cylinder bolt. "
        "Keep your hand clear of the terminal so you don't learn the hard way. "
        "A crisp blue snap means the coil is still healthy. "
        "Weak orange sparks point straight to corroded breaker points or a tired condenser. "
        "File the contacts flat, set the gap with a brass feeler gauge, and crank the handle once more. "
        "Old engines reward careful hands and stubborn common sense every single time."
    )


class TestAuthorStyleProfilesAndFieldGuides(unittest.TestCase):
    def test_owner_default_profile_seeded_and_protected(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = BookLedgerStore(Path(td) / "style.db")
            profiles = ledger.list_style_profiles()
            self.assertEqual(len(profiles), 1)
            self.assertEqual(profiles[0]["id"], DEFAULT_OWNER_PROFILE_ID)
            self.assertTrue(profiles[0]["is_builtin"])

            active = ledger.get_active_style_profile(None)
            self.assertEqual(active.id, DEFAULT_OWNER_PROFILE_ID)

            with self.assertRaises(ValueError):
                ledger.delete_style_profile(DEFAULT_OWNER_PROFILE_ID)

    def test_owner_default_profile_enforces_formal_register_and_bans_buzzwords(self):
        owner = build_default_owner_profile()
        clean = _owner_style_prose(360)
        res_ok = evaluate_author_style_gate(
            clean,
            profile=owner,
            matching_guides=[],
            book_category="nonfiction",
            genre_module_id="economics_political_economy",
        )
        self.assertTrue(res_ok.passed, f"Expected clean owner prose to pass, got: {res_ok.violations}")
        self.assertGreaterEqual(res_ok.style_match_score, 85)

        casual_buzz = (
            "Let's dive in and unpack this game-changer! We don't need boring old books when we can't stop "
            "leveraging synergy and shifting the paradigm! It's super awesome! You're gonna love how it's totally "
            "disrupting everything! We won't look back! That's why we're winning!"
        )
        res_bad = evaluate_author_style_gate(
            casual_buzz,
            profile=owner,
            matching_guides=[],
            book_category="nonfiction",
            genre_module_id="economics_political_economy",
        )
        self.assertFalse(res_bad.passed)
        joined = " ".join(v.message for v in res_bad.violations).lower()
        self.assertIn("contraction", joined)
        self.assertIn("exclamation", joined)

    def test_extract_custom_author_style_from_buyer_works(self):
        buyer = extract_author_style_from_works(
            profile_id="",
            name="Practical Mechanic Voice",
            works_text=_buyer_casual_works(),
            description="Short-sentence hands-on manual voice",
            forbidden_phrases=["paradigm shift"],
            preferred_terms=["magneto", "carburetor"],
        )
        self.assertFalse(buyer.is_builtin)
        self.assertLess(buyer.target_avg_sentence_words, 18.0)
        self.assertGreater(buyer.max_contractions_per_1k or 0.0, 5.0)
        self.assertTrue(len(buyer.voice_excerpt) > 40)

        # Buyer's own prose should pass the buyer's calibrated profile!
        res = evaluate_author_style_gate(
            _buyer_casual_works(),
            profile=buyer,
            matching_guides=[],
            book_category="nonfiction",
            genre_module_id="practical_howto",
        )
        self.assertTrue(res.passed, f"Expected buyer prose to pass own profile, got: {res.violations}")

    def test_field_scoped_style_guide_validation_and_strict_field_isolation(self):
        # Invalid scope or unknown field ID must raise ValueError
        with self.assertRaises(ValueError):
            validate_style_scope("invalid_mode", [])
        with self.assertRaises(ValueError):
            validate_style_scope("fields", [])
        with self.assertRaises(ValueError):
            validate_style_scope("fields", ["nonexistent_field_xyz"])

        with tempfile.TemporaryDirectory() as td:
            ledger = BookLedgerStore(Path(td) / "guides.db")
            guide = StyleGuide.from_dict(
                {
                    "name": "Austrian & Reformed Treatise Guide",
                    "description": "Applies ONLY to economics and theology",
                    "scope_mode": "fields",
                    "applied_fields": ["economics_political_economy", "religion_theology"],
                    "rules_text": "Ground arguments in primary sources and classical institutional categories.",
                    "forbidden_phrases": ["late-stage capitalism"],
                    "required_terms": ["institution", "covenant"],
                    "forbid_first_person": True,
                    "forbid_second_person": True,
                    "min_sentence_cv": 0.15,
                    "priority": 5,
                }
            )
            ledger.upsert_style_guide(guide)

            # Matching fields
            econ_guides = ledger.get_matching_style_guides("nonfiction", "economics_political_economy")
            theo_guides = ledger.get_matching_style_guides("nonfiction", "religion_theology")
            self.assertEqual([g.name for g in econ_guides], ["Austrian & Reformed Treatise Guide"])
            self.assertEqual([g.name for g in theo_guides], ["Austrian & Reformed Treatise Guide"])

            # Non-matching fields (both another nonfiction field AND a fiction field)
            hist_guides = ledger.get_matching_style_guides("nonfiction", "history_geopolitics")
            fic_guides = ledger.get_matching_style_guides("fiction", "literary_fiction")
            self.assertEqual(hist_guides, [])
            self.assertEqual(fic_guides, [])

            # Broad category guide matches all fiction only
            fic_only = StyleGuide.from_dict(
                {
                    "name": "Fiction Dialogue & Scene Guide",
                    "scope_mode": "fiction",
                    "applied_fields": [],
                    "rules_text": "Keep narrative third-person close.",
                    "priority": 10,
                }
            )
            ledger.upsert_style_guide(fic_only)
            self.assertEqual(len(ledger.get_matching_style_guides("fiction", "literary_fiction")), 1)
            self.assertEqual(len(ledger.get_matching_style_guides("nonfiction", "history_geopolitics")), 0)

            # Evaluate prose violating the Economics guide in Economics vs History
            owner = build_default_owner_profile()
            violating = _owner_style_prose(
                220,
                extra="I believe late-stage capitalism explains why you should question every ledger today.",
            )
            econ_eval = evaluate_author_style_gate(
                violating,
                profile=owner,
                matching_guides=econ_guides,
                book_category="nonfiction",
                genre_module_id="economics_political_economy",
            )
            self.assertFalse(econ_eval.passed)
            joined = " ".join(v.message for v in econ_eval.violations).lower()
            self.assertIn("late-stage capitalism", joined)
            self.assertIn("first-person", joined)
            self.assertIn("second-person", joined)

            # Same prose in History (where the Economics guide does NOT apply) does not trigger that guide
            hist_eval = evaluate_author_style_gate(
                violating,
                profile=owner,
                matching_guides=hist_guides,
                book_category="nonfiction",
                genre_module_id="history_geopolitics",
            )
            self.assertTrue(hist_eval.passed, f"Non-matching field should not enforce econ guide: {hist_eval.violations}")

    def test_controller_draft_and_edit_gates_enforce_field_style_guide_and_repair(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = BookLedgerStore(Path(td) / "ctrl_style.db")
            ctrl = QwenBookController(ledger=ledger)
            ctrl.update_config({"sentence_review_enabled": False, "max_beat_retries": 3, "enforce_author_style_gate": True})

            # Add a strict Economics-only Style Guide
            ledger.upsert_style_guide(
                StyleGuide.from_dict(
                    {
                        "name": "Strict Sound Money Style Guide",
                        "scope_mode": "fields",
                        "applied_fields": ["economics_political_economy"],
                        "rules_text": "Never use the phrase trickle-down economics; cite institutional mechanisms.",
                        "forbidden_phrases": ["trickle-down economics"],
                        "required_terms": ["institution"],
                        "forbid_first_person": True,
                    }
                )
            )

            proj = ledger.create_project(
                title="Clearinghouses and Sound Credit",
                brief="A study of historical banking institutions and capital formation.",
                book_category="nonfiction",
                genre_module="economics_political_economy",
                target_beats=2,
                min_words=500,
                target_words=560,
            )
            ledger.save_beat_plan(
                proj["id"],
                [
                    {
                        "beat_index": 1,
                        "chapter_number": 1,
                        "chapter_title": "Foundations",
                        "beat_goal": "Examine how clearinghouse discipline restrained balance-sheet expansion.",
                    },
                    {
                        "beat_index": 2,
                        "chapter_number": 1,
                        "chapter_title": "Foundations",
                        "beat_goal": "Trace statutory charter reforms.",
                    },
                ],
            )

            bad_draft = _owner_style_prose(
                520,
                extra="I contend that trickle-down economics obscures how clearinghouses operated.",
            )
            good_draft = _owner_style_prose(540)

            draft_prompts = []

            async def fake_draft_gen(*, prompt, **kwargs):
                draft_prompts.append(prompt)
                content = bad_draft if len(draft_prompts) == 1 else good_draft
                return {"content": content, "model": "qwen3:8b", "elapsed_ms": 15}

            with patch.object(ctrl, "generate", side_effect=fake_draft_gen):
                res = asyncio.run(ctrl.draft_beat_with_gates(proj["id"], 1))

            self.assertTrue(res["committed"], f"Expected commit after style repair, got: {res}")
            self.assertEqual(res["attempts"], 2)
            self.assertIn("Strict Sound Money Style Guide", draft_prompts[0])
            self.assertIn("trickle-down economics", draft_prompts[1].lower())
            self.assertTrue(res["author_style_report"]["passed"])
            self.assertEqual(res["author_style_report"]["profile_id"], DEFAULT_OWNER_PROFILE_ID)

            # Now test edit_beat_with_gates rejects a style-guide violation (preserving original) and accepts clean prose
            edit_prompts = []

            async def fake_bad_edit(*, prompt, **kwargs):
                edit_prompts.append(prompt)
                return {"content": bad_draft, "model": "qwen3:8b", "elapsed_ms": 12}

            with patch.object(ctrl, "generate", side_effect=fake_bad_edit):
                bad_edit_res = asyncio.run(
                    ctrl.edit_beat_with_gates(
                        proj["id"],
                        1,
                        instructions="Sharpen the opening paragraph.",
                    )
                )
            self.assertFalse(bad_edit_res["committed"])
            self.assertFalse(bad_edit_res["author_style_report"]["passed"])
            self.assertIn("trickle-down economics", bad_edit_res["error"].lower())
            self.assertIn("Strict Sound Money Style Guide", edit_prompts[0])

            async def fake_good_edit(*, prompt, **kwargs):
                return {"content": good_draft, "model": "qwen3:8b", "elapsed_ms": 12}

            with patch.object(ctrl, "generate", side_effect=fake_good_edit):
                good_edit_res = asyncio.run(
                    ctrl.edit_beat_with_gates(
                        proj["id"],
                        1,
                        instructions="Sharpen the opening paragraph.",
                    )
                )
            self.assertTrue(good_edit_res["committed"])
            self.assertTrue(good_edit_res["author_style_report"]["passed"])

            # Quick test write in economics should also evaluate and attach author_style
            qt_prompts = []

            async def fake_qt_gen(*, prompt, **kwargs):
                qt_prompts.append(prompt)
                content = bad_draft if len(qt_prompts) == 1 else good_draft
                return {"content": content, "model": "qwen3:8b", "elapsed_ms": 10}

            with patch.object(ctrl, "generate", side_effect=fake_qt_gen):
                qt_res = asyncio.run(
                    ctrl.quick_test_write(
                        topic="Clearinghouse discipline",
                        book_category="nonfiction",
                        genre_module="economics_political_economy",
                        min_words=500,
                    )
                )
            self.assertTrue(qt_res["passed"])
            self.assertEqual(qt_res["attempts"], 2)
            self.assertTrue(qt_res["author_style_report"]["passed"])


class TestStyleApiEndpoints(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self._orig_db_path = book_ledger.db_path
        self._orig_ctrl_ledger = qwen_controller.ledger
        new_db = Path(self._td.name) / "style_api.db"
        book_ledger.db_path = new_db
        book_ledger._init_db()

    def tearDown(self):
        book_ledger.db_path = self._orig_db_path
        book_ledger._init_db()
        qwen_controller.ledger = self._orig_ctrl_ledger
        self._td.cleanup()

    def test_style_profiles_guides_upload_evaluate_and_book_binding(self):
        with TestClient(app) as client:
            # 1. Owner default profile is active immediately
            r_prof = client.get("/api/v1/style/profiles")
            self.assertEqual(r_prof.status_code, 200)
            pdata = r_prof.json()
            self.assertEqual(pdata["default_owner_profile_id"], DEFAULT_OWNER_PROFILE_ID)
            self.assertEqual(pdata["active_style_profile_id"], DEFAULT_OWNER_PROFILE_ID)
            self.assertEqual(len(pdata["profiles"]), 1)

            # Cannot delete owner default profile
            self.assertEqual(client.delete(f"/api/v1/style/profiles/{DEFAULT_OWNER_PROFILE_ID}").status_code, 400)

            # 2. Extract custom author profile via base64 file upload
            b64_works = base64.b64encode(_buyer_casual_works().encode("utf-8")).decode("ascii")
            r_ext = client.post(
                "/api/v1/style/profiles/extract",
                json={
                    "name": "Buyer Workshop Voice",
                    "description": "Extracted from tractor repair essays",
                    "filename": "tractor_manual.txt",
                    "content_b64": b64_works,
                    "activate": True,
                },
            )
            self.assertEqual(r_ext.status_code, 200, r_ext.text)
            buyer_prof = r_ext.json()["profile"]
            self.assertTrue(buyer_prof["is_active"])

            # Too-short extraction fails cleanly with 400
            r_short = client.post(
                "/api/v1/style/profiles/extract",
                json={"name": "Too Short", "works_text": "Only ten words here.", "activate": False},
            )
            self.assertEqual(r_short.status_code, 400)

            # Switch back to Owner Default
            r_act = client.post(f"/api/v1/style/profiles/{DEFAULT_OWNER_PROFILE_ID}/activate")
            self.assertEqual(r_act.status_code, 200)
            self.assertEqual(r_act.json()["active_style_profile_id"], DEFAULT_OWNER_PROFILE_ID)

            # 3. Guides catalog returns all 32 fields (16 nonfiction + 16 fiction)
            r_guides = client.get("/api/v1/style/guides")
            self.assertEqual(r_guides.status_code, 200)
            gdata = r_guides.json()
            self.assertEqual(len(gdata["fields"]["nonfiction"]), 16)
            self.assertEqual(len(gdata["fields"]["fiction"]), 16)

            # Upload a field-scoped guide targeting ONLY theology & philosophy
            guide_doc = "Cite classical Reformed theologians (Hooker, Calvin, Knox) precisely. Avoid modern therapeutic jargon."
            r_up = client.post(
                "/api/v1/style/guides/upload",
                json={
                    "name": "Classical Reformed Theology Guide",
                    "filename": "reformed_style.md",
                    "content_b64": base64.b64encode(guide_doc.encode("utf-8")).decode("ascii"),
                    "scope_mode": "fields",
                    "applied_fields": ["religion_theology", "philosophy_ethics"],
                    "forbidden_phrases": ["lived experience", "safe space"],
                    "forbid_first_person": True,
                    "priority": 5,
                },
            )
            self.assertEqual(r_up.status_code, 200, r_up.text)
            guide_id = r_up.json()["guide"]["id"]

            # Reject invalid field ID on POST /guides
            r_bad_field = client.post(
                "/api/v1/style/guides",
                json={
                    "name": "Bad Field Guide",
                    "scope_mode": "fields",
                    "applied_fields": ["fake_field"],
                    "rules_text": "test",
                },
            )
            self.assertEqual(r_bad_field.status_code, 400)

            # 4. Evaluate prose against theology (matches guide -> FAIL) vs literary_fiction (no guide -> PASS)
            test_prose = _owner_style_prose(
                220,
                extra="I suggest that lived experience defines every doctrinal dispute.",
            )
            r_eval_theo = client.post(
                "/api/v1/style/evaluate",
                json={
                    "text": test_prose,
                    "book_category": "nonfiction",
                    "genre_module": "religion_theology",
                },
            )
            self.assertEqual(r_eval_theo.status_code, 200)
            eval_theo = r_eval_theo.json()
            self.assertFalse(eval_theo["result"]["passed"])
            self.assertEqual(len(eval_theo["result"]["applied_guides"]), 1)
            self.assertIn("Classical Reformed Theology Guide", eval_theo["prompt_directives_preview"])

            r_eval_fic = client.post(
                "/api/v1/style/evaluate",
                json={
                    "text": test_prose,
                    "book_category": "fiction",
                    "genre_module": "literary_fiction",
                },
            )
            self.assertEqual(r_eval_fic.status_code, 200)
            eval_fic = r_eval_fic.json()
            self.assertTrue(eval_fic["result"]["passed"])
            self.assertEqual(eval_fic["result"]["applied_guides"], [])

            # 5. Create a theology book, verify GET /books/{id} surfaces active profile + matching guides
            r_bk = client.post(
                "/api/v1/books",
                json={
                    "title": "Law and Polity in Richard Hooker",
                    "brief": "An examination of Reformed Neoplatonic jurisprudence.",
                    "book_category": "nonfiction",
                    "genre_module": "religion_theology",
                },
            )
            self.assertEqual(r_bk.status_code, 200)
            book_id = r_bk.json()["project"]["id"]

            r_get = client.get(f"/api/v1/books/{book_id}")
            self.assertEqual(r_get.status_code, 200)
            bdata = r_get.json()
            self.assertEqual(bdata["active_style_profile"]["id"], DEFAULT_OWNER_PROFILE_ID)
            self.assertEqual(len(bdata["matching_style_guides"]), 1)
            self.assertEqual(bdata["matching_style_guides"][0]["id"], guide_id)

            # Bind per-book override to buyer_prof and confirm
            r_bind = client.post(
                f"/api/v1/books/{book_id}/style-profile",
                json={"style_profile_id": buyer_prof["id"]},
            )
            self.assertEqual(r_bind.status_code, 200)
            bdata2 = client.get(f"/api/v1/books/{book_id}").json()
            self.assertEqual(bdata2["active_style_profile"]["id"], buyer_prof["id"])

            # style-lint endpoint returns both structural lint and author_style gate
            r_lint = client.post(f"/api/v1/books/{book_id}/style-lint", json={"text": test_prose})
            self.assertEqual(r_lint.status_code, 200)
            self.assertIn("author_style", r_lint.json())
            self.assertFalse(r_lint.json()["author_style"]["passed"])

            # Delete custom profile & custom guide cleanly
            self.assertEqual(client.delete(f"/api/v1/style/profiles/{buyer_prof['id']}").status_code, 200)
            self.assertEqual(client.delete(f"/api/v1/style/guides/{guide_id}").status_code, 200)

            # Studio UI exposes the new Style Gates & Guides tab and endpoints
            for token in (
                'data-tab="style"',
                'id="tab-style"',
                '/api/v1/style/profiles/extract',
                '/api/v1/style/guides/upload',
                '/api/v1/style/evaluate',
                'cfgEnforceAuthorStyle',
                'bookStyleProfileSelect',
            ):
                self.assertIn(token, STUDIO_HTML)


if __name__ == "__main__":
    unittest.main()


class TestNumberedParagraphsPdfPolishAndStartWizard(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self._orig_db_path = book_ledger.db_path
        self._orig_ctrl_ledger = qwen_controller.ledger
        new_db = Path(self._td.name) / "np_pdf_wizard.db"
        book_ledger.db_path = new_db
        book_ledger._init_db()

    def tearDown(self):
        book_ledger.db_path = self._orig_db_path
        book_ledger._init_db()
        qwen_controller.ledger = self._orig_ctrl_ledger
        self._td.cleanup()

    def test_owner_profile_numbered_paragraphs_guard_and_auto_detection(self):
        owner = build_default_owner_profile()
        self.assertEqual(owner.structure_mode, "numbered_paragraphs")
        self.assertEqual(owner.paragraph_number_format, "bracket")
        self.assertEqual(owner.paragraph_start_index, 1)

        # Chapter headings inside numbered-paragraph prose must be rejected by the Style Gate
        with_chapter = "Chapter 1: Monetary Foundations\n\n" + _owner_style_prose(180)
        res = evaluate_author_style_gate(
            with_chapter,
            profile=owner,
            matching_guides=[],
            book_category="nonfiction",
            genre_module_id="economics_political_economy",
        )
        self.assertFalse(res.passed)
        codes = [v.code for v in res.violations]
        self.assertIn("STYLE_CHAPTER_HEADING_FORBIDDEN", codes)

        # Auto-detection: [0] / [1] bracketed works -> numbered_paragraphs starting at 0
        bracket_works = (
            "[0] " + _owner_style_prose(80) + "\n\n[1] " + _owner_style_prose(80)
        )
        p_br = extract_author_style_from_works(profile_id="", name="Bracket Author", works_text=bracket_works)
        self.assertEqual(p_br.structure_mode, "numbered_paragraphs")
        self.assertEqual(p_br.paragraph_number_format, "bracket")
        self.assertEqual(p_br.paragraph_start_index, 0)

        # Auto-detection: Chapter 1 / Chapter 2 works -> chapters
        chap_works = (
            "Chapter 1: Early Morning\n\n" + _buyer_casual_works() + "\n\nChapter 2: The Forge\n\n" + _buyer_casual_works()
        )
        p_ch = extract_author_style_from_works(profile_id="", name="Chapter Author", works_text=chap_works)
        self.assertEqual(p_ch.structure_mode, "chapters")

    def test_numbered_paragraphs_assembly_pdf_export_polish_and_quick_launch(self):
        with TestClient(app) as client:
            # 1. Start Setup Wizard quick-launch (manual mode first to test assembly/PDF/polish deterministically)
            src_text = "Richard Hooker observed: that order which God before all ages has set down with himself governs every created estate."
            r_ql = client.post(
                "/api/v1/books/quick-launch",
                json={
                    "title": "Treatise on Institutional Law",
                    "author_name": "Isaiz James Tomey",
                    "brief": "A rigorous defense of classical Reformed jurisprudence and sound economic institutions.",
                    "book_category": "nonfiction",
                    "genre_module": "religion_theology",
                    "total_target_words": 20000,
                    "structure_mode": "",
                    "sources": [
                        {
                            "filename": "hooker_notes.txt",
                            "content_b64": base64.b64encode(src_text.encode("utf-8")).decode("ascii"),
                        }
                    ],
                    "start_autopilot": False,
                    "auto_approve_stages": True,
                },
            )
            self.assertEqual(r_ql.status_code, 200, r_ql.text)
            qdata = r_ql.json()
            pid = qdata["project"]["id"]
            self.assertEqual(qdata["attached_sources_count"], 1)
            self.assertEqual(qdata["manuscript_structure"]["structure_mode"], "numbered_paragraphs")
            self.assertEqual(qdata["manuscript_structure"]["paragraph_number_format"], "bracket")

            # Seed two committed beats (one with a deliberate seam echo and repeated 7-word phrase) + LOTUS evidence quote
            book_ledger.save_beat_plan(
                pid,
                [
                    {"beat_index": 1, "chapter_number": 1, "chapter_title": "Part 1", "beat_goal": "Establish first principles."},
                    {"beat_index": 2, "chapter_number": 2, "chapter_title": "Part 2", "beat_goal": "Examine institutional credit."},
                ],
            )
            beat1_prose = (
                "[99] Every durable institution rests upon settled law and accountable stewardship rather than improvised decree, "
                "confirming Hooker's maxim on that order which God before all ages has set down with himself.\n\n"
                "Every durable institution requires disciplined balance-sheet accounting across commercial clearinghouses and lawful assemblies."
            )
            beat2_prose = (
                "Historical ledgers demonstrate that settled law and accountable stewardship rather than improvised decree "
                "prevented reckless credit expansion across provincial markets."
            )
            book_ledger.commit_beat(pid, 1, prose=beat1_prose, attempts=1, lint_report={"passed": True})
            book_ledger.commit_beat(pid, 2, prose=beat2_prose, attempts=1, lint_report={"passed": True})
            src_docs = book_ledger.list_source_documents(pid, include_content=False)
            book_ledger.add_evidence_record(
                pid,
                doc_id=src_docs[0]["doc_id"],
                doc_filename="hooker_notes.txt",
                doc_sha256=src_docs[0]["sha256"],
                start_offset=0,
                end_offset=len(src_text),
                category="quote",
                claim_summary="Hooker First Eternal Law",
                verbatim_quote="that order which God before all ages has set down with himself",
            )

            # 2. Markdown & HTML export use continuous [1], [2], [3] numbering (NO Chapter headers, strips stale [99])
            md = client.get(f"/api/v1/books/{pid}/export").text
            self.assertIn("[1] Every durable institution", md)
            self.assertIn("[2] Every durable institution", md)
            self.assertIn("[3] Historical ledgers", md)
            self.assertNotIn("[99]", md)
            self.assertNotIn("## Chapter", md)
            self.assertIn("## Notes and Sources", md)
            self.assertIn("hooker_notes.txt", md)

            # 3. Primary Print-Ready PDF export returns valid PDF 1.4 with numbered paragraphs + notes
            r_pdf = client.get(f"/api/v1/books/{pid}/export.pdf")
            self.assertEqual(r_pdf.status_code, 200)
            self.assertEqual(r_pdf.headers["content-type"], "application/pdf")
            pdf_bytes = r_pdf.content
            self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4\n"))
            self.assertTrue(pdf_bytes.rstrip().endswith(b"%%EOF"))
            self.assertIn(b"[1]", pdf_bytes)
            self.assertIn(b"[2]", pdf_bytes)
            self.assertIn(b"[3]", pdf_bytes)
            self.assertIn(b"NOTES AND SOURCES", pdf_bytes)
            self.assertNotIn(b"CHAPTER 1", pdf_bytes)

            # 4. Manuscript Polish & Citations detects seam echo ([1]->[2]), cross-paragraph repeat ([1]&[3]), and links quote to [1]
            r_pol = client.post(f"/api/v1/books/{pid}/polish")
            self.assertEqual(r_pol.status_code, 200, r_pol.text)
            pol = r_pol.json()
            self.assertEqual(pol["paragraph_count"], 3)
            self.assertGreaterEqual(len(pol["seam_issues"]), 1)
            self.assertGreaterEqual(len(pol["repetition_issues"]), 1)
            self.assertEqual(pol["citations_compiled"], 1)
            self.assertIn("[1]", pol["citations"][0]["referenced_in_paragraphs"])

            # 5. Switching project structure override to chapters switches PDF/MD to Chapters
            r_st = client.post(f"/api/v1/books/{pid}/structure", json={"structure_mode": "chapters"})
            self.assertEqual(r_st.status_code, 200)
            md_ch = client.get(f"/api/v1/books/{pid}/export").text
            self.assertIn("## Chapter 1", md_ch)
            self.assertIn("## Chapter 2", md_ch)
            pdf_ch = client.get(f"/api/v1/books/{pid}/export.pdf").content
            self.assertIn(b"CHAPTER 1", pdf_ch)

            # 6. Quick-launch with start_autopilot=True starts hands-free Autopilot cleanly
            with patch.object(qwen_controller, "start_autopilot", return_value={"running": True, "status": "running"}) as mock_ap:
                r_wild = client.post(
                    "/api/v1/books/quick-launch",
                    json={
                        "title": "Go Wild Pilot Treatise",
                        "brief": "Full unattended test of the Start Setup Wizard launcher.",
                        "book_category": "nonfiction",
                        "genre_module": "economics_political_economy",
                        "total_target_words": 15000,
                        "start_autopilot": True,
                        "auto_approve_stages": True,
                    },
                )
                self.assertEqual(r_wild.status_code, 200, r_wild.text)
                mock_ap.assert_called_once()
                _, kwargs = mock_ap.call_args
                self.assertTrue(kwargs.get("auto_approve_stages"))

            # 7. Studio UI exposes Start Wizard, primary PDF export, structure selector, and Polish & Citations
            for token in (
                'id="tab-start"',
                'id="btnGoWildLaunch"',
                '/api/v1/books/quick-launch',
                'id="btnExportPdf"',
                '/export.pdf',
                'id="bookStructureSelect"',
                'runManuscriptPolish()',
                'id="sgStructureMode"',
            ):
                self.assertIn(token, STUDIO_HTML)
