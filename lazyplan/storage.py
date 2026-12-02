"""API pública de persistencia de proyectos.

La implementación vive en ``sqlite_store``; acá se exponen las operaciones
que usan la CLI y la TUI.
"""

from lazyplan.sqlite_store import (
    delete_project,
    get_project,
    import_projects,
    load_projects,
    needs_migration,
    save_project,
)

__all__ = [
    "load_projects",
    "save_project",
    "delete_project",
    "get_project",
    "import_projects",
    "needs_migration",
]
