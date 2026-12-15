# Tomey General Company — Qwen Book Studio (`TomeyGeneralCompany/ai-book-writer`)

A lean, standalone **100% local Qwen** book writing studio built to **Tomey General Company, LLC** standards (matching **WALT**, **MAVIS**, and **LOTUS** in both controller architecture and visual design): Python holds all durable state, context, cursors, leases, and SHA-256 gate receipts in **SQLite WAL**, while local Ollama Qwen acts strictly as a stateless single-step worker.

Zero cloud LLM APIs. Zero Node/Next.js build step. Zero Postgres/Redis/Docker overhead. **4 Python dependencies.**

## Quick Start

```bash
pip install -r requirements.txt
python3 run.py
```

Open **`http://127.0.0.1:8000/studio`**. Everything loads with sane defaults and is configurable directly from the Web UI (no terminal commands needed).

## 500–1,000 Word Random-Topic Clearance Gate Test

Run directly from the **Clearance Gate** tab in `/studio` (1-click **Run 500w Random Clearance** or **Run 1,000w Random Clearance**), or from the command line against your running local Ollama instance:

```bash
python3 test_clearance.py --min-words 500 --show-prose
python3 test_clearance.py --min-words 1000 --show-prose
```

A pass records a persisted SHA-256 `final_accepted` receipt in SQLite and flips the sidebar status badge to **CLEARANCE: PASSED**.

## Key Architecture & Features

- **Tomey General Company, LLC Studio UI (`/studio`)**: Matches WALT & MAVIS (`#000000` canvas, `#c9031e` brand card with official logo, `#00beb6` sidebar & workspace cards, Official Seal of Quality header, live streaming word/char counter, and kill-switch).
- **Controller-Owned Context & Crash Auto-Resume (`backend/app/book_ledger.py`, `backend/app/qwen_controller.py`)**: SQLite WAL checkpoints, SHA-256 receipts (`READ`, `WRITE`, `REVIEW`, `SENTENCE_REVIEW`, `EDIT`, `CONTINUITY`, `QUICK_TEST`), automatic startup resume of enabled autopilots, and transient Ollama retry/backoff.
- **Shared OS Ollama Lock + Non-Blocking Warm Context Reuse**: Coordinates via `ollama-inference.lock` so Book Studio never collides with WALT, MAVIS, or LOTUS, and reuses warm-loaded `num_ctx` from `/api/ps`.
- **Flexible Beat-Level Chunking + Per-Book Voice Sample + ~1,500-Word Verbatim Prose Anchor**: Supports full-length books (150–250 beats, 700–1,000w floors) and shorter books (8–300 beats, 100–1,000w floors), global + per-book human voice samples, manual beat edit/reset, and project deletion.
- **Sentence-by-Sentence Review + Deterministic Anti-LLM Style Gate (`backend/app/style_gate.py`)**: Flags and rewrites awkward sentences and lexical echoes while rejecting em dashes, discipline signposting, AI filler openers, narrative bullets, non-final wrap-ups, `<think>` tags, and Qwen3 meta-preamble leaks.

## Unit Tests

```bash
python3 -m unittest discover -s backend/tests -p "test_qwen_controller.py" -v
```
