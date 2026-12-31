"""Abrir carpetas y URLs desde la CLI o la TUI sin acoplarse al sistema."""

import os
import shlex
import subprocess
import sys
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class OpenResult:
    success: bool
    error: str = ""
    command: list[str] = field(default_factory=list)


def editor_command() -> list[str] | None:
    """Devuelve el editor configurado en LAZYPLAN_EDITOR, VISUAL o EDITOR."""
    raw = (
        os.environ.get("LAZYPLAN_EDITOR")
        or os.environ.get("VISUAL")
        or os.environ.get("EDITOR")
        or ""
    ).strip()
    if not raw:
        return None
    try:
        command = shlex.split(raw)
    except ValueError:
        return None
    return command or None


def folder_command(path: str | Path) -> tuple[list[str], bool]:
    """Devuelve (comando, es_editor_interactivo) para abrir una carpeta."""
    target = str(Path(path).expanduser())
    editor = editor_command()
    if editor:
        return [*editor, target], True

    if sys.platform == "darwin":
        return ["open", target], False
    if sys.platform.startswith("win"):
        return ["cmd", "/c", "start", "", target], False
    return ["xdg-open", target], False


def open_folder(
    path: str | Path,
    *,
    wait: bool = True,
    suspend=None,
) -> OpenResult:
    """Abre una carpeta en el editor configurado o en el gestor de archivos.

    En la TUI conviene pasar ``suspend=self.app.suspend`` y ``wait=True`` si
    hay un editor interactivo, para devolverle la terminal al editor.
    """
    folder = Path(path).expanduser()
    if not folder.exists():
        return OpenResult(False, f"La carpeta no existe: {folder}")
    if not folder.is_dir():
        return OpenResult(False, f"La ruta no es una carpeta: {folder}")

    command, is_editor = folder_command(folder)
    try:
        if wait:
            if is_editor and suspend is not None:
                with suspend():
                    completed = subprocess.run(command)
            else:
                completed = subprocess.run(
                    command,
                    timeout=None if is_editor else 30,
                )
            if completed.returncode != 0:
                return OpenResult(
                    False,
                    f"El comando salió con código {completed.returncode}.",
                    command,
                )
        else:
            subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        return OpenResult(True, command=command)
    except FileNotFoundError:
        return OpenResult(False, f"No se encontró el comando '{command[0]}'.", command)
    except (OSError, subprocess.SubprocessError) as exc:
        return OpenResult(False, str(exc), command)


def open_url(url: str) -> OpenResult:
    """Abre una URL en el navegador por defecto."""
    value = (url or "").strip()
    if not value:
        return OpenResult(False, "No hay URL para abrir.")
    if not (
        value.startswith("http://")
        or value.startswith("https://")
        or value.startswith("mailto:")
    ):
        return OpenResult(False, f"URL no soportada: {value}")
    try:
        opened = webbrowser.open(value, new=2)
    except webbrowser.Error as exc:
        return OpenResult(False, str(exc))
    if not opened:
        return OpenResult(False, f"No se pudo abrir el navegador para {value}")
    return OpenResult(True)
