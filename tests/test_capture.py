from lazyplan.filtering import matches, normalize_text, sort_projects
from lazyplan.models import Priority, Project, Status
from lazyplan.quick_capture import parse_quick_capture


def test_captura_rapida_separa_titulo_tags_prioridad_y_stack():
    parsed = parse_quick_capture(
        "App de turnos #salud #Salud !alta @TypeScript @FastAPI"
    )

    assert parsed.title == "App de turnos"
    assert parsed.tags == ["salud"]
    assert parsed.priority is Priority.ALTA
    assert parsed.stack == ["TypeScript", "FastAPI"]


def test_captura_rapida_prioridad_invalida_queda_en_el_titulo():
    parsed = parse_quick_capture("Idea !urgente #web")

    assert parsed.title == "Idea !urgente"
    assert parsed.tags == ["web"]
    assert parsed.priority is None


def test_captura_rapida_limpia_puntuacion():
    parsed = parse_quick_capture("Idea #tag, !media @Python.")

    assert parsed.title == "Idea"
    assert parsed.tags == ["tag"]
    assert parsed.priority is Priority.MEDIA
    assert parsed.stack == ["Python"]


def test_normalizacion_ignora_acentos_y_mayusculas():
    assert normalize_text("Diseño de Aplicación") == "diseno de aplicacion"


def test_busqueda_encuentra_en_tags_next_action_links_y_rutas():
    project = Project(
        title="Demo",
        description="Una descripción",
        tags=["salud"],
        next_action="Llamar a clínica",
        links=["https://ejemplo.com/guia"],
        github_url="https://github.com/me/demo",
        folder_path="/home/me/Proyectos/demo",
    )

    assert matches(project, query="diseno") is False
    assert matches(project, query="salud")
    assert matches(project, query="#salud")
    assert matches(project, query="clinica")
    assert matches(project, query="guia")
    assert matches(project, query="github.com/me")
    assert matches(project, query="proyectos/demo")


def test_filtros_por_estado_tag_y_prioridad():
    project = Project(
        title="Demo",
        status=Status.ACTIVA,
        tags=["salud"],
        priority=Priority.ALTA,
    )

    assert matches(project, status=Status.ACTIVA)
    assert matches(project, status="activa")
    assert not matches(project, status=Status.CRUDA)
    assert matches(project, tag="salud")
    assert matches(project, tag="#SALUD")
    assert not matches(project, tag="web")
    assert matches(project, priority=Priority.ALTA)
    assert not matches(project, priority="baja")


def test_orden_prioridad_y_titulo():
    baja = Project(title="Zeta", priority=Priority.BAJA, created_at="2026-03-01T00:00:00")
    alta_vieja = Project(title="Alfa", priority=Priority.ALTA, created_at="2026-01-01T00:00:00")
    alta_nueva = Project(title="Beta", priority=Priority.ALTA, created_at="2026-02-01T00:00:00")

    ordered = sort_projects([baja, alta_vieja, alta_nueva], "prioridad")
    assert [p.title for p in ordered] == ["Beta", "Alfa", "Zeta"]

    by_title = sort_projects([baja, alta_vieja, alta_nueva], "titulo")
    assert [p.title for p in by_title] == ["Alfa", "Beta", "Zeta"]
