# Qwen Book Studio (`TomeyGeneralCompany/ai-book-writer`)

A **100% local Qwen** long-form book writing system powered exclusively by **Ollama** with **zero third-party LLM APIs, cloud proxies, or OAuth plugins**. All configuration, model selection, stage gates, beat drafting, continuity ledger entries, and style-gate rules are loaded with sane defaults on startup and controlled directly from the Web UI (no terminal flags required).

## Core Architecture & Deterministic Gates

1. **Pure Local Qwen Controller (`backend/app/qwen_controller.py`)**
   - Strictly allows local `qwen*` models served by Ollama (`http://127.0.0.1:11434` by default). All non-Qwen models, cloud endpoints, LiteLLM proxies, and external OAuth plugins have been stripped out.
   - Auto-discovers installed local Ollama Qwen models via `/api/tags` directly in the Web UI.
   - Persists all controller settings in SQLite (`data/qwen_book_studio.db`) so changes made in the UI survive restarts automatically.
   - Enforces concurrency caps, per-minute RPM limits, per-session step/token budgets, prompt caps, and a 1-click UI Kill Switch (`Pause` / `Resume`).

2. **True Sequential Stage-Gate Machine**
   - Hard-blocks jumping ahead past unpassed gates (`STAGE_GATE_LOCKED`):
     `CONCEPT` → `OUTLINE` → `BEAT_PLAN` → `BEAT_DRAFT` → `EDIT` / `CONTINUITY`
   - Gate state is persisted per book project in SQLite.

3. **Beat-Level Chunking with Word Floors & Strict No-Wrap-Up Rule**
   - Splits every book into **150 to 250 granular beats** (default **180 beats**, **700–1,000 words** each) instead of 20 broad chapters.
   - Enforces a configurable **`min_words` floor** (default `750`, range `700–1000`) on every beat.
   - Enforces a strict **no wrap-up / no recap** contract on every non-final beat (`beat_index < total_beats`) so Qwen writes sustained narrative prose instead of rushing to premature conclusions.

4. **SQLite Rolling State Ledger + Verbatim ~1,500-Word Prose Anchor (`backend/app/book_ledger.py`)**
   - Stores locked `definition`, `timeline`, `argument_dependency`, `terminology`, and `character` entries in SQLite (`state_ledger`) and injects them as immutable canon before every beat.
   - Feeds the **last ~1,500 words of actual committed preceding prose** verbatim (never a lossy summary) into each new beat so rhythm, cadence, and voice never fracture.

5. **Deterministic Anti-LLM Style Gate (`backend/app/style_gate.py`)**
   - Fast pure-Python linter executed by the controller on **every generated beat before committing it** to SQLite.
   - Automatically rejects and regenerates (with targeted repair instructions, up to `max_beat_retries`) any beat that violates:
     - `min_words` floor (`700–1000` words)
     - Em dashes (`—`, `--`, spaced en-dashes)
     - Discipline signposting (e.g., *"From a sociological perspective..."*)
     - Banned AI filler openers (e.g., *"In today's world..."*, *"Let's delve into..."*)
     - Bullet/numbered list crutches in narrative sections
     - Recap/wrap-up endings on non-final beats (e.g., *"In conclusion..."*, *"Ultimately, this demonstrates..."*)
     - Leaked `<think>` blocks or assistant preamble chatter
   - Dirty prose is **never committed** to the manuscript.

## Quick Start (Zero-CLI UI Configuration)

1. Start Ollama locally with any Qwen model installed (e.g. `qwen3:8b`, `qwen3:4b`, `qwen2.5:7b`).
2. Start the backend:
   ```bash
   uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   ```
3. Open the built-in Web UI immediately at **`http://127.0.0.1:8000/studio`** (or run the Next.js UI on `http://localhost:3000`).
4. Click **Scan Ollama**, pick your local Qwen model, adjust beat count (150–250), word floor (700–1000), prose anchor (~1500 words), or Style Gate checkboxes directly in the interface, and click **Save Configuration**.

## Key Endpoints

- `GET /studio` — Built-in zero-build Qwen Book Studio Web UI
- `GET /api/v1/controller/status` — Live Qwen controller policy, stage gates, limits & audit trail
- `GET/POST /api/v1/controller/config` — Read/update SQLite-persisted UI configuration
- `GET /api/v1/controller/models` — Auto-discover installed local Ollama Qwen models
- `POST /api/v1/controller/pause` & `/resume` — Emergency kill switch
- `GET/POST /api/v1/books` — List & create book projects
- `POST /api/v1/books/{id}/stage/{concept|outline|beat-plan}` — Run stage-gated pipeline steps
- `POST /api/v1/books/{id}/beats/{beat_index}/draft` & `/beats/draft-next` — Draft beats through Rolling Ledger + Verbatim Prose Anchor + Anti-LLM Style Gate
- `GET/POST/DELETE /api/v1/books/{id}/ledger` — Manage locked SQLite Rolling State Ledger entries
- `POST /api/v1/books/{id}/style-lint` — Test any passage against the deterministic Python Anti-LLM Style Gate
- `GET /api/v1/books/{id}/export` — Export committed beats as a complete Markdown manuscript

## Running Unit Tests

```bash
python3 -m unittest discover -s backend/tests -p "test_qwen_controller.py" -v
```
