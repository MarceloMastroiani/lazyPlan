"""
Creación de carpetas locales para los proyectos de LazyPlan.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
import shutil


# Carpeta base por defecto donde se crean los proyectos
DEFAULT_PROJECTS_DIR = Path.home() / "Proyectos"

# Subcarpetas estándar que se crean dentro de la carpeta del proyecto
DEFAULT_SUBFOLDERS = ["src", "docs"]


@dataclass
class FolderResult:
    success: bool
    path: str = ""
    created: list[str] = field(default_factory=list)
    error: str = ""


def to_slug(title: str) -> str:
    """Convierte un título a un nombre de carpeta válido."""
    slug = title.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug) # Esto elimina caracteres no alfanuméricos
    slug = re.sub(r"[\s_]+", "-", slug) # Esto reemplaza espacios y guiones bajos por guiones
    slug = re.sub(r"-+", "-", slug).strip("-") # Esto elimina guiones dobles y espacios al principio/fin
    return slug or "mi-proyecto"


def suggested_path(title: str, base_dir: Path | str | None = None) -> Path:
    """Devuelve la ruta que se usaría para la carpeta del proyecto."""
    base = Path(base_dir).expanduser() if base_dir else DEFAULT_PROJECTS_DIR
    return base / to_slug(title)

def delete_project_folder(folder_path: str) -> FolderResult:
    """Elimina la carpeta del proyecto y todo su contenido."""

    if not folder_path:
        return FolderResult(
            success=False,
            error="El proyecto no tiene una carpeta asociada.",
        )

    folder = Path(folder_path)

    try:
        if not folder.exists():
            return FolderResult(
                success=False,
                path=str(folder),
                error="La carpeta no existe.",
            )

        if not folder.is_dir():
            return FolderResult(
                success=False,
                path=str(folder),
                error="La ruta no corresponde a una carpeta.",
            )

        shutil.rmtree(folder)

        return FolderResult(
            success=True,
            path=str(folder),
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
                readme.write_text(body)
                created.append(str(readme))

        return FolderResult(success=True, path=str(root), created=created)

    except OSError as e:
        return FolderResult(success=False, path=str(root), error=str(e))
