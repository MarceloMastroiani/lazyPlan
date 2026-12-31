from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Label, Static

from lazyplan.models import Project
from lazyplan.screens.base import LazyPlanModalScreen


class ConfirmDeleteFolderScreen(LazyPlanModalScreen):
    """Confirmación antes de mover la carpeta de un proyecto a la papelera."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancelar"),
        Binding("y", "confirm", "Confirmar", show=False),
    ]

    def __init__(self, project: Project):
        super().__init__()
        self._project = project

    def compose(self) -> ComposeResult:
        path = self._project.folder_path or "—"
        yield Vertical(
            Static("⚠  Mover carpeta a la papelera", id="confirm-title"),
            Label(
                f'¿Mover la carpeta de\n[b]"{self._project.title}"[/b]?\n\n'
                f"{path}\n\n"
                "Se moverá a .lazyplan-trash y podrás recuperarla manualmente.",
                id="confirm-body",
            ),
            Horizontal(
                Button("Sí, mover  (y)", variant="warning", id="btn-confirm"),
                Button("Cancelar  (esc)", variant="default", id="btn-cancel"),
                id="confirm-buttons",
            ),
            id="confirm-dialog",
        )

    @on(Button.Pressed, "#btn-confirm")
    def on_confirm(self) -> None:
        self.action_confirm()

    @on(Button.Pressed, "#btn-cancel")
    def on_cancel(self) -> None:
        self.action_cancel()

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)
