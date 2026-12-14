"""SQLite Rolling State Ledger, Persistent UI Controller Config & Beat-Level Chunk Store.

Zero external database required to run the Qwen Book Studio locally:
  - controller_config : Persists all Qwen controller, beat chunking, and Anti-LLM Style Gate
                        settings edited from the Web UI (loaded automatically on startup).
  - book_projects     : Tracks each book's brief, style guide, beat sizing (150-250 beats,
                        700-1000 word floor), prose anchor length (~1500 words), and passed
                        deterministic stage gates.
  - book_beats        : Stores 150-250 ordered beats with objective, committed prose, word
                        count, retry count, and Style Gate lint report.
  - state_ledger      : Rolling SQLite ledger of locked definitions, timeline dependencies,
                        argument dependencies, terminology locks, and character facts.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional
import uuid

from .style_gate import count_words


DEFAULT_DB_PATH = str(
    Path(os.getenv("QWEN_BOOK_DB_PATH") or (Path(__file__).resolve().parents[2] / "data" / "qwen_book_studio.db"))
)

DEFAULT_CONTROLLER_CONFIG: Dict[str, Any] = {
    "default_model": "qwen3:4b",
    "ollama_url": "http://127.0.0.1:11434",
    "max_concurrent": 1,
    "max_rpm": 20,
    "max_steps_per_session": 350,
    "max_session_tokens": 500_000,
    "request_timeout_s": 180.0,
    "strip_think_tags": True,
    "allow_custom_qwen_tag": False,
    "allow_remote_host": False,
    "paused": False,
    # Deterministic stage gates & beat-level chunking defaults
    "enforce_stage_gates": True,
    "target_beats": 180,
    "min_words": 750,
    "target_words": 850,
    "max_words": 1000,
    "prose_anchor_words": 1500,
    "max_beat_retries": 3,
    # Deterministic Anti-LLM Style Gate defaults
    "ban_em_dashes": True,
    "ban_discipline_signposting": True,
    "ban_filler_openers": True,
    "ban_narrative_bullets": True,
    "ban_nonfinal_wrapup": True,
}

LEDGER_CATEGORIES = (
    "definition",
    "timeline",
    "argument_dependency",
    "terminology",
    "character",
)

DDL = """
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
    genre TEXT NOT NULL DEFAULT '',
    target_beats INTEGER NOT NULL DEFAULT 180,
    min_words INTEGER NOT NULL DEFAULT 750,
    target_words INTEGER NOT NULL DEFAULT 850,
    prose_anchor_words INTEGER NOT NULL DEFAULT 1500,
    current_stage TEXT NOT NULL DEFAULT 'concept',
    passed_gates_json TEXT NOT NULL DEFAULT '[]',
    concept_json TEXT NOT NULL DEFAULT '{}',
    outline_text TEXT NOT NULL DEFAULT '',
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
    prose TEXT NOT NULL DEFAULT '',
    word_count INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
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
    depends_on TEXT NOT NULL DEFAULT '',
    introduced_at_beat INTEGER NOT NULL DEFAULT 0,
    locked INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES book_projects(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_state_ledger_project ON state_ledger(project_id, category);
CREATE INDEX IF NOT EXISTS idx_book_beats_status ON book_beats(project_id, status, beat_index);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class BookLedgerStore:
    """Thread-safe SQLite store for controller config, stage gates, beats, and rolling ledger."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._mem_conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._mem_conn.row_factory = sqlite3.Row
            self._mem_conn.executescript(DDL)
            self._mem_conn.commit()
        else:
            with self._connect() as conn:
                conn.executescript(DDL)

    def _connect(self) -> sqlite3.Connection:
        if self._mem_conn is not None:
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _finish(self, conn: sqlite3.Connection) -> None:
        conn.commit()
        if self._mem_conn is None:
            conn.close()

    # ------------------------------------------------------------------
    # Persistent UI-Editable Controller Configuration
    # ------------------------------------------------------------------

    def load_controller_config(self) -> Dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT config_json FROM controller_config WHERE id = 1").fetchone()
            merged = dict(DEFAULT_CONTROLLER_CONFIG)
            if row:
                saved = json.loads(row["config_json"] or "{}")
                if isinstance(saved, dict):
                    merged.update(saved)
            return merged
        finally:
            if self._mem_conn is None:
                conn.close()

    def save_controller_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        current = self.load_controller_config()
        current.update(updates)
        # Clamp beat chunking & word floor ranges safely
        current["target_beats"] = max(150, min(250, int(current.get("target_beats") or 180)))
        current["min_words"] = max(700, min(1000, int(current.get("min_words") or 750)))
        current["target_words"] = max(current["min_words"], min(1000, int(current.get("target_words") or 850)))
        current["max_words"] = max(current["target_words"], min(1500, int(current.get("max_words") or 1000)))
        current["prose_anchor_words"] = max(500, min(3000, int(current.get("prose_anchor_words") or 1500)))
        current["max_beat_retries"] = max(1, min(8, int(current.get("max_beat_retries") or 3)))
        current["max_concurrent"] = max(1, min(4, int(current.get("max_concurrent") or 1)))
        current["max_rpm"] = max(1, min(120, int(current.get("max_rpm") or 20)))
        current["max_steps_per_session"] = max(1, min(1000, int(current.get("max_steps_per_session") or 350)))
        current["max_session_tokens"] = max(5000, min(5_000_000, int(current.get("max_session_tokens") or 500_000)))
        current["request_timeout_s"] = max(10.0, min(900.0, float(current.get("request_timeout_s") or 180.0)))

        conn = self._connect()
        try:
            conn.execute(
                """INSERT INTO controller_config (id, config_json, updated_at)
                   VALUES (1, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET config_json = excluded.config_json, updated_at = excluded.updated_at""",
                (json.dumps(current), _now()),
            )
            self._finish(conn)
            return current
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise

    # ------------------------------------------------------------------
    # Book Projects & Stage-Gate Persistence
    # ------------------------------------------------------------------

    def create_project(
        self,
        *,
        title: str,
        brief: str,
        style_guide: str = "",
        genre: str = "",
        target_beats: int = 180,
        min_words: int = 750,
        target_words: int = 850,
        prose_anchor_words: int = 1500,
    ) -> Dict[str, Any]:
        pid = str(uuid.uuid4())
        ts = _now()
        tb = max(150, min(250, int(target_beats)))
        mw = max(700, min(1000, int(min_words)))
        tw = max(mw, min(1000, int(target_words)))
        paw = max(500, min(3000, int(prose_anchor_words)))
        conn = self._connect()
        try:
            conn.execute(
                """INSERT INTO book_projects
                   (id, title, brief, style_guide, genre, target_beats, min_words, target_words,
                    prose_anchor_words, current_stage, passed_gates_json, concept_json, outline_text,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'concept', '[]', '{}', '', ?, ?)""",
                (pid, title.strip()[:200], brief.strip(), style_guide.strip(), genre.strip()[:80], tb, mw, tw, paw, ts, ts),
            )
            self._finish(conn)
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise
        return self.get_project(pid) or {}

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
            proj = self._hydrate_project(row)
            counts = conn.execute(
                "SELECT COUNT(*) AS total, SUM(CASE WHEN status='committed' THEN 1 ELSE 0 END) AS done, SUM(word_count) AS words FROM book_beats WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            proj["beats_total"] = int(counts["total"] or 0)
            proj["beats_committed"] = int(counts["done"] or 0)
            proj["total_words"] = int(counts["words"] or 0)
            return proj
        finally:
            if self._mem_conn is None:
                conn.close()

    def _hydrate_project(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["passed_gates"] = json.loads(d.get("passed_gates_json") or "[]")
        d["concept"] = json.loads(d.get("concept_json") or "{}")
        return d

    def mark_gate_passed(
        self,
        project_id: str,
        stage_name: str,
        *,
        concept: Optional[Dict[str, Any]] = None,
        outline_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Project {project_id} not found")
        passed = list(proj["passed_gates"])
        if stage_name not in passed:
            passed.append(stage_name)
        c_json = json.dumps(concept, default=str) if concept is not None else proj["concept_json"]
        o_txt = outline_text if outline_text is not None else proj["outline_text"]
        conn = self._connect()
        try:
            conn.execute(
                """UPDATE book_projects
                   SET current_stage = ?, passed_gates_json = ?, concept_json = ?, outline_text = ?, updated_at = ?
                   WHERE id = ?""",
                (stage_name, json.dumps(passed), c_json, o_txt, _now(), project_id),
            )
            self._finish(conn)
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise
        return self.get_project(project_id) or {}

    # ------------------------------------------------------------------
    # Beat-Level Chunking (150-250 Small Beats)
    # ------------------------------------------------------------------

    def save_beat_plan(self, project_id: str, beats: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        ts = _now()
        total = len(beats)
        conn = self._connect()
        try:
            conn.execute("DELETE FROM book_beats WHERE project_id = ?", (project_id,))
            for idx, b in enumerate(beats, start=1):
                is_final = 1 if idx == total else 0
                conn.execute(
                    """INSERT INTO book_beats
                       (project_id, beat_index, chapter_number, title, objective, is_narrative,
                        is_final, status, prose, word_count, attempts, lint_report_json, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', '', 0, 0, '{}', ?)""",
                    (
                        project_id,
                        idx,
                        int(b.get("chapter_number") or ((idx - 1) // 10) + 1),
                        str(b.get("title") or f"Beat {idx}")[:200],
                        str(b.get("objective") or "")[:1000],
                        1 if b.get("is_narrative", True) else 0,
                        is_final,
                        ts,
                    ),
                )
            self._finish(conn)
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise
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
                "SELECT beat_index FROM book_beats WHERE project_id = ? AND status != 'committed' ORDER BY beat_index ASC LIMIT 1",
                (project_id,),
            ).fetchone()
        finally:
            if self._mem_conn is None:
                conn.close()
        return self.get_beat(project_id, int(r["beat_index"])) if r else None

    def commit_beat(
        self,
        project_id: str,
        beat_index: int,
        *,
        prose: str,
        attempts: int,
        lint_report: Dict[str, Any],
    ) -> Dict[str, Any]:
        wc = count_words(prose)
        conn = self._connect()
        try:
            conn.execute(
                """UPDATE book_beats
                   SET status = 'committed', prose = ?, word_count = ?, attempts = ?,
                       lint_report_json = ?, updated_at = ?
                   WHERE project_id = ? AND beat_index = ?""",
                (prose, wc, int(attempts), json.dumps(lint_report), _now(), project_id, int(beat_index)),
            )
            self._finish(conn)
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise
        return self.get_beat(project_id, beat_index) or {}

    def record_beat_failure(
        self,
        project_id: str,
        beat_index: int,
        *,
        attempts: int,
        lint_report: Dict[str, Any],
    ) -> Dict[str, Any]:
        conn = self._connect()
        try:
            conn.execute(
                """UPDATE book_beats
                   SET status = 'failed', attempts = ?, lint_report_json = ?, updated_at = ?
                   WHERE project_id = ? AND beat_index = ?""",
                (int(attempts), json.dumps(lint_report), _now(), project_id, int(beat_index)),
            )
            self._finish(conn)
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise
        return self.get_beat(project_id, beat_index) or {}

    # ------------------------------------------------------------------
    # Verbatim Prose Anchor (~1,500 Words of Actual Preceding Prose)
    # ------------------------------------------------------------------

    def get_prose_anchor(
        self,
        project_id: str,
        *,
        before_beat_index: int,
        target_words: int = 1500,
    ) -> str:
        """Return the last ~target_words of actual verbatim preceding committed prose (never a summary)."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """SELECT beat_index, prose FROM book_beats
                   WHERE project_id = ? AND status = 'committed' AND beat_index < ?
                   ORDER BY beat_index DESC LIMIT 8""",
                (project_id, int(before_beat_index)),
            ).fetchall()
        finally:
            if self._mem_conn is None:
                conn.close()

        if not rows:
            return ""

        collected_chunks: List[str] = []
        total_words = 0
        for r in rows:
            chunk = str(r["prose"] or "").strip()
            if not chunk:
                continue
            collected_chunks.append(chunk)
            total_words += count_words(chunk)
            if total_words >= target_words:
                break

        # Restore chronological reading order and slice cleanly to trailing target_words
        chronological = "\n\n".join(reversed(collected_chunks))
        tokens = chronological.split()
        if len(tokens) <= target_words:
            return chronological
        return " ".join(tokens[-target_words:])

    # ------------------------------------------------------------------
    # Rolling State Ledger (Definitions, Timeline, Dependencies, Terminology)
    # ------------------------------------------------------------------

    def upsert_ledger_entry(
        self,
        project_id: str,
        *,
        category: str,
        entry_key: str,
        entry_value: str,
        depends_on: str = "",
        introduced_at_beat: int = 0,
        locked: bool = True,
    ) -> Dict[str, Any]:
        cat = category.strip().lower()
        if cat not in LEDGER_CATEGORIES:
            cat = "definition"
        ek = entry_key.strip()[:160]
        ev = entry_value.strip()[:1200]
        if not ek or not ev:
            raise ValueError("Ledger entry_key and entry_value are required.")
        ts = _now()
        conn = self._connect()
        try:
            existing = conn.execute(
                "SELECT id FROM state_ledger WHERE project_id = ? AND category = ? AND lower(entry_key) = lower(?)",
                (project_id, cat, ek),
            ).fetchone()
            if existing:
                eid = existing["id"]
                conn.execute(
                    """UPDATE state_ledger
                       SET entry_value = ?, depends_on = ?, introduced_at_beat = ?, locked = ?, updated_at = ?
                       WHERE id = ?""",
                    (ev, depends_on.strip()[:240], int(introduced_at_beat), 1 if locked else 0, ts, eid),
                )
            else:
                eid = str(uuid.uuid4())
                conn.execute(
                    """INSERT INTO state_ledger
                       (id, project_id, category, entry_key, entry_value, depends_on, introduced_at_beat, locked, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (eid, project_id, cat, ek, ev, depends_on.strip()[:240], int(introduced_at_beat), 1 if locked else 0, ts),
                )
            self._finish(conn)
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise
        return {
            "id": eid,
            "project_id": project_id,
            "category": cat,
            "entry_key": ek,
            "entry_value": ev,
            "depends_on": depends_on.strip(),
            "introduced_at_beat": int(introduced_at_beat),
            "locked": bool(locked),
            "updated_at": ts,
        }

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
            self._finish(conn)
            return cur.rowcount > 0
        except Exception:
            if self._mem_conn is None:
                conn.close()
            raise

    def render_locked_ledger_prompt(self, project_id: str) -> str:
        """Format all locked Rolling State Ledger constraints for prompt injection."""
        entries = self.list_ledger_entries(project_id, locked_only=True)
        if not entries:
            return "No locked state ledger entries yet."
        lines = ["LOCKED ROLLING STATE LEDGER (DO NOT CONTRADICT THESE FACTS OR TERMS):"]
        for e in entries:
            dep = f" [depends on: {e['depends_on']}]" if e.get("depends_on") else ""
            beat_tag = f" (beat {e['introduced_at_beat']})" if e.get("introduced_at_beat") else ""
            lines.append(f"[{e['category'].upper()}] {e['entry_key']}: {e['entry_value']}{dep}{beat_tag}")
        return "\n".join(lines)

    def export_manuscript(self, project_id: str) -> str:
        """Stitch all committed beats into a clean markdown manuscript."""
        proj = self.get_project(project_id)
        if not proj:
            return ""
        beats = [b for b in self.list_beats(project_id, limit=500) if b["status"] == "committed"]
        parts = [f"# {proj['title']}\n"]
        last_chapter = 0
        for b in beats:
            ch = int(b.get("chapter_number") or 1)
            if ch != last_chapter:
                parts.append(f"\n## Chapter {ch}\n")
                last_chapter = ch
            parts.append(b["prose"].strip() + "\n")
        return "\n".join(parts).strip() + "\n"


# Shared default SQLite store singleton
book_ledger = BookLedgerStore()
