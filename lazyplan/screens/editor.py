from textual.app import ComposeResult
from textual.widgets import Footer, Input, TextArea, Select, Label, Button, Static
from textual.binding import Binding
from textual.containers import Vertical, Horizontal, ScrollableContainer
from textual import on

from lazyplan.screens.base import BaseScreen


from lazyplan.models import PRIORITY_LABELS, Priority, Project, Status

STACK_SUGGESTIONS = [
    # Backend
    "NestJS", "FastAPI", "Django", "Express", "Flask", "Hono", "Elysia",
    # Frontend
    "React", "Next.js", "Vue", "Nuxt", "Svelte", "Astro", "HTML/CSS",
    # Mobile
    "React Native", "Flutter",
    # DB
    "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis",
    # DevOps
    "Docker", "GitHub Actions", "Nginx", "Caddy",
    # Lenguajes
    "Python", "TypeScript", "JavaScript", "Rust", "Go",
    # Otros
    "Textual", "Prisma", "GraphQL", "tRPC", "Tailwind",
]


class EditorScreen(BaseScreen):
    """Screen para crear o editar un proyecto."""

    BINDINGS = [
        Binding("escape",   "cancel",        "Cancelar"),
        Binding("ctrl+s",   "save",          "Guardar"),
    ]


    def __init__(self, project: Project | None = None):
        super().__init__()
        self._project    = project
        self._is_editing = project is not None

    def compose(self) -> ComposeResult:
        p      = self._project
        title  = "Editar proyecto" if self._is_editing else "Nuevo proyecto"

        status_options = [(s.value.capitalize(), s) for s in Status]

        yield ScrollableContainer(
            Vertical(
                Static(f" 💤 LazyPlan  ›  {title}", id="editor-title"),

                Label("Título *", classes="form-label"),
                Input(
                    value=p.title if p else "",
                    placeholder="Nombre del proyecto",
                    id="input-title",
                ),

                Label("Descripción", classes="form-label"),
                TextArea(
                    text=p.description if p else "",
                    id="input-desc",
                ),

                Label("Stack (separado por comas)", classes="form-label"),
                Input(
                    value=p.stack_str if (p and p.stack) else "",
                    placeholder="Python, Textual, SQLite...",
                    id="input-stack",
                ),
                Static(
                    "Sugerencias: " + "  ·  ".join(STACK_SUGGESTIONS[:10]),
                    classes="form-hint",
                ),

                Label("Estado", classes="form-label"),
                Select(
                    options=status_options,
                    value=p.status if p else Status.CRUDA,
                    id="input-status",
                ),

                Label("Prioridad", classes="form-label"),
                Select(
                    options=[
                        (
                            "Sin prioridad" if priority is Priority.NINGUNA else PRIORITY_LABELS[priority],
                            priority,
                        )
                        for priority in Priority
                    ],
                    value=p.priority if p else Priority.NINGUNA,
                    id="input-priority",
                ),

                Label("Etiquetas (separadas por comas)", classes="form-label"),
                Input(
                    value=", ".join(p.tags) if (p and p.tags) else "",
                    placeholder="salud, ia, web...",
                    id="input-tags",
                ),

                Label("Próxima acción", classes="form-label"),
                Input(
                    value=p.next_action if p else "",
                    placeholder="Siguiente paso concreto",
                    id="input-next",
                ),

                Label("Links (separados por comas)", classes="form-label"),
                Input(
                    value=", ".join(p.links) if (p and p.links) else "",
                    placeholder="https://..., https://...",
                    id="input-links",
                ),

                Static("", id="form-error"),

                Horizontal(
                    Button("Guardar  ctrl+s", variant="primary", id="btn-save"),
                    Button("Cancelar  esc",   variant="default",  id="btn-cancel"),
                    id="form-buttons",
                ),

                id="editor-form",
            ),
            id="editor-scroll",
        )
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#input-title", Input).focus()

    # ── Buttons ──────────────────────────────────────────────────────────────

    @on(Button.Pressed, "#btn-save")
    def on_save_clicked(self) -> None:
        self.action_save()

    @on(Button.Pressed, "#btn-cancel")
    def on_cancel_clicked(self) -> None:
        self.action_cancel()

    # ── Actions ──────────────────────────────────────────────────────────────

    def action_cancel(self) -> None:
        self.app.pop_screen()

    def action_save(self) -> None:
        title = self.query_one("#input-title", Input).value.strip()
        if not title:
            self.query_one("#form-error", Static).update(
                "[red]⚠  El título es obligatorio.[/red]"
            )
            self.query_one("#input-title", Input).focus()
            return

        desc     = self.query_one("#input-desc",     TextArea).text.strip()
        status   = Status(self.query_one("#input-status", Select).value)
        priority = Priority(self.query_one("#input-priority", Select).value)
        next_action = self.query_one("#input-next", Input).value.strip()

        raw_stack = self.query_one("#input-stack", Input).value
        stack = [item.strip() for item in raw_stack.split(",") if item.strip()]

        raw_tags = self.query_one("#input-tags", Input).value
        tags: list[str] = []
        for item in raw_tags.split(","):
            tag = item.strip().lstrip("#").lower()
            if tag and tag not in tags:
                tags.append(tag)

        raw_links = self.query_one("#input-links", Input).value
        links = [item.strip() for item in raw_links.split(",") if item.strip()]

        if self._is_editing and self._project:
            self._project.title       = title
            self._project.description = desc
            self._project.stack       = stack
            self._project.status      = status
            self._project.links       = links
            self._project.tags        = tags
            self._project.priority    = priority
            self._project.next_action = next_action
            self._project.touch()
            project = self._project
        else:
            project = Project(
                title=title,
                description=desc,
                stack=stack,
                status=status,
                links=links,
                tags=tags,
                priority=priority,
                next_action=next_action,
            )

        self.lazyplan.save_project(project)
        self.lazyplan.notify(f"Proyecto guardado: {project.title}", timeout=3)
        self.lazyplan.pop_screen()
