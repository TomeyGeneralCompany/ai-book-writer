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
from .style_gate import count_words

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
    book_category TEXT NOT NULL DEFAULT 'nonfiction',
    genre_module TEXT NOT NULL DEFAULT 'economics_political_economy',
    genre TEXT NOT NULL DEFAULT '',
    source_text TEXT NOT NULL DEFAULT '',
    source_digest TEXT NOT NULL DEFAULT '',
    read_cursor INTEGER NOT NULL DEFAULT 0,
    notes_json TEXT NOT NULL DEFAULT '[]',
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
CREATE INDEX IF NOT EXISTS idx_controller_events_proj ON qwen_controller_events(project_id, id);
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
                ("source_text", "TEXT NOT NULL DEFAULT ''"),
                ("source_digest", "TEXT NOT NULL DEFAULT ''"),
                ("read_cursor", "INTEGER NOT NULL DEFAULT 0"),
                ("notes_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("approved_gates_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("autopilot_enabled", "INTEGER NOT NULL DEFAULT 0"),
                ("autopilot_status", "TEXT NOT NULL DEFAULT 'idle'"),
                ("autopilot_error", "TEXT NOT NULL DEFAULT ''"),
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
        book_category: Optional[str] = None,
        genre_module: Optional[str] = None,
        genre: str = "",
        source_text: str = "",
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
        tb = max(8, min(300, int(target_beats)))
        mw = max(100, min(1000, int(min_words)))
        tw = max(mw, min(1200, int(target_words)))
        pa = max(500, min(3000, int(prose_anchor_words)))
        src_digest = compute_source_digest(brief, style_guide, source_text)
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO book_projects (
                    id, title, brief, style_guide, voice_sample, book_category, genre_module, genre,
                    source_text, source_digest,
                    read_cursor, notes_json, target_beats, min_words, target_words,
                    prose_anchor_words, passed_gates_json, approved_gates_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '[]', ?, ?, ?, ?, '[]', '[]', ?, ?)
                """,
                (
                    pid,
                    title.strip(),
                    brief.strip(),
                    style_guide.strip(),
                    voice_sample.strip()[:3000],
                    mod.category,
                    mod.id,
                    mod.label,
                    source_text.strip(),
                    src_digest,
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
        mod = resolve_genre_module(
            d.get("book_category") or DEFAULT_BOOK_CATEGORY,
            d.get("genre_module") or DEFAULT_GENRE_MODULE,
            strict=False,
        )
        d["book_category"] = mod.category
        d["genre_module"] = mod.id
        d["genre"] = mod.label
        d["module_spec"] = mod.to_dict()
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

    def export_manuscript(self, project_id: str) -> str:
        proj = self.get_project(project_id)
        if not proj:
            return ""
        beats = self.list_beats(project_id, limit=500)
        lines = [f"# {proj['title']}", ""]
        current_chapter = None
        for b in beats:
            if b["status"] != "committed" or not b["prose"]:
                continue
            if b["chapter_number"] != current_chapter:
                current_chapter = b["chapter_number"]
                lines.append(f"## Chapter {current_chapter}")
                lines.append("")
            lines.append(b["prose"].strip())
            lines.append("")
        return "\n".join(lines).strip() + "\n"

    def export_manuscript_html(self, project_id: str) -> str:
        proj = self.get_project(project_id)
        if not proj:
            return ""
        beats = self.list_beats(project_id, limit=500)
        parts = [
            "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
            f"<title>{html_lib.escape(proj['title'])}</title>",
            "<style>body{max-width:720px;margin:48px auto;padding:0 24px;font-family:Georgia,serif;line-height:1.75;color:#1b1f23}h1{font-size:2.2em;border-bottom:1px solid #ddd;padding-bottom:12px}h2{margin-top:2.4em;font-size:1.45em}p{margin:0 0 1.1em;text-indent:1.4em}</style>",
            f"</head><body><h1>{html_lib.escape(proj['title'])}</h1>",
        ]
        current_chapter = None
        for b in beats:
            if b["status"] != "committed" or not b["prose"]:
                continue
            if b["chapter_number"] != current_chapter:
                current_chapter = b["chapter_number"]
                parts.append(f"<h2>Chapter {current_chapter}</h2>")
            for para in b["prose"].strip().split("\n\n"):
                p = para.strip()
                if p:
                    parts.append(f"<p>{html_lib.escape(p)}</p>")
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


book_ledger = BookLedgerStore()
