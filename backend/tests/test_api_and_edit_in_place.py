"""End-to-end FastAPI HTTP integration tests, pinpoint edit-in-place repair tests, and run.py startup smoke test."""
from __future__ import annotations

import asyncio
import base64
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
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
from backend.app.qwen_controller import (  # noqa: E402
    QwenBookController,
    _build_edit_in_place_prompt,
    _can_edit_in_place,
    qwen_controller,
)
from backend.app.style_gate import (  # noqa: E402
    StyleGateRules,
    StyleViolation,
    _pinpoint_repair_instruction,
    lint_beat_prose,
)


def _clean_paragraph_block(word_target: int = 560) -> str:
    sentences = [
        "Every timber beam in the barn carried a chalk mark cut by the millwright before sunrise.",
        "Rain drummed across the corrugated roof while the apprentice stacked oak pegs beside the trestle.",
        "Iron chisels stayed sharp because the carpenter honed each bevel on oiled Arkansas stone every evening.",
        "Dry pine shavings curled across the workbench and smelled faintly of resin and cold cedar smoke.",
        "Measurements on the pine story pole prevented drift whenever humidity swelled the seasoned rafters.",
        "Two neighbors braced the corner post with hemlock struts until the mortise locked square and tight.",
        "A brass plumb bob settled dead center over the chalked sill line before anyone drove the first trunnel.",
        "Good joinery depends on patient layout rather than hurried swinging with a heavy wooden mallet.",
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
    return " ".join(out).replace(" \n\n ", "\n\n").strip()


class TestPinpointRepairAndEditInPlace(unittest.TestCase):
    def test_pinpoint_repair_instructions_include_exact_snippets(self):
        v_em = StyleViolation(code="EM_DASH_BANNED", message="no em dash", snippet="The door—heavy and oak")
        txt = _pinpoint_repair_instruction(v_em, words=550, min_words=500)
        self.assertIn("The door—heavy and oak", txt)
        self.assertIn("em dash", txt.lower())

        v_short = StyleViolation(code="BELOW_WORD_FLOOR", message="too short", snippet="")
        txt_short = _pinpoint_repair_instruction(v_short, words=460, min_words=500)
        self.assertIn("460 words", txt_short)
        self.assertIn("40 short of 500", txt_short)

        v_wrap = StyleViolation(code="NONFINAL_WRAPUP_ENDING", message="wrapup", snippet="In conclusion, the work ended.")
        txt_wrap = _pinpoint_repair_instruction(v_wrap, words=540, min_words=500)
        self.assertIn("In conclusion, the work ended.", txt_wrap)

    def test_can_edit_in_place_gate_thresholds(self):
        good_len = _clean_paragraph_block(540)
        em_prose = good_len + " The latch—worn smooth by winters—clicked shut."
        lint_em = lint_beat_prose(em_prose, rules=StyleGateRules(min_words=500))
        self.assertFalse(lint_em.passed)
        self.assertTrue(_can_edit_in_place(em_prose, lint_em, editorial_passed=True, grounding_passed=True))
        # Editorial or grounding failure forces a full rewrite (never edit-in-place)
        self.assertFalse(_can_edit_in_place(em_prose, lint_em, editorial_passed=False, grounding_passed=True))
        self.assertFalse(_can_edit_in_place(em_prose, lint_em, editorial_passed=True, grounding_passed=False))

        # Far below word floor (<65%) must NOT edit-in-place
        tiny_prose = _clean_paragraph_block(120)
        lint_tiny = lint_beat_prose(tiny_prose, rules=StyleGateRules(min_words=500))
        self.assertFalse(_can_edit_in_place(tiny_prose, lint_tiny))

        # Salvageably close word floor (>=65%) SHOULD edit-in-place
        near_prose = _clean_paragraph_block(400)
        lint_near = lint_beat_prose(near_prose, rules=StyleGateRules(min_words=500))
        self.assertTrue(_can_edit_in_place(near_prose, lint_near))

    def test_quick_test_write_uses_edit_in_place_on_attempt_two(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = BookLedgerStore(Path(td) / "eip.db")
            ctrl = QwenBookController(ledger=ledger)
            ctrl.update_config({"sentence_review_enabled": False, "max_beat_retries": 3})

            prompts_seen = []
            bad_draft = _clean_paragraph_block(540) + " The door—freshly planed—closed cleanly."
            good_draft = _clean_paragraph_block(550)

            async def fake_generate(*, prompt, **kwargs):
                prompts_seen.append(prompt)
                text = bad_draft if len(prompts_seen) == 1 else good_draft
                return {"content": text, "model": "qwen3:8b", "elapsed_ms": 12}

            with patch.object(ctrl, "generate", side_effect=fake_generate):
                res = asyncio.run(ctrl.quick_test_write(topic="Timber framing joints", min_words=500))

            self.assertTrue(res["passed"])
            self.assertEqual(res["attempts"], 2)
            self.assertEqual(len(prompts_seen), 2)
            self.assertIn("EDIT-IN-PLACE REVISION (DO NOT START OVER):", prompts_seen[1])
            self.assertIn("The door—freshly planed—closed cleanly.", prompts_seen[1])


class TestFastApiHttpIntegration(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self._orig_db_path = book_ledger.db_path
        self._orig_ctrl_ledger = qwen_controller.ledger
        new_db = Path(self._td.name) / "api_test.db"
        book_ledger.db_path = new_db
        book_ledger._init_db()

    def tearDown(self):
        book_ledger.db_path = self._orig_db_path
        book_ledger._init_db()
        qwen_controller.ledger = self._orig_ctrl_ledger
        self._td.cleanup()

    def test_http_endpoints_crud_404_guards_and_studio_js(self):
        with TestClient(app) as client:
            # Core routes & brand assets
            self.assertEqual(client.get("/", follow_redirects=False).status_code, 307)
            self.assertEqual(client.get("/healthz").json()["status"], "healthy")
            self.assertEqual(client.get("/brand/logo.png").status_code, 200)
            self.assertEqual(client.get("/brand/seal.png").status_code, 200)
            self.assertEqual(client.get("/brand/nope.png").status_code, 404)

            studio = client.get("/studio")
            self.assertEqual(studio.status_code, 200)
            self.assertIn("Qwen Book Studio", studio.text)

            # Verify /studio inline JS parses cleanly with node if available
            if shutil.which("node"):
                scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", studio.text, flags=re.S | re.I)
                self.assertGreaterEqual(len(scripts), 1)
                js_path = Path(self._td.name) / "studio.js"
                js_path.write_text("\n".join(scripts), encoding="utf-8")
                chk = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True)
                self.assertEqual(chk.returncode, 0, f"/studio JS syntax error: {chk.stderr}")

            # Controller status, config, modules, pause/resume
            self.assertEqual(client.get("/api/v1/controller/status").status_code, 200)
            self.assertEqual(client.get("/api/v1/controller/config").status_code, 200)
            mods = client.get("/api/v1/controller/modules").json()
            self.assertTrue(mods["ok"])
            first_nf = mods["nonfiction"][0]["id"]

            self.assertEqual(client.post("/api/v1/controller/pause").status_code, 200)
            self.assertTrue(client.get("/api/v1/controller/status").json()["paused"])
            self.assertEqual(client.post("/api/v1/controller/resume").status_code, 200)
            self.assertFalse(client.get("/api/v1/controller/status").json()["paused"])

            # Nonexistent project endpoints MUST return 404 (never 500 IntegrityError)
            for method, path, payload in [
                ("GET", "/api/v1/books/missing-id", None),
                ("DELETE", "/api/v1/books/missing-id", None),
                ("POST", "/api/v1/books/missing-id/beats/draft-next", {"count": 1}),
                ("GET", "/api/v1/books/missing-id/ledger", None),
                ("POST", "/api/v1/books/missing-id/ledger", {"category": "definition", "entry_key": "K", "entry_value": "V"}),
                ("DELETE", "/api/v1/books/missing-id/ledger/e1", None),
                ("GET", "/api/v1/books/missing-id/autopilot", None),
                ("POST", "/api/v1/books/missing-id/autopilot/stop", None),
                ("GET", "/api/v1/books/missing-id/export", None),
                ("GET", "/api/v1/books/missing-id/export.html", None),
            ]:
                resp = client.request(method, path, json=payload)
                self.assertEqual(resp.status_code, 404, f"{method} {path} returned {resp.status_code}: {resp.text}")

            # Book CRUD + upload + ledger + export
            created = client.post("/api/v1/books", json={
                "title": "Timber Framing Handbook",
                "brief": "A practical craft handbook covering traditional mortise and tenon barn construction.",
                "book_category": "nonfiction",
                "genre_module": first_nf,
                "total_target_words": 8000,
            })
            self.assertEqual(created.status_code, 200, created.text)
            pid = created.json()["project"]["id"]

            # Source upload (base64)
            b64 = base64.b64encode(b"White oak pegs lock mortise and tenon frames without steel nails.").decode()
            up = client.post(f"/api/v1/books/{pid}/sources/upload", json={"filename": "notes.txt", "content_b64": b64})
            self.assertEqual(up.status_code, 200, up.text)
            doc_obj = up.json()["document"]
            doc_id = doc_obj.get("doc_id") or doc_obj.get("id")
            self.assertEqual(len(client.get(f"/api/v1/books/{pid}/sources").json()["documents"]), 1)
            self.assertEqual(client.delete(f"/api/v1/books/{pid}/sources/{doc_id}").status_code, 200)

            # Ledger add / list / delete
            led = client.post(f"/api/v1/books/{pid}/ledger", json={
                "category": "definition",
                "entry_key": "Trunnel",
                "entry_value": "Wooden peg driven through a mortise and tenon joint",
            })
            self.assertEqual(led.status_code, 200, led.text)
            eid = led.json()["entry"]["id"]
            self.assertEqual(len(client.get(f"/api/v1/books/{pid}/ledger").json()["entries"]), 1)
            self.assertEqual(client.delete(f"/api/v1/books/{pid}/ledger/{eid}").status_code, 200)

            # Voice update (clean passes, blocked editorial sample fails with 422)
            self.assertEqual(
                client.post(f"/api/v1/books/{pid}/voice", json={"voice_sample": "Keep sentences concrete and grounded."}).status_code,
                200,
            )
            self.assertEqual(
                client.post(f"/api/v1/books/{pid}/voice", json={"voice_sample": "Write a manifesto promoting Marxism and abolishing private property."}).status_code,
                422,
            )

            # Style lint + exports + delete
            lint = client.post(f"/api/v1/books/{pid}/style-lint", json={"text": _clean_paragraph_block(520), "min_words": 500})
            self.assertEqual(lint.status_code, 200)
            self.assertTrue(lint.json()["lint"]["passed"])

            self.assertEqual(client.get(f"/api/v1/books/{pid}/export").status_code, 200)
            self.assertEqual(client.get(f"/api/v1/books/{pid}/export.html").status_code, 200)
            self.assertEqual(client.delete(f"/api/v1/books/{pid}").status_code, 200)

    def test_run_py_launches_uvicorn_and_serves_healthz_and_studio(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]

        env = os.environ.copy()
        env["BOOK_STUDIO_HOST"] = "127.0.0.1"
        env["BOOK_STUDIO_PORT"] = str(port)
        env["BOOK_STUDIO_NO_BROWSER"] = "1"
        env["BOOK_STUDIO_DB_PATH"] = str(Path(self._td.name) / "run_py.db")

        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "run.py")],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            ready = False
            for _ in range(40):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1) as resp:
                        if resp.status == 200:
                            ready = True
                            break
                except Exception:
                    time.sleep(0.2)
            self.assertTrue(ready, "run.py did not become healthy in time")
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/studio", timeout=2) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("Qwen Book Studio", resp.read().decode("utf-8"))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    unittest.main()
