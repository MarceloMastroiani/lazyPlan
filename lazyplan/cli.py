import json
import os
import sqlite3
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from typing import Optional

import typer

from lazyplan import config, db, github, storage
from lazyplan.json_legacy import load_json_projects
from lazyplan.models import Project, Status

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


@app.command()
def new(
    title: str = typer.Option(..., "-t", "--title", help="Título del proyecto"),
    stack: str = typer.Option("", "-s", "--stack", help="Stack separado por comas"),
    desc: str = typer.Option("", "-d", "--desc", help="Descripción"),
    status: Status = typer.Option(Status.CRUDA, "--status", help="Estado inicial"),
):
    """Guarda un proyecto rápido sin abrir la TUI."""
    title = title.strip()
    if not title:
        typer.echo("El título es obligatorio.", err=True)
        raise typer.Exit(code=1)

    _auto_backup_silently()
    stack_list = [s.strip() for s in stack.split(",") if s.strip()]
    project = Project(
        title=title,
        description=desc.strip(),
        stack=stack_list,
        status=status,
    )
    storage.save_project(project)
    typer.echo(f"✅  Proyecto '{title}' guardado  [ID: {project.id}]")


@app.command()
def ls():
    """Lista los proyectos en la terminal (sin TUI)."""
    if storage.needs_migration():
        typer.echo(
            "⚠  Hay datos en projects.json sin migrar. "
            "Corré: lazyplan migrate"
        )
        return

    projects = storage.load_projects()
    if not projects:
        typer.echo("Sin proyectos todavía. Usá: lazyplan new -t 'Mi idea'")
        return
    for p in projects:
        typer.echo(f"  {p.id}  {p.status_label}  {p.title}  [{p.stack_str}]")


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

        version = db.schema_version()
        typer.echo(
            f"Esquema:          {version if version is not None else 'desconocido'}"
        )
        try:
            projects = storage.load_projects()
            typer.echo(f"Proyectos:        {len(projects)}")
        except (OSError, sqlite3.Error) as exc:
            typer.echo(f"Proyectos:        ❌ no se pudo leer ({exc})")
            healthy = False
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
