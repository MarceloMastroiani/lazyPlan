"""
Creación de carpetas locales para los proyectos de LazyPlan.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from lazyplan import trash
from lazyplan.slugs import to_slug


# Carpeta base por defecto donde se crean los proyectos
DEFAULT_PROJECTS_DIR = Path.home() / "Proyectos"

# Subcarpetas estándar que se crean dentro de la carpeta del proyecto
DEFAULT_SUBFOLDERS = ["src", "docs"]

# Carpeta oculta adonde se mueven las carpetas borradas desde la TUI
TRASH_DIR_NAME = trash.TRASH_DIR_NAME


@dataclass
class FolderResult:
    success: bool
    path: str = ""
    created: list[str] = field(default_factory=list)
    error: str = ""
    trash_path: str = ""


def suggested_path(title: str, base_dir: Path | str | None = None) -> Path:
    """Devuelve la ruta que se usaría para la carpeta del proyecto."""
    base = Path(base_dir).expanduser() if base_dir else DEFAULT_PROJECTS_DIR
    return base / to_slug(title)

def check_safe_folder_path(folder_path: str | Path) -> str:
    """Devuelve un mensaje de error si la carpeta no es segura de borrar.

    Vacío significa que se puede mover a la papelera. Se bloquean la raíz,
    el home, directorios de primer nivel, enlaces simbólicos y la carpeta
    que contiene el directorio de trabajo actual.
    """
    folder = Path(folder_path).expanduser()

    if not folder.exists():
        return "La carpeta no existe."
    if folder.is_symlink():
        return "La ruta es un enlace simbólico; no se elimina automáticamente."
    if not folder.is_dir():
        return "La ruta no corresponde a una carpeta."

    resolved = folder.resolve(strict=True)
    home = Path.home().resolve()
    anchor = Path(resolved.anchor)

    if resolved == anchor:
        return "No se puede eliminar la raíz del sistema."
    if resolved == home:
        return "No se puede eliminar tu carpeta personal."
    if resolved in home.parents:
        return "No se puede eliminar un directorio que contiene tu carpeta personal."
    if resolved.parent == anchor:
        return "No se puede eliminar un directorio de primer nivel."
    if TRASH_DIR_NAME in resolved.parts:
        return "La carpeta ya está dentro de la papelera."

    try:
        Path.cwd().resolve().relative_to(resolved)
    except ValueError:
        pass
    else:
        return "No se puede eliminar una carpeta que contiene el directorio actual."

    return ""


def delete_project_folder(
    folder_path: str,
    *,
    project_id: str = "",
    project_title: str = "",
    manifest_path: Path | str | None = None,
) -> FolderResult:
    """Mueve la carpeta del proyecto a una papelera local recuperable.

    No borra contenido de forma definitiva: la mueve a
    ``.lazyplan-trash/`` dentro de la misma carpeta madre, con un nombre
    único que incluye la fecha y hora, y registra la entrada en el
    manifiesto de la papelera.
    """
    if not folder_path:
        return FolderResult(
            success=False,
            error="El proyecto no tiene una carpeta asociada.",
        )

    folder = Path(folder_path).expanduser()
    validation_error = check_safe_folder_path(folder)
    if validation_error:
        return FolderResult(
            success=False,
            path=str(folder),
            error=validation_error,
        )

    try:
        trash_dir = folder.parent / TRASH_DIR_NAME
        trash_dir.mkdir(parents=True, exist_ok=True)

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        destination = trash_dir / f"{folder.name}-{stamp}"
        suffix = 1
        while destination.exists():
            destination = trash_dir / f"{folder.name}-{stamp}-{suffix}"
            suffix += 1

        folder.rename(destination)
        try:
            trash.register_deleted(
                folder,
                destination,
                project_id=project_id,
                project_title=project_title,
                manifest_path=manifest_path,
            )
        except (OSError, trash.TrashError) as exc:
            try:
                destination.rename(folder)
            except OSError:
                pass
            return FolderResult(
                success=False,
                path=str(folder),
                error=f"No se pudo registrar la papelera: {exc}",
            )

        return FolderResult(
            success=True,
            path=str(folder),
            trash_path=str(destination),
        )

    except OSError as e:
        return FolderResult(
            success=False,
            path=str(folder),
            error=str(e),
        )

def create_project_folders(
    title: str,
    base_dir: Path | str | None = None,
    subfolders: list[str] | None = None,
    with_readme: bool = True,
    description: str = "",
) -> FolderResult:
    """
    Crea la carpeta raíz del proyecto y sus subcarpetas.

    Args:
        title: título del proyecto (se usa como nombre de carpeta, slugificado)
        base_dir: carpeta base donde crear el proyecto (default: ~/Proyectos)
        subfolders: subcarpetas a crear dentro de la raíz (default: ["src", "docs"])
        with_readme: si True, crea un README.md inicial con el título/descripción
        description: descripción a incluir en el README

    Returns:
        FolderResult con success, path (ruta raíz creada) y created (todas las
        rutas creadas), o error si algo falló.
    """
    root = suggested_path(title, base_dir)
    subfolders = DEFAULT_SUBFOLDERS if subfolders is None else subfolders

    try:
        # Evitar pisar una carpeta ya existente con contenido
        if root.exists() and any(root.iterdir()):
            return FolderResult(
                success=False,
                path=str(root),
                error="La carpeta ya existe y no está vacía.",
                # error=f"La carpeta '{root}' ya existe y no está vacía.",
            )

        created: list[str] = []

        root.mkdir(parents=True, exist_ok=True)
        created.append(str(root))

        for sub in subfolders:
            sub = sub.strip().strip("/") # Eliminar espacios y barras al principio/fin
            if not sub: 
                continue 
            sub_path = root / sub
            sub_path.mkdir(parents=True, exist_ok=True)
            created.append(str(sub_path))

        if with_readme:
            readme = root / "README.md"
            if not readme.exists():
                body = f"# {title}\n\n{description}\n" if description else f"# {title}\n"
                readme.write_text(body, encoding="utf-8")
                created.append(str(readme))

        return FolderResult(success=True, path=str(root), created=created)

    except OSError as e:
        return FolderResult(success=False, path=str(root), error=str(e))
