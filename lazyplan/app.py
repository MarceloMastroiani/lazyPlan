import sqlite3

from textual.app import App, SystemCommand
from textual.theme import Theme

from lazyplan import db, storage, trash
from lazyplan.models import Project
from lazyplan.screens.editor import EditorScreen
from lazyplan.screens.help import HelpScreen
from lazyplan.screens.main import MainScreen
from lazyplan.screens.trash import TrashScreen


arctic_theme = Theme(
    name="onyx-violet",
    primary="#A78BFA",
    secondary="#7C3AED",
    accent="#C4B5FD",
    background="#0C0C10",
    surface="#16151D",
    panel="#100F17",
    foreground="#EDEDF0",
    boost="#0A0912",
    success="#4ADE80",
    warning="#FCD34D",
    error="#F87171",
    dark=True,
    variables={
        "block-cursor-text-style": "none",
        "footer-key-foreground": "#A78BFA",
        "input-selection-background": "#A78BFA 35%",
    },
)


class LazyPlanApp(App):
    """TUI para capturar y gestionar ideas de proyectos."""

    CSS_PATH = "lazyplan.tcss"
    TITLE = "LazyPlan"
    DARK = True

    def __init__(self):
        super().__init__()
        self._needs_migration = storage.needs_migration()

    def on_mount(self) -> None:
        self.register_theme(arctic_theme)
        self.theme = "onyx-violet"

        backup_error = None
        try:
            db.maybe_auto_backup()
        except (OSError, sqlite3.Error) as exc:
            backup_error = str(exc)

        self.push_screen(MainScreen())

        if backup_error:
            self.notify(
                f"No se pudo crear el backup automático: {backup_error}",
                severity="warning",
                timeout=10,
            )

        if self._needs_migration:
            self.notify(
                "Hay datos en projects.json sin migrar a SQLite. "
                "Cerrá la TUI y corré: lazyplan migrate",
                severity="warning",
                timeout=10,
            )

    # ── Command palette ──────────────────────────────────────────────────────

    def _main_screen(self) -> MainScreen | None:
        for screen in reversed(self.screen_stack):
            if isinstance(screen, MainScreen):
                return screen
        return None

    def _return_to_main(self) -> MainScreen | None:
        main = self._main_screen()
        if main is None:
            return None
        while self.screen is not main and len(self.screen_stack) > 1:
            self.pop_screen()
        return main

    def command_new_project(self) -> None:
        self.push_screen(EditorScreen())

    def command_focus_search(self) -> None:
        main = self._return_to_main()
        if main is not None:
            main.action_focus_search()

    def command_filter(self, filter_id: str) -> None:
        main = self._return_to_main()
        if main is not None:
            main.set_filter_from_command(filter_id)

    def command_cycle_sort(self) -> None:
        main = self._return_to_main()
        if main is not None:
            main.cycle_sort_from_command()

    def command_help(self) -> None:
        self.push_screen(HelpScreen())

    def command_trash(self) -> None:
        self._return_to_main()
        self.push_screen(TrashScreen())

    def command_backup(self) -> None:
        try:
            destination = db.create_backup()
        except (OSError, sqlite3.Error) as exc:
            self.notify(f"No se pudo crear el backup: {exc}", severity="error")
            return
        if destination is None:
            self.notify("No hay base de datos todavía.", severity="warning")
            return
        self.notify(f"Backup creado: {destination.name}", timeout=5)

    def get_system_commands(self, screen):
        yield from super().get_system_commands(screen)
        yield SystemCommand(
            "Nuevo proyecto",
            "Abrir el formulario de nuevo proyecto",
            self.command_new_project,
        )
        yield SystemCommand(
            "Buscar proyecto",
            "Enfocar el buscador de la lista",
            self.command_focus_search,
        )
        for label, filter_id in (
            ("Todos", "all"),
            ("Cruda", "cruda"),
            ("Activa", "activa"),
            ("Pausada", "pausada"),
            ("Descartada", "descartada"),
        ):
            yield SystemCommand(
                f"Filtrar: {label}",
                f"Mostrar proyectos en estado {label}",
                lambda value=filter_id: self.command_filter(value),
            )
        yield SystemCommand(
            "Cambiar orden",
            "Rotar el orden de la lista (recientes, actualizados, prioridad, título)",
            self.command_cycle_sort,
        )
        yield SystemCommand(
            "Papelera",
            "Ver, restaurar o eliminar carpetas de la papelera local",
            self.command_trash,
        )
        yield SystemCommand(
            "Crear backup",
            "Crear una copia de seguridad de la base ahora",
            self.command_backup,
        )
        yield SystemCommand(
            "Ayuda",
            "Ver los atajos de teclado",
            self.command_help,
        )

    # ── Data operations (llamadas desde las screens) ─────────────────────────

    def load_projects(self) -> list[Project]:
        return storage.load_projects()

    def get_project(self, project_id: str) -> Project | None:
        return storage.get_project(project_id)

    def save_project(self, project: Project) -> None:
        storage.save_project(project)

    def delete_project(self, project_id: str) -> None:
        storage.delete_project(project_id)

    def restore_trash_entry(self, entry: trash.TrashEntry) -> trash.TrashResult:
        result = trash.restore(entry)
        if result.success and entry.project_id:
            project = storage.get_project(entry.project_id)
            if project is not None and not project.folder_path:
                project.folder_path = result.path
                project.touch()
                storage.save_project(project)
        return result

    def purge_trash_entry(self, entry: trash.TrashEntry) -> trash.TrashResult:
        return trash.purge(entry)


def run():
    LazyPlanApp().run()


if __name__ == "__main__":
    run()
