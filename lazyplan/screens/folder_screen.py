"""
Screen modal para crear la carpeta local de un proyecto desde la TUI.
Se abre desde la vista de detalle con 'f'.
"""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, Horizontal
from textual.widgets import Button, Input, Label, Static
from textual import on

from pathlib import Path


from lazyplan.screens.base import LazyPlanModalScreen
from lazyplan.screens.confirm_delete_folder import ConfirmDeleteFolderScreen
from lazyplan.models import Project
from lazyplan import folders


class FolderScreen(LazyPlanModalScreen):
    """Modal para crear la(s) carpeta(s) local(es) de un proyecto."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancelar"),
    ]

    def __init__(self, project: Project):
        super().__init__()
        self._project = project

    def compose(self) -> ComposeResult:
        p = self._project
        default_base = str(folders.DEFAULT_PROJECTS_DIR)
        suggested = folders.suggested_path(p.title)

        yield Vertical(
            Static("📁  Crear carpeta del proyecto", id="folder-title"),
            Label(f"Proyecto: [b]{p.title}[/b]", id="folder-project-label"),

            Label("Carpeta base", classes="form-label"),
            Input(value=default_base, id="input-base-dir"),

            Static(f"Se creará: [b]{suggested}[/b]", id="folder-preview"),

            Label("Subcarpetas (separadas por comas)", classes="form-label"),
            Input(
                value=", ".join(folders.DEFAULT_SUBFOLDERS),
                placeholder="src, docs...",
                id="input-subfolders",
            ),

            Static("", id="folder-status"),

            Horizontal(
                Button("Crear carpeta  ↵", variant="primary", id="btn-create"),
                Button("Cancelar  esc",    variant="default",  id="btn-cancel"),
                Button("A papelera",       variant="default",  id="btn-delete"),
                id="folder-buttons",
            ),
            id="folder-dialog",
        )

    def on_mount(self) -> None:
        self.query_one("#input-base-dir", Input).focus()
        delete_button = self.query_one("#btn-delete", Button)
        folder_path = self._project.folder_path
        if folder_path == "":
            delete_button.display = False
        else:
            delete_button.display = Path(folder_path).exists()

    # ── Preview en vivo de la ruta ─────────────────────────────────────────────

    @on(Input.Changed, "#input-base-dir")
    def on_base_dir_changed(self, event: Input.Changed) -> None:
        self._update_preview(event.value)

    def _update_preview(self, base_dir: str) -> None:
        suggested = folders.suggested_path(self._project.title, base_dir.strip() or None)
        self.query_one("#folder-preview", Static).update(f"Se creará: [b]{suggested}[/b]")

    # ── Botones ──────────────────────────────────────────────────────────────

    @on(Button.Pressed, "#btn-cancel")
    def on_cancel(self) -> None:
        self.action_cancel()


    @on(Button.Pressed, "#btn-delete")
    def on_delete(self) -> None:
        self.app.push_screen(
            ConfirmDeleteFolderScreen(self._project),
            callback=self._on_delete_confirmed,
        )

    def _on_delete_confirmed(self, confirmed: bool | None) -> None:
        if not confirmed:
            return

        result = folders.delete_project_folder(
            self._project.folder_path,
            project_id=self._project.id,
            project_title=self._project.title,
        )

        if not result.success:
            self.query_one("#folder-status", Static).update(
                f"[red]❌ {result.error}[/red]"
            )
            return

        self._project.folder_path = ""
        self._project.touch()
        self.app.save_project(self._project)

        self.query_one("#btn-delete", Button).display = False
        self.query_one("#btn-create", Button).disabled = False

        self.query_one("#folder-status", Static).update(
            "[green]✅ Carpeta movida a la papelera local.[/green]"
        )
        self.app.notify(
            f"Carpeta movida a: {result.trash_path}",
            severity="information",
            timeout=8,
        )

    @on(Button.Pressed, "#btn-create")
    def on_create(self) -> None:
        base_dir = self.query_one("#input-base-dir", Input).value.strip() or None
        raw_subfolders = self.query_one("#input-subfolders", Input).value
        subfolders = [s.strip() for s in raw_subfolders.split(",") if s.strip()]

        result = folders.create_project_folders(
            title=self._project.title,
            base_dir=base_dir,
            subfolders=subfolders,
            description=self._project.description,
        )
        self._on_result(result)

    def action_cancel(self) -> None:
        self.app.pop_screen()

    # ── Resultado ────────────────────────────────────────────────────────────

    def _on_result(self, result: "folders.FolderResult") -> None:
        status = self.query_one("#folder-status", Static)
        if result.success:
            status.update(f"[green]✅ Carpeta creada: {result.path}[/green]")
            self._project.folder_path = result.path
            self._project.touch()
            self.app.save_project(self._project)
            self.query_one("#btn-create", Button).disabled = True
            self.app.notify(f"Carpeta creada: {result.path}", timeout=4)
        else:
            status.update(f"[red]❌ {result.error}[/red]")
