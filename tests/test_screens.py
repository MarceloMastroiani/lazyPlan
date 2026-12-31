import asyncio
from pathlib import Path

import pytest
from textual.widgets import DataTable, Input

from lazyplan import storage
from lazyplan.app import LazyPlanApp
from lazyplan.models import Project, Status
from lazyplan.screens.detail import DetailScreen
from lazyplan.screens.main import MainScreen


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYPLAN_DATA_DIR", str(tmp_path))
    return tmp_path


def test_delete_from_detail_returns_to_main(data_dir):
    storage.save_project(Project(title="Demo"))

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, MainScreen)

            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, DetailScreen)

            await pilot.press("d")
            await pilot.pause()
            await pilot.press("y")
            await pilot.pause()
            await pilot.pause()

            assert isinstance(app.screen, MainScreen)
            assert storage.load_projects() == []
            assert app.screen.query_one(DataTable).row_count == 0

    asyncio.run(scenario())


def test_delete_from_main_returns_to_list(data_dir):
    storage.save_project(Project(title="Demo"))

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("d")
            await pilot.pause()
            await pilot.press("y")
            await pilot.pause()
            await pilot.pause()

            assert isinstance(app.screen, MainScreen)
            assert storage.load_projects() == []
            assert app.screen.query_one(DataTable).row_count == 0

    asyncio.run(scenario())


def test_create_and_edit_reload_list(data_dir):
    storage.save_project(Project(title="Viejo"))

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, MainScreen)

            await pilot.press("e")
            await pilot.pause()
            app.screen.query_one("#input-title", Input).value = "Editado"
            await pilot.press("ctrl+s")
            await pilot.pause()

            assert isinstance(app.screen, MainScreen)
            assert [p.title for p in storage.load_projects()] == ["Editado"]
            assert app.screen.query_one(DataTable).row_count == 1

            await pilot.press("n")
            await pilot.pause()
            app.screen.query_one("#input-title", Input).value = "Nuevo"
            await pilot.press("ctrl+s")
            await pilot.pause()

            assert isinstance(app.screen, MainScreen)
            titles = [p.title for p in storage.load_projects()]
            assert titles == ["Nuevo", "Editado"]
            assert app.screen.query_one(DataTable).row_count == 2

    asyncio.run(scenario())


def test_editor_guarda_tags_prioridad_y_next(data_dir):
    from lazyplan.models import Priority
    from textual.widgets import Select

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.press("n")
            await pilot.pause()
            app.screen.query_one("#input-title", Input).value = "Nueva idea"
            app.screen.query_one("#input-tags", Input).value = "#Salud, web"
            app.screen.query_one("#input-next", Input).value = "Llamar clínica"
            app.screen.query_one("#input-priority", Select).value = Priority.ALTA
            await pilot.press("ctrl+s")
            await pilot.pause()

            project = storage.load_projects()[0]
            assert project.title == "Nueva idea"
            assert project.tags == ["salud", "web"]
            assert project.priority is Priority.ALTA
            assert project.next_action == "Llamar clínica"

    asyncio.run(scenario())


def test_detalle_muestra_campos_nuevos(data_dir):
    from lazyplan.models import Priority
    from textual.widgets import Static

    storage.save_project(
        Project(
            title="Demo",
            tags=["salud", "web"],
            priority=Priority.ALTA,
            next_action="Llamar clínica",
            description="Diseño de turnos",
        )
    )

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, DetailScreen)
            assert "salud" in str(app.screen.query_one("#detail-tags", Static).render())
            assert "Alta" in str(app.screen.query_one("#detail-priority", Static).render())
            assert "Llamar clínica" in str(app.screen.query_one("#detail-next", Static).render())

    asyncio.run(scenario())


def test_filtros_atajos_orden_y_ayuda(data_dir):
    from lazyplan.screens.help import HelpScreen

    storage.save_project(Project(title="Cruda"))
    storage.save_project(Project(title="Activa", status=Status.ACTIVA))

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("question_mark")
            await pilot.pause()
            assert isinstance(app.screen, HelpScreen)
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, MainScreen)

            await pilot.press("3")
            await pilot.pause()
            assert app.screen.query_one(DataTable).row_count == 1
            await pilot.press("1")
            await pilot.pause()
            assert app.screen.query_one(DataTable).row_count == 2

            await pilot.press("s")
            await pilot.pause()
            assert app.screen._sort_key == "actualizados"

    asyncio.run(scenario())


def test_busqueda_ignora_acentos_y_encuentra_tags(data_dir):
    from lazyplan.models import Priority

    storage.save_project(
        Project(
            title="Turnos",
            description="Diseño de interfaz",
            tags=["salud"],
            priority=Priority.ALTA,
        )
    )
    storage.save_project(Project(title="Otra cosa"))

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            search = app.screen.query_one("#search", Input)
            search.value = "diseno"
            await pilot.pause()
            assert app.screen.query_one(DataTable).row_count == 1

            search.value = "#salud"
            await pilot.pause()
            assert app.screen.query_one(DataTable).row_count == 1

            search.value = "alta"
            await pilot.pause()
            assert app.screen.query_one(DataTable).row_count == 1

            search.value = ""
            await pilot.pause()
            assert app.screen.query_one(DataTable).row_count == 2

    asyncio.run(scenario())


