"""SQLite persistence, schema initialization, uniqueness constraints, and audit logs."""
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import config

# Mutable module-level DB path so tests (including legacy check.py) can redirect to a temp DB.
DB_PATH: Path = config.DEFAULT_DB_PATH

SEED_STUDENTS = [
    {
        "student_id": "Chandu",
        "full_name": "Chandu Esukula",
        "email": "chandu.demo@example.com",
        "program": "M.S. in Software Engineering (SEIS)",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "any", "excluded_days": []},
    },
    {
        "student_id": "Maya",
        "full_name": "Maya Patel",
        "email": "maya.demo@example.com",
        "program": "M.S. in Data Science",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "morning", "excluded_days": []},
    },
    {
        "student_id": "Alex",
        "full_name": "Alex Rivera",
        "email": "alex.demo@example.com",
        "program": "M.S. in Artificial Intelligence",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "afternoon", "excluded_days": []},
    },
    {
        "student_id": "Priya",
        "full_name": "Priya Sharma",
        "email": "priya.demo@example.com",
        "program": "M.S. in Mechanical Engineering (Prospective)",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "any", "excluded_days": []},
    },
    {
        "student_id": "Jordan",
        "full_name": "Jordan Brooks",
        "email": "jordan.demo@example.com",
        "program": "Undergraduate Business & Student Employment",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "afternoon", "excluded_days": []},
    },
    {
        "student_id": "Luis",
        "full_name": "Luis Mendoza",
        "email": "luis.demo@example.com",
        "program": "Graduate Housing & Campus Life",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "any", "excluded_days": []},
    },
    {
        "student_id": "Sam",
        "full_name": "Sam Okafor",
        "email": "sam.demo@example.com",
        "program": "College of Engineering Graduate Programs",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "afternoon", "excluded_days": []},
    },
    {
        "student_id": "Noor",
        "full_name": "Noor Al-Mansoor",
        "email": "noor.demo@example.com",
        "program": "M.A. in Music Education",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "morning", "excluded_days": []},
    },
    {
        "student_id": "Emma",
        "full_name": "Emma Lindqvist",
        "email": "emma.demo@example.com",
        "program": "M.S. in Artificial Intelligence (Prospective)",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "any", "excluded_days": []},
    },
    {
        "student_id": "Kai",
        "full_name": "Kai Tanaka",
        "email": "kai.demo@example.com",
        "program": "Opus College of Business (MBA)",
        "timezone": config.CENTRAL_TZ_NAME,
        "preferences": {"preferred_period": "afternoon", "excluded_days": []},
    },
]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS students (
    student_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    program TEXT NOT NULL,
    timezone TEXT NOT NULL DEFAULT 'America/Chicago',
    preferences_json TEXT NOT NULL DEFAULT '{}',
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS offers (
    token TEXT PRIMARY KEY,
    student TEXT NOT NULL,
    action_type TEXT NOT NULL DEFAULT 'book',
    slot TEXT NOT NULL,
    target_visit_id INTEGER,
    target_slot TEXT,
    email_thread_id TEXT,
    expiry REAL NOT NULL,
    created_at REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending'
);

CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot TEXT NOT NULL,
    student TEXT NOT NULL,
    token TEXT UNIQUE,
    status TEXT NOT NULL DEFAULT 'confirmed',
    calendar_event_id TEXT,
    meet_link TEXT,
    email_status TEXT NOT NULL DEFAULT 'pending',
    email_message_id TEXT,
    email_thread_id TEXT,
    notes TEXT,
    created_at REAL NOT NULL DEFAULT 0,
    updated_at REAL NOT NULL DEFAULT 0
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_visits_active_slot
    ON visits(slot) WHERE status = 'confirmed';

CREATE TABLE IF NOT EXISTS context (
    student TEXT PRIMARY KEY,
    day TEXT,
    period TEXT,
    constraints_json TEXT NOT NULL DEFAULT '{}',
    updated_at REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS conversations (
    conversation_id TEXT PRIMARY KEY,
    student TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT 'New conversation',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT,
    student TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS transcript_emails (
    idempotency_key TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    student TEXT NOT NULL,
    recipient TEXT NOT NULL,
    status TEXT NOT NULL,
    message_id TEXT,
    provider TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_emails (
    message_id TEXT PRIMARY KEY,
    thread_id TEXT,
    sender TEXT,
    subject TEXT,
    student TEXT,
    status TEXT NOT NULL DEFAULT 'processed',
    processed_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    student TEXT,
    actor TEXT NOT NULL,
    event_type TEXT NOT NULL,
    tool_name TEXT,
    decision TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    student TEXT NOT NULL,
    message TEXT NOT NULL,
    reply TEXT NOT NULL,
    termination_reason TEXT NOT NULL,
    iterations INTEGER NOT NULL,
    total_tokens INTEGER NOT NULL,
    latency_ms REAL NOT NULL,
    estimated_cost_usd REAL NOT NULL DEFAULT 0.0,
    trace_json TEXT NOT NULL DEFAULT '[]',
    memory_used_json TEXT NOT NULL DEFAULT '{}',
    auth_decisions_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    suite TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    cases_json TEXT NOT NULL
);
"""


EMPTY_TITLE = "New conversation"
LEGACY_TITLE = "Admissions Conversation"


def conversation_title(message: str) -> str:
    """Build a short, stable title locally, preserving names and course codes."""
    text = " ".join(message.split()).strip(" *#_`")
    text = re.sub(r"^(?:\d+[.)]\s+)?(?:(?:hi|hey|hello|btw)[,!:. ]+)*", "", text, flags=re.I)
    text = text.strip(" ?!.\u201c\u201d\"'")
    if not text:
        return EMPTY_TITLE
    if text.count('"') == 1:
        text = text.replace('"', "")
    text = re.sub(r"\b(?:i|ai|ust|seis|gpa|mba|cpt|opt)\b", lambda m: m[0].upper(), text, flags=re.I)
    text = re.sub(r"\bm\.?s\.?\s+in\s+", "M.S. in ", text, flags=re.I)
    text = re.sub(r"\bdata science\b", "Data Science", text, flags=re.I)
    text = re.sub(r"\bwhats\b", "What's", text, flags=re.I)
    text = re.sub(r"\b(?:tuituion|tuituin)\b", "tuition", text, flags=re.I)
    text = re.sub(r"\bcoruse\b", "course", text, flags=re.I)
    program = re.search(r"\bM\.S\. in (?:AI|Data Science)\b", text)
    if program and re.search(r"\btuition\b", text, re.I) and re.search(r"\bdeadlines?\b", text, re.I):
        return f"{program[0]} — Tuition & Deadlines"
    text = text[0].upper() + text[1:]
    if len(text) <= 55:
        return text
    cut = text.rfind(" ", 30, 55)
    return text[:cut if cut != -1 else 54].rstrip(" ,;:-") + "…"


def backfill_conversation_titles(conn: sqlite3.Connection) -> None:
    """Match transcript order and ownership without changing conversation recency."""
    rows = conn.execute(
        """
        SELECT c.conversation_id, m.content
        FROM conversations c
        LEFT JOIN (
            SELECT conversation_id, student, MIN(id) AS first_id FROM messages
            WHERE role = 'user' AND trim(content, char(9, 10, 13, 32)) <> ''
            GROUP BY conversation_id, student
        ) first_user USING (conversation_id, student)
        LEFT JOIN messages m ON m.id = first_user.first_id
        WHERE c.title = ?
        """,
        (LEGACY_TITLE,),
    ).fetchall()
    conn.executemany(
        "UPDATE conversations SET title = ? WHERE conversation_id = ? AND title = ?",
        ((conversation_title(content or ""), cid, LEGACY_TITLE) for cid, content in rows),
    )


def _ensure_migrations(conn: sqlite3.Connection) -> None:
    """Safely upgrade legacy MissDesk SQLite databases without losing existing rows."""
    # Check if legacy visits table lacks 'id' or 'status' columns.
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(visits)").fetchall()}
    if cols and "status" not in cols:
        conn.executescript(
            """
            ALTER TABLE visits RENAME TO visits_legacy;
            CREATE TABLE visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slot TEXT NOT NULL,
                student TEXT NOT NULL,
                token TEXT UNIQUE,
                status TEXT NOT NULL DEFAULT 'confirmed',
                calendar_event_id TEXT,
                meet_link TEXT,
                email_status TEXT NOT NULL DEFAULT 'skipped',
                email_message_id TEXT,
                email_thread_id TEXT,
                notes TEXT,
                created_at REAL NOT NULL DEFAULT 0,
                updated_at REAL NOT NULL DEFAULT 0
            );
            INSERT INTO visits (slot, student, token, status, created_at, updated_at)
            SELECT slot, student, token, 'confirmed', strftime('%s','now'), strftime('%s','now')
            FROM visits_legacy;
            DROP TABLE visits_legacy;
            CREATE UNIQUE INDEX IF NOT EXISTS idx_visits_active_slot
                ON visits(slot) WHERE status = 'confirmed';
            """
        )

    offer_cols = {r["name"] for r in conn.execute("PRAGMA table_info(offers)").fetchall()}
    if offer_cols and "action_type" not in offer_cols:
        conn.execute("ALTER TABLE offers ADD COLUMN action_type TEXT NOT NULL DEFAULT 'book'")
        conn.execute("ALTER TABLE offers ADD COLUMN target_visit_id INTEGER")
        conn.execute("ALTER TABLE offers ADD COLUMN target_slot TEXT")
        conn.execute("ALTER TABLE offers ADD COLUMN email_thread_id TEXT")
        conn.execute("ALTER TABLE offers ADD COLUMN created_at REAL NOT NULL DEFAULT 0")
        conn.execute("ALTER TABLE offers ADD COLUMN status TEXT NOT NULL DEFAULT 'pending'")

    ctx_cols = {r["name"] for r in conn.execute("PRAGMA table_info(context)").fetchall()}
    if ctx_cols and "constraints_json" not in ctx_cols:
        conn.execute("ALTER TABLE context ADD COLUMN constraints_json TEXT NOT NULL DEFAULT '{}'")
        conn.execute("ALTER TABLE context ADD COLUMN updated_at REAL NOT NULL DEFAULT 0")

    msg_cols = {r["name"] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}
    if msg_cols and "conversation_id" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN conversation_id TEXT")
    if msg_cols and "metadata_json" not in msg_cols:
        conn.execute("ALTER TABLE messages ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'")

    # This migration runs after legacy message columns have been added.
    if conn.execute("PRAGMA user_version").fetchone()[0] == 0:
        backfill_conversation_titles(conn)
        conn.execute("PRAGMA user_version = 1")


def _seed_students(conn: sqlite3.Connection) -> None:
    now = time.time()
    for s in SEED_STUDENTS:
        conn.execute(
            """
            INSERT OR IGNORE INTO students
                (student_id, full_name, email, program, timezone, preferences_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                s["student_id"],
                s["full_name"],
                s["email"],
                s["program"],
                s["timezone"],
                json.dumps(s["preferences"]),
                now,
            ),
        )


def set_db_path(path: Path) -> None:
    global DB_PATH
    DB_PATH = Path(path)


def get_db_path() -> Path:
    return DB_PATH


@contextmanager
def connect(db_path: Optional[Path] = None):
    path = Path(db_path) if db_path else DB_PATH
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA_SQL)
        _ensure_migrations(conn)
        _seed_students(conn)
        conn.commit()
        with conn:
            yield conn
    finally:
        conn.close()


def format_slot_label(slot: str) -> str:
    return datetime.fromisoformat(slot).strftime("%a, %b %-d · %-I:%M %p")


def log_audit(
    conn: sqlite3.Connection,
    student: Optional[str],
    actor: str,
    event_type: str,
    decision: str,
    tool_name: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (timestamp, student, actor, event_type, tool_name, decision, details_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            time.time(),
            student,
            actor,
            event_type,
            tool_name,
            decision,
            json.dumps(details or {}),
        ),
    )


def get_student(conn: sqlite3.Connection, student_id: str) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM students WHERE student_id = ?", (student_id,)).fetchone()
    if not row:
        now = time.time()
        email = f"{student_id.lower()}.demo@example.com"
        conn.execute(
            """
            INSERT INTO students (student_id, full_name, email, program, timezone, preferences_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (student_id, student_id, email, "Graduate Admissions Applicant", config.CENTRAL_TZ_NAME, "{}", now),
        )
        row = conn.execute("SELECT * FROM students WHERE student_id = ?", (student_id,)).fetchone()
    data = dict(row)
    data["preferences"] = json.loads(data.pop("preferences_json") or "{}")
    return data


def get_student_context(conn: sqlite3.Connection, student_id: str) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM context WHERE student = ?", (student_id,)).fetchone()
    if not row:
        return {}
    constraints = json.loads(row["constraints_json"] or "{}")
    return {
        "day": row["day"],
        "period": row["period"],
        "constraints": constraints,
        "updated_at": row["updated_at"],
    }


def save_student_context(
    conn: sqlite3.Connection,
    student_id: str,
    day: Optional[str],
    period: Optional[str],
    constraints: Optional[Dict[str, Any]] = None,
) -> None:
    conn.execute(
        """
        INSERT INTO context (student, day, period, constraints_json, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(student) DO UPDATE SET
            day = excluded.day,
            period = excluded.period,
            constraints_json = excluded.constraints_json,
            updated_at = excluded.updated_at
        """,
        (student_id, day, period, json.dumps(constraints or {}), time.time()),
    )


def update_student_preferences(
    conn: sqlite3.Connection, student_id: str, updates: Dict[str, Any]
) -> Dict[str, Any]:
    student = get_student(conn, student_id)
    prefs = dict(student.get("preferences") or {})
    prefs.update({k: v for k, v in updates.items() if v is not None})
    conn.execute(
        "UPDATE students SET preferences_json = ?, updated_at = ? WHERE student_id = ?",
        (json.dumps(prefs), time.time(), student_id),
    )
    return prefs


def create_conversation(conn: sqlite3.Connection, student_id: str, title: str = EMPTY_TITLE) -> str:
    import secrets

    conv_id = f"MD-{datetime.now(config.CENTRAL).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"
    now = time.time()
    conn.execute(
        "INSERT INTO conversations (conversation_id, student, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
        (conv_id, student_id, title, now, now),
    )
    return conv_id


def get_or_create_active_conversation(conn: sqlite3.Connection, student_id: str) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM conversations WHERE student = ? ORDER BY updated_at DESC LIMIT 1",
        (student_id,),
    ).fetchone()
    if row:
        return dict(row)
    conv_id = create_conversation(conn, student_id)
    row = conn.execute("SELECT * FROM conversations WHERE conversation_id = ?", (conv_id,)).fetchone()
    return dict(row)


def get_conversation_by_id(conn: sqlite3.Connection, conversation_id: str) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM conversations WHERE conversation_id = ?",
        (conversation_id,),
    ).fetchone()
    return dict(row) if row else None


def list_student_conversations(conn: sqlite3.Connection, student_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM conversations WHERE student = ? ORDER BY updated_at DESC LIMIT ?",
        (student_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def append_message(
    conn: sqlite3.Connection,
    student_id: str,
    role: str,
    content: str,
    conversation_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> str:
    if not conversation_id:
        conv = get_or_create_active_conversation(conn, student_id)
        conversation_id = conv["conversation_id"]
    now = time.time()
    conn.execute(
        "INSERT INTO messages (conversation_id, student, role, content, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (conversation_id, student_id, role, content, json.dumps(metadata or {}), now),
    )
    title = conversation_title(content) if role == "user" else None
    conn.execute(
        """
        UPDATE conversations SET updated_at = ?,
            title = CASE WHEN title IN (?, ?) THEN COALESCE(?, title) ELSE title END
        WHERE conversation_id = ? AND student = ?
        """,
        (now, EMPTY_TITLE, LEGACY_TITLE, title, conversation_id, student_id),
    )
    return conversation_id


def get_recent_messages(
    conn: sqlite3.Connection, student_id: str, limit: int = 8, conversation_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    if conversation_id:
        rows = conn.execute(
            "SELECT id, conversation_id, role, content, metadata_json, created_at FROM messages "
            "WHERE student = ? AND conversation_id = ? ORDER BY id DESC LIMIT ?",
            (student_id, conversation_id, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, conversation_id, role, content, metadata_json, created_at FROM messages "
            "WHERE student = ? ORDER BY id DESC LIMIT ?",
            (student_id, limit),
        ).fetchall()
    out = []
    for r in reversed(rows):
        d = dict(r)
        d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
        out.append(d)
    return out


def get_full_conversation_messages(conn: sqlite3.Connection, conversation_id: str, student_id: str) -> List[Dict[str, Any]]:
    """Return the COMPLETE chronological conversation for PDF transcript export (not capped to LLM context window)."""
    rows = conn.execute(
        "SELECT id, conversation_id, role, content, metadata_json, created_at FROM messages "
        "WHERE conversation_id = ? AND student = ? ORDER BY id ASC",
        (conversation_id, student_id),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
        out.append(d)
    return out


def get_active_visits(conn: sqlite3.Connection, student_id: str) -> List[Dict[str, Any]]:
    now_iso = datetime.now(config.CENTRAL).strftime("%Y-%m-%dT%H:%M")
    rows = conn.execute(
        """
        SELECT id, slot, student, token, status, calendar_event_id, meet_link,
               email_status, email_message_id, email_thread_id, notes, created_at, updated_at
        FROM visits
        WHERE student = ? AND status = 'confirmed' AND slot >= ?
        ORDER BY slot ASC
        """,
        (student_id, now_iso),
    ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        d["label"] = format_slot_label(d["slot"])
        results.append(d)
    return results


def get_all_busy_slots(conn: sqlite3.Connection) -> set:
    rows = conn.execute("SELECT slot FROM visits WHERE status = 'confirmed'").fetchall()
    return {r["slot"] for r in rows}


def record_agent_run(
    conn: sqlite3.Connection,
    student: str,
    message: str,
    reply: str,
    termination_reason: str,
    iterations: int,
    total_tokens: int,
    latency_ms: float,
    trace: List[Dict[str, Any]],
    memory_used: Dict[str, Any],
    auth_decisions: List[Dict[str, Any]],
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    provider: str = "",
    model_name: str = "",
    estimated_cost_usd: Optional[float] = None,
) -> int:
    cost = (
        round(float(estimated_cost_usd), 6)
        if estimated_cost_usd is not None
        else round((total_tokens / 1000.0) * config.ESTIMATED_COST_PER_1K_TOKENS_USD, 6)
    )
    mem_copy = dict(memory_used or {})
    mem_copy["compute"] = {
        "prompt_tokens": int(prompt_tokens or 0),
        "completion_tokens": int(completion_tokens or 0),
        "total_tokens": int(total_tokens or (prompt_tokens + completion_tokens)),
        "provider": provider or "local_llama",
        "model_name": model_name or config.LLM_MODEL,
        "estimated_cost_usd": cost,
    }
    cur = conn.execute(
        """
        INSERT INTO agent_runs (
            timestamp, student, message, reply, termination_reason,
            iterations, total_tokens, latency_ms, estimated_cost_usd,
            trace_json, memory_used_json, auth_decisions_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            time.time(),
            student,
            message,
            reply,
            termination_reason,
            iterations,
            int(total_tokens or (prompt_tokens + completion_tokens)),
            round(latency_ms, 2),
            cost,
            json.dumps(trace),
            json.dumps(mem_copy),
            json.dumps(auth_decisions),
        ),
    )
    return int(cur.lastrowid)


def get_recent_agent_runs(conn: sqlite3.Connection, student: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
    if student:
        rows = conn.execute(
            "SELECT * FROM agent_runs WHERE student = ? ORDER BY id DESC LIMIT ?",
            (student, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM agent_runs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    runs = []
    for r in rows:
        d = dict(r)
        d["trace"] = json.loads(d.pop("trace_json") or "[]")
        d["memory_used"] = json.loads(d.pop("memory_used_json") or "{}")
        d["auth_decisions"] = json.loads(d.pop("auth_decisions_json") or "[]")
        runs.append(d)
    return runs


def save_eval_run(conn: sqlite3.Connection, suite: str, summary: Dict[str, Any], cases: List[Dict[str, Any]]) -> int:
    cur = conn.execute(
        "INSERT INTO eval_runs (timestamp, suite, summary_json, cases_json) VALUES (?, ?, ?, ?)",
        (time.time(), suite, json.dumps(summary), json.dumps(cases)),
    )
    return int(cur.lastrowid)


def get_latest_eval_runs(conn: sqlite3.Connection, limit: int = 10) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM eval_runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["summary"] = json.loads(d.pop("summary_json") or "{}")
        d["cases"] = json.loads(d.pop("cases_json") or "[]")
        out.append(d)
    return out
