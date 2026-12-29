from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from typing import Iterator

from app.core.config import settings

_db_lock = threading.Lock()


def _create_connection() -> sqlite3.Connection:
    settings.ensure_directories()
    conn = sqlite3.connect(str(settings.db_path), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    conn = _create_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with _db_lock:
        with get_connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    script TEXT NOT NULL,
                    duration INTEGER NOT NULL DEFAULT 60,
                    style TEXT NOT NULL DEFAULT 'cinematic',
                    voice TEXT NOT NULL DEFAULT 'rahasya-deep',
                    aspect_ratio TEXT NOT NULL DEFAULT '16:9',
                    language TEXT NOT NULL DEFAULT 'te',
                    status TEXT NOT NULL DEFAULT 'draft',
                    progress INTEGER NOT NULL DEFAULT 0,
                    stage TEXT NOT NULL DEFAULT 'idle',
                    error_message TEXT,
                    video_url TEXT,
                    audio_url TEXT,
                    thumbnail_url TEXT,
                    captions_srt TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scenes (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    scene_index INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    narration TEXT NOT NULL,
                    visual_prompt TEXT NOT NULL,
                    camera_motion TEXT NOT NULL DEFAULT 'slow-zoom-in',
                    mood TEXT NOT NULL DEFAULT 'mystery',
                    duration REAL NOT NULL DEFAULT 10.0,
                    image_url TEXT,
                    audio_url TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_scenes_project_index
                    ON scenes(project_id, scene_index);

                CREATE TABLE IF NOT EXISTS generation_jobs (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress INTEGER NOT NULL DEFAULT 0,
                    stage TEXT NOT NULL DEFAULT 'queued',
                    log TEXT NOT NULL DEFAULT '',
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_project_started
                    ON generation_jobs(project_id, started_at DESC);
                """
            )


def check_db_health() -> bool:
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
        return True
    except sqlite3.Error:
        return False
