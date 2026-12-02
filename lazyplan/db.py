"""Conexión y esquema de la base SQLite de LazyPlan."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from lazyplan import config

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    stack       TEXT NOT NULL DEFAULT '[]',
    status      TEXT NOT NULL DEFAULT 'cruda',
    links       TEXT NOT NULL DEFAULT '[]',
    github_url  TEXT NOT NULL DEFAULT '',
    folder_path TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_projects_created
    ON projects (created_at DESC);
"""


@contextmanager
def connect(db_path: Path | None = None):
    """Abre una conexión, la confirma o revierte, y la cierra."""
    path = db_path or config.db_file()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Crea el esquema si no existe y aplica la versión actual."""
    with connect(db_path) as conn:
        conn.executescript(_SCHEMA)
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        if current < SCHEMA_VERSION:
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def backup_db(destination: Path) -> None:
    """Copia consistente de la base usando la API de backup de SQLite.

    No copia el archivo a mano: con WAL eso puede dejar una copia
    inconsistente. Si la base todavía no existe, no hace nada.
    """
    source = config.db_file()
    if not source.exists():
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(source)
    try:
        dst = sqlite3.connect(destination)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()

