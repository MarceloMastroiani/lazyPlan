"""Resolución de las rutas de datos de LazyPlan.

Por defecto los datos viven en la carpeta estándar del usuario, de modo que
cada usuario tenga la suya. La variable de entorno ``LAZYPLAN_DATA_DIR``
permite apuntar a otra ubicación; es la vía pensada para separar los datos de
producción de los de desarrollo sin agregar ningún "modo dev" al producto.
"""

import os
from pathlib import Path

APP_NAME = "lazyplan"


def default_data_dir() -> Path:
    """Devuelve la ruta de datos por defecto, ignorando el override."""
    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    base = (
        Path(xdg_data_home).expanduser()
        if xdg_data_home
        else Path.home() / ".local" / "share"
    )
    return base / APP_NAME


def data_dir() -> Path:
    """Devuelve la carpeta de datos activa.

    Si ``LAZYPLAN_DATA_DIR`` está definida, se usa esa ruta. En caso contrario
    se respeta ``XDG_DATA_HOME`` y, si tampoco existe, se cae en
    ``~/.local/share/lazyplan``.
    """
    override = os.environ.get("LAZYPLAN_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return default_data_dir()


def legacy_json_file() -> Path:
    """Devuelve la ruta del archivo JSON de proyectos (legacy)."""
    return data_dir() / "projects.json"


def db_file() -> Path:
    """Devuelve la ruta de la base de datos SQLite."""
    return data_dir() / "lazyplan.db"


def backups_dir() -> Path:
    """Devuelve la carpeta donde se guardan los backups automáticos."""
    return data_dir() / "backups"


def trash_manifest_file() -> Path:
    """Devuelve el manifiesto de la papelera local de carpetas."""
    return data_dir() / "trash.json"


def is_default_location() -> bool:
    """True si la ubicación activa es la de producción por defecto."""
    return data_dir() == default_data_dir()

