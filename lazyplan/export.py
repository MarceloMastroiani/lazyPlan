"""Exportación de proyectos a Markdown."""

from lazyplan.models import Project


def _inline(value: str) -> str:
    return value.strip() if value and value.strip() else "—"


def render_project(project: Project, *, heading_level: int = 1) -> str:
    """Renderiza un proyecto como sección Markdown."""
    hashes = "#" * max(1, min(heading_level, 6))
    lines = [
        f"{hashes} {project.title}",
        "",
        f"- **ID:** `{project.id}`",
        f"- **Estado:** {project.status_label}",
        f"- **Prioridad:** {project.priority_label}",
        f"- **Etiquetas:** {' '.join(f'#{tag}' for tag in project.tags) if project.tags else '—'}",
        f"- **Stack:** {_inline(project.stack_str)}",
        f"- **Próxima acción:** {_inline(project.next_action)}",
        f"- **GitHub:** {_inline(project.github_url)}",
        f"- **Carpeta:** {_inline(project.folder_path)}",
        f"- **Creado:** {_inline(project.created_at[:19].replace('T', ' ') if project.created_at else '')}",
        f"- **Editado:** {_inline(project.updated_at[:19].replace('T', ' ') if project.updated_at else '')}",
    ]

    if project.links:
        lines.append("- **Links:**")
        lines.extend(f"  - {link}" for link in project.links)
    else:
        lines.append("- **Links:** —")

    lines.extend(["", "### Descripción", ""])
    lines.append(project.description.strip() if project.description.strip() else "_Sin descripción._")
    return "\n".join(lines) + "\n"


def render_projects(projects: list[Project]) -> str:
    """Renderiza una colección de proyectos como documento Markdown."""
    sections = ["# Proyectos LazyPlan", ""]
    for project in projects:
        sections.append(render_project(project, heading_level=2))
        sections.append("---")
        sections.append("")
    if not projects:
        sections.append("_Sin proyectos._")
        sections.append("")
    return "\n".join(sections).rstrip() + "\n"
