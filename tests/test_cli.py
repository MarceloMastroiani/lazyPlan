import json

import pytest
from typer.testing import CliRunner

from lazyplan import storage
from lazyplan.cli import app
from lazyplan.models import Project, Status

runner = CliRunner()


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYPLAN_DATA_DIR", str(tmp_path))
    return tmp_path


def _payload(title="Viejo", **overrides):
    item = {
        "id": "abc12345",
        "title": title,
        "description": "",
        "stack": [],
        "status": "cruda",
        "links": [],
        "github_url": "",
        "folder_path": "",
        "created_at": "2026-01-01T00:00:00",
        "updated_at": "2026-01-01T00:00:00",
    }
    item.update(overrides)
    return item


def _output(result):
    return result.output + (getattr(result, "stderr", "") or "")


def test_new_guarda(data_dir):
    result = runner.invoke(
        app, ["new", "-t", "Demo", "-s", "Python, Go", "--status", "activa"]
    )
    assert result.exit_code == 0, _output(result)

    projects = storage.load_projects()
    assert len(projects) == 1
    assert projects[0].title == "Demo"
    assert projects[0].status is Status.ACTIVA
    assert projects[0].stack == ["Python", "Go"]


def test_new_status_invalido(data_dir):
    result = runner.invoke(app, ["new", "-t", "Demo", "--status", "inventado"])

    assert result.exit_code != 0
    assert "inventado" in _output(result)
    assert storage.load_projects() == []


def test_new_titulo_vacio(data_dir):
    result = runner.invoke(app, ["new", "-t", "   "])

    assert result.exit_code != 0
    assert "título" in _output(result).lower()


def test_ls_lista(data_dir):
    storage.save_project(Project(title="Demo"))

    result = runner.invoke(app, ["ls"])

    assert result.exit_code == 0, _output(result)
    assert "Demo" in _output(result)


def test_ls_avisa_si_hay_json_sin_migrar(data_dir):
    (data_dir / "projects.json").write_text("[]")

    result = runner.invoke(app, ["ls"])

    assert result.exit_code == 0, _output(result)
    assert "migrate" in _output(result)
    assert "Sin proyectos" not in _output(result)


def test_where_no_crea_la_base(data_dir):
    (data_dir / "projects.json").write_text("[]")

    result = runner.invoke(app, ["where"])

    assert result.exit_code == 0, _output(result)
    assert str(data_dir) in _output(result)
    assert "personalizada" in _output(result)
    assert not (data_dir / "lazyplan.db").exists()


def test_migrate_dry_run_no_escribe(data_dir):
    (data_dir / "projects.json").write_text(json.dumps([_payload()]))

    result = runner.invoke(app, ["migrate", "--dry-run"])

    assert result.exit_code == 0, _output(result)
    assert "Se importarían 1" in _output(result)
    assert not (data_dir / "lazyplan.db").exists()
    assert (data_dir / "projects.json").exists()


def test_migrate_from_json_no_renombra(data_dir):
    source = data_dir / "backup.json"
    source.write_text(json.dumps([_payload()]))

    result = runner.invoke(app, ["migrate", "--from-json", str(source)])

    assert result.exit_code == 0, _output(result)
    assert source.exists()
    assert [p.title for p in storage.load_projects()] == ["Viejo"]


def test_migrate_replace_cancelado(data_dir):
    (data_dir / "projects.json").write_text(json.dumps([_payload("Nuevo")]))
    storage.save_project(Project(title="Actual"))

    result = runner.invoke(app, ["migrate", "--replace"], input="n\n")

    assert result.exit_code != 0
    assert [p.title for p in storage.load_projects()] == ["Actual"]
    assert (data_dir / "projects.json").exists()


def test_migrate_replace_con_yes_respalda_db(data_dir):
    (data_dir / "projects.json").write_text(json.dumps([_payload("Nuevo")]))
    storage.save_project(Project(title="Actual"))

    result = runner.invoke(app, ["migrate", "--replace", "--yes"])

    assert result.exit_code == 0, _output(result)
    assert [p.title for p in storage.load_projects()] == ["Nuevo"]
    assert list(data_dir.glob("lazyplan.db.bak-*"))
    assert list(data_dir.glob("projects.json.bak-*"))


def test_backup_lista_y_restaura(data_dir):
    storage.save_project(Project(title="Original"))

    created = runner.invoke(app, ["backup"])
    assert created.exit_code == 0, _output(created)
    assert "Backup creado" in _output(created)

    listed = runner.invoke(app, ["backups"])
    assert listed.exit_code == 0, _output(listed)
    assert "lazyplan-" in _output(listed)

    storage.save_project(Project(title="Agregado"))
    restored = runner.invoke(app, ["restore", "--latest", "--yes"])
    assert restored.exit_code == 0, _output(restored)
    assert [p.title for p in storage.load_projects()] == ["Original"]


def test_doctor_revisa_base_sana(data_dir):
    storage.save_project(Project(title="Demo"))

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == 0, _output(result)
    output = _output(result)
    assert "Base de datos:" in output
    assert "✅" in output
    assert "Proyectos:        1" in output
