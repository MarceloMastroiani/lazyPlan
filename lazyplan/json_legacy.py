"""Lectura del formato JSON anterior, usado solo para migrar a SQLite."""

import json
from pathlib import Path

from lazyplan.models import Priority, Project, Status


def load_json_projects(path: Path) -> list[Project]:
    """Carga projects.json y lo convierte a la lista de Project."""
    data = json.loads(path.read_text(encoding="utf-8"))
    projects: list[Project] = []

    for raw in data:
        item = dict(raw)
        item["status"] = Status(item.get("status", "cruda"))
        item.setdefault("stack", [])
        item.setdefault("links", [])
        item.setdefault("github_url", "")
        item.setdefault("folder_path", "")
        item.setdefault("tags", [])
        item.setdefault("next_action", "")
        try:
            item["priority"] = Priority(item.get("priority", "ninguna"))
        except ValueError:
            item["priority"] = Priority.NINGUNA
        projects.append(Project(**item))

    return projects
