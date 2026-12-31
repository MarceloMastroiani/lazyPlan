import json

import pytest

from lazyplan import storage
from lazyplan.cli import app
from lazyplan.json_legacy import load_json_projects
from lazyplan.models import Project, Status
from typer.testing import CliRunner


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYPLAN_DATA_DIR", str(tmp_path))
    return tmp_path


def test_roundtrip(data_dir):
    p = Project(
        title="Demo",
        description="desc",
        stack=["Python"],
        links=["https://x"],
    )
    storage.save_project(p)

    loaded = storage.load_projects()
    assert len(loaded) == 1
    assert loaded[0].id == p.id
    assert loaded[0].title == "Demo"
    assert loaded[0].stack == ["Python"]
    assert loaded[0].links == ["https://x"]
    assert loaded[0].status is Status.CRUDA


def test_upsert_preserves_created_at(data_dir):
    p = Project(title="Demo")
    storage.save_project(p)
    created = p.created_at

    p.title = "Editado"
    p.touch()
    storage.save_project(p)

    loaded = storage.load_projects()
    assert len(loaded) == 1
    assert loaded[0].title == "Editado"
    assert loaded[0].created_at == created
    assert loaded[0].updated_at == p.updated_at


def test_delete(data_dir):
    p = Project(title="Demo")
    storage.save_project(p)
    storage.delete_project(p.id)
    assert storage.load_projects() == []


def test_order_newest_first(data_dir):
    first = Project(title="Primero", created_at="2026-01-01T00:00:00")
    second = Project(title="Segundo", created_at="2026-02-01T00:00:00")
    storage.save_project(first)
    storage.save_project(second)

    assert [p.title for p in storage.load_projects()] == ["Segundo", "Primero"]


def test_import_from_json(data_dir):
    payload = [
        {
            "id": "abc12345",
            "title": "Viejo",
            "description": "",
            "stack": ["Go"],
            "status": "activa",
            "links": [],
            "github_url": "",
            "folder_path": "",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        }
    ]
    json_path = data_dir / "projects.json"
    json_path.write_text(json.dumps(payload))

    projects = load_json_projects(json_path)
    imported = storage.import_projects(projects)

    assert imported == 1
    loaded = storage.load_projects()
    assert loaded[0].title == "Viejo"
    assert loaded[0].status is Status.ACTIVA
    assert loaded[0].stack == ["Go"]


def test_needs_migration(data_dir):
    assert storage.needs_migration() is False

    (data_dir / "projects.json").write_text("[]")
    assert storage.needs_migration() is True

    storage.save_project(Project(title="Algo"))
    assert storage.needs_migration() is False


def test_migrate_command(data_dir):
    payload = [
        {
            "id": "abc12345",
            "title": "Viejo",
            "description": "",
            "stack": [],
            "status": "cruda",
            "links": [],
            "github_url": "",
            "folder_path": "",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        }
    ]
    (data_dir / "projects.json").write_text(json.dumps(payload))

    result = CliRunner().invoke(app, ["migrate"])

    assert result.exit_code == 0, result.output
    assert (data_dir / "lazyplan.db").exists()
    assert not (data_dir / "projects.json").exists()
    assert list(data_dir.glob("projects.json.bak-*"))
    assert [p.title for p in storage.load_projects()] == ["Viejo"]


def test_needs_migration_advierte_si_json_tiene_ids_ausentes_en_db(data_dir):
    storage.save_project(Project(id="actual01", title="Actual"))
    (data_dir / "projects.json").write_text(
        json.dumps([{"id": "faltante", "title": "Pendiente"}]),
        encoding="utf-8",
    )

    assert storage.needs_migration() is True


def test_needs_migration_no_advierte_si_todos_los_ids_ya_estan(data_dir):
    storage.save_project(Project(id="igual001", title="Actual"))
    (data_dir / "projects.json").write_text(
        json.dumps([{"id": "igual001", "title": "Actual"}]),
        encoding="utf-8",
    )

    assert storage.needs_migration() is False


def test_needs_migration_json_invalido_con_db_llena_advierte(data_dir):
    storage.save_project(Project(title="Actual"))
    (data_dir / "projects.json").write_text("{roto", encoding="utf-8")

    assert storage.needs_migration() is True


def test_needs_migration_json_vacio_con_db_llena_no_advierte(data_dir):
    storage.save_project(Project(title="Actual"))
    (data_dir / "projects.json").write_text("[]", encoding="utf-8")

    assert storage.needs_migration() is False
