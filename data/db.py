"""
SQLite database — schema, initialisation, and data retention.
DB lives at ~/.claude/pulse/pulse.db (co-located with Claude config).
"""
import hashlib
import logging
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from config.settings import DB_PATH, RETAIN_ITEMS_DAYS, RETAIN_DIGESTS_DAYS

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source          TEXT NOT NULL,
    source_item_id  TEXT,
    title           TEXT NOT NULL,
    url             TEXT,
    content_text    TEXT,
    published_at    TEXT,
    ingested_at     TEXT NOT NULL,
    content_hash    TEXT NOT NULL,
    category        TEXT,
    relevance_score REAL DEFAULT 0.0,
    trending        INTEGER DEFAULT 0,
    trend_sources   TEXT,
    UNIQUE(content_hash)
);

CREATE TABLE IF NOT EXISTS recommendations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id         INTEGER REFERENCES items(id),
    category        TEXT NOT NULL,
    summary         TEXT NOT NULL,
    change_type     TEXT NOT NULL,
    proposal_text   TEXT,
    target_file     TEXT,
    status          TEXT DEFAULT 'pending',
    created_at      TEXT NOT NULL,
    actioned_at     TEXT
);

CREATE TABLE IF NOT EXISTS config_snapshots (
    id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_date            TEXT NOT NULL,
    settings_json            TEXT,
    global_claude_md         TEXT,
    installed_claude_version TEXT,
    latest_npm_version       TEXT
);

CREATE TABLE IF NOT EXISTS digests (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date            TEXT NOT NULL UNIQUE,
    pdf_path            TEXT,
    item_count          INTEGER DEFAULT 0,
    actionable_count    INTEGER DEFAULT 0,
    recommendation_count INTEGER DEFAULT 0,
    sent_at             TEXT
);
"""

# Migration: add columns to existing DBs that pre-date schema additions
MIGRATIONS = [
    "ALTER TABLE items ADD COLUMN trending INTEGER DEFAULT 0",
    "ALTER TABLE items ADD COLUMN trend_sources TEXT",
    "ALTER TABLE digests ADD COLUMN recommendation_count INTEGER DEFAULT 0",
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    # Apply migrations gracefully (ignore if column already exists)
    for sql in MIGRATIONS:
        try:
            conn.execute(sql)
            conn.commit()
        except sqlite3.OperationalError:
            pass
    conn.close()
    logger.info("Database initialised at %s", DB_PATH)


def make_content_hash(source: str, item_id: str, title: str) -> str:
    raw = f"{source}|{item_id}|{title}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def upsert_item(
    source: str,
    source_item_id: str,
    title: str,
    url: str,
    content_text: str,
    published_at: str,
    category: str,
    relevance_score: float,
) -> bool:
    """Insert item if not already seen. Returns True if new, False if duplicate."""
    content_hash = make_content_hash(source, source_item_id, title)
    conn = get_connection()
    try:
        conn.execute(
            """INSERT OR IGNORE INTO items
               (source, source_item_id, title, url, content_text, published_at,
                ingested_at, content_hash, category, relevance_score)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (source, source_item_id, title, url, content_text, published_at,
             datetime.now().isoformat(), content_hash, category, relevance_score),
        )
        inserted = conn.total_changes > 0
        conn.commit()
        return inserted
    finally:
        conn.close()


def mark_trending(item_id: int, trend_sources: str):
    conn = get_connection()
    conn.execute(
        "UPDATE items SET trending=1, trend_sources=? WHERE id=?",
        (trend_sources, item_id),
    )
    conn.commit()
    conn.close()


