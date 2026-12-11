PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    hand TEXT NOT NULL CHECK(hand IN ('Left','Right')),
    sample_count INTEGER NOT NULL CHECK(sample_count >= 3),
    created_at TEXT NOT NULL,
    consent_version TEXT NOT NULL,
    pipeline TEXT NOT NULL,
    template BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
    attempt_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    score REAL,
    threshold REAL NOT NULL,
    outcome TEXT NOT NULL,
    reason TEXT NOT NULL,
    duration_ms REAL NOT NULL CHECK(duration_ms >= 0)
);
CREATE INDEX IF NOT EXISTS attempts_time ON attempts(timestamp);