def test_detalle_abre_carpeta_y_github(data_dir, monkeypatch):
    from lazyplan import opening

    storage.save_project(
        Project(
            title="Demo",
            folder_path=str(data_dir / "demo"),
            github_url="https://github.com/me/demo",
        )
    )
    calls = []
    monkeypatch.setattr(opening, "editor_command", lambda: None)
    monkeypatch.setattr(
        opening,
        "open_folder",
        lambda path, **kwargs: calls.append(("folder", path)) or opening.OpenResult(True),
    )
    monkeypatch.setattr(
        opening,
        "open_url",
        lambda url: calls.append(("url", url)) or opening.OpenResult(True),
    )

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("o")
            await pilot.pause()
            await pilot.press("g")
            await pilot.pause()
            assert calls == [
                ("folder", str(data_dir / "demo")),
                ("url", "https://github.com/me/demo"),
            ]

    asyncio.run(scenario())


def test_command_palette_incluye_comandos_propios(data_dir):
    async def scenario():
        app = LazyPlanApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            titles = [cmd.title for cmd in app.get_system_commands(app.screen)]
            assert "Nuevo proyecto" in titles
            assert "Buscar proyecto" in titles
            assert "Filtrar: Activa" in titles
            assert "Cambiar orden" in titles
            assert "Crear backup" in titles
            assert "Ayuda" in titles

    asyncio.run(scenario())


def _prepare_trash(data_dir, title="Demo"):
    from lazyplan import folders, trash

    folder = data_dir / title
    folder.mkdir()
    (folder / "dato.txt").write_text("contenido", encoding="utf-8")
    project = Project(title=title, folder_path=str(folder))
    storage.save_project(project)
    moved = folders.delete_project_folder(
        str(folder), project_id=project.id, project_title=project.title
    )
    assert moved.success
    project.folder_path = ""
    storage.save_project(project)
    return project, folder, trash.load_entries()[0]


def test_papelera_modal_restaura_carpeta_y_revincula_proyecto(data_dir):
    from lazyplan import trash
    from lazyplan.screens.trash import TrashScreen

    project, folder, entry = _prepare_trash(data_dir, "Demo")

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 45)) as pilot:
            await pilot.pause()
            await pilot.press("t")
            await pilot.pause()
            assert isinstance(app.screen, TrashScreen)
            table = app.screen.query_one("#trash-table", DataTable)
            assert table.row_count == 1
            assert "Demo" in str(table.get_row_at(0))

            await pilot.press("r")
            await pilot.pause()
            await pilot.pause()

            assert folder.is_dir()
            assert (folder / "dato.txt").read_text(encoding="utf-8") == "contenido"
            assert storage.get_project(project.id).folder_path == str(folder)
            assert trash.load_entries() == []
            assert app.screen.query_one("#trash-table", DataTable).row_count == 0

            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, MainScreen)

    asyncio.run(scenario())


def test_papelera_modal_elimina_definitivamente_con_confirmacion(data_dir):
    from lazyplan.screens.trash import ConfirmPurgeScreen, TrashScreen

    project, folder, entry = _prepare_trash(data_dir, "Borrar")

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 45)) as pilot:
            await pilot.pause()
            await pilot.press("t")
            await pilot.pause()
            assert isinstance(app.screen, TrashScreen)

            await pilot.press("x")
            await pilot.pause()
            assert isinstance(app.screen, ConfirmPurgeScreen)

            await pilot.press("y")
            await pilot.pause()
            await pilot.pause()
            assert isinstance(app.screen, TrashScreen)
            assert not Path(entry.trash_path).exists()
            assert app.screen.query_one("#trash-table", DataTable).row_count == 0

    asyncio.run(scenario())


def test_command_palette_interactivo_filtra_y_abre_papelera(data_dir):
    from lazyplan.screens.trash import TrashScreen

    storage.save_project(Project(title="Cruda"))
    storage.save_project(Project(title="Activa", status=Status.ACTIVA))

    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press(*"filtrar activa")
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            assert isinstance(app.screen, MainScreen)
            assert app.screen._active_filter == "activa"
            assert app.screen.query_one(DataTable).row_count == 1

            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press(*"papelera")
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()
            assert isinstance(app.screen, TrashScreen)

    asyncio.run(scenario())


def test_snapshot_basico_svg(data_dir):
    async def scenario():
        app = LazyPlanApp()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            svg = app.export_screenshot()
            assert "<svg" in svg
            assert "LazyPlan" in svg

    asyncio.run(scenario())
