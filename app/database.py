"""Penyimpanan antrean; setiap thread membuka koneksinya sendiri."""
import sqlite3
from contextlib import closing
from pathlib import Path


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    return db


def initialize(path: Path) -> None:
    with closing(connect(path)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS template_versions (
            id TEXT PRIMARY KEY, config_json TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, source_path TEXT NOT NULL, path_key TEXT NOT NULL,
            source_size INTEGER, source_mtime_ns INTEGER,
            template_version TEXT REFERENCES template_versions(id), copies INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL, original_path TEXT, output_path TEXT, error_message TEXT,
            output_dir_snapshot TEXT,
            output_sha256 TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE UNIQUE INDEX IF NOT EXISTS jobs_identity ON jobs(path_key, source_size, source_mtime_ns)
          WHERE source_size IS NOT NULL AND source_mtime_ns IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS jobs_pending_path ON jobs(path_key)
          WHERE status IN ('DETECTED', 'VALIDATING');
        CREATE TABLE IF NOT EXISTS ignored_files (
            path_key TEXT NOT NULL, source_size INTEGER NOT NULL, source_mtime_ns INTEGER NOT NULL,
            PRIMARY KEY(path_key, source_size, source_mtime_ns)
        );
        CREATE TABLE IF NOT EXISTS print_attempts (
            id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id), copy_number INTEGER NOT NULL,
            status TEXT NOT NULL, destination TEXT, details TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        columns = {row['name'] for row in db.execute('PRAGMA table_info(jobs)')}
        if 'output_dir_snapshot' not in columns:
            db.execute('ALTER TABLE jobs ADD COLUMN output_dir_snapshot TEXT')
            db.commit()
        if 'output_sha256' not in columns:
            db.execute('ALTER TABLE jobs ADD COLUMN output_sha256 TEXT')
            db.commit()
        attempt_columns = {row['name'] for row in db.execute('PRAGMA table_info(print_attempts)')}
        if 'staging_path' not in attempt_columns:
            db.execute('ALTER TABLE print_attempts ADD COLUMN staging_path TEXT')
            db.commit()


def get_setting(db: sqlite3.Connection, key: str, default: str = "") -> str:
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def set_setting(db: sqlite3.Connection, key: str, value: str) -> None:
    db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
