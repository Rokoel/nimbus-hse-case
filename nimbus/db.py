"""SQLite schema and connection helpers."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = "3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS import_batch(
  batch_id INTEGER PRIMARY KEY,
  file TEXT NOT NULL, sha256 TEXT NOT NULL, imported_at TEXT NOT NULL,
  rows_read INTEGER, rows_loaded INTEGER, rows_quarantined INTEGER,
  rows_duplicate INTEGER, rows_repaired INTEGER, cutoff TEXT,
  source TEXT,
  coverage_start TEXT, coverage_end TEXT,   -- the period the export declares it covers [start, end)
  coverage_declared_by TEXT,
  UNIQUE(file, sha256)
);

CREATE TABLE IF NOT EXISTS record(
  record_id TEXT PRIMARY KEY,
  source TEXT NOT NULL CHECK(source IN ('review','chat')),
  ts TEXT NOT NULL, day TEXT NOT NULL, week TEXT NOT NULL,
  text TEXT NOT NULL,            -- display/matching text (HTML entities and <br> decoded)
  text_raw TEXT NOT NULL,        -- exactly as exported
  rating INTEGER, store TEXT, platform TEXT, channel TEXT,
  app_version TEXT, release_id TEXT, version_status TEXT,
  category_l1 TEXT, category_l2 TEXT, helpful_votes INTEGER,
  issues TEXT, batch_id INTEGER
);
CREATE INDEX IF NOT EXISTS record_source_week ON record(source, week);

CREATE TABLE IF NOT EXISTS quarantine(
  batch_id INTEGER, source TEXT, record_id TEXT, reason TEXT, raw TEXT
);

CREATE TABLE IF NOT EXISTS release(
  release_id TEXT PRIMARY KEY, version TEXT, date TEXT, type TEXT, notes TEXT
);
CREATE TABLE IF NOT EXISTS team(team TEXT PRIMARY KEY, owns TEXT);
CREATE TABLE IF NOT EXISTS support_daily(date TEXT, category_l1 TEXT, category_l2 TEXT, chats INTEGER);
CREATE TABLE IF NOT EXISTS rating_daily(date TEXT, store TEXT, ratings_count INTEGER, avg_rating REAL);

-- Automatic output (rules or model). Preserved unchanged for evaluation.
CREATE TABLE IF NOT EXISTS assignment(
  record_id TEXT NOT NULL, topic TEXT NOT NULL, rule_id TEXT NOT NULL,
  span_start INTEGER, span_end INTEGER, matched TEXT, taxonomy_version TEXT,
  score REAL, threshold REAL, model TEXT,   -- model only: decision score, applied threshold, model version
  features TEXT,                 -- model only: JSON list of the positively weighted features that contributed most
  PRIMARY KEY(record_id, topic)
);
CREATE TABLE IF NOT EXISTS record_status(
  record_id TEXT PRIMARY KEY,
  status TEXT NOT NULL,          -- topic | empty | no_issue | vague | near_miss | other_issue
  near_miss TEXT                 -- topics with partial evidence (comma list), also when another topic is supported
);

-- Analyst corrections. They change the next snapshot, never the automatic assignment.
CREATE TABLE IF NOT EXISTS correction(
  correction_id INTEGER PRIMARY KEY,
  record_id TEXT NOT NULL, topic TEXT NOT NULL,
  action TEXT NOT NULL CHECK(action IN ('add','remove')),
  reason TEXT NOT NULL, analyst TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS snapshot(
  snapshot_id INTEGER PRIMARY KEY,
  week TEXT NOT NULL, edition INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('published','held')),
  created_at TEXT NOT NULL, cutoff TEXT NOT NULL,
  taxonomy_version TEXT, code_version TEXT, data_sha256 TEXT,
  checks TEXT NOT NULL,          -- JSON list of {name, ok, detail}
  note TEXT,
  feeds TEXT,                    -- JSON per source: file, sha256, imported_at, declared coverage, eligible
  UNIQUE(week, edition)
);
-- A frozen edition carries its own evidence, so a later import or rules change cannot alter it.
CREATE TABLE IF NOT EXISTS snapshot_member(
  snapshot_id INTEGER NOT NULL, record_id TEXT NOT NULL, source TEXT NOT NULL,
  status TEXT,                   -- automatic status at freeze time
  near_miss TEXT,                -- topics with partial evidence at freeze time
  final_status TEXT,             -- 'topic' or the residual after corrections; every member has exactly one
  record_json TEXT,              -- the record as shown at freeze time (text and metadata)
  PRIMARY KEY(snapshot_id, record_id)
);
CREATE TABLE IF NOT EXISTS snapshot_assignment(
  snapshot_id INTEGER NOT NULL, record_id TEXT NOT NULL, topic TEXT NOT NULL,
  origin TEXT NOT NULL,          -- rule | model | analyst
  rule_id TEXT,
  span_start INTEGER, span_end INTEGER, matched TEXT, taxonomy_version TEXT,
  score REAL, threshold REAL, model TEXT, features TEXT,
  PRIMARY KEY(snapshot_id, record_id, topic)
);
CREATE TABLE IF NOT EXISTS snapshot_count(
  snapshot_id INTEGER NOT NULL, source TEXT NOT NULL, topic TEXT NOT NULL,
  n INTEGER NOT NULL, denom INTEGER NOT NULL, eligible INTEGER NOT NULL,
  ci_low REAL, ci_high REAL, est_volume REAL,
  PRIMARY KEY(snapshot_id, source, topic)
);

CREATE TABLE IF NOT EXISTS decision(
  decision_id INTEGER PRIMARY KEY,
  snapshot_id INTEGER NOT NULL, week TEXT NOT NULL, edition INTEGER NOT NULL,
  source TEXT NOT NULL, topic TEXT NOT NULL,
  decision TEXT NOT NULL CHECK(decision IN ('act','investigate','defer')),
  reason TEXT NOT NULL, lead TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_item(
  snapshot_id INTEGER NOT NULL, record_id TEXT NOT NULL, stratum TEXT NOT NULL,
  PRIMARY KEY(snapshot_id, record_id)
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    # Create the schema only when it is missing: running the DDL script on every page request
    # takes a write lock and makes simultaneous readers wait.
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='audit_item'").fetchone():
        # A brand-new file: create the current schema. Older files are upgraded by build.ensure_db.
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
    return conn


def get_meta(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (key, value))
