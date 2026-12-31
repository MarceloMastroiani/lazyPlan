import json
import os
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from typing import Iterable, Optional

import typer

from lazyplan import config, db, filtering, github, opening, storage
from lazyplan.json_legacy import load_json_projects
from lazyplan.models import Priority, Project, Status
from lazyplan.quick_capture import parse_quick_capture

app = typer.Typer(
    name="lazyplan",
    help="TUI para capturar y gestionar ideas de proyectos.",
    no_args_is_help=False,
)


def version_callback(value: bool):
    if value:
        typer.echo(f"lazyplan {version('lazyplan')}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def default(
    ctx: typer.Context,
    data_dir: Optional[str] = typer.Option(
        None,
        "--data-dir",
        help=(
            "Carpeta de datos a usar. Útil para separar los datos de "
            "producción de los de desarrollo."
        ),
        envvar="LAZYPLAN_DATA_DIR",
    ),
    v: bool = typer.Option(
        False,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="Muestra la versión de LazyPlan.",
    ),
):
    """Abre la TUI si no se pasa ningún subcomando."""
    if data_dir:
        os.environ["LAZYPLAN_DATA_DIR"] = str(data_dir)

    if ctx.invoked_subcommand is None:
        from lazyplan.app import LazyPlanApp

        LazyPlanApp().run()


# ── Helpers ──────────────────────────────────────────────────────────────────


def _fail(message: str, code: int = 1) -> None:
    typer.echo(message, err=True)
    raise typer.Exit(code=code)


def _split_csv(raw: str) -> list[str]:
    return [item.strip() for item in (raw or "").split(",") if item.strip()]


def _dedupe(items: Iterable[str], *, casefold: bool = False) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if not item:
            continue
        key = item.casefold() if casefold else item
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def _normalize_tags(tags: Iterable[str]) -> list[str]:
    cleaned = [tag.strip().lstrip("#").lower() for tag in tags if tag and tag.strip()]
    return _dedupe(cleaned)


