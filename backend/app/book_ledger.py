"""SQLite WAL Persistence for the WALT/MAVIS/LOTUS-Style Qwen Book Controller.

The Python controller owns ALL durable state, context, cursors, leases, and gate receipts:
  - `controller_config`: UI-editable Qwen, Ollama, beat-chunking, pacing & Style Gate settings
  - `book_projects`: project metadata, source_text, source_digest, read_cursor, notes_json,
                     passed_gates, approved_gates, autopilot state
  - `book_beats`: 150-250 granular beats with `pending_prose` staging buffer BEFORE `REVIEW`
                  commits to `prose` (dirty prose NEVER lands in committed manuscript)
  - `state_ledger`: locked definitions, timeline, argument dependencies, terminology,
                    characters, and verbatim-quoted source facts
  - `qwen_controller_tasks`: crash-safe READ -> WRITE -> REVIEW -> COMPLETE checkpoint tasks
                             with process leases
  - `qwen_controller_events`: immutable SHA-256 input/output digest receipt log for every gate
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import html as html_lib
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid
from typing import Any, Dict, List, Optional

from .genre_modules import DEFAULT_BOOK_CATEGORY, DEFAULT_GENRE_MODULE, resolve_genre_module
from .lotus_context import (
    compute_evidence_id,
    covered_char_count,
    default_research_mode_for_module,
    extract_keywords,
    first_unread_offset,
    is_document_complete,
    merge_ranges,
    normalize_research_mode,
    score_relevance,
    sha256_text,
)
from .style_gate import count_words
from .style_profiles import (
    AuthorStyleProfile,
    DEFAULT_OWNER_PROFILE_ID,
    StyleGuide,
    build_default_owner_profile,
    format_paragraph_number,
    normalize_structure_mode,
    resolve_manuscript_structure,
    strip_leading_paragraph_number,
)

DEFAULT_DB_PATH = Path(
    os.getenv(
        "BOOK_STUDIO_DB_PATH",
        str(Path(__file__).resolve().parents[2] / "data" / "qwen_book_studio.db"),
    )
)

LEDGER_CATEGORIES = (
    "definition",
    "timeline",
    "argument_dependency",
    "terminology",
    "character",
    "source_fact",
)

DEFAULT_CONTROLLER_CONFIG: Dict[str, Any] = {
    "default_model": "qwen3:8b",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_lock_path": "",
    "num_ctx": 8192,
    "num_threads": 4,
    "max_concurrent": 1,
    "max_rpm": 20,
    "max_steps_per_session": 600,
    "max_session_tokens": 1_500_000,
    "request_timeout_s": 900.0,
    "strip_think_tags": True,
    "allow_custom_qwen_tag": True,
    "allow_remote_host": False,
    "paused": False,
    "enforce_stage_gates": True,
    "require_stage_approval": False,
    "read_chunk_bytes": 3200,
    "target_beats": 180,
    "min_words": 750,
    "target_words": 850,
    "max_words": 1200,
    "prose_anchor_words": 1500,
    "max_beat_retries": 3,
    "beat_cooldown_s": 1.0,
    "max_consecutive_failures": 3,
    "auto_extract_ledger": True,
    "continuity_every_n_beats": 10,
    "ban_em_dashes": True,
    "ban_discipline_signposting": True,
    "ban_filler_openers": True,
    "ban_narrative_bullets": True,
    "ban_nonfinal_wrapup": True,
    "ban_meta_preamble": True,
    "sentence_review_enabled": True,
    "enforce_author_style_gate": True,
    "active_style_profile_id": DEFAULT_OWNER_PROFILE_ID,
    "voice_sample": "",
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS controller_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    config_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS book_projects (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    brief TEXT NOT NULL,
    style_guide TEXT NOT NULL DEFAULT '',
    voice_sample TEXT NOT NULL DEFAULT '',
    style_profile_id TEXT NOT NULL DEFAULT '',
    structure_mode TEXT NOT NULL DEFAULT '',
    author_name TEXT NOT NULL DEFAULT 'Isaiz James Tomey',
    book_category TEXT NOT NULL DEFAULT 'nonfiction',
    genre_module TEXT NOT NULL DEFAULT 'economics_political_economy',
    genre TEXT NOT NULL DEFAULT '',
    source_text TEXT NOT NULL DEFAULT '',
    source_digest TEXT NOT NULL DEFAULT '',
    read_cursor INTEGER NOT NULL DEFAULT 0,
    notes_json TEXT NOT NULL DEFAULT '[]',
    total_target_words INTEGER NOT NULL DEFAULT 150000,
    research_mode TEXT NOT NULL DEFAULT 'assisted_research',
    target_beats INTEGER NOT NULL DEFAULT 180,
    min_words INTEGER NOT NULL DEFAULT 750,
    target_words INTEGER NOT NULL DEFAULT 850,
    prose_anchor_words INTEGER NOT NULL DEFAULT 1500,
    concept_json TEXT NOT NULL DEFAULT '{}',
    outline_text TEXT NOT NULL DEFAULT '',
    passed_gates_json TEXT NOT NULL DEFAULT '[]',
    approved_gates_json TEXT NOT NULL DEFAULT '[]',
    autopilot_enabled INTEGER NOT NULL DEFAULT 0,
    autopilot_status TEXT NOT NULL DEFAULT 'idle',
    autopilot_error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS book_beats (
    project_id TEXT NOT NULL,
    beat_index INTEGER NOT NULL,
    chapter_number INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    objective TEXT NOT NULL,
    is_narrative INTEGER NOT NULL DEFAULT 1,
    is_final INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    pending_prose TEXT NOT NULL DEFAULT '',
    prose TEXT NOT NULL DEFAULT '',
    word_count INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    review_feedback TEXT NOT NULL DEFAULT '',
    lint_report_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL,
    PRIMARY KEY (project_id, beat_index),
    FOREIGN KEY (project_id) REFERENCES book_projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS state_ledger (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    category TEXT NOT NULL,
    entry_key TEXT NOT NULL,
    entry_value TEXT NOT NULL,
    source_quote TEXT NOT NULL DEFAULT '',
    depends_on TEXT NOT NULL DEFAULT '',
    introduced_at_beat INTEGER NOT NULL DEFAULT 0,
    locked INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES book_projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS qwen_controller_tasks (
    task_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    stage TEXT NOT NULL,
    source_digest TEXT NOT NULL DEFAULT '',
    read_cursor INTEGER NOT NULL DEFAULT 0,
    read_chunk_bytes INTEGER NOT NULL DEFAULT 3200,
    notes_json TEXT NOT NULL DEFAULT '[]',
    unit_cursor INTEGER NOT NULL DEFAULT 0,
    pending_json TEXT NOT NULL DEFAULT '{}',
    result_json TEXT NOT NULL DEFAULT '{}',
    unit_attempts INTEGER NOT NULL DEFAULT 0,
    review_feedback TEXT NOT NULL DEFAULT '',
    error TEXT NOT NULL DEFAULT '',
    lease_owner TEXT NOT NULL DEFAULT '',
    lease_until REAL NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS qwen_controller_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    event TEXT NOT NULL,
    input_digest TEXT NOT NULL,
    output_digest TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_state_ledger_project ON state_ledger(project_id, category);
CREATE INDEX IF NOT EXISTS idx_book_beats_status ON book_beats(project_id, status, beat_index);
CREATE TABLE IF NOT EXISTS source_documents (
    doc_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    char_count INTEGER NOT NULL DEFAULT 0,
    byte_count INTEGER NOT NULL DEFAULT 0,
    content_text TEXT NOT NULL DEFAULT '',
    read_ranges_json TEXT NOT NULL DEFAULT '[]',
    completed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES book_projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS evidence_archive (
    evidence_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    doc_id TEXT NOT NULL DEFAULT '',
    doc_filename TEXT NOT NULL DEFAULT '',
    doc_sha256 TEXT NOT NULL DEFAULT '',
    start_offset INTEGER NOT NULL DEFAULT 0,
    end_offset INTEGER NOT NULL DEFAULT 0,
    category TEXT NOT NULL DEFAULT 'source_fact',
    claim_summary TEXT NOT NULL,
    verbatim_quote TEXT NOT NULL DEFAULT '',
    keywords_json TEXT NOT NULL DEFAULT '[]',
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES book_projects(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_controller_events_proj ON qwen_controller_events(project_id, id);
CREATE INDEX IF NOT EXISTS idx_source_docs_proj ON source_documents(project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_evidence_archive_proj ON evidence_archive(project_id, pinned, created_at);

CREATE TABLE IF NOT EXISTS author_style_profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    is_builtin INTEGER NOT NULL DEFAULT 0,
    profile_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS style_guides (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    scope_mode TEXT NOT NULL DEFAULT 'fields',
    applied_fields_json TEXT NOT NULL DEFAULT '[]',
    priority INTEGER NOT NULL DEFAULT 10,
    guide_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_digest(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def compute_source_digest(brief: str, style_guide: str, source_text: str) -> str:
    payload = f"{brief.strip()}\n---\n{style_guide.strip()}\n---\n{source_text.strip()}"
    return sha256_digest(payload)


class BookLedgerStore:
    """Zero-config SQLite WAL store for controller config, projects, beats, tasks, receipts & ledger."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        self.db_path = str(db_path) if db_path is not None else str(DEFAULT_DB_PATH)
        self._mem_conn: Optional[sqlite3.Connection] = None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        if self.db_path == ":memory:":
            if self._mem_conn is None:
                self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._mem_conn.row_factory = sqlite3.Row
                self._mem_conn.execute("PRAGMA foreign_keys = ON")
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(SCHEMA_SQL)
            # Safe additive migrations for existing SQLite files
            proj_cols = {r["name"] for r in conn.execute("PRAGMA table_info(book_projects)")}
            for col, ddl in (
                ("voice_sample", "TEXT NOT NULL DEFAULT ''"),
                ("book_category", "TEXT NOT NULL DEFAULT 'nonfiction'"),
                ("genre_module", "TEXT NOT NULL DEFAULT 'economics_political_economy'"),
                ("total_target_words", "INTEGER NOT NULL DEFAULT 150000"),
                ("research_mode", "TEXT NOT NULL DEFAULT 'assisted_research'"),
                ("source_text", "TEXT NOT NULL DEFAULT ''"),
                ("source_digest", "TEXT NOT NULL DEFAULT ''"),
                ("read_cursor", "INTEGER NOT NULL DEFAULT 0"),
                ("notes_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("approved_gates_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("autopilot_enabled", "INTEGER NOT NULL DEFAULT 0"),
                ("autopilot_status", "TEXT NOT NULL DEFAULT 'idle'"),
                ("autopilot_error", "TEXT NOT NULL DEFAULT ''"),
                ("style_profile_id", "TEXT NOT NULL DEFAULT ''"),
                ("structure_mode", "TEXT NOT NULL DEFAULT ''"),
                ("author_name", "TEXT NOT NULL DEFAULT 'Isaiz James Tomey'"),
            ):
                if col not in proj_cols:
                    conn.execute(f"ALTER TABLE book_projects ADD COLUMN {col} {ddl}")

            beat_cols = {r["name"] for r in conn.execute("PRAGMA table_info(book_beats)")}
            for col, ddl in (
                ("pending_prose", "TEXT NOT NULL DEFAULT ''"),
                ("review_feedback", "TEXT NOT NULL DEFAULT ''"),
            ):
                if col not in beat_cols:
                    conn.execute(f"ALTER TABLE book_beats ADD COLUMN {col} {ddl}")

            led_cols = {r["name"] for r in conn.execute("PRAGMA table_info(state_ledger)")}
            if "source_quote" not in led_cols:
                conn.execute("ALTER TABLE state_ledger ADD COLUMN source_quote TEXT NOT NULL DEFAULT ''")

            row = conn.execute("SELECT id FROM controller_config WHERE id = 1").fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO controller_config (id, config_json, updated_at) VALUES (1, ?, ?)",
                    (json.dumps(DEFAULT_CONTROLLER_CONFIG), _now()),
                )
            owner_row = conn.execute(
                "SELECT id FROM author_style_profiles WHERE id = ?",
                (DEFAULT_OWNER_PROFILE_ID,),
            ).fetchone()
            if not owner_row:
                default_prof = build_default_owner_profile()
                now_ts = _now()
                conn.execute(
                    """
                    INSERT INTO author_style_profiles (id, name, is_builtin, profile_json, created_at, updated_at)
                    VALUES (?, ?, 1, ?, ?, ?)
                    """,
                    (
                        default_prof.id,
                        default_prof.name,
                        json.dumps(default_prof.to_dict(), ensure_ascii=False),
                        now_ts,
                        now_ts,
                    ),
                )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()

    # ------------------------------------------------------------------
    # Persisted UI Controller Config
    # ------------------------------------------------------------------

    def load_controller_config(self) -> Dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT config_json FROM controller_config WHERE id = 1").fetchone()
            merged = dict(DEFAULT_CONTROLLER_CONFIG)
            if row and row["config_json"]:
                saved = json.loads(row["config_json"])
                if isinstance(saved, dict):
                    merged.update(saved)
            return merged
        finally:
            if self._mem_conn is None:
                conn.close()

    def save_controller_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        current = self.load_controller_config()
        current.update(updates or {})
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO controller_config (id, config_json, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET config_json = excluded.config_json, updated_at = excluded.updated_at
                """,
                (json.dumps(current), _now()),
            )
            conn.commit()
            return current
        finally:
            if self._mem_conn is None:
                conn.close()

    # ------------------------------------------------------------------
    # Cryptographic Gate Receipts & WALT Task Checkpoints
    # ------------------------------------------------------------------

    def record_event(
        self,
        *,
        task_id: str,
        project_id: str,
        stage: str,
        event: str,
        input_text: str = "",
        output_text: str = "",
        detail: str = "",
    ) -> Dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT COALESCE(MAX(ordinal), 0) AS m FROM qwen_controller_events WHERE task_id = ? AND stage = ?",
                (task_id, stage),
            ).fetchone()
            ordinal = int(row["m"] or 0) + 1
            in_dig = sha256_digest(input_text)
            out_dig = sha256_digest(output_text)
            now_ts = time.time()
            conn.execute(
                """
                INSERT INTO qwen_controller_events
                (task_id, project_id, stage, ordinal, event, input_digest, output_digest, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (task_id, project_id, stage, ordinal, event, in_dig, out_dig, detail[:500], now_ts),
            )
            conn.commit()
            return {
                "task_id": task_id,
                "project_id": project_id,
                "stage": stage,
                "ordinal": ordinal,
                "event": event,
                "input_digest": in_dig,
                "output_digest": out_dig,
                "detail": detail[:500],
                "created_at": now_ts,
            }
        finally:
            if self._mem_conn is None:
                conn.close()

    def list_events(self, project_id: Optional[str] = None, *, limit: int = 50) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            lim = max(1, min(200, int(limit)))
            if project_id:
                rows = conn.execute(
                    "SELECT * FROM qwen_controller_events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
                    (project_id, lim),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM qwen_controller_events ORDER BY id DESC LIMIT ?",
                    (lim,),
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            if self._mem_conn is None:
                conn.close()

    def upsert_task_checkpoint(
        self,
        *,
        task_id: str,
        project_id: str,
        operation: str,
        stage: str,
        source_digest: str = "",
        read_cursor: int = 0,
        read_chunk_bytes: int = 3200,
        notes: Optional[List[Dict[str, Any]]] = None,
        unit_cursor: int = 0,
        pending: Optional[Dict[str, Any]] = None,
        result: Optional[Dict[str, Any]] = None,
        unit_attempts: int = 0,
        review_feedback: str = "",
        error: str = "",
        lease_owner: str = "",
        lease_seconds: float = 600.0,
    ) -> Dict[str, Any]:
        now_ts = time.time()
        lease_until = now_ts + lease_seconds if lease_owner else 0.0
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO qwen_controller_tasks (
                    task_id, project_id, operation, stage, source_digest,
                    read_cursor, read_chunk_bytes, notes_json, unit_cursor,
                    pending_json, result_json, unit_attempts, review_feedback,
                    error, lease_owner, lease_until, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    stage = excluded.stage,
                    source_digest = excluded.source_digest,
                    read_cursor = excluded.read_cursor,
                    read_chunk_bytes = excluded.read_chunk_bytes,
                    notes_json = excluded.notes_json,
                    unit_cursor = excluded.unit_cursor,
                    pending_json = excluded.pending_json,
                    result_json = excluded.result_json,
                    unit_attempts = excluded.unit_attempts,
                    review_feedback = excluded.review_feedback,
                    error = excluded.error,
                    lease_owner = excluded.lease_owner,
                    lease_until = excluded.lease_until,
                    updated_at = excluded.updated_at
                """,
                (
                    task_id,
                    project_id,
                    operation,
                    stage,
                    source_digest,
                    int(read_cursor),
                    int(read_chunk_bytes),
                    json.dumps(notes or []),
                    int(unit_cursor),
                    json.dumps(pending or {}),
                    json.dumps(result or {}),
                    int(unit_attempts),
                    review_feedback,
                    error,
                    lease_owner,
                    lease_until,
                    now_ts,
                    now_ts,
                ),
            )
            conn.commit()
            return self.get_task_checkpoint(task_id) or {}
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_task_checkpoint(self, task_id: str) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM qwen_controller_tasks WHERE task_id = ?", (task_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["notes"] = json.loads(d.get("notes_json") or "[]")
            d["pending"] = json.loads(d.get("pending_json") or "{}")
            d["result"] = json.loads(d.get("result_json") or "{}")
            return d
        finally:
            if self._mem_conn is None:
                conn.close()

    # ------------------------------------------------------------------
    # Book Projects & Upstream-Change Gate Revocation
    # ------------------------------------------------------------------

    def create_project(
        self,
        *,
        title: str,
        brief: str,
        style_guide: str = "",
        voice_sample: str = "",
        style_profile_id: str = "",
        structure_mode: str = "",
        author_name: str = "Isaiz James Tomey",
        book_category: Optional[str] = None,
        genre_module: Optional[str] = None,
        genre: str = "",
        source_text: str = "",
        total_target_words: Optional[int] = None,
        research_mode: Optional[str] = None,
        target_beats: int = 180,
        min_words: int = 750,
        target_words: int = 850,
        prose_anchor_words: int = 1500,
    ) -> Dict[str, Any]:
        pid = str(uuid.uuid4())
        now = _now()
        mod = resolve_genre_module(
            book_category or DEFAULT_BOOK_CATEGORY,
            genre_module,
            strict=bool(book_category or genre_module),
        )
        rmode = normalize_research_mode(research_mode, mod)
        tb = max(8, min(300, int(target_beats)))
        mw = max(100, min(1000, int(min_words)))
        tw = max(mw, min(1200, int(target_words)))
        pa = max(500, min(3000, int(prose_anchor_words)))
        ttw = max(2000, min(250_000, int(total_target_words or (tb * tw))))
        cleaned_src = (source_text or "").strip()
        src_digest = compute_source_digest(brief, style_guide, cleaned_src)
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO book_projects (
                    id, title, brief, style_guide, voice_sample, style_profile_id, structure_mode, author_name, book_category, genre_module, genre,
                    source_text, source_digest,
                    read_cursor, notes_json, total_target_words, research_mode,
                    target_beats, min_words, target_words,
                    prose_anchor_words, passed_gates_json, approved_gates_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '[]', ?, ?, ?, ?, ?, ?, '[]', '[]', ?, ?)
                """,
                (
                    pid,
                    title.strip(),
                    brief.strip(),
                    style_guide.strip(),
                    voice_sample.strip()[:3000],
                    (style_profile_id or "").strip()[:80],
                    normalize_structure_mode(structure_mode, allow_empty=True),
                    (author_name or "Isaiz James Tomey").strip()[:160] or "Isaiz James Tomey",
                    mod.category,
                    mod.id,
                    mod.label,
                    cleaned_src,
                    src_digest,
                    ttw,
                    rmode,
                    tb,
                    mw,
                    tw,
                    pa,
                    now,
                    now,
                ),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        if cleaned_src:
            self.add_source_document(pid, filename="initial_source_notes.txt", content_text=cleaned_src, revoke_gates=False)
        return self.get_project(pid)  # type: ignore[return-value]

    def update_project_source(
        self,
        project_id: str,
        *,
        source_text: Optional[str] = None,
        brief: Optional[str] = None,
        style_guide: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update source research/brief/style; if source_digest changes, revoke stale downstream gates."""
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Unknown project_id: {project_id}")
        new_brief = brief.strip() if brief is not None else proj["brief"]
        new_style = style_guide.strip() if style_guide is not None else proj["style_guide"]
        new_source = source_text.strip() if source_text is not None else proj["source_text"]
        new_digest = compute_source_digest(new_brief, new_style, new_source)
        changed = new_digest != (proj.get("source_digest") or "")

        passed = [] if changed else list(proj.get("passed_gates") or [])
        approved = [] if changed else list(proj.get("approved_gates") or [])
        read_cursor = 0 if changed else int(proj.get("read_cursor") or 0)
        notes_json = "[]" if changed else json.dumps(proj.get("notes") or [])

        conn = self._connect()
        try:
            conn.execute(
                """
                UPDATE book_projects
                SET brief = ?, style_guide = ?, source_text = ?, source_digest = ?,
                    read_cursor = ?, notes_json = ?, passed_gates_json = ?,
                    approved_gates_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_brief,
                    new_style,
                    new_source,
                    new_digest,
                    read_cursor,
                    notes_json,
                    json.dumps(passed),
                    json.dumps(approved),
                    _now(),
                    project_id,
                ),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()

        if source_text is not None:
            conn2 = self._connect()
            try:
                conn2.execute(
                    "DELETE FROM source_documents WHERE project_id = ? AND filename = ?",
                    (project_id, "initial_source_notes.txt"),
                )
                conn2.commit()
            finally:
                if self._mem_conn is None:
                    conn2.close()
            if new_source:
                self.add_source_document(
                    project_id,
                    filename="initial_source_notes.txt",
                    content_text=new_source,
                    revoke_gates=False,
                )
            else:
                self._recompute_project_corpus_digest(project_id, revoke_gates=False)

        if changed:
            self.record_event(
                task_id=f"project:{project_id}",
                project_id=project_id,
                stage="source",
                event="gates_revoked_source_changed",
                input_text=proj.get("source_digest") or "",
                output_text=new_digest,
                detail="Source/brief/style changed; reset read_cursor and revoked downstream gate passes.",
            )
        return self.get_project(project_id)  # type: ignore[return-value]

    def save_read_progress(
        self,
        project_id: str,
        *,
        read_cursor: int,
        notes: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE book_projects SET read_cursor = ?, notes_json = ?, updated_at = ? WHERE id = ?",
                (int(read_cursor), json.dumps(notes), _now(), project_id),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.get_project(project_id)  # type: ignore[return-value]

    def list_projects(self) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM book_projects ORDER BY updated_at DESC").fetchall()
            out = []
            for r in rows:
                d = self._hydrate_project(r)
                counts = conn.execute(
                    "SELECT COUNT(*) AS total, SUM(CASE WHEN status='committed' THEN 1 ELSE 0 END) AS done, SUM(word_count) AS words FROM book_beats WHERE project_id = ?",
                    (d["id"],),
                ).fetchone()
                d["beats_total"] = int(counts["total"] or 0)
                d["beats_committed"] = int(counts["done"] or 0)
                d["total_words"] = int(counts["words"] or 0)
                out.append(d)
            return out
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM book_projects WHERE id = ?", (project_id,)).fetchone()
            if not row:
                return None
            d = self._hydrate_project(row)
            counts = conn.execute(
                "SELECT COUNT(*) AS total, SUM(CASE WHEN status='committed' THEN 1 ELSE 0 END) AS done, SUM(word_count) AS words FROM book_beats WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            d["beats_total"] = int(counts["total"] or 0)
            d["beats_committed"] = int(counts["done"] or 0)
            d["total_words"] = int(counts["words"] or 0)
            return d
        finally:
            if self._mem_conn is None:
                conn.close()

    def _hydrate_project(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["concept"] = json.loads(d.get("concept_json") or "{}")
        d["passed_gates"] = json.loads(d.get("passed_gates_json") or "[]")
        d["approved_gates"] = json.loads(d.get("approved_gates_json") or "[]")
        d["notes"] = json.loads(d.get("notes_json") or "[]")
        d["autopilot_enabled"] = bool(d.get("autopilot_enabled", 0))
        d["source_bytes"] = len((d.get("source_text") or "").encode("utf-8"))
        d["source_chars"] = len(d.get("source_text") or "")
        mod = resolve_genre_module(
            d.get("book_category") or DEFAULT_BOOK_CATEGORY,
            d.get("genre_module") or DEFAULT_GENRE_MODULE,
            strict=False,
        )
        d["book_category"] = mod.category
        d["genre_module"] = mod.id
        d["genre"] = mod.label
        d["module_spec"] = mod.to_dict()
        d["research_mode"] = d.get("research_mode") or default_research_mode_for_module(mod)
        d["total_target_words"] = int(d.get("total_target_words") or (int(d.get("target_beats") or 180) * int(d.get("target_words") or 850)))
        d["structure_mode"] = str(d.get("structure_mode") or "")
        d["author_name"] = str(d.get("author_name") or "Isaiz James Tomey").strip() or "Isaiz James Tomey"
        return d

    def mark_gate_passed(
        self,
        project_id: str,
        stage: str,
        *,
        concept: Optional[Dict[str, Any]] = None,
        outline_text: Optional[str] = None,
        auto_approve: bool = False,
    ) -> Dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Unknown project_id: {project_id}")
        gates = list(proj["passed_gates"])
        if stage not in gates:
            gates.append(stage)
        approved = list(proj["approved_gates"])
        if auto_approve and stage not in approved:
            approved.append(stage)
        conn = self._connect()
        try:
            conn.execute(
                """
                UPDATE book_projects
                SET passed_gates_json = ?,
                    approved_gates_json = ?,
                    concept_json = COALESCE(?, concept_json),
                    outline_text = COALESCE(?, outline_text),
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps(gates),
                    json.dumps(approved),
                    json.dumps(concept) if concept is not None else None,
                    outline_text,
                    _now(),
                    project_id,
                ),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.get_project(project_id)  # type: ignore[return-value]

    def approve_gate(self, project_id: str, stage: str) -> Dict[str, Any]:
        """Record human sign-off for a passed stage gate."""
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Unknown project_id: {project_id}")
        approved = list(proj["approved_gates"])
        if stage not in approved:
            approved.append(stage)
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE book_projects SET approved_gates_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(approved), _now(), project_id),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        self.record_event(
            task_id=f"project:{project_id}",
            project_id=project_id,
            stage=stage,
            event="human_gate_approved",
            detail=f"Human approved stage gate '{stage}'",
        )
        return self.get_project(project_id)  # type: ignore[return-value]

    def set_autopilot_state(
        self,
        project_id: str,
        *,
        enabled: bool,
        status: str,
        error: str = "",
    ) -> Dict[str, Any]:
        conn = self._connect()
        try:
            conn.execute(
                """
                UPDATE book_projects
                SET autopilot_enabled = ?, autopilot_status = ?, autopilot_error = ?, updated_at = ?
                WHERE id = ?
                """,
                (1 if enabled else 0, status, error[:500], _now(), project_id),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.get_project(project_id)  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Beat-Level Chunking (150-250 Beats + pending_prose -> committed prose)
    # ------------------------------------------------------------------

    def save_beat_plan(self, project_id: str, beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        total = len(beats)
        now = _now()
        conn = self._connect()
        try:
            conn.execute("DELETE FROM book_beats WHERE project_id = ?", (project_id,))
            for idx, b in enumerate(beats, start=1):
                is_final = 1 if idx == total else 0
                conn.execute(
                    """
                    INSERT INTO book_beats (
                        project_id, beat_index, chapter_number, title, objective,
                        is_narrative, is_final, status, pending_prose, prose,
                        word_count, attempts, review_feedback, lint_report_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', '', '', 0, 0, '', '{}', ?)
                    """,
                    (
                        project_id,
                        idx,
                        int(b.get("chapter_number") or 1),
                        str(b.get("title") or f"Beat {idx}").strip()[:200],
                        str(b.get("objective") or "").strip()[:1200],
                        1 if b.get("is_narrative", True) else 0,
                        is_final,
                        now,
                    ),
                )
            conn.execute(
                "UPDATE book_projects SET target_beats = ?, updated_at = ? WHERE id = ?",
                (total, now, project_id),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.list_beats(project_id)

    def list_beats(self, project_id: str, *, limit: int = 300) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM book_beats WHERE project_id = ? ORDER BY beat_index ASC LIMIT ?",
                (project_id, max(1, min(500, int(limit)))),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["is_narrative"] = bool(d["is_narrative"])
                d["is_final"] = bool(d["is_final"])
                d["lint_report"] = json.loads(d.get("lint_report_json") or "{}")
                out.append(d)
            return out
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_beat(self, project_id: str, beat_index: int) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT * FROM book_beats WHERE project_id = ? AND beat_index = ?",
                (project_id, int(beat_index)),
            ).fetchone()
            if not r:
                return None
            d = dict(r)
            d["is_narrative"] = bool(d["is_narrative"])
            d["is_final"] = bool(d["is_final"])
            d["lint_report"] = json.loads(d.get("lint_report_json") or "{}")
            return d
        finally:
            if self._mem_conn is None:
                conn.close()

    def next_pending_beat(self, project_id: str) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT * FROM book_beats WHERE project_id = ? AND status != 'committed' ORDER BY beat_index ASC LIMIT 1",
                (project_id,),
            ).fetchone()
            if not r:
                return None
            d = dict(r)
            d["is_narrative"] = bool(d["is_narrative"])
            d["is_final"] = bool(d["is_final"])
            d["lint_report"] = json.loads(d.get("lint_report_json") or "{}")
            return d
        finally:
            if self._mem_conn is None:
                conn.close()

    def stage_pending_beat(
        self,
        project_id: str,
        beat_index: int,
        *,
        pending_prose: str,
        attempts: int,
    ) -> None:
        """WRITE stage places candidate prose into `pending_prose` ONLY — never commits directly."""
        conn = self._connect()
        try:
            conn.execute(
                """
                UPDATE book_beats
                SET pending_prose = ?, status = 'in_review', attempts = ?, updated_at = ?
                WHERE project_id = ? AND beat_index = ?
                """,
                (pending_prose, int(attempts), _now(), project_id, int(beat_index)),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()

    def commit_beat(
        self,
        project_id: str,
        beat_index: int,
        *,
        prose: str,
        attempts: int,
        lint_report: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Promote verified prose from REVIEW into committed manuscript & clear pending_prose."""
        wc = count_words(prose)
        now = _now()
        conn = self._connect()
        try:
            conn.execute(
                """
                UPDATE book_beats
                SET status = 'committed',
                    pending_prose = '',
                    prose = ?,
                    word_count = ?,
                    attempts = ?,
                    review_feedback = '',
                    lint_report_json = ?,
                    updated_at = ?
                WHERE project_id = ? AND beat_index = ?
                """,
                (prose.strip(), wc, int(attempts), json.dumps(lint_report), now, project_id, int(beat_index)),
            )
            conn.execute("UPDATE book_projects SET updated_at = ? WHERE id = ?", (now, project_id))
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.get_beat(project_id, beat_index)  # type: ignore[return-value]

    def record_beat_failure(
        self,
        project_id: str,
        beat_index: int,
        *,
        attempts: int,
        lint_report: Dict[str, Any],
        review_feedback: str = "",
    ) -> Dict[str, Any]:
        """Record REVIEW rejection without committing dirty prose into `prose`."""
        conn = self._connect()
        try:
            conn.execute(
                """
                UPDATE book_beats
                SET status = 'failed',
                    attempts = ?,
                    review_feedback = ?,
                    lint_report_json = ?,
                    updated_at = ?
                WHERE project_id = ? AND beat_index = ?
                """,
                (int(attempts), review_feedback[:2000], json.dumps(lint_report), _now(), project_id, int(beat_index)),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.get_beat(project_id, beat_index)  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Rolling Prose Anchor (~1,500 Words of ACTUAL Verbatim Preceding Prose)
    # ------------------------------------------------------------------

    def get_prose_anchor(
        self,
        project_id: str,
        *,
        before_beat_index: int,
        target_words: int = 1500,
    ) -> str:
        """Return the last ~target_words of ACTUAL verbatim preceding committed prose (never a summary)."""
        goal = max(300, min(4000, int(target_words)))
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT beat_index, prose
                FROM book_beats
                WHERE project_id = ? AND beat_index < ? AND status = 'committed' AND prose != ''
                ORDER BY beat_index DESC
                LIMIT 12
                """,
                (project_id, int(before_beat_index)),
            ).fetchall()
        finally:
            if self._mem_conn is None:
                conn.close()

        if not rows:
            return ""

        collected_chunks: List[str] = []
        total_words = 0
        for row in rows:
            text = (row["prose"] or "").strip()
            if not text:
                continue
            wc = count_words(text)
            if total_words + wc <= goal:
                collected_chunks.append(text)
                total_words += wc
            else:
                needed = max(0, goal - total_words)
                if needed > 0:
                    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
                    tail_paras: List[str] = []
                    acc = 0
                    for p in reversed(paras):
                        pw = count_words(p)
                        tail_paras.append(p)
                        acc += pw
                        if acc >= needed:
                            break
                    tail_paras.reverse()
                    collected_chunks.append("\n\n".join(tail_paras))
                break

        collected_chunks.reverse()
        return "\n\n".join(collected_chunks).strip()

    # ------------------------------------------------------------------
    # Rolling SQLite State Ledger (Locked Definitions, Timeline, Facts)
    # ------------------------------------------------------------------

    def upsert_ledger_entry(
        self,
        project_id: str,
        *,
        category: str,
        entry_key: str,
        entry_value: str,
        source_quote: str = "",
        depends_on: str = "",
        introduced_at_beat: int = 0,
        locked: bool = True,
    ) -> Dict[str, Any]:
        cat = category.strip().lower()
        if cat not in LEDGER_CATEGORIES:
            cat = "definition"
        key = entry_key.strip()
        val = entry_value.strip()
        now = _now()
        conn = self._connect()
        try:
            existing = conn.execute(
                "SELECT id, locked FROM state_ledger WHERE project_id = ? AND category = ? AND lower(entry_key) = lower(?)",
                (project_id, cat, key),
            ).fetchone()
            if existing:
                # Never silently overwrite an already-locked entry during auto-extraction if locked=False
                eid = existing["id"]
                if bool(existing["locked"]) and not locked:
                    row = conn.execute("SELECT * FROM state_ledger WHERE id = ?", (eid,)).fetchone()
                    d = dict(row)
                    d["locked"] = bool(d["locked"])
                    return d
                conn.execute(
                    """
                    UPDATE state_ledger
                    SET entry_value = ?, source_quote = COALESCE(NULLIF(?, ''), source_quote),
                        depends_on = ?, introduced_at_beat = ?, locked = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (val, source_quote.strip(), depends_on.strip(), int(introduced_at_beat), 1 if locked else 0, now, eid),
                )
            else:
                eid = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO state_ledger (
                        id, project_id, category, entry_key, entry_value, source_quote,
                        depends_on, introduced_at_beat, locked, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        eid,
                        project_id,
                        cat,
                        key,
                        val,
                        source_quote.strip(),
                        depends_on.strip(),
                        int(introduced_at_beat),
                        1 if locked else 0,
                        now,
                    ),
                )
            conn.commit()
            row = conn.execute("SELECT * FROM state_ledger WHERE id = ?", (eid,)).fetchone()
            d = dict(row)
            d["locked"] = bool(d["locked"])
            return d
        finally:
            if self._mem_conn is None:
                conn.close()

    def list_ledger_entries(self, project_id: str, *, locked_only: bool = False) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            sql = "SELECT * FROM state_ledger WHERE project_id = ?"
            params: List[Any] = [project_id]
            if locked_only:
                sql += " AND locked = 1"
            sql += " ORDER BY category ASC, introduced_at_beat ASC, entry_key ASC"
            rows = conn.execute(sql, params).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["locked"] = bool(d["locked"])
                out.append(d)
            return out
        finally:
            if self._mem_conn is None:
                conn.close()

    def delete_ledger_entry(self, project_id: str, entry_id: str) -> bool:
        conn = self._connect()
        try:
            cur = conn.execute(
                "DELETE FROM state_ledger WHERE project_id = ? AND id = ?",
                (project_id, entry_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            if self._mem_conn is None:
                conn.close()


    # ------------------------------------------------------------------
    # LOTUS Multi-Document Source Coverage & SHA-256 Evidence Archive
    # ------------------------------------------------------------------

    def _recompute_project_corpus_digest(self, project_id: str, *, revoke_gates: bool = True) -> str:
        conn = self._connect()
        try:
            proj_row = conn.execute(
                "SELECT brief, style_guide, source_text FROM book_projects WHERE id = ?",
                (project_id,),
            ).fetchone()
            if not proj_row:
                return ""
            doc_rows = conn.execute(
                "SELECT filename, sha256 FROM source_documents WHERE project_id = ? ORDER BY created_at ASC, rowid ASC",
                (project_id,),
            ).fetchall()
            corpus_sig = "|".join(f"{r['filename']}:{r['sha256']}" for r in doc_rows)
            new_digest = compute_source_digest(
                proj_row["brief"],
                proj_row["style_guide"],
                corpus_sig or (proj_row["source_text"] or ""),
            )
            now = _now()
            if revoke_gates:
                conn.execute(
                    """
                    UPDATE book_projects
                    SET source_digest = ?, passed_gates_json = '[]', approved_gates_json = '[]', updated_at = ?
                    WHERE id = ?
                    """,
                    (new_digest, now, project_id),
                )
            else:
                conn.execute(
                    "UPDATE book_projects SET source_digest = ?, updated_at = ? WHERE id = ?",
                    (new_digest, now, project_id),
                )
            conn.commit()
            return new_digest
        finally:
            if self._mem_conn is None:
                conn.close()

    def add_source_document(
        self,
        project_id: str,
        *,
        filename: str,
        content_text: str,
        revoke_gates: bool = True,
    ) -> Dict[str, Any]:
        cleaned = (content_text or "").strip()
        if not cleaned:
            raise ValueError("Source document content cannot be empty.")
        safe_name = (filename or "research_source.txt").strip()[:160]
        doc_sha = sha256_text(cleaned)
        doc_id = str(uuid.uuid4())
        now = _now()
        conn = self._connect()
        try:
            # Deduplicate identical content within same project
            existing = conn.execute(
                "SELECT * FROM source_documents WHERE project_id = ? AND sha256 = ?",
                (project_id, doc_sha),
            ).fetchone()
            if existing:
                return self._hydrate_source_doc(existing, include_content=False)
            conn.execute(
                """
                INSERT INTO source_documents (
                    doc_id, project_id, filename, sha256, char_count, byte_count,
                    content_text, read_ranges_json, completed, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, '[]', 0, ?, ?)
                """,
                (
                    doc_id,
                    project_id,
                    safe_name,
                    doc_sha,
                    len(cleaned),
                    len(cleaned.encode("utf-8")),
                    cleaned,
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM source_documents WHERE doc_id = ?", (doc_id,)).fetchone()
        finally:
            if self._mem_conn is None:
                conn.close()
        self._recompute_project_corpus_digest(project_id, revoke_gates=revoke_gates)
        return self._hydrate_source_doc(row, include_content=False)

    def _hydrate_source_doc(self, row: sqlite3.Row, *, include_content: bool = False) -> Dict[str, Any]:
        d = dict(row)
        content = d.get("content_text") or ""
        ranges = json.loads(d.get("read_ranges_json") or "[]")
        char_count = int(d.get("char_count") or len(content))
        byte_count = int(d.get("byte_count") or len(content.encode("utf-8")))
        merged = merge_ranges(ranges)
        covered = covered_char_count(char_count, merged)
        covered_bytes = (
            min(byte_count, sum(len(content[max(0, a):min(char_count, b)].encode("utf-8")) for a, b in merged))
            if content
            else min(byte_count, covered)
        )
        d["char_count"] = char_count
        d["byte_count"] = byte_count
        d["read_ranges"] = merged
        d["first_unread_offset"] = first_unread_offset(char_count, merged)
        d["covered_chars"] = covered
        d["covered_bytes"] = covered_bytes
        d["percent_read"] = round((covered / char_count) * 100.0, 1) if char_count > 0 else 100.0
        d["completed"] = bool(is_document_complete(char_count, merged))
        if not include_content:
            d.pop("content_text", None)
        return d

    def list_source_documents(self, project_id: str, *, include_content: bool = False) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM source_documents WHERE project_id = ? ORDER BY created_at ASC, rowid ASC",
                (project_id,),
            ).fetchall()
            return [self._hydrate_source_doc(r, include_content=include_content) for r in rows]
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_source_document(self, project_id: str, doc_id: str, *, include_content: bool = True) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM source_documents WHERE project_id = ? AND doc_id = ?",
                (project_id, doc_id),
            ).fetchone()
            return self._hydrate_source_doc(row, include_content=include_content) if row else None
        finally:
            if self._mem_conn is None:
                conn.close()

    def delete_source_document(self, project_id: str, doc_id: str) -> bool:
        conn = self._connect()
        try:
            conn.execute("DELETE FROM evidence_archive WHERE project_id = ? AND doc_id = ?", (project_id, doc_id))
            cur = conn.execute("DELETE FROM source_documents WHERE project_id = ? AND doc_id = ?", (project_id, doc_id))
            conn.commit()
            deleted = cur.rowcount > 0
        finally:
            if self._mem_conn is None:
                conn.close()
        if deleted:
            self._recompute_project_corpus_digest(project_id, revoke_gates=True)
        return deleted

    def record_document_read_range(self, project_id: str, doc_id: str, start: int, end: int) -> Dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM source_documents WHERE project_id = ? AND doc_id = ?",
                (project_id, doc_id),
            ).fetchone()
            if not row:
                raise ValueError(f"Unknown source document '{doc_id}'")
            # LOTUS assertUnchanged check: verify SHA-256 of stored content matches frozen digest
            actual_sha = sha256_text(row["content_text"] or "")
            if actual_sha != row["sha256"]:
                raise ValueError(f"SOURCE_CHANGED_DURING_READ: {row['filename']}")
            char_count = int(row["char_count"] or 0)
            ranges = json.loads(row["read_ranges_json"] or "[]")
            ranges.append([max(0, int(start)), min(char_count, int(end))])
            merged = merge_ranges(ranges)
            done = 1 if is_document_complete(char_count, merged) else 0
            conn.execute(
                """
                UPDATE source_documents
                SET read_ranges_json = ?, completed = ?, updated_at = ?
                WHERE project_id = ? AND doc_id = ?
                """,
                (json.dumps(merged), done, _now(), project_id, doc_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM source_documents WHERE doc_id = ?", (doc_id,)).fetchone()
            return self._hydrate_source_doc(updated, include_content=False)
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_source_coverage_status(self, project_id: str) -> Dict[str, Any]:
        docs = self.list_source_documents(project_id, include_content=False)
        total_docs = len(docs)
        completed_docs = sum(1 for d in docs if d["completed"])
        total_chars = sum(int(d["char_count"]) for d in docs)
        covered_chars = sum(int(d["covered_chars"]) for d in docs)
        total_bytes = sum(int(d["byte_count"]) for d in docs)
        covered_bytes = sum(int(d["covered_bytes"]) for d in docs)
        corpus_sha = sha256_text("|".join(f"{d['filename']}:{d['sha256']}" for d in docs)) if docs else ""
        pct = round((covered_chars / total_chars) * 100.0, 1) if total_chars > 0 else 100.0
        return {
            "docs_total": total_docs,
            "docs_completed": completed_docs,
            "all_complete": (total_docs == 0) or (completed_docs == total_docs),
            "total_chars": total_chars,
            "covered_chars": covered_chars,
            "total_bytes": total_bytes,
            "covered_bytes": covered_bytes,
            "percent_complete": pct,
            "corpus_sha256": corpus_sha,
            "documents": docs,
        }

    def add_evidence_record(
        self,
        project_id: str,
        *,
        doc_id: str,
        doc_filename: str,
        doc_sha256: str,
        start_offset: int,
        end_offset: int,
        category: str,
        claim_summary: str,
        verbatim_quote: str = "",
        pinned: bool = False,
    ) -> Dict[str, Any]:
        cat = category if category in LEDGER_CATEGORIES else "source_fact"
        claim = (claim_summary or "").strip()[:1200]
        quote = (verbatim_quote or "").strip()[:450]
        eid = compute_evidence_id(
            doc_sha256=doc_sha256,
            start_offset=start_offset,
            end_offset=end_offset,
            category=cat,
            claim_summary=claim,
            verbatim_quote=quote,
        )
        kws = extract_keywords(f"{claim} {quote} {doc_filename}")
        now = _now()
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO evidence_archive (
                    evidence_id, project_id, doc_id, doc_filename, doc_sha256,
                    start_offset, end_offset, category, claim_summary, verbatim_quote,
                    keywords_json, pinned, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(evidence_id) DO UPDATE SET
                    pinned = MAX(pinned, excluded.pinned)
                """,
                (
                    eid,
                    project_id,
                    doc_id,
                    doc_filename[:160],
                    doc_sha256,
                    int(start_offset),
                    int(end_offset),
                    cat,
                    claim,
                    quote,
                    json.dumps(kws),
                    1 if pinned else 0,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM evidence_archive WHERE evidence_id = ?", (eid,)).fetchone()
            return self._hydrate_evidence(row)
        finally:
            if self._mem_conn is None:
                conn.close()

    def _hydrate_evidence(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["keywords"] = json.loads(d.get("keywords_json") or "[]")
        d["pinned"] = bool(d.get("pinned", 0))
        expected = compute_evidence_id(
            doc_sha256=d.get("doc_sha256") or "",
            start_offset=int(d.get("start_offset") or 0),
            end_offset=int(d.get("end_offset") or 0),
            category=d.get("category") or "source_fact",
            claim_summary=d.get("claim_summary") or "",
            verbatim_quote=d.get("verbatim_quote") or "",
        )
        d["integrity_ok"] = (expected == d.get("evidence_id"))
        return d

    def list_evidence_records(self, project_id: str, *, limit: int = 200) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM evidence_archive WHERE project_id = ? ORDER BY pinned DESC, created_at DESC LIMIT ?",
                (project_id, max(1, min(500, int(limit)))),
            ).fetchall()
            return [self._hydrate_evidence(r) for r in rows]
        finally:
            if self._mem_conn is None:
                conn.close()

    def retrieve_bounded_evidence(
        self,
        project_id: str,
        *,
        query_text: str,
        priority_categories: Sequence[str] = (),
        max_records: int = 18,
        max_chars: int = 7500,
    ) -> List[Dict[str, Any]]:
        """LOTUS ControllerEvidenceArchive.retrieveBounded: returns SHA-256-verified records capped to a strict budget."""
        all_recs = self.list_evidence_records(project_id, limit=400)
        if not all_recs:
            return []
        q_tokens = extract_keywords(query_text, max_terms=28)
        prio_set = set(priority_categories or ())
        scored: List[Tuple[int, int, Dict[str, Any]]] = []
        for idx, rec in enumerate(all_recs):
            if not rec.get("integrity_ok", False):
                raise ValueError(f"Evidence archive SHA-256 integrity mismatch for {rec.get('evidence_id')}")
            s = 1000 if rec.get("pinned") else 0
            if rec.get("category") in prio_set:
                s += 3
            s += score_relevance(q_tokens, f"{rec.get('claim_summary', '')} {rec.get('verbatim_quote', '')} {rec.get('doc_filename', '')}")
            scored.append((s, -idx, rec))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)

        selected: List[Dict[str, Any]] = []
        chars = 0
        for _score, _ord, rec in scored:
            if len(selected) >= max_records:
                break
            est = len(rec.get("claim_summary") or "") + len(rec.get("verbatim_quote") or "") + 64
            if chars + est > max_chars and selected:
                continue
            selected.append(rec)
            chars += est
        return selected

    def get_all_corpus_texts(self, project_id: str) -> Tuple[List[str], List[str]]:
        """Return (raw_source_doc_texts, archived_evidence_quotes) for deterministic grounding verification."""
        docs = self.list_source_documents(project_id, include_content=True)
        doc_texts = [d.get("content_text") or "" for d in docs if d.get("content_text")]
        proj = self.get_project(project_id)
        if proj and proj.get("source_text") and not doc_texts:
            doc_texts.append(proj["source_text"])
        ev_recs = self.list_evidence_records(project_id, limit=500)
        ev_quotes = [
            f"{r.get('verbatim_quote', '')} {r.get('claim_summary', '')}"
            for r in ev_recs
        ]
        # Also include locked ledger entries as verified project canon
        for entry in self.list_ledger_entries(project_id, locked_only=True):
            ev_quotes.append(f"{entry.get('source_quote', '')} {entry.get('entry_value', '')}")
        return doc_texts, ev_quotes

    def render_scoped_ledger_prompt(
        self,
        project_id: str,
        *,
        query_text: str,
        priority_categories: Sequence[str] = (),
        max_entries: int = 36,
        max_chars: int = 6500,
    ) -> str:
        """Beat-scoped Rolling State Ledger retrieval so 200k-word books never overflow Qwen's context window."""
        entries = self.list_ledger_entries(project_id, locked_only=True)
        if not entries:
            return "(No locked ledger entries yet.)"
        q_tokens = extract_keywords(query_text, max_terms=24)
        prio_set = set(priority_categories or ())
        scored: List[Tuple[int, int, Dict[str, Any]]] = []
        for idx, e in enumerate(entries):
            # Beat 0 entries are foundational global canon -> always high priority
            s = 50 if int(e.get("introduced_at_beat") or 0) == 0 else 0
            if e.get("category") in prio_set:
                s += 4
            s += score_relevance(q_tokens, f"{e.get('entry_key', '')} {e.get('entry_value', '')} {e.get('depends_on', '')}")
            scored.append((s, -idx, e))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)

        lines: List[str] = []
        chars = 0
        for _score, _ord, e in scored[:max_entries]:
            dep = f" [depends on: {e['depends_on']}]" if e.get("depends_on") else ""
            beat_tag = f" (beat {e['introduced_at_beat']})" if e.get("introduced_at_beat") else ""
            quote_tag = f' [quote: "{e["source_quote"][:120]}"]' if e.get("source_quote") else ""
            line = f"- [{e['category'].upper()}] {e['entry_key']}{beat_tag}: {e['entry_value']}{dep}{quote_tag}"
            if chars + len(line) + 1 > max_chars and lines:
                break
            lines.append(line)
            chars += len(line) + 1
        return "\n".join(lines)

    def get_chapter_arc_summary(self, project_id: str, *, before_beat_index: int, max_chars: int = 1600) -> str:
        """Compact controller-held progress tracker across chapters so Qwen knows structural position."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT beat_index, chapter_number, title, objective, word_count
                FROM book_beats
                WHERE project_id = ? AND status = 'committed' AND beat_index < ?
                ORDER BY beat_index ASC
                """,
                (project_id, int(before_beat_index)),
            ).fetchall()
            if not rows:
                return ""
            # Group older chapters into 1-line chapter headings; list last 6 committed beats verbatim
            recent = rows[-6:]
            older = rows[:-6]
            lines: List[str] = []
            if older:
                by_ch: Dict[int, List[str]] = {}
                for r in older:
                    ch = int(r["chapter_number"])
                    by_ch.setdefault(ch, []).append(str(r["title"]))
                for ch, titles in sorted(by_ch.items()):
                    lines.append(f"Ch {ch} completed ({len(titles)} beats): {titles[0]} -> {titles[-1]}")
            for r in recent:
                lines.append(f"Beat #{r['beat_index']} (Ch {r['chapter_number']}, {r['word_count']}w): {r['title']} — {str(r['objective'])[:110]}")
            text = "\n".join(lines)
            return text[-max_chars:]
        finally:
            if self._mem_conn is None:
                conn.close()

    def render_locked_ledger_prompt(self, project_id: str, *, max_entries: int = 80) -> str:
        """Render locked definitions, timeline, argument dependencies, terminology & source facts for Qwen."""
        entries = self.list_ledger_entries(project_id, locked_only=True)[:max_entries]
        if not entries:
            return "(No locked ledger entries yet.)"
        lines: List[str] = []
        for e in entries:
            dep = f" [depends on: {e['depends_on']}]" if e.get("depends_on") else ""
            beat_tag = f" (beat {e['introduced_at_beat']})" if e.get("introduced_at_beat") else ""
            quote_tag = f' [quote: "{e["source_quote"][:120]}"]' if e.get("source_quote") else ""
            lines.append(f"- [{e['category'].upper()}] {e['entry_key']}{beat_tag}: {e['entry_value']}{dep}{quote_tag}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Clean Manuscript Export (Markdown & Printable HTML)
    # ------------------------------------------------------------------

    def assemble_manuscript(self, project_id: str) -> Optional[Dict[str, Any]]:
        """Assemble committed beats into a publication-ready manuscript structure.

        Respects the resolved structure_mode ('numbered_paragraphs' or 'chapters')
        from project override -> matching Field Style Guides -> active Author Style Profile,
        deterministically assigns unbroken sequential paragraph numbers ([1], [2], [3]...),
        and compiles citations/sources from the LOTUS evidence archive.
        """
        proj = self.get_project(project_id)
        if not proj:
            return None
        profile = self.get_active_style_profile(project_id)
        guides = self.get_matching_style_guides(proj["book_category"], proj["genre_module"], enabled_only=True)
        structure_mode, num_fmt, start_idx = resolve_manuscript_structure(
            profile=profile,
            matching_guides=guides,
            book_category=proj["book_category"],
            genre_module_id=proj["genre_module"],
            project_structure_mode=proj.get("structure_mode") or "",
        )
        beats = self.list_beats(project_id, limit=500)
        paragraphs: List[Dict[str, Any]] = []
        pnum = start_idx
        total_words = 0
        for b in beats:
            if b["status"] != "committed" or not b["prose"]:
                continue
            raw_chunks = [c.strip() for c in str(b["prose"]).replace("\r\n", "\n").split("\n\n") if c.strip()]
            for chunk in raw_chunks:
                cleaned = strip_leading_paragraph_number(chunk)
                if not cleaned:
                    continue
                marker = format_paragraph_number(pnum, num_fmt) if structure_mode == "numbered_paragraphs" else ""
                paragraphs.append(
                    {
                        "number": pnum,
                        "marker": marker,
                        "chapter_number": int(b.get("chapter_number") or 1),
                        "beat_index": int(b.get("beat_index") or 1),
                        "text": cleaned,
                    }
                )
                total_words += len(cleaned.split())
                pnum += 1

        # Compile citations / bibliography from LOTUS Evidence Archive & attached sources
        evidence = self.list_evidence_records(project_id, limit=250)
        sources = self.list_source_documents(project_id, include_content=False)
        citations: List[Dict[str, Any]] = []
        seen_cites = set()
        for ev in evidence:
            quote = (ev.get("verbatim_quote") or "").strip()
            claim = (ev.get("claim_summary") or "").strip()
            fname = (ev.get("doc_filename") or "Attached Source").strip()
            key = (fname.lower(), (quote or claim).lower()[:120])
            if key in seen_cites:
                continue
            seen_cites.add(key)
            citations.append(
                {
                    "number": len(citations) + 1,
                    "source_name": fname,
                    "category": ev.get("category") or "fact",
                    "claim_summary": claim,
                    "verbatim_quote": quote,
                    "doc_sha256": (ev.get("doc_sha256") or "")[:12],
                }
            )
        source_bibliography = [
            {
                "filename": s.get("filename") or "Source Document",
                "word_count": int(s.get("word_count") or max(1, round(int(s.get("char_count") or 0) / 5.5)) if int(s.get("char_count") or 0) > 0 else 0),
                "sha256": (s.get("sha256") or "")[:12],
            }
            for s in sources
        ]
        return {
            "project_id": proj["id"],
            "title": proj["title"],
            "author_name": proj.get("author_name") or "Isaiz James Tomey",
            "genre": proj["genre"],
            "book_category": proj["book_category"],
            "genre_module": proj["genre_module"],
            "structure_mode": structure_mode,
            "paragraph_number_format": num_fmt,
            "paragraph_start_index": start_idx,
            "profile_name": profile.name,
            "total_words": total_words,
            "paragraph_count": len(paragraphs),
            "paragraphs": paragraphs,
            "citations": citations,
            "sources": source_bibliography,
        }

    def export_manuscript(self, project_id: str) -> str:
        ms = self.assemble_manuscript(project_id)
        if not ms:
            return ""
        lines = [
            f"# {ms['title']}",
            "",
            f"*By {ms['author_name']}*",
            "",
            f"*{ms['genre']} · {ms['total_words']:,} words · {ms['paragraph_count']} paragraphs*",
            "",
        ]
        if ms["structure_mode"] == "numbered_paragraphs":
            for p in ms["paragraphs"]:
                lines.append(f"{p['marker']} {p['text']}")
                lines.append("")
        else:
            current_chapter = None
            for p in ms["paragraphs"]:
                if p["chapter_number"] != current_chapter:
                    current_chapter = p["chapter_number"]
                    lines.append(f"## Chapter {current_chapter}")
                    lines.append("")
                lines.append(p["text"])
                lines.append("")

        if ms["citations"] or ms["sources"]:
            lines.append("## Notes and Sources")
            lines.append("")
            for c in ms["citations"]:
                entry = f"[{c['number']}] {c['source_name']}"
                if c["claim_summary"]:
                    entry += f" — {c['claim_summary']}"
                if c["verbatim_quote"]:
                    entry += f' ("{c["verbatim_quote"]}")'
                lines.append(entry)
                lines.append("")
            if ms["sources"]:
                lines.append("### Source Documents")
                lines.append("")
                for s in ms["sources"]:
                    lines.append(f"- {s['filename']} ({s['word_count']:,} words, SHA-256: {s['sha256']})")
                lines.append("")
        return "\n".join(lines).strip() + "\n"

    def export_manuscript_html(self, project_id: str) -> str:
        ms = self.assemble_manuscript(project_id)
        if not ms:
            return ""
        parts = [
            "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
            f"<title>{html_lib.escape(ms['title'])}</title>",
            "<style>body{max-width:720px;margin:48px auto;padding:0 24px;font-family:Georgia,serif;line-height:1.78;color:#1b1f23}h1{font-size:2.1em;border-bottom:1px solid #ddd;padding-bottom:10px;margin-bottom:6px}.byline{font-style:italic;color:#444;margin-bottom:28px}h2{margin-top:2.4em;font-size:1.35em}p{margin:0 0 1.15em;text-align:justify}.pnum{font-weight:700;margin-right:0.45em;color:#111}.notes{margin-top:3em;border-top:1px solid #ccc;padding-top:16px;font-size:0.92em}</style>",
            f"</head><body><h1>{html_lib.escape(ms['title'])}</h1>",
            f"<div class='byline'>By {html_lib.escape(ms['author_name'])} &middot; {html_lib.escape(ms['genre'])}</div>",
        ]
        if ms["structure_mode"] == "numbered_paragraphs":
            for p in ms["paragraphs"]:
                parts.append(
                    f"<p><span class='pnum'>{html_lib.escape(p['marker'])}</span>{html_lib.escape(p['text'])}</p>"
                )
        else:
            current_chapter = None
            for p in ms["paragraphs"]:
                if p["chapter_number"] != current_chapter:
                    current_chapter = p["chapter_number"]
                    parts.append(f"<h2>Chapter {current_chapter}</h2>")
                parts.append(f"<p>{html_lib.escape(p['text'])}</p>")
        if ms["citations"] or ms["sources"]:
            parts.append("<section class='notes'><h2>Notes and Sources</h2>")
            for c in ms["citations"]:
                body = f"[{c['number']}] {c['source_name']}"
                if c["claim_summary"]:
                    body += f" — {c['claim_summary']}"
                if c["verbatim_quote"]:
                    body += f' ("{c["verbatim_quote"]}")'
                parts.append(f"<p>{html_lib.escape(body)}</p>")
            if ms["sources"]:
                parts.append("<h3>Source Documents</h3><ul>")
                for s in ms["sources"]:
                    parts.append(
                        f"<li>{html_lib.escape(s['filename'])} ({s['word_count']:,} words, SHA-256: {html_lib.escape(s['sha256'])})</li>"
                    )
                parts.append("</ul>")
            parts.append("</section>")
        parts.append("</body></html>")
        return "\n".join(parts)


    def delete_project(self, project_id: str) -> bool:
        conn = self._connect()
        try:
            cur = conn.execute("DELETE FROM book_projects WHERE id = ?", (project_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            if self._mem_conn is None:
                conn.close()

    def update_project_voice(self, project_id: str, voice_sample: str) -> Dict[str, Any]:
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE book_projects SET voice_sample = ?, updated_at = ? WHERE id = ?",
                ((voice_sample or "").strip()[:3000], _now(), project_id),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Unknown project_id: {project_id}")
        return proj

    def update_project_module(
        self,
        project_id: str,
        *,
        book_category: str,
        genre_module: str,
    ) -> Dict[str, Any]:
        mod = resolve_genre_module(book_category, genre_module, strict=True)
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE book_projects SET book_category = ?, genre_module = ?, genre = ?, updated_at = ? WHERE id = ?",
                (mod.category, mod.id, mod.label, _now(), project_id),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Unknown project_id: {project_id}")
        return proj

    def list_autopilot_enabled_projects(self) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM book_projects WHERE autopilot_enabled = 1 ORDER BY updated_at DESC"
            ).fetchall()
            return [self._hydrate_project(r) for r in rows]
        finally:
            if self._mem_conn is None:
                conn.close()

    def manual_update_beat(
        self,
        project_id: str,
        beat_index: int,
        *,
        prose: Optional[str] = None,
        reset_to_pending: bool = False,
    ) -> Dict[str, Any]:
        beat = self.get_beat(project_id, beat_index)
        if not beat:
            raise ValueError(f"Beat #{beat_index} not found")
        now = _now()
        conn = self._connect()
        try:
            if reset_to_pending:
                conn.execute(
                    """
                    UPDATE book_beats
                    SET status = 'pending', pending_prose = '', prose = '', word_count = 0,
                        attempts = 0, review_feedback = '', lint_report_json = '{}', updated_at = ?
                    WHERE project_id = ? AND beat_index = ?
                    """,
                    (now, project_id, int(beat_index)),
                )
            elif prose is not None:
                cleaned = prose.strip()
                wc = count_words(cleaned)
                new_status = "committed" if cleaned else "pending"
                conn.execute(
                    """
                    UPDATE book_beats
                    SET status = ?, pending_prose = '', prose = ?, word_count = ?,
                        review_feedback = '', updated_at = ?
                    WHERE project_id = ? AND beat_index = ?
                    """,
                    (new_status, cleaned, wc, now, project_id, int(beat_index)),
                )
            conn.execute("UPDATE book_projects SET updated_at = ? WHERE id = ?", (now, project_id))
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.get_beat(project_id, beat_index)  # type: ignore[return-value]

    def get_latest_clearance_receipt(self) -> Dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM qwen_controller_events WHERE stage = 'QUICK_TEST' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return {"passed": False, "status": "NOT_RUN", "event": None, "detail": "", "created_at": None}
            rec = dict(row)
            ev = str(rec.get("event") or "")
            passed = ev == "final_accepted"
            rec["passed"] = passed
            rec["status"] = "PASSED" if passed else "REJECTED"
            return rec
        finally:
            if self._mem_conn is None:
                conn.close()


    # ------------------------------------------------------------------
    # Author Style Profiles & Field-Scoped Style Guides
    # ------------------------------------------------------------------

    def list_style_profiles(self) -> List[Dict[str, Any]]:
        cfg = self.load_controller_config()
        active_id = str(cfg.get("active_style_profile_id") or DEFAULT_OWNER_PROFILE_ID)
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT id, profile_json, is_builtin, created_at, updated_at FROM author_style_profiles ORDER BY is_builtin DESC, updated_at DESC"
            ).fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = AuthorStyleProfile.from_dict(json.loads(r["profile_json"])).to_dict()
                d["is_builtin"] = bool(r["is_builtin"])
                d["is_active"] = d["id"] == active_id
                d["created_at"] = r["created_at"]
                d["updated_at"] = r["updated_at"]
                out.append(d)
            return out
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_style_profile(self, profile_id: str) -> Optional[AuthorStyleProfile]:
        pid = (profile_id or "").strip()
        if not pid:
            return None
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT profile_json, is_builtin FROM author_style_profiles WHERE id = ?",
                (pid,),
            ).fetchone()
            if not row:
                return None
            prof = AuthorStyleProfile.from_dict(json.loads(row["profile_json"]))
            prof.is_builtin = bool(row["is_builtin"])
            return prof
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_active_style_profile(self, project_id: Optional[str] = None) -> AuthorStyleProfile:
        if project_id:
            proj = self.get_project(project_id)
            if proj and proj.get("style_profile_id"):
                found = self.get_style_profile(str(proj["style_profile_id"]))
                if found:
                    return found
        cfg = self.load_controller_config()
        active_id = str(cfg.get("active_style_profile_id") or DEFAULT_OWNER_PROFILE_ID)
        return self.get_style_profile(active_id) or self.get_style_profile(DEFAULT_OWNER_PROFILE_ID) or build_default_owner_profile()

    def upsert_style_profile(self, profile: AuthorStyleProfile) -> Dict[str, Any]:
        if not profile.id:
            profile.id = f"author_{uuid.uuid4().hex[:10]}"
        if not profile.name.strip():
            raise ValueError("Style profile name is required.")
        now = _now()
        conn = self._connect()
        try:
            existing = conn.execute(
                "SELECT is_builtin, created_at FROM author_style_profiles WHERE id = ?",
                (profile.id,),
            ).fetchone()
            is_builtin = int(existing["is_builtin"]) if existing else int(bool(profile.is_builtin))
            created = existing["created_at"] if existing else now
            profile.is_builtin = bool(is_builtin)
            conn.execute(
                """
                INSERT OR REPLACE INTO author_style_profiles (id, name, is_builtin, profile_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    profile.id,
                    profile.name.strip(),
                    is_builtin,
                    json.dumps(profile.to_dict(), ensure_ascii=False),
                    created,
                    now,
                ),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        cfg = self.load_controller_config()
        out = profile.to_dict()
        out["is_active"] = profile.id == str(cfg.get("active_style_profile_id") or DEFAULT_OWNER_PROFILE_ID)
        return out

    def delete_style_profile(self, profile_id: str) -> bool:
        pid = (profile_id or "").strip()
        if pid == DEFAULT_OWNER_PROFILE_ID:
            raise ValueError("Cannot delete the built-in Tomey General Company default author style profile.")
        conn = self._connect()
        try:
            cur = conn.execute("DELETE FROM author_style_profiles WHERE id = ? AND is_builtin = 0", (pid,))
            conn.execute("UPDATE book_projects SET style_profile_id = '' WHERE style_profile_id = ?", (pid,))
            conn.commit()
            deleted = cur.rowcount > 0
        finally:
            if self._mem_conn is None:
                conn.close()
        if deleted:
            cfg = self.load_controller_config()
            if cfg.get("active_style_profile_id") == pid:
                self.save_controller_config({"active_style_profile_id": DEFAULT_OWNER_PROFILE_ID})
        return deleted

    def update_project_structure(
        self,
        project_id: str,
        *,
        structure_mode: Optional[str] = None,
        author_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        updates = ["updated_at = ?"]
        vals: List[Any] = [_now()]
        if structure_mode is not None:
            sm = normalize_structure_mode(structure_mode, allow_empty=True)
            updates.append("structure_mode = ?")
            vals.append(sm)
        if author_name is not None:
            an = (author_name or "").strip()[:160] or "Isaiz James Tomey"
            updates.append("author_name = ?")
            vals.append(an)
        vals.append(project_id)
        conn = self._connect()
        try:
            conn.execute(f"UPDATE book_projects SET {', '.join(updates)} WHERE id = ?", tuple(vals))
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Unknown project_id: {project_id}")
        return proj

    def update_project_style_profile(self, project_id: str, style_profile_id: str) -> Dict[str, Any]:
        pid = (style_profile_id or "").strip()
        if pid and not self.get_style_profile(pid):
            raise ValueError(f"Unknown style_profile_id: {pid}")
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE book_projects SET style_profile_id = ?, updated_at = ? WHERE id = ?",
                (pid, _now(), project_id),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Unknown project_id: {project_id}")
        return proj

    def list_style_guides(self) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT guide_json, created_at, updated_at FROM style_guides ORDER BY priority DESC, updated_at DESC"
            ).fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                g = StyleGuide.from_dict(json.loads(r["guide_json"])).to_dict()
                g["created_at"] = r["created_at"]
                g["updated_at"] = r["updated_at"]
                out.append(g)
            return out
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_style_guide(self, guide_id: str) -> Optional[StyleGuide]:
        gid = (guide_id or "").strip()
        if not gid:
            return None
        conn = self._connect()
        try:
            row = conn.execute("SELECT guide_json FROM style_guides WHERE id = ?", (gid,)).fetchone()
            if not row:
                return None
            return StyleGuide.from_dict(json.loads(row["guide_json"]))
        finally:
            if self._mem_conn is None:
                conn.close()

    def upsert_style_guide(self, guide: StyleGuide) -> Dict[str, Any]:
        if not guide.id:
            guide.id = f"guide_{uuid.uuid4().hex[:10]}"
        if not guide.name.strip():
            raise ValueError("Style guide name is required.")
        now = _now()
        conn = self._connect()
        try:
            existing = conn.execute("SELECT created_at FROM style_guides WHERE id = ?", (guide.id,)).fetchone()
            created = existing["created_at"] if existing else now
            conn.execute(
                """
                INSERT OR REPLACE INTO style_guides (
                    id, name, enabled, scope_mode, applied_fields_json, priority, guide_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    guide.id,
                    guide.name.strip(),
                    1 if guide.enabled else 0,
                    guide.scope_mode,
                    json.dumps(guide.applied_fields),
                    int(guide.priority),
                    json.dumps(guide.to_dict(), ensure_ascii=False),
                    created,
                    now,
                ),
            )
            conn.commit()
        finally:
            if self._mem_conn is None:
                conn.close()
        out = guide.to_dict()
        out["created_at"] = created
        out["updated_at"] = now
        return out

    def delete_style_guide(self, guide_id: str) -> bool:
        conn = self._connect()
        try:
            cur = conn.execute("DELETE FROM style_guides WHERE id = ?", ((guide_id or "").strip(),))
            conn.commit()
            return cur.rowcount > 0
        finally:
            if self._mem_conn is None:
                conn.close()

    def get_matching_style_guides(
        self,
        book_category: str,
        genre_module_id: str,
        *,
        enabled_only: bool = True,
    ) -> List[StyleGuide]:
        conn = self._connect()
        try:
            sql = "SELECT guide_json FROM style_guides"
            if enabled_only:
                sql += " WHERE enabled = 1"
            sql += " ORDER BY priority ASC, name ASC"
            rows = conn.execute(sql).fetchall()
            matched: List[StyleGuide] = []
            for r in rows:
                g = StyleGuide.from_dict(json.loads(r["guide_json"]))
                if g.matches_field(book_category, genre_module_id):
                    matched.append(g)
            return matched
        finally:
            if self._mem_conn is None:
                conn.close()

book_ledger = BookLedgerStore()
