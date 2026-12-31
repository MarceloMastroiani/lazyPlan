from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Input, Label, Static

from lazyplan import filtering
from lazyplan.models import Project, Status
from lazyplan.screens.base import BaseScreen
from lazyplan.screens.confirm_delete import ConfirmDeleteScreen
from lazyplan.screens.detail import DetailScreen
from lazyplan.screens.editor import EditorScreen
from lazyplan.screens.help import HelpScreen
from lazyplan.screens.trash import TrashScreen


class MainScreen(BaseScreen):
    """Pantalla principal: lista de proyectos."""

    BINDINGS = [
        Binding("n",       "new_project",    "Nuevo"),
        Binding("enter",   "open_detail",    "Ver detalle"),
        Binding("e",       "edit_project",   "Editar"),
        Binding("d",       "delete_project", "Eliminar"),
        Binding("j",       "move_down",      "Abajo",  show=False),
        Binding("k",       "move_up",        "Arriba", show=False),
        Binding("ctrl+f",  "focus_search",   "Buscar"),
        Binding("escape",  "clear_search",   "Limpiar", show=False),
        Binding("1",       "filter_all",       "Todos", show=False),
        Binding("2",       "filter_cruda",     "Cruda", show=False),
        Binding("3",       "filter_activa",    "Activa", show=False),
        Binding("4",       "filter_pausada",   "Pausada", show=False),
        Binding("5",       "filter_descartada", "Descartada", show=False),
        Binding("s",       "cycle_sort",     "Orden", show=False),
        Binding("t",       "open_trash",   "Papelera"),
        Binding("question_mark", "show_help", "Ayuda"),
        Binding("q",       "quit_app",       "Salir"),
    ]

    def __init__(self):
        super().__init__()
        self._all_projects: list[Project] = []
        self._filtered: list[Project] = []
        self._active_filter = "all"
        self._sort_key = "recientes"
        self._table_ready = False

    # ── Layout ───────────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static(" 💤 LazyPlan", id="app-title"),
            Horizontal(
                Input(
                    placeholder="  🔍  Buscar título, tags, stack... (ctrl+f)",
                    id="search",
                ),
                id="search-bar",
            ),
            Horizontal(
                Label("[b]Filtro:[/b]", id="filter-label"),
                Static("[u]Todos[/u]",     id="f-all",        classes="filter-btn active"),
                Static("🟡 Cruda",         id="f-cruda",      classes="filter-btn"),
                Static("🟢 Activa",        id="f-activa",     classes="filter-btn"),
                Static("⚪ Pausada",       id="f-pausada",    classes="filter-btn"),
                Static("🔴 Descartada",   id="f-descartada", classes="filter-btn"),
                id="filter-bar",
            ),
            DataTable(id="project-table", cursor_type="row", zebra_stripes=True),
            Static(self._status_bar(), id="status-bar"),
            id="main-layout",
        )
        yield Footer()

    def on_mount(self) -> None:
        self._setup_table()
        self._table_ready = True
        self._reload()
        self.query_one(DataTable).focus()

    def on_screen_resume(self) -> None:
        """Recarga desde la base al volver de otra screen."""
        if self._table_ready:
            self._reload()

    # ── Datos y tabla ────────────────────────────────────────────────────────

    def _reload(self) -> None:
        self._all_projects = self.lazyplan.load_projects()
        self._apply_filters(self.query_one("#search", Input).value)

    def _setup_table(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("ID", "Título", "Prior.", "Tags", "Stack", "Estado", "Creado")

    def _populate_table(self) -> None:
        table = self.query_one(DataTable)
        selected_id = None
        if table.row_count:
            try:
                selected_id = table.get_row_at(table.cursor_row)[0]
            except Exception:
                selected_id = None

        table.clear()
        for p in self._filtered:
            created = p.created_at[:10] if p.created_at else "—"
            tags = ", ".join(p.tags)
            tags = tags[:24] + ("…" if len(tags) > 24 else "")
            stack = p.stack_str[:30] + ("…" if len(p.stack_str) > 30 else "")
            table.add_row(
                p.id,
                p.title,
                p.priority_label,
                tags or "—",
                stack,
                p.status_label,
                created,
                key=p.id,
            )

        if selected_id is not None:
            try:
                table.move_cursor(row=table.get_row_index(selected_id))
            except Exception:
                pass

        self.query_one("#status-bar", Static).update(self._status_bar())

    def _status_bar(self) -> str:
        total = len(self._all_projects)
        showing = len(self._filtered)
        activos = sum(1 for p in self._all_projects if p.status is Status.ACTIVA)
        sort_label = filtering.SORT_LABELS.get(self._sort_key, self._sort_key)
        return (
            f" {showing}/{total} proyectos  ·  "
            f"🟢 {activos} activos  ·  "
            f"Orden: {sort_label}  ·  "
            f"[dim]n=nuevo  enter=detalle  ?=ayuda  q=salir[/dim]"
        )

    # ── Filtro y búsqueda ────────────────────────────────────────────────────

    def _apply_filters(self, query: str = "") -> None:
        status = None if self._active_filter == "all" else self._active_filter
        result = [
            p
            for p in self._all_projects
            if filtering.matches(p, query=query, status=status)
        ]
        self._filtered = filtering.sort_projects(result, self._sort_key)
        self._populate_table()

    def _set_filter(self, filter_id: str) -> None:
        valid = {"all", "cruda", "activa", "pausada", "descartada"}
        if filter_id not in valid:
            return
        self._active_filter = filter_id
        for btn in self.query(".filter-btn"):
            btn.remove_class("active")
            if btn.id == f"f-{filter_id}":
                btn.add_class("active")
        search_text = self.query_one("#search", Input).value
        self._apply_filters(search_text)

    def set_filter_from_command(self, filter_id: str) -> None:
        self._set_filter(filter_id)

    @on(Input.Changed, "#search")
    def on_search_changed(self, event: Input.Changed) -> None:
        self._apply_filters(event.value)

    def on_static_click(self, event) -> None:
        """Maneja clicks en los botones de filtro."""
        widget_id = event.widget.id
        if not widget_id or not widget_id.startswith("f-"):
            return
        self._set_filter(widget_id.replace("f-", ""))

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _selected_project(self) -> Project | None:
        table = self.query_one(DataTable)
        if not table.row_count:
            return None
        try:
            row_data = table.get_row_at(table.cursor_row)
            project_id = row_data[0]
        except Exception:
            return None
        return next((p for p in self._filtered if p.id == project_id), None)

    # ── Actions ──────────────────────────────────────────────────────────────

    def action_move_down(self) -> None:
        self.query_one(DataTable).action_scroll_down()

    def action_move_up(self) -> None:
        self.query_one(DataTable).action_scroll_up()

    def action_focus_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_clear_search(self) -> None:
        search = self.query_one("#search", Input)
        if search.value:
            search.value = ""
        else:
            self.query_one(DataTable).focus()

    def action_new_project(self) -> None:
        self.lazyplan.push_screen(EditorScreen())

    def action_open_detail(self) -> None:
        project = self._selected_project()
        if project:
            self.lazyplan.push_screen(DetailScreen(project))

    def action_edit_project(self) -> None:
        project = self._selected_project()
        if project:
            self.lazyplan.push_screen(EditorScreen(project))

    def action_delete_project(self) -> None:
        project = self._selected_project()
        if project:
            self.lazyplan.push_screen(ConfirmDeleteScreen(project))

    def action_filter_all(self) -> None:
        self._set_filter("all")

    def action_filter_cruda(self) -> None:
        self._set_filter("cruda")

    def action_filter_activa(self) -> None:
        self._set_filter("activa")

    def action_filter_pausada(self) -> None:
        self._set_filter("pausada")

    def action_filter_descartada(self) -> None:
        self._set_filter("descartada")

    def action_cycle_sort(self) -> None:
        keys = filtering.SORT_KEYS
        index = keys.index(self._sort_key) if self._sort_key in keys else 0
        self._sort_key = keys[(index + 1) % len(keys)]
        self._apply_filters(self.query_one("#search", Input).value)
        self.lazyplan.notify(
            f"Orden: {filtering.SORT_LABELS[self._sort_key]}",
            timeout=2,
        )

    def cycle_sort_from_command(self) -> None:
        self.action_cycle_sort()

    def action_open_trash(self) -> None:
        self.lazyplan.push_screen(TrashScreen())

    def action_show_help(self) -> None:
        self.lazyplan.push_screen(HelpScreen())

    def action_quit_app(self) -> None:
        self.app.exit()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        project = self._selected_project()
        if project:
            self.lazyplan.push_screen(DetailScreen(project))
