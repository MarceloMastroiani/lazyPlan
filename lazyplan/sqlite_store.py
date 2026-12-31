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


def _db_project_ids(db_path: Path) -> set[str] | None:
    """Lee los IDs de la base en modo solo-lectura.

    Devuelve el conjunto de IDs si pudo consultar la tabla, o None si la base
    todavía no tiene la tabla o no se puede leer.
    """
    uri = db_path.resolve().as_uri() + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
        try:
            rows = conn.execute("SELECT id FROM projects").fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return None
    return {str(row[0]) for row in rows}


def _legacy_json_status() -> tuple[set[str] | None, bool] | None:
    """Devuelve (IDs del JSON, es_válido) o None si el archivo no existe.

    Un JSON vacío devuelve un conjunto vacío válido. Un JSON con elementos
    sin ID no permite verificar si ya fue importado y se considera pendiente.
    """
    path = config.legacy_json_file()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, False
    if not isinstance(data, list):
        return None, False
    if not data:
        return set(), True

    ids: set[str] = set()
    for item in data:
        if not isinstance(item, dict) or not item.get("id"):
            return None, False
        ids.add(str(item["id"]))
    return ids, True


def needs_migration() -> bool:
    """True si hay un projects.json con datos que podrían no estar en SQLite.

    No crea ni modifica la base: se puede usar desde comandos de solo lectura.
    Si la base todavía no tiene proyectos, cualquier projects.json existente
    cuenta como pendiente. Si la base ya tiene datos, solo se considera
    pendiente cuando el JSON no se puede verificar o contiene IDs que no están
    en la base (por ejemplo, una migración parcial o un JSON residual distinto).
    """
    status = _legacy_json_status()
    if status is None:
        return False

    legacy_ids, valid = status
    db_path = config.db_file()
    if not db_path.exists():
        return True

    db_ids = _db_project_ids(db_path)
    if db_ids is None or not db_ids:
        return True

    if not valid or legacy_ids is None:
        return True
    return any(project_id not in db_ids for project_id in legacy_ids)
