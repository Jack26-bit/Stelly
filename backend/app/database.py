"""SQLite persistence. One file, no ORM, no login."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patient (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'en-IN',
    city TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS caregiver (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL,
    relation TEXT NOT NULL DEFAULT 'Daughter',
    phone TEXT NOT NULL DEFAULT '',
    ui_language TEXT NOT NULL DEFAULT 'en-IN',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS medicines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    time TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    taken_date TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    relation TEXT NOT NULL DEFAULT 'Family',
    phone TEXT NOT NULL DEFAULT '',
    aliases TEXT NOT NULL DEFAULT '',
    is_primary INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sensitive_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    keywords TEXT NOT NULL DEFAULT '',
    answers_json TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS rules (
    action TEXT PRIMARY KEY,
    mode TEXT NOT NULL CHECK (mode IN ('auto', 'approval', 'blocked'))
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    speaker TEXT NOT NULL,
    transcript TEXT NOT NULL DEFAULT '',
    reply TEXT NOT NULL DEFAULT '',
    action TEXT NOT NULL DEFAULT 'unclear',
    language TEXT NOT NULL DEFAULT 'en-IN',
    voice_label TEXT NOT NULL DEFAULT 'unverified',
    confidence REAL,
    voice_score REAL,
    status TEXT NOT NULL DEFAULT 'completed',
    meta_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS question_counts (
    question_key TEXT PRIMARY KEY,
    question TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 1,
    last_asked TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL,
    acknowledged INTEGER NOT NULL DEFAULT 0,
    meta_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS voice_profiles (
    speaker TEXT PRIMARY KEY,
    embedding_json TEXT NOT NULL,
    sample_count INTEGER NOT NULL,
    source TEXT NOT NULL DEFAULT 'enrollment',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS voice_matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    speaker TEXT NOT NULL,
    score REAL NOT NULL,
    label TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'interaction'
);

CREATE TABLE IF NOT EXISTS pending_confirmations (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    intent TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    question TEXT NOT NULL,
    language TEXT NOT NULL,
    transcript TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    attempts INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending'
);

CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_name TEXT NOT NULL,
    contact_phone TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'simulated',
    created_at TEXT NOT NULL,
    interaction_id INTEGER
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    remind_at TEXT,
    status TEXT NOT NULL DEFAULT 'scheduled',
    created_at TEXT NOT NULL,
    interaction_id INTEGER
);

CREATE INDEX IF NOT EXISTS idx_interactions_created ON interactions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_created ON alerts(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_voice_matches_created ON voice_matches(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_question_counts_count ON question_counts(count DESC);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")
        return conn

    @contextmanager
    def connection(self):
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(SCHEMA)

    def query(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [dict(row) for row in rows]

    def query_one(self, sql: str, params: Iterable[Any] = ()) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(sql, tuple(params)).fetchone()
        return dict(row) if row else None

    def execute(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self.connection() as conn:
            cursor = conn.execute(sql, tuple(params))
            return int(cursor.lastrowid or 0)

    def execute_many(self, sql: str, rows: Iterable[Iterable[Any]]) -> None:
        with self.connection() as conn:
            conn.executemany(sql, [tuple(row) for row in rows])

    def scalar(self, sql: str, params: Iterable[Any] = (), default: Any = None) -> Any:
        with self.connect() as conn:
            row = conn.execute(sql, tuple(params)).fetchone()
        if row is None:
            return default
        value = row[0]
        return default if value is None else value

    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self.query_one("SELECT value FROM settings WHERE key = ?", (key,))
        return row["value"] if row else default

    def set_setting(self, key: str, value: Any) -> None:
        self.execute(
            """INSERT INTO settings(key, value) VALUES(?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (key, str(value)),
        )

    def get_meta(self, key: str, default: Any = None) -> Any:
        row = self.query_one("SELECT value FROM meta WHERE key = ?", (key,))
        return row["value"] if row else default

    def set_meta(self, key: str, value: Any) -> None:
        self.execute(
            """INSERT INTO meta(key, value) VALUES(?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (key, str(value)),
        )