def _resolve_project(project_id: str) -> Project:
    project = storage.get_project(project_id)
    if project is not None:
        return project

    projects = storage.load_projects()
    matches = [p for p in projects if p.id.startswith(project_id)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        ids = ", ".join(p.id for p in matches)
        _fail(f"ID ambiguo '{project_id}': coincide con {ids}.")
    _fail(f"No existe el proyecto: {project_id}")
    raise AssertionError("inalcanzable")


def _project_line(project: Project) -> str:
    parts = [f"  {project.id}", project.status_label, project.title]
    extras: list[str] = []
    if project.priority is not Priority.NINGUNA:
        extras.append(project.priority_label)
    if project.stack:
        extras.append(f"[{project.stack_str}]")
    if project.tags:
        extras.append(" ".join(f"#{tag}" for tag in project.tags))
    line = "  ".join(parts)
    if extras:
        line += "  " + " · ".join(extras)
    return line


def _list_projects(
    *,
    query: str = "",
    status: Optional[Status] = None,
    tag: Optional[str] = None,
    priority: Optional[Priority] = None,
    sort_key: str = "recientes",
    json_output: bool = False,
) -> None:
    if sort_key not in filtering.SORT_LABELS:
        choices = ", ".join(filtering.SORT_KEYS)
        _fail(f"Orden inválido: {sort_key}. Usá uno de: {choices}.")

    if storage.needs_migration():
        typer.echo(
            "⚠  Hay datos en projects.json sin migrar. Corré: lazyplan migrate",
            err=True,
        )
        if json_output:
            typer.echo("[]")
        return

    projects = storage.load_projects()
    projects = [
        p
        for p in projects
        if filtering.matches(
            p, query=query, status=status, tag=tag, priority=priority
        )
    ]
    projects = filtering.sort_projects(projects, sort_key)

    if json_output:
        typer.echo(json.dumps([p.to_dict() for p in projects], ensure_ascii=False, indent=2))
        return

    if not projects:
        if query or status or tag or priority:
            typer.echo("Sin proyectos que coincidan con el filtro.")
        else:
            typer.echo(
                "Sin proyectos todavía. Probá: lazyplan new 'Mi idea #tag !alta @Python'"
            )
        return

    for project in projects:
        typer.echo(_project_line(project))


# ── Captura y edición ────────────────────────────────────────────────────────


@app.command()
def new(
    text: Optional[str] = typer.Argument(
        None,
        help="Captura rápida: 'Mi idea #tag !alta @Python'. Usá '-' para leer stdin.",
    ),
    title: Optional[str] = typer.Option(None, "-t", "--title", help="Título del proyecto"),
    stack: str = typer.Option("", "-s", "--stack", help="Stack separado por comas"),
    desc: str = typer.Option("", "-d", "--desc", help="Descripción"),
    status: Status = typer.Option(Status.CRUDA, "--status", help="Estado inicial"),
    link: Optional[list[str]] = typer.Option(None, "--link", "-l", help="Link (repetible)"),
    tag: Optional[list[str]] = typer.Option(None, "--tag", help="Etiqueta (repetible)"),
    priority: Optional[Priority] = typer.Option(None, "--priority", "-p", help="Prioridad"),
    next_action: str = typer.Option("", "--next", help="Próxima acción concreta"),
    read_stdin: bool = typer.Option(False, "--stdin", help="Lee la idea desde stdin"),
):
    """Guarda un proyecto rápido sin abrir la TUI.

    Acepta captura rápida: ``#etiqueta``, ``!alta|!media|!baja`` y ``@Stack``.
    """
    if read_stdin or text == "-":
        if title is not None or (text and text != "-"):
            _fail("Usá --stdin (o '-') o un texto rápido, no ambos.")
        source = sys.stdin.read().strip()
        if not source:
            _fail("No se recibió texto por stdin.")
        explicit_title = None
        if len(source.splitlines()) > 1:
            desc = desc or "\n".join(source.splitlines()[1:]).strip()
            source = source.splitlines()[0].strip()
    else:
        if text and title is not None:
            _fail("Usá un texto rápido o -t/--title, no los dos.")
        source = (text or "").strip()
        explicit_title = title.strip() if title is not None else None

    parsed = parse_quick_capture(source)
    resolved_title = explicit_title if explicit_title is not None else parsed.title
    if not resolved_title:
        _fail("El título es obligatorio.")

    stack_items = _dedupe(
        [*parsed.stack, *_split_csv(stack)],
        casefold=True,
    )
    tags = _normalize_tags([*parsed.tags, *(tag or [])])
    links = _dedupe(link_item.strip() for link_item in (link or []))
    resolved_priority = (
        priority if priority is not None else (parsed.priority or Priority.NINGUNA)
    )

    _auto_backup_silently()
    project = Project(
        title=resolved_title,
        description=desc.strip(),
        stack=stack_items,
        status=status,
        links=links,
        tags=tags,
        priority=resolved_priority,
        next_action=next_action.strip(),
    )
    storage.save_project(project)
    typer.echo(f"✅  Proyecto '{resolved_title}' guardado  [ID: {project.id}]")


@app.command()
def edit(
    project_id: str = typer.Argument(..., metavar="ID"),
    title: Optional[str] = typer.Option(None, "-t", "--title", help="Nuevo título"),
    desc: Optional[str] = typer.Option(None, "-d", "--desc", help="Nueva descripción"),
    stack: Optional[str] = typer.Option(
        None, "-s", "--stack", help="Stack separado por comas (reemplaza el actual)"
    ),
    status: Optional[Status] = typer.Option(None, "--status", help="Nuevo estado"),
    links: Optional[str] = typer.Option(
        None, "--links", help="Links separados por comas (reemplaza los actuales)"
    ),
    tags: Optional[str] = typer.Option(
        None, "--tags", help="Etiquetas separadas por comas (reemplaza las actuales)"
    ),
    priority: Optional[Priority] = typer.Option(
        None, "--priority", "-p", help="Nueva prioridad"
    ),
    next_action: Optional[str] = typer.Option(
        None, "--next", "--next-action", help="Próxima acción"
    ),
):
    """Edita un proyecto existente por ID."""
    project = _resolve_project(project_id)
    changed = False

    if title is not None:
        cleaned = title.strip()
        if not cleaned:
            _fail("El título no puede quedar vacío.")
        project.title = cleaned
        changed = True
    if desc is not None:
        project.description = desc.strip()
        changed = True
    if stack is not None:
        project.stack = _dedupe(_split_csv(stack), casefold=True)
        changed = True
    if status is not None:
        project.status = status
        changed = True
    if links is not None:
        project.links = _dedupe(_split_csv(links))
        changed = True
    if tags is not None:
        project.tags = _normalize_tags(_split_csv(tags))
        changed = True
    if priority is not None:
        project.priority = priority
        changed = True
    if next_action is not None:
        project.next_action = next_action.strip()
        changed = True

    if not changed:
        typer.echo("Sin cambios.")
        return

    project.touch()
    storage.save_project(project)
    typer.echo(f"✅  Proyecto actualizado: {project.title}  [ID: {project.id}]")


@app.command()
def rm(
    project_id: str = typer.Argument(..., metavar="ID"),
    yes: bool = typer.Option(False, "--yes", "-y", help="No pide confirmación."),
):
    """Elimina un proyecto de la base (por ID)."""
    project = _resolve_project(project_id)
    if not yes and not typer.confirm(
        f"¿Eliminar '{project.title}'? Esta acción no se puede deshacer.",
        default=False,
    ):
        typer.echo("Eliminación cancelada.")
        raise typer.Exit(code=1)

    storage.delete_project(project.id)
    typer.echo(f"✅  Proyecto eliminado: {project.title}  [ID: {project.id}]")


# ── Consulta ─────────────────────────────────────────────────────────────────


@app.command()
def ls(
    status: Optional[Status] = typer.Option(None, "--status", help="Filtra por estado."),
    tag: Optional[str] = typer.Option(None, "--tag", help="Filtra por etiqueta."),
    priority: Optional[Priority] = typer.Option(
        None, "--priority", "-p", help="Filtra por prioridad."
    ),
    query: str = typer.Option(
        "", "--search", "-q", help="Busca en título, descripción, stack, tags, links..."
    ),
    sort: str = typer.Option(
        "recientes", "--sort", help="recientes | actualizados | prioridad | titulo"
    ),
    json_output: bool = typer.Option(False, "--json", help="Salida JSON."),
):
    """Lista los proyectos en la terminal (sin TUI)."""
    _list_projects(
        query=query,
        status=status,
        tag=tag,
        priority=priority,
        sort_key=sort,
        json_output=json_output,
    )


@app.command()
def search(
    query: str = typer.Argument(..., help="Texto a buscar (ignora acentos)."),
    status: Optional[Status] = typer.Option(None, "--status", help="Filtra por estado."),
    tag: Optional[str] = typer.Option(None, "--tag", help="Filtra por etiqueta."),
    priority: Optional[Priority] = typer.Option(
        None, "--priority", "-p", help="Filtra por prioridad."
    ),
    sort: str = typer.Option(
        "recientes", "--sort", help="recientes | actualizados | prioridad | titulo"
    ),
    json_output: bool = typer.Option(False, "--json", help="Salida JSON."),
):
    """Busca proyectos en la terminal."""
    _list_projects(
        query=query,
        status=status,
        tag=tag,
        priority=priority,
        sort_key=sort,
        json_output=json_output,
    )


@app.command()
def show(
    project_id: str = typer.Argument(..., metavar="ID"),
    json_output: bool = typer.Option(False, "--json", help="Salida JSON."),
):
    """Muestra el detalle de un proyecto."""
    project = _resolve_project(project_id)
    if json_output:
        typer.echo(json.dumps(project.to_dict(), ensure_ascii=False, indent=2))
        return

    def line(label: str, value: str) -> str:
        return f"{label:<16} {value or '—'}"

    typer.echo(line("ID:", project.id))
    typer.echo(line("Título:", project.title))
    typer.echo(line("Estado:", project.status_label))
    typer.echo(line("Prioridad:", project.priority_label))
    typer.echo(line("Etiquetas:", project.tags_str))
    typer.echo(line("Stack:", project.stack_str))
    typer.echo(line("Próxima acción:", project.next_action))
    typer.echo(line("Descripción:", project.description))
    typer.echo(line("Links:", "\n                 ".join(project.links)))
    typer.echo(line("GitHub:", project.github_url))
    typer.echo(line("Carpeta:", project.folder_path))
    typer.echo(line("Creado:", project.created_at[:19].replace("T", " ")))
    typer.echo(line("Editado:", project.updated_at[:19].replace("T", " ")))


@app.command("open")
def open_project(
    project_id: str = typer.Argument(..., metavar="ID"),
    folder: bool = typer.Option(False, "--folder", help="Abre la carpeta local."),
    github: bool = typer.Option(False, "--github", help="Abre GitHub en el navegador."),
):
    """Abre la carpeta o el repositorio de un proyecto."""
    if folder and github:
        _fail("Elegí --folder o --github, no los dos.")

    project = _resolve_project(project_id)

    if folder:
        if not project.folder_path:
            _fail("El proyecto no tiene carpeta local asociada.")
        result = opening.open_folder(project.folder_path, wait=True)
    elif github:
        if not project.github_url:
            _fail("El proyecto no tiene repositorio de GitHub.")
        result = opening.open_url(project.github_url)
    elif project.folder_path and Path(project.folder_path).expanduser().exists():
        result = opening.open_folder(project.folder_path, wait=True)
    elif project.github_url:
        result = opening.open_url(project.github_url)
    else:
        _fail("El proyecto no tiene carpeta local ni repositorio de GitHub.")

    if not result.success:
        _fail(f"No se pudo abrir: {result.error}")
    typer.echo(f"✅  Abriendo {project.title}")


@app.command()
def stats(json_output: bool = typer.Option(False, "--json", help="Salida JSON.")):
    """Muestra estadísticas de tus proyectos."""
    projects = storage.load_projects()
    by_status = Counter(p.status.value for p in projects)
    by_priority = Counter(p.priority.value for p in projects)
    tags_counter = Counter(tag for p in projects for tag in p.tags)

    data = {
        "total": len(projects),
        "por_estado": {status.value: by_status.get(status.value, 0) for status in Status},
        "por_prioridad": {
            priority.value: by_priority.get(priority.value, 0) for priority in Priority
        },
        "con_carpeta": sum(1 for p in projects if p.folder_path),
        "con_github": sum(1 for p in projects if p.github_url),
        "con_tags": sum(1 for p in projects if p.tags),
        "con_next_action": sum(1 for p in projects if p.next_action),
        "tags": dict(tags_counter.most_common()),
    }

    if json_output:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2))
        return

    typer.echo(f"Total:            {data['total']}")
    for status in Status:
        typer.echo(f"{status.value.capitalize():<18} {by_status.get(status.value, 0)}")
    typer.echo("")
    typer.echo("Por prioridad:")
    for priority in Priority:
        typer.echo(
            f"  {priority.value.capitalize():<12} {by_priority.get(priority.value, 0)}"
        )
    typer.echo("")
    typer.echo(f"Con carpeta:      {data['con_carpeta']}")
    typer.echo(f"Con GitHub:       {data['con_github']}")
    typer.echo(f"Con etiquetas:    {data['con_tags']}")
    typer.echo(f"Con próxima acción: {data['con_next_action']}")
    if tags_counter:
        typer.echo(
            "Etiquetas:        "
            + ", ".join(f"#{tag} ({count})" for tag, count in tags_counter.most_common())
        )


