"""Conexión, esquema, backups y restauración de la base SQLite."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from lazyplan import config

SCHEMA_VERSION = 2

BACKUP_PREFIX = "lazyplan-"
BACKUP_SUFFIX = ".db"
DEFAULT_BACKUP_KEEP = 7
BACKUP_INTERVAL_HOURS = 24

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

# Cada entrada es la migración que lleva el esquema a esa versión.
_MIGRATIONS: dict[int, tuple[str, ...]] = {
    2: (
        "ALTER TABLE projects ADD COLUMN tags TEXT NOT NULL DEFAULT '[]'",
        "ALTER TABLE projects ADD COLUMN priority TEXT NOT NULL DEFAULT 'ninguna'",
        "ALTER TABLE projects ADD COLUMN next_action TEXT NOT NULL DEFAULT ''",
    ),
}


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


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """Lleva la base de su versión actual a ``SCHEMA_VERSION`` paso a paso."""
    current = conn.execute("PRAGMA user_version").fetchone()[0]

    if current == 0:
        # La tabla base (_SCHEMA) corresponde a la versión 1. Una base nueva
        # (o una anterior a que existiera user_version) arranca allí.
        current = 1
        conn.execute("PRAGMA user_version = 1")

    if current > SCHEMA_VERSION:
        raise RuntimeError(
            f"La base usa el esquema v{current}, más nuevo que esta versión "
            f"de LazyPlan (v{SCHEMA_VERSION}). Actualizá LazyPlan."
        )

    while current < SCHEMA_VERSION:
        current += 1
        statements = _MIGRATIONS.get(current)
        if statements is None:
            raise RuntimeError(
                f"Falta la migración del esquema hacia la versión {current}."
            )
        for statement in statements:
            conn.execute(statement)
        conn.execute(f"PRAGMA user_version = {current}")


def _backup_before_migration(path: Path, current_version: int) -> Path | None:
    """Respalda la base antes de aplicar una migración de esquema."""
    destination = (
        path.parent
        / "backups"
        / f"pre-migration-v{current_version}-{_backup_timestamp()}.db"
    )
    backup_db(destination, source=path)
    return destination if destination.exists() else None


def init_db(db_path: Path | None = None) -> None:
    """Crea el esquema si no existe y aplica las migraciones pendientes."""
    path = Path(db_path) if db_path is not None else config.db_file()
    if path.exists() and path.stat().st_size > 0:
        current = schema_version(path)
        if current is not None and current < SCHEMA_VERSION:
            _backup_before_migration(path, current)

    with connect(db_path) as conn:
        conn.executescript(_SCHEMA)
        _apply_migrations(conn)


def backup_db(destination: Path, source: Path | None = None) -> None:
    """Copia consistente de la base usando la API de backup de SQLite.

    No copia el archivo a mano: con WAL eso puede dejar una copia
    inconsistente. Si la base todavía no existe, no hace nada.
    """
    source_path = Path(source) if source is not None else config.db_file()
    destination = Path(destination)
    if not source_path.exists():
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(source_path)
    try:
        dst = sqlite3.connect(destination)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def _backup_timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def list_backups(destination_dir: Path | None = None) -> list[Path]:
    """Devuelve los backups automáticos, del más viejo al más nuevo."""
    directory = Path(destination_dir) if destination_dir is not None else config.backups_dir()
    if not directory.exists():
        return []
    return sorted(
        path
        for path in directory.glob(f"{BACKUP_PREFIX}*{BACKUP_SUFFIX}")
        if path.is_file()
    )


def latest_backup(destination_dir: Path | None = None) -> Path | None:
    """Devuelve el backup automático más reciente, o None."""
    backups = list_backups(destination_dir)
    return backups[-1] if backups else None


def _prune_backups(destination_dir: Path, keep: int) -> None:
    if keep < 1:
        return
    backups = list_backups(destination_dir)
    for old in backups[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass


def create_backup(
    destination_dir: Path | None = None,
    *,
    source: Path | None = None,
    keep: int = DEFAULT_BACKUP_KEEP,
) -> Path | None:
    """Crea un backup con nombre único y rota los anteriores.

    Devuelve la ruta creada, o None si la base todavía no existe.
    """
    source_path = Path(source) if source is not None else config.db_file()
    if not source_path.exists():
        return None

    directory = Path(destination_dir) if destination_dir is not None else config.backups_dir()
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{BACKUP_PREFIX}{_backup_timestamp()}{BACKUP_SUFFIX}"
    backup_db(destination, source=source_path)
    _prune_backups(directory, keep)
    return destination


def maybe_auto_backup(
    interval_hours: float = BACKUP_INTERVAL_HOURS,
    destination_dir: Path | None = None,
) -> Path | None:
    """Crea un backup automático si pasó el intervalo configurado."""
    source_path = config.db_file()
    if not source_path.exists():
        return None

    backups = list_backups(destination_dir)
    if backups:
        newest = backups[-1]
        try:
            age_hours = (datetime.now().timestamp() - newest.stat().st_mtime) / 3600
        except OSError:
            age_hours = interval_hours
        if age_hours < interval_hours:
            return None

    return create_backup(destination_dir, source=source_path)


def integrity_status(db_path: Path | None = None) -> tuple[bool, str]:
    """Ejecuta PRAGMA integrity_check sobre una base existente."""
    path = Path(db_path) if db_path is not None else config.db_file()
    if not path.exists():
        return True, "la base todavía no existe"
    try:
        conn = sqlite3.connect(path)
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return False, str(exc)
    detail = str(row[0]) if row else "sin resultado"
    return detail == "ok", detail


def schema_version(db_path: Path | None = None) -> int | None:
    """Lee PRAGMA user_version en modo solo-lectura."""
    path = Path(db_path) if db_path is not None else config.db_file()
    if not path.exists():
        return None
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
        try:
            return int(conn.execute("PRAGMA user_version").fetchone()[0])
        finally:
            conn.close()
    except (sqlite3.Error, TypeError, ValueError):
        return None


def _validate_backup(backup_path: Path) -> None:
    """Verifica que el archivo sea un SQLite sano con la tabla projects."""
    try:
        conn = sqlite3.connect(backup_path)
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            if not row or str(row[0]) != "ok":
                raise sqlite3.DatabaseError(
                    f"El backup no pasó la verificación de integridad: {row[0] if row else 'sin resultado'}"
                )
            conn.execute("SELECT 1 FROM projects LIMIT 1").fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise sqlite3.DatabaseError(f"Backup inválido: {exc}") from exc


def restore_db(
    backup_path: Path,
    db_path: Path | None = None,
    *,
    pre_restore_backup: bool = True,
) -> Path | None:
    """Restaura un backup sobre la base activa.

    Antes de reemplazar la base actual crea un backup explícito
    ``pre-restore-*.db`` para poder deshacer. Devuelve la ruta de ese
    backup previo, o None si no había base.
    """
    source = Path(backup_path).expanduser()
    if not source.exists():
        raise FileNotFoundError(f"No existe el backup: {source}")
    if not source.is_file():
        raise ValueError(f"El backup no es un archivo: {source}")

    destination = Path(db_path) if db_path is not None else config.db_file()
    if source.resolve() == destination.resolve():
        raise ValueError("El backup elegido es la misma base activa.")

    _validate_backup(source)

    pre_backup = None
    if pre_restore_backup and destination.exists():
        directory = config.backups_dir()
        directory.mkdir(parents=True, exist_ok=True)
        pre_backup = directory / f"pre-restore-{_backup_timestamp()}.db"
        backup_db(pre_backup, source=destination)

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

    return pre_backup
