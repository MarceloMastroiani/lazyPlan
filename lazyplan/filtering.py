"""Búsqueda, filtros y orden compartidos entre la CLI y la TUI."""

import unicodedata

from lazyplan.models import PRIORITY_RANK, Priority, Project, Status

SORT_LABELS = {
    "recientes": "Recientes",
    "actualizados": "Actualizados",
    "prioridad": "Prioridad",
    "titulo": "Título",
}
SORT_KEYS = tuple(SORT_LABELS)


def normalize_text(text: str) -> str:
    """Pasa a minúsculas y quita acentos para búsquedas tolerantes."""
    decomposed = unicodedata.normalize("NFD", (text or "").casefold())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def matches(
    project: Project,
    *,
    query: str = "",
    status: Status | str | None = None,
    tag: str | None = None,
    priority: Priority | str | None = None,
) -> bool:
    """Indica si el proyecto cumple todos los filtros indicados."""
    if status is not None:
        expected = status.value if isinstance(status, Status) else str(status)
        if project.status.value != expected:
            return False

    if priority is not None:
        expected = priority.value if isinstance(priority, Priority) else str(priority)
        if project.priority.value != expected:
            return False

    if tag:
        wanted = normalize_text(tag.lstrip("#").strip())
        if wanted and wanted not in {normalize_text(t) for t in project.tags}:
            return False

    needle = normalize_text(query.strip())
    if needle:
        haystack = "\n".join(
            [
                project.id,
                project.title,
                project.description,
                project.stack_str,
                project.tags_str,
                " ".join(f"#{tag}" for tag in project.tags),
                project.next_action,
                project.status_label,
                project.priority_label,
                "\n".join(project.links),
                project.github_url,
                project.folder_path,
            ]
        )
        if needle not in normalize_text(haystack):
            return False

    return True


def sort_projects(projects: list[Project], key: str = "recientes") -> list[Project]:
    """Devuelve una lista ordenada según una de las claves de ``SORT_KEYS``."""
    if key == "actualizados":
        return sorted(projects, key=lambda p: p.updated_at or "", reverse=True)
    if key == "prioridad":
        newest_first = sorted(
            projects, key=lambda p: p.created_at or "", reverse=True
        )
        return sorted(
            newest_first,
            key=lambda p: PRIORITY_RANK.get(p.priority, PRIORITY_RANK[Priority.NINGUNA]),
        )
    if key == "titulo":
        return sorted(projects, key=lambda p: normalize_text(p.title))
    # "recientes" (y cualquier valor desconocido) ordena como la base.
    return sorted(projects, key=lambda p: p.created_at or "", reverse=True)
