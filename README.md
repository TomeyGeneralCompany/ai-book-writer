# Qwen Book Studio (`TomeyGeneralCompany/ai-book-writer`)

A lean, standalone **100% local Qwen** book writing package built on the **WALT / MAVIS / LOTUS controller-owned context architecture**: Python holds all durable state, context, cursors, leases, and cryptographic gate receipts in **SQLite WAL**, while local Ollama Qwen acts strictly as a stateless single-step worker.

Zero cloud LLM APIs. Zero Node/Next.js build step. Zero Postgres/Redis/Docker overhead. **4 Python dependencies.**

## Quick Start

```bash
pip install -r requirements.txt
python3 run.py
```

Open **`http://127.0.0.1:8000/studio`**. Everything loads with sane defaults and is configurable directly from the Web UI (no terminal commands needed).

## Architecture

- **Controller-Owned Context & SQLite WAL Checkpoints (`backend/app/book_ledger.py`, `backend/app/qwen_controller.py`)**
  - `qwen_controller_tasks` stores `read_cursor`, `unit_cursor`, `notes_json`, `pending_json`, `result_json`, `review_feedback`, and leases.
  - `qwen_controller_events` logs immutable SHA-256 input/output receipts for every `READ`, `WRITE`, `REVIEW`, `EDIT`, `CONTINUITY`, and `QUICK_TEST` gate.
  - Editing source research, brief, or style guide recomputes `source_digest` and automatically revokes stale downstream gate passes.
- **Shared OS Ollama Lock + Warm Context Reuse**
  - Coordinates via `ollama-inference.lock` (configurable in UI or `EL_GRANDE_OLLAMA_LOCK_PATH`) so Book Studio never collides with WALT, MAVIS, or LOTUS.
  - Queries Ollama `/api/ps` to reuse warm-loaded `num_ctx` and prevent CPU weight unload/reload thrashing.
- **Chunked `READ` Stage**
  - Slices pasted research/source text into ~3,200-byte chunks, advances `read_cursor`, verifies verbatim quotes against the actual chunk, and locks verified facts into `state_ledger`.
- **Sequential Stage Gates + Optional Human Sign-Off**
  - `READ` → `CONCEPT` → `OUTLINE` → `BEAT_PLAN` (150–250 beats) → `BEAT_DRAFT` (`WRITE → pending_prose → REVIEW → COMMIT`) → `EDIT` / `CONTINUITY`.
- **Beat-Level Chunking + Rolling State Ledger + ~1,500-Word Verbatim Prose Anchor**
  - Splits every book into **150–250 beats** (default 180, **700–1,000 word floor**), enforces a strict **no wrap-up** rule on all non-final beats, injects locked SQLite canon + the last **~1,500 words of actual verbatim preceding prose**, and automatically extracts new facts after each committed beat.
- **Deterministic Anti-LLM Style Gate + WALT Qwen3 Meta-Preamble Guard (`backend/app/style_gate.py`)**
  - Rejects and auto-regenerates any beat below word floor or containing em dashes, discipline signposting, AI filler openers, narrative bullets, non-final wrap-up endings, `<think>`/ChatML tags, or Qwen3 meta-preamble leaks (*"Okay, the user wants..."*).
- **Unattended Overnight Autopilot & 500-Word Smoke Test**
  - Click **Start Overnight Autopilot** for crash-safe beat-by-beat drafting with beat pacing, periodic continuity audits, and a consecutive-failure circuit breaker.
  - Use **Quick 500-Word Topic Smoke Test** anytime to verify local Qwen + Style Gate on any or a random topic without setting up a full book.

## Tests

```bash
python3 -m unittest discover -s backend/tests -p "test_qwen_controller.py" -v
```
