import sqlite3

from textual.app import App
from textual.theme import Theme

from lazyplan import db, storage
from lazyplan.models import Project
from lazyplan.screens.main import MainScreen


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

    # ── Data operations (llamadas desde las screens) ─────────────────────────

    def load_projects(self) -> list[Project]:
        return storage.load_projects()

    def get_project(self, project_id: str) -> Project | None:
        return storage.get_project(project_id)

    def save_project(self, project: Project) -> None:
        storage.save_project(project)

    def delete_project(self, project_id: str) -> None:
        storage.delete_project(project_id)


def run():
    LazyPlanApp().run()


if __name__ == "__main__":
    run()
