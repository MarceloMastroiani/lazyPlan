"""Modal de la papelera local: listar, restaurar y eliminar definitivamente."""

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Label, Static

from lazyplan import trash
from lazyplan.screens.base import LazyPlanModalScreen


def _format_date(value: str) -> str:
    return value[:19].replace("T", " ") if value else "—"


class ConfirmPurgeScreen(LazyPlanModalScreen):
    """Confirmación para eliminar definitivamente una entrada de la papelera."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancelar"),
        Binding("y", "confirm", "Confirmar", show=False),
    ]

    def __init__(self, entry: trash.TrashEntry):
        super().__init__()
        self._entry = entry

    def compose(self) -> ComposeResult:
        title = self._entry.project_title or self._entry.folder_name
        yield Vertical(
            Static("⚠  Eliminar definitivamente", id="confirm-title"),
            Label(
                f'¿Eliminar para siempre\n[b]"{title}"[/b]?\n\n'
                f"{self._entry.trash_path}\n\n"
                "Esta acción no se puede deshacer.",
                id="confirm-body",
            ),
            Horizontal(
                Button("Sí, eliminar  (y)", variant="error", id="btn-confirm"),
                Button("Cancelar  (esc)", variant="default", id="btn-cancel"),
                id="confirm-buttons",
            ),
            id="confirm-dialog",
        )

    @on(Button.Pressed, "#btn-confirm")
    def on_confirm_button(self) -> None:
        self.action_confirm()

    @on(Button.Pressed, "#btn-cancel")
    def on_cancel_button(self) -> None:
        self.action_cancel()

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class TrashScreen(LazyPlanModalScreen):
    """Lista las carpetas de la papelera local y permite restaurarlas."""

    BINDINGS = [
        Binding("escape", "close", "Volver"),
        Binding("r", "restore", "Restaurar"),
        Binding("enter", "restore", "Restaurar", show=False),
        Binding("x", "purge", "Eliminar definitivamente"),
    ]

    def __init__(self):
        super().__init__()
        self._entries: list[trash.TrashEntry] = []
        self._pending_purge: trash.TrashEntry | None = None

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("🗑  Papelera local", id="trash-title"),
            Static(
                "Carpetas movidas desde LazyPlan. r/enter restaura; x elimina para siempre.",
                id="trash-subtitle",
            ),
            DataTable(id="trash-table", cursor_type="row", zebra_stripes=True),
            Static("", id="trash-status"),
            Static(
                "[dim]r/enter=restaurar  x=eliminar definitivamente  esc=volver[/dim]",
                id="trash-hint",
            ),
            id="trash-dialog",
        )

    def on_mount(self) -> None:
        table = self.query_one("#trash-table", DataTable)
        table.add_columns("ID", "Proyecto", "Carpeta", "Ruta original", "Eliminado", "Estado")
        self._reload()
        table.focus()

    def on_screen_resume(self) -> None:
        if self._entries is not None:
            self._reload()

    def _reload(self) -> None:
        table = self.query_one("#trash-table", DataTable)
        selected_id = None
        if table.row_count:
            try:
                selected_id = table.get_row_at(table.cursor_row)[0]
            except Exception:
                selected_id = None

        try:
            self._entries = trash.load_entries()
        except trash.TrashError as exc:
            self._entries = []
            self._set_status(f"[red]❌ {exc}[/red]")
        table.clear()
        for entry in self._entries:
            state = "disponible" if entry.exists else "⚠ faltante"
            table.add_row(
                entry.id,
                entry.project_title or "—",
                entry.folder_name,
                entry.original_path,
                _format_date(entry.deleted_at),
                state,
                key=entry.id,
            )

        if not self._entries:
            self._set_status("La papelera está vacía.")
        elif selected_id is not None:
            try:
                table.move_cursor(row=table.get_row_index(selected_id))
            except Exception:
                pass

    def _set_status(self, message: str) -> None:
        self.query_one("#trash-status", Static).update(message)

    def _selected_entry(self) -> trash.TrashEntry | None:
        table = self.query_one("#trash-table", DataTable)
        if not table.row_count:
            return None
        try:
            entry_id = table.get_row_at(table.cursor_row)[0]
        except Exception:
            return None
        return next((entry for entry in self._entries if entry.id == entry_id), None)

    @on(DataTable.RowSelected, "#trash-table")
    def on_row_selected(self, event: DataTable.RowSelected) -> None:
        self.action_restore()

    def action_close(self) -> None:
        self.dismiss()

    def action_restore(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self.app.notify("No hay ninguna carpeta seleccionada.", severity="warning", timeout=3)
            return

        result = self.app.restore_trash_entry(entry)
        if not result.success:
            self.app.notify(
                f"No se pudo restaurar: {result.error}",
                severity="error",
                timeout=6,
            )
            self._set_status(f"[red]❌ {result.error}[/red]")
            return

        self.app.notify(f"Carpeta restaurada en {result.path}", timeout=4)
        self._reload()
        self._set_status(f"[green]✅ Restaurada en {result.path}[/green]")

    def action_purge(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self.app.notify("No hay ninguna carpeta seleccionada.", severity="warning", timeout=3)
            return
        self._pending_purge = entry
        self.app.push_screen(
            ConfirmPurgeScreen(entry),
            callback=self._on_purge_confirmed,
        )

    def _on_purge_confirmed(self, confirmed: bool | None) -> None:
        entry = self._pending_purge
        self._pending_purge = None
        if not confirmed or entry is None:
            return

        result = self.app.purge_trash_entry(entry)
        if not result.success:
            self.app.notify(
                f"No se pudo eliminar: {result.error}",
                severity="error",
                timeout=6,
            )
            self._set_status(f"[red]❌ {result.error}[/red]")
            return

        self.app.notify("Entrada eliminada definitivamente.", timeout=4)
        self._reload()
        self._set_status("[green]✅ Eliminada definitivamente.[/green]")
