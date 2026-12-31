from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.widgets import Footer, Static

from lazyplan import opening
from lazyplan.models import Project
from lazyplan.screens.base import BaseScreen
from lazyplan.screens.confirm_delete import ConfirmDeleteScreen
from lazyplan.screens.editor import EditorScreen
from lazyplan.screens.folder_screen import FolderScreen
from lazyplan.screens.github_screen import GithubScreen
from lazyplan.screens.help import HelpScreen


def _format_date(value: str) -> str:
    return value[:10].replace("-", "/") if value else "—"


def _format_links(links: list[str]) -> str:
    return "\n".join(f"• {link}" for link in links) if links else "—"


def _format_tags(tags: list[str]) -> str:
    return "  ".join(f"#{tag}" for tag in tags) if tags else "—"


class DetailScreen(BaseScreen):
    """Vista de detalle de un proyecto (solo lectura)."""

    BINDINGS = [
        Binding("escape", "go_back",      "Volver"),
        Binding("e",      "edit_project", "Editar"),
        Binding("d",      "delete",       "Eliminar"),
        Binding("f",      "create_folder", "Carpeta"),
        Binding("o",      "open_folder",  "Abrir carpeta"),
        Binding("ctrl+g", "open_github",  "Crear repo"),
        Binding("g",      "open_github_url", "Abrir GitHub"),
        Binding("question_mark", "show_help", "Ayuda"),
    ]

    def __init__(self, project: Project):
        super().__init__()
        self._project = project
        self._deleted = False

    def compose(self) -> ComposeResult:
        p = self._project
        created = _format_date(p.created_at)
        updated = _format_date(p.updated_at)
        links = _format_links(p.links)
        tags = _format_tags(p.tags)

        yield ScrollableContainer(
            Vertical(
                # ── Bloque 1: Header ─────────────────────────────
                Horizontal(
                    Static(f"💤 lazyplan >> {p.title}", id="detail-title"),
                    Static(p.status_label, id="status-badge"),
                    id="detail-header",
                ),

                # ── Bloque 2: Próxima acción ───────────────────────
                Vertical(
                    Static(" Próxima acción", classes="block-title"),
                    Static(p.next_action or "—", id="detail-next"),
                    id="next-block",
                ),

                # ── Bloque 3: Descripción ─────────────────────────
                Vertical(
                    Static(" Descripción", classes="block-title"),
                    Static(p.description or "No especificado.", id="detail-desc"),
                    id="desc-block",
                ),

                # ── Bloque 4: Información + Metadatos ─────────────
                Horizontal(
                    Vertical(
                        Static(" Información", classes="block-title"),
                        Static("Stack", classes="field-label"),
                        Static(p.stack_str or "—", classes="field-value", id="detail-stack"),
                        Static("Etiquetas", classes="field-label"),
                        Static(tags, classes="field-value", id="detail-tags"),
                        Static("GitHub", classes="field-label"),
                        Static(p.github_url or "—", classes="field-value", id="detail-github"),
                        id="col-info",
                        classes="detail-col",
                    ),
                    Vertical(
                        Static(" Metadatos", classes="block-title"),
                        Static("Estado", classes="field-label"),
                        Static(p.status_label, classes="field-value", id="detail-status"),
                        Static("Prioridad", classes="field-label"),
                        Static(p.priority_label, classes="field-value", id="detail-priority"),
                        Static("Carpeta", classes="field-label"),
                        Static(p.folder_path or "—", classes="field-value", id="detail-folder"),
                        id="col-meta",
                        classes="detail-col",
                    ),
                    id="info-block",
                ),

                # ── Bloque 5: Links + Fechas ──────────────────────
                Horizontal(
                    Vertical(
                        Static(" Links", classes="block-title"),
                        Static(links or "—", id="detail-links"),
                        id="col-links",
                        classes="detail-col",
                    ),
                    Vertical(
                        Static(" Fechas", classes="block-title"),
                        Static("Creado", classes="field-label"),
                        Static(created, classes="field-value", id="detail-created"),
                        Static("Editado", classes="field-label"),
                        Static(updated, classes="field-value", id="detail-updated"),
                        id="col-dates",
                        classes="detail-col",
                    ),
                    id="links-block",
                ),

                Static(
                    "[dim]e=editar  d=eliminar  o=carpeta  g=GitHub  f=crear carpeta  ctrl+g=crear repo  ?=ayuda  esc=volver[/dim]",
                    id="detail-hint",
                ),

                id="detail-content",
            ),
            id="detail-scroll",
        )
        yield Footer()

    def on_screen_resume(self) -> None:
        """Recarga el proyecto o cierra el detalle si ya no existe."""
        if self._deleted:
            self.app.pop_screen()
            return

        project = self.lazyplan.get_project(self._project.id)
        if project is None:
            self.app.pop_screen()
            return

        self._project = project
        self._refresh()

    def _refresh(self) -> None:
        """Actualiza los textos visibles con el estado actual del proyecto."""
        p = self._project
        self.query_one("#detail-title", Static).update(
            f"💤 lazyplan >> {p.title}"
        )
        self.query_one("#status-badge", Static).update(p.status_label)
        self.query_one("#detail-next", Static).update(p.next_action or "—")
        self.query_one("#detail-desc", Static).update(
            p.description or "No especificado."
        )
        self.query_one("#detail-stack", Static).update(p.stack_str or "—")
        self.query_one("#detail-tags", Static).update(_format_tags(p.tags))
        self.query_one("#detail-github", Static).update(p.github_url or "—")
        self.query_one("#detail-status", Static).update(p.status_label)
        self.query_one("#detail-priority", Static).update(p.priority_label)
        self.query_one("#detail-folder", Static).update(p.folder_path or "—")
        self.query_one("#detail-links", Static).update(_format_links(p.links))
        self.query_one("#detail-created", Static).update(_format_date(p.created_at))
        self.query_one("#detail-updated", Static).update(_format_date(p.updated_at))

    def _on_delete_result(self, deleted: bool | None) -> None:
        self._deleted = bool(deleted)

    # ── Actions ──────────────────────────────────────────────────────────────

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def action_edit_project(self) -> None:
        self.app.pop_screen()
        self.lazyplan.push_screen(EditorScreen(self._project))

    def action_delete(self) -> None:
        self.lazyplan.push_screen(
            ConfirmDeleteScreen(self._project),
            callback=self._on_delete_result,
        )

    def action_open_github(self) -> None:
        self.lazyplan.push_screen(GithubScreen(self._project))

    def action_create_folder(self) -> None:
        self.lazyplan.push_screen(FolderScreen(self._project))

    def action_show_help(self) -> None:
        self.lazyplan.push_screen(HelpScreen())

    def action_open_folder(self) -> None:
        path = self._project.folder_path
        if not path:
            self.lazyplan.notify(
                "Este proyecto no tiene carpeta local. Usá f para crearla.",
                severity="warning",
                timeout=4,
            )
            return

        if opening.editor_command():
            result = opening.open_folder(path, wait=True, suspend=self.app.suspend)
        else:
            result = opening.open_folder(path, wait=False)

        if not result.success:
            self.lazyplan.notify(
                f"No se pudo abrir la carpeta: {result.error}",
                severity="error",
                timeout=6,
            )

    def action_open_github_url(self) -> None:
        url = self._project.github_url
        if not url:
            self.lazyplan.notify(
                "Este proyecto no tiene repo de GitHub. Usá ctrl+g para crearlo.",
                severity="warning",
                timeout=4,
            )
            return

        result = opening.open_url(url)
        if not result.success:
            self.lazyplan.notify(
                f"No se pudo abrir GitHub: {result.error}",
                severity="error",
                timeout=6,
            )
