from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Static

from lazyplan.screens.base import LazyPlanModalScreen


HELP_TEXT = """[b]Lista de proyectos[/b]
  n  nuevo proyecto          enter  ver detalle
  e  editar                  d      eliminar
  ctrl+f  buscar             esc    limpiar búsqueda
  1  todos   2  cruda   3  activa   4  pausada   5  descartada
  s  cambiar orden (recientes / actualizados / prioridad / título)
  t  papelera local          ?      ayuda
  q  salir

[b]Detalle del proyecto[/b]
  e  editar                  d      eliminar
  f  crear carpeta           o      abrir carpeta
  ctrl+g  crear repo GitHub  g      abrir GitHub
  ?  ayuda                   esc    volver

[b]Editor[/b]
  ctrl+s  guardar            esc    cancelar

[b]Papelera local[/b]
  r / enter  restaurar       x      eliminar definitivamente
  esc        volver

[b]Captura rápida por CLI[/b]
  lazyplan new "Mi idea #salud !alta @Python"

[dim]Cerrá esta ayuda con esc o ?[/dim]"""


class HelpScreen(LazyPlanModalScreen):
    """Modal de ayuda con los atajos principales."""

    BINDINGS = [
        Binding("escape", "close", "Cerrar"),
        Binding("question_mark", "close", "Cerrar", show=False),
    ]

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("⌨  Atajos de LazyPlan", id="help-title"),
            Static(HELP_TEXT, id="help-body"),
            id="help-dialog",
        )

    def action_close(self) -> None:
        self.dismiss()
