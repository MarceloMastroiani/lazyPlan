"""Papelera local de carpetas: manifiesto, restauración y borrado definitivo."""

import json
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from lazyplan import config

TRASH_DIR_NAME = ".lazyplan-trash"
MANIFEST_VERSION = 1


class TrashError(Exception):
    """Error al leer o escribir el manifiesto de la papelera."""


@dataclass
class TrashEntry:
    id: str
    project_id: str
    project_title: str
    original_path: str
    trash_path: str
    deleted_at: str

    @property
    def exists(self) -> bool:
        return Path(self.trash_path).expanduser().is_dir()

    @property
    def folder_name(self) -> str:
        return Path(self.original_path).name or self.project_title or self.id

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "project_title": self.project_title,
            "original_path": self.original_path,
            "trash_path": self.trash_path,
            "deleted_at": self.deleted_at,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "TrashEntry":
        if not isinstance(raw, dict):
            raise TrashError("Entrada de papelera inválida.")
        required = ("id", "original_path", "trash_path")
        if any(not str(raw.get(key, "")).strip() for key in required):
            raise TrashError("Entrada de papelera incompleta.")
        return cls(
            id=str(raw["id"]),
            project_id=str(raw.get("project_id", "") or ""),
            project_title=str(raw.get("project_title", "") or ""),
            original_path=str(raw["original_path"]),
            trash_path=str(raw["trash_path"]),
            deleted_at=str(raw.get("deleted_at", "") or ""),
        )


@dataclass
class TrashResult:
    success: bool
    entry: TrashEntry | None = None
    path: str = ""
    error: str = ""


def _manifest_path(path: Path | str | None = None) -> Path:
    return Path(path).expanduser() if path is not None else config.trash_manifest_file()


def load_entries(manifest_path: Path | str | None = None) -> list[TrashEntry]:
    """Lee las entradas de la papelera, de la más reciente a la más vieja."""
    path = _manifest_path(manifest_path)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TrashError(f"No se pudo leer el manifiesto de la papelera: {exc}") from exc

    items = raw.get("entries", []) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise TrashError("El manifiesto de la papelera tiene un formato inválido.")

    entries: list[TrashEntry] = []
    for item in items:
        try:
            entries.append(TrashEntry.from_dict(item))
        except TrashError:
            continue
    return sorted(entries, key=lambda entry: entry.deleted_at, reverse=True)


def _save_entries(entries: list[TrashEntry], manifest_path: Path | str | None = None) -> None:
    path = _manifest_path(manifest_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": MANIFEST_VERSION,
            "entries": [entry.to_dict() for entry in entries],
        }
        temporary = path.with_name(f".{path.name}.tmp-{uuid.uuid4().hex[:8]}")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(path)
    except OSError as exc:
        raise TrashError(f"No se pudo guardar el manifiesto de la papelera: {exc}") from exc


def register_deleted(
    original_path: str | Path,
    trash_path: str | Path,
    *,
    project_id: str = "",
    project_title: str = "",
    deleted_at: str | None = None,
    manifest_path: Path | str | None = None,
) -> TrashEntry:
    """Registra una carpeta ya movida a la papelera."""
    entries = load_entries(manifest_path)
    existing_ids = {entry.id for entry in entries}
    entry_id = uuid.uuid4().hex[:8]
    while entry_id in existing_ids:
        entry_id = uuid.uuid4().hex[:8]

    entry = TrashEntry(
        id=entry_id,
        project_id=project_id,
        project_title=project_title,
        original_path=str(Path(original_path).expanduser()),
        trash_path=str(Path(trash_path).expanduser()),
        deleted_at=deleted_at or datetime.now().isoformat(),
    )
    entries.append(entry)
    _save_entries(entries, manifest_path)
    return entry


def find_entries(query: str, manifest_path: Path | str | None = None) -> list[TrashEntry]:
    """Busca entradas por ID, prefijo de ID, título o nombre de carpeta."""
    wanted = (query or "").strip()
    if not wanted:
        return []
    entries = load_entries(manifest_path)

    exact = [entry for entry in entries if entry.id == wanted]
    if exact:
        return exact

    needle = wanted.casefold()
    matches: list[TrashEntry] = []
    for entry in entries:
        haystacks = {
            entry.id.casefold(),
            entry.project_title.casefold(),
            entry.folder_name.casefold(),
            Path(entry.trash_path).name.casefold(),
        }
        if entry.id.casefold().startswith(needle) or needle in haystacks:
            matches.append(entry)
    return matches


def check_safe_trash_path(path: str | Path) -> str:
    """Devuelve un error si la ruta no es una carpeta segura de la papelera."""
    folder = Path(path).expanduser()
    if not folder.exists() and not folder.is_symlink():
        return ""
    if folder.is_symlink():
        return "La ruta es un enlace simbólico; no se elimina automáticamente."
    if not folder.is_dir():
        return "La ruta no corresponde a una carpeta."
    if folder.parent.name != TRASH_DIR_NAME:
        return "La ruta no está directamente dentro de .lazyplan-trash."

    resolved = folder.resolve()
    home = Path.home().resolve()
    if resolved == Path(resolved.anchor) or resolved == home:
        return "No se puede eliminar esa ruta."
    return ""


def restore(
    entry: TrashEntry,
    *,
    manifest_path: Path | str | None = None,
    create_parent: bool = True,
) -> TrashResult:
    """Devuelve una carpeta desde la papelera a su ruta original."""
    source = Path(entry.trash_path).expanduser()
    target = Path(entry.original_path).expanduser()

    if not source.exists():
        return TrashResult(False, entry, error="La carpeta ya no existe en la papelera.")
    if source.is_symlink() or not source.is_dir():
        return TrashResult(False, entry, error="La entrada de la papelera no es una carpeta válida.")
    if source.parent.name != TRASH_DIR_NAME:
        return TrashResult(False, entry, error="La entrada no está dentro de .lazyplan-trash.")
    if target.exists():
        return TrashResult(
            False,
            entry,
            error=f"La ruta original ya existe: {target}",
        )
    if TRASH_DIR_NAME in target.parts:
        return TrashResult(False, entry, error="La ruta original apunta a la papelera.")

    try:
        if create_parent:
            target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
    except OSError as exc:
        return TrashResult(False, entry, error=str(exc))

    try:
        entries = load_entries(manifest_path)
        _save_entries([item for item in entries if item.id != entry.id], manifest_path)
    except TrashError as exc:
        try:
            target.rename(source)
        except OSError:
            pass
        return TrashResult(False, entry, error=str(exc))

    return TrashResult(True, entry, path=str(target))


def purge(
    entry: TrashEntry,
    *,
    manifest_path: Path | str | None = None,
) -> TrashResult:
    """Elimina definitivamente una carpeta de la papelera y su entrada."""
    source = Path(entry.trash_path).expanduser()
    validation_error = check_safe_trash_path(source)
    if validation_error:
        return TrashResult(False, entry, error=validation_error)

    if source.exists():
        try:
            shutil.rmtree(source)
        except OSError as exc:
            return TrashResult(False, entry, error=str(exc))

    try:
        entries = load_entries(manifest_path)
        _save_entries([item for item in entries if item.id != entry.id], manifest_path)
    except TrashError as exc:
        return TrashResult(
            False,
            entry,
            error=f"La carpeta se eliminó, pero no se pudo actualizar el manifiesto: {exc}",
        )

    return TrashResult(True, entry, path=str(source))
