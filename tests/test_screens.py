import asyncio

import pytest
from textual.widgets import DataTable, Input

from lazyplan import storage
from lazyplan.app import LazyPlanApp
from lazyplan.models import Project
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
