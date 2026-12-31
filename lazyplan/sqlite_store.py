"""Implementación SQLite de la persistencia de proyectos."""

import json
import sqlite3
from pathlib import Path

from lazyplan import config, db
from lazyplan.models import Priority, Project, Status

_COLUMNS = (
    "id, title, description, stack, status, links, "
    "github_url, folder_path, tags, priority, next_action, "
    "created_at, updated_at"
)

_INSERT = f"""
INSERT INTO projects ({_COLUMNS})
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
    title       = excluded.title,
    description = excluded.description,
    stack       = excluded.stack,
    status      = excluded.status,
    links       = excluded.links,
    github_url  = excluded.github_url,
    folder_path = excluded.folder_path,
    tags        = excluded.tags,
    priority    = excluded.priority,
    next_action = excluded.next_action,
    updated_at  = excluded.updated_at
"""


def _to_params(project: Project) -> tuple:
    return (
        project.id,
        project.title,
        project.description,
        json.dumps(project.stack),
        project.status.value,
        json.dumps(project.links),
        project.github_url,
        project.folder_path,
        json.dumps(project.tags),
        project.priority.value,
        project.next_action,
        project.created_at,
        project.updated_at,
    )


def _from_row(row: sqlite3.Row) -> Project:
    try:
        status = Status(row["status"])
    except ValueError:
        status = Status.CRUDA

    try:
        priority = Priority(row["priority"])
    except ValueError:
        priority = Priority.NINGUNA

    return Project(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        stack=json.loads(row["stack"] or "[]"),
        status=status,
        links=json.loads(row["links"] or "[]"),
        github_url=row["github_url"],
        folder_path=row["folder_path"],
        tags=json.loads(row["tags"] or "[]"),
        priority=priority,
        next_action=row["next_action"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def load_projects() -> list[Project]:
    """Devuelve todos los proyectos, del más nuevo al más viejo."""
    db.init_db()
    with db.connect() as conn:
        rows = conn.execute(
            f"SELECT {_COLUMNS} FROM projects "
            "ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
    return [_from_row(row) for row in rows]


def get_project(project_id: str) -> Project | None:
    """Devuelve un proyecto por su ID, o None si no existe."""
    db.init_db()
    with db.connect() as conn:
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM projects WHERE id = ?",
            (project_id,),
        ).fetchone()
    return _from_row(row) if row else None


def save_project(project: Project) -> None:
    """Inserta o actualiza un proyecto (upsert por ID)."""
    db.init_db()
    with db.connect() as conn:
        conn.execute(_INSERT, _to_params(project))


def delete_project(project_id: str) -> None:
    """Elimina un proyecto por su ID."""
    db.init_db()
    with db.connect() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))


def import_projects(projects: list[Project], *, replace: bool = False) -> int:
    """Importa una lista de proyectos, opcionalmente reemplazando los actuales."""
    db.init_db()
    with db.connect() as conn:
        if replace:
            conn.execute("DELETE FROM projects")
        conn.executemany(_INSERT, [_to_params(p) for p in projects])
    return len(projects)


def _db_has_projects(db_path: Path) -> bool | None:
    """Lee la base en modo solo-lectura.

    Devuelve True/False si pudo consultar, o None si la base existe pero
    todavía no tiene la tabla (o no se puede leer).
    """
    uri = db_path.resolve().as_uri() + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
        try:
            row = conn.execute("SELECT 1 FROM projects LIMIT 1").fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return None
    return row is not None


def needs_migration() -> bool:
    """True si hay un projects.json con datos y la base está vacía.

    No crea ni modifica la base: se puede usar desde comandos de solo lectura.
    """
    if not config.legacy_json_file().exists():
        return False

    db_path = config.db_file()
    if not db_path.exists():
        return True

    has_projects = _db_has_projects(db_path)
    return has_projects is None or has_projects is False