def get_recent_items(hours: int = 48, min_relevance: float = 0.0) -> list[dict]:
    since = (datetime.now() - timedelta(hours=hours)).isoformat()
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM items
           WHERE ingested_at >= ? AND relevance_score >= ?
           ORDER BY relevance_score DESC, ingested_at DESC""",
        (since, min_relevance),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_trending_items(hours: int = 24) -> list[dict]:
    since = (datetime.now() - timedelta(hours=hours)).isoformat()
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM items
           WHERE ingested_at >= ? AND trending=1
           ORDER BY relevance_score DESC""",
        (since,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Recommendations ───────────────────────────────────────────────────────────

def insert_recommendation(
    item_id: int,
    category: str,
    summary: str,
    change_type: str,
    proposal_text: str,
    target_file: str,
) -> int:
    """Insert a new pending recommendation. Returns inserted row id."""
    conn = get_connection()
    cur = conn.execute(
        """INSERT INTO recommendations
           (item_id, category, summary, change_type, proposal_text, target_file,
            status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)""",
        (item_id, category, summary, change_type, proposal_text, target_file,
         datetime.now().isoformat()),
    )
    rec_id = cur.lastrowid
    conn.commit()
    conn.close()
    return rec_id


def get_pending_recommendations() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT r.*, i.title as item_title, i.url as item_url, i.source as item_source
           FROM recommendations r
           LEFT JOIN items i ON r.item_id = i.id
           WHERE r.status = 'pending'
           ORDER BY r.created_at DESC""",
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_recommendations(limit: int = 50) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT r.*, i.title as item_title, i.url as item_url, i.source as item_source
           FROM recommendations r
           LEFT JOIN items i ON r.item_id = i.id
           ORDER BY r.created_at DESC LIMIT ?""",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_recommendation_status(rec_id: int, status: str):
    conn = get_connection()
    conn.execute(
        "UPDATE recommendations SET status=?, actioned_at=? WHERE id=?",
        (status, datetime.now().isoformat(), rec_id),
    )
    conn.commit()
    conn.close()


def get_recommendation(rec_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        """SELECT r.*, i.title as item_title, i.url as item_url
           FROM recommendations r
           LEFT JOIN items i ON r.item_id = i.id
           WHERE r.id = ?""",
        (rec_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# ── Config snapshots ──────────────────────────────────────────────────────────

def save_config_snapshot(
    settings_json: str,
    global_claude_md: str,
    installed_version: str,
    latest_npm_version: str,
):
    conn = get_connection()
    conn.execute(
        """INSERT INTO config_snapshots
           (snapshot_date, settings_json, global_claude_md,
            installed_claude_version, latest_npm_version)
           VALUES (?, ?, ?, ?, ?)""",
        (datetime.now().date().isoformat(), settings_json, global_claude_md,
         installed_version, latest_npm_version),
    )
    conn.commit()
    conn.close()


def get_latest_config_snapshot() -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM config_snapshots ORDER BY snapshot_date DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# ── Digest recording + purge ──────────────────────────────────────────────────

def record_digest(
    run_date: str,
    pdf_path: str,
    item_count: int,
    actionable_count: int,
    recommendation_count: int = 0,
):
    conn = get_connection()
    conn.execute(
        """INSERT OR REPLACE INTO digests
           (run_date, pdf_path, item_count, actionable_count, recommendation_count, sent_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (run_date, pdf_path, item_count, actionable_count, recommendation_count,
         datetime.now().isoformat()),
    )
    conn.commit()
    conn.close()


def purge_old_data():
    cutoff_items   = (datetime.now() - timedelta(days=RETAIN_ITEMS_DAYS)).isoformat()
    cutoff_digests = (datetime.now() - timedelta(days=RETAIN_DIGESTS_DAYS)).isoformat()
    conn = get_connection()
    r1 = conn.execute("DELETE FROM items WHERE ingested_at < ?", (cutoff_items,))
    r2 = conn.execute("DELETE FROM digests WHERE run_date < ?", (cutoff_digests,))
    conn.commit()
    conn.close()
    logger.info("Purge complete — items: %d, digests: %d", r1.rowcount, r2.rowcount)


def get_status() -> dict:
    conn = get_connection()
    item_count    = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    digest_count  = conn.execute("SELECT COUNT(*) FROM digests").fetchone()[0]
    pending_recs  = conn.execute("SELECT COUNT(*) FROM recommendations WHERE status='pending'").fetchone()[0]
    last_digest   = conn.execute("SELECT run_date FROM digests ORDER BY run_date DESC LIMIT 1").fetchone()
    conn.close()
    return {
        "total_items":       item_count,
        "total_digests":     digest_count,
        "pending_recommendations": pending_recs,
        "last_digest":       last_digest[0] if last_digest else "never",
        "db_path":           str(DB_PATH),
    }