# ── Utilidades de datos ──────────────────────────────────────────────────────


@app.command()
def where():
    """Muestra la carpeta de datos que está usando LazyPlan."""
    path = config.data_dir()
    kind = "por defecto" if config.is_default_location() else "personalizada"
    typer.echo(f"Carpeta de datos: {path}  ({kind})")
    typer.echo(f"Base de datos:    {config.db_file()}")
    typer.echo(f"JSON legacy:      {config.legacy_json_file()}")
    if not path.exists():
        typer.echo("(la carpeta todavía no existe; se crea al guardar)")


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def _backup_path(path: Path) -> Path:
    return path.with_name(f"{path.name}.bak-{_timestamp()}")


def _auto_backup_silently() -> None:
    """Intenta el backup diario sin impedir que la operación principal siga."""
    try:
        db.maybe_auto_backup()
    except (OSError, sqlite3.Error):
        pass


@app.command()
def backup():
    """Crea una copia de seguridad de la base de datos."""
    try:
        destination = db.create_backup()
    except (OSError, sqlite3.Error) as exc:
        typer.echo(f"No se pudo crear el backup: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if destination is None:
        typer.echo("No hay base de datos todavía; no se creó ningún backup.", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"✅ Backup creado: {destination}")


@app.command()
def backups():
    """Lista los backups automáticos disponibles."""
    items = db.list_backups()
    if not items:
        typer.echo("No hay backups todavía. Usá: lazyplan backup")
        return

    for path in reversed(items):
        try:
            size_kb = path.stat().st_size / 1024
        except OSError:
            size_kb = 0
        typer.echo(f"  {path.name}  ({size_kb:.1f} KB)")


@app.command()
def restore(
    backup_file: Optional[Path] = typer.Argument(
        None,
        help="Archivo de backup a restaurar.",
    ),
    latest: bool = typer.Option(
        False,
        "--latest",
        help="Usa el backup automático más reciente.",
    ),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="No pide confirmación.",
    ),
):
    """Restaura la base de datos desde un backup."""
    if latest and backup_file is not None:
        typer.echo("Usá un archivo o --latest, no los dos.", err=True)
        raise typer.Exit(code=1)

    if latest:
        source = db.latest_backup()
        if source is None:
            typer.echo("No hay backups automáticos para restaurar.", err=True)
            raise typer.Exit(code=1)
    elif backup_file is not None:
        source = backup_file.expanduser()
    else:
        typer.echo("Indicá un archivo de backup o usá --latest.", err=True)
        raise typer.Exit(code=1)

    if not source.exists():
        typer.echo(f"No existe el backup: {source}", err=True)
        raise typer.Exit(code=1)

    if not yes:
        if not typer.confirm(
            f"¿Restaurar la base desde {source}? La base actual se respaldará antes.",
            default=False,
        ):
            typer.echo("Restauración cancelada.")
            raise typer.Exit(code=1)

    try:
        pre_backup = db.restore_db(source)
    except (OSError, sqlite3.Error, ValueError) as exc:
        typer.echo(f"No se pudo restaurar el backup: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if pre_backup is not None:
        typer.echo(f"Base actual respaldada en {pre_backup}")
    typer.echo(f"✅ Base restaurada desde {source}")


@app.command()
def doctor():
    """Revisa la salud de la base, backups y herramientas externas."""
    healthy = True
    typer.echo(f"Carpeta de datos: {config.data_dir()}")

    db_path = config.db_file()
    if db_path.exists():
        ok, detail = db.integrity_status()
        typer.echo(
            f"Base de datos:    {'✅' if ok else '❌'} {db_path}  ({detail})"
        )
        if not ok:
            healthy = False

        try:
            projects = storage.load_projects()
            typer.echo(f"Proyectos:        {len(projects)}")
        except (OSError, sqlite3.Error, RuntimeError) as exc:
            typer.echo(f"Proyectos:        ❌ no se pudo leer ({exc})")
            healthy = False

        version = db.schema_version()
        typer.echo(
            f"Esquema:          {version if version is not None else 'desconocido'}"
            f" (esperado: {db.SCHEMA_VERSION})"
        )
    else:
        typer.echo("Base de datos:    ⚠ todavía no existe")

    legacy = config.legacy_json_file()
    if legacy.exists():
        if storage.needs_migration():
            typer.echo(f"JSON legacy:      ⚠ pendiente de migrar ({legacy})")
        else:
            typer.echo(
                f"JSON legacy:      ℹ existe pero la base ya tiene datos ({legacy})"
            )
    else:
        typer.echo("JSON legacy:      ✅ no hay archivo pendiente")

    items = db.list_backups()
    if items:
        typer.echo(
            f"Backups:          ✅ {len(items)} (último: {items[-1].name})"
        )
    else:
        typer.echo("Backups:          ⚠ todavía no hay backups")

    gh_ok = github.gh_available()
    typer.echo(
        "gh:               "
        + ("✅ autenticado" if gh_ok else "⚠ no disponible o sin autenticar")
    )
    git_ok = github.git_available()
    typer.echo("git:              " + ("✅ instalado" if git_ok else "⚠ no instalado"))

    if not healthy:
        raise typer.Exit(code=1)


@app.command()
def migrate(
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Muestra cuántos proyectos se importarían sin escribir nada.",
    ),
    from_json: Optional[Path] = typer.Option(
        None,
        "--from-json",
        help="Importa desde un JSON alternativo sin renombrarlo.",
    ),
    replace: bool = typer.Option(
        False,
        "--replace",
        help="Reemplaza la base actual (respalda la DB antes).",
    ),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="No pide confirmación para --replace.",
    ),
):
    """Migra los proyectos de projects.json a SQLite."""
    source = from_json or config.legacy_json_file()
    if not source.exists():
        typer.echo(f"No existe el archivo: {source}", err=True)
        raise typer.Exit(code=1)

    try:
        projects = load_json_projects(source)
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        typer.echo(f"No se pudo leer {source}: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if dry_run:
        typer.echo(f"Se importarían {len(projects)} proyectos desde {source}")
        return

    if replace and not yes:
        if not typer.confirm(
            f"¿Reemplazar la base actual con {len(projects)} proyectos "
            f"de {source}?",
            default=False,
        ):
            typer.echo("Migración cancelada.")
            raise typer.Exit(code=1)

    if replace:
        backup = _backup_path(config.db_file())
        db.backup_db(backup)
        if backup.exists():
            typer.echo(f"Base respaldada en {backup}")

    imported = storage.import_projects(projects, replace=replace)

    if from_json is None:
        backup_json = _backup_path(source)
        try:
            source.rename(backup_json)
        except OSError as exc:
            typer.echo(
                f"Importados {imported} proyectos, pero no se pudo renombrar "
                f"{source}: {exc}",
                err=True,
            )
            raise typer.Exit(code=1) from exc
        typer.echo(
            f"Importados {imported} proyectos. JSON respaldado en {backup_json}"
        )
    else:
        typer.echo(f"Importados {imported} proyectos desde {source}")


if __name__ == "__main__":
    app()
