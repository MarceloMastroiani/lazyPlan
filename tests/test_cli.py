import json

import pytest
from typer.testing import CliRunner

from lazyplan import storage
from lazyplan.cli import app
from lazyplan.models import Priority, Project, Status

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


def test_new_captura_rapida(data_dir):
    result = runner.invoke(
        app, ["new", "App de turnos #salud !alta @TypeScript @FastAPI"]
    )

    assert result.exit_code == 0, _output(result)
    project = storage.load_projects()[0]
    assert project.title == "App de turnos"
    assert project.tags == ["salud"]
    assert project.priority.value == "alta"
    assert project.stack == ["TypeScript", "FastAPI"]


def test_new_recibe_stdin(data_dir):
    result = runner.invoke(
        app,
        ["new", "--stdin"],
        input="Idea pipe #cli !baja @Go\nDetalle desde stdin\n",
    )

    assert result.exit_code == 0, _output(result)
    project = storage.load_projects()[0]
    assert project.title == "Idea pipe"
    assert project.description == "Detalle desde stdin"
    assert project.tags == ["cli"]
    assert project.priority.value == "baja"
    assert project.stack == ["Go"]


def test_new_con_links_tags_priority_y_next(data_dir):
    result = runner.invoke(
        app,
        [
            "new",
            "Mi idea",
            "--link",
            "https://ejemplo.com",
            "--link",
            "https://otro.com",
            "--tag",
            "#Web",
            "--priority",
            "media",
            "--next",
            "Escribir README",
        ],
    )

    assert result.exit_code == 0, _output(result)
    project = storage.load_projects()[0]
    assert project.links == ["https://ejemplo.com", "https://otro.com"]
    assert project.tags == ["web"]
    assert project.priority.value == "media"
    assert project.next_action == "Escribir README"


def test_show_json_y_edit(data_dir):
    storage.save_project(
        Project(
            title="Demo",
            tags=["salud"],
            priority=Priority.ALTA,
            next_action="Llamar",
        )
    )
    project_id = storage.load_projects()[0].id

    shown = runner.invoke(app, ["show", project_id[:4], "--json"])
    assert shown.exit_code == 0, _output(shown)
    payload = json.loads(shown.output)
    assert payload["title"] == "Demo"
    assert payload["tags"] == ["salud"]
    assert payload["priority"] == "alta"

    edited = runner.invoke(
        app,
        [
            "edit",
            project_id,
            "--title",
            "Demo editada",
            "--desc",
            "Nueva desc",
            "--stack",
            "Python, Go",
            "--status",
            "activa",
            "--links",
            "https://a.com, https://b.com",
            "--tags",
            "web, ia",
            "--priority",
            "baja",
            "--next",
            "Publicar",
        ],
    )
    assert edited.exit_code == 0, _output(edited)

    project = storage.get_project(project_id)
    assert project.title == "Demo editada"
    assert project.description == "Nueva desc"
    assert project.stack == ["Python", "Go"]
    assert project.status is Status.ACTIVA
    assert project.links == ["https://a.com", "https://b.com"]
    assert project.tags == ["web", "ia"]
    assert project.priority.value == "baja"
    assert project.next_action == "Publicar"


def test_rm_pide_confirmacion_y_elimina_con_yes(data_dir):
    storage.save_project(Project(title="Demo"))
    project_id = storage.load_projects()[0].id

    cancelled = runner.invoke(app, ["rm", project_id], input="n\n")
    assert cancelled.exit_code != 0
    assert len(storage.load_projects()) == 1

    deleted = runner.invoke(app, ["rm", project_id, "--yes"])
    assert deleted.exit_code == 0, _output(deleted)
    assert storage.load_projects() == []


def test_ls_filtros_busqueda_y_json(data_dir):
    storage.save_project(
        Project(
            title="Diseño web",
            description="Interfaz",
            status=Status.ACTIVA,
            tags=["salud"],
            priority=Priority.ALTA,
        )
    )
    storage.save_project(
        Project(title="CLI tool", status=Status.CRUDA, priority=Priority.BAJA)
    )

    active = runner.invoke(app, ["ls", "--status", "activa", "--json"])
    assert active.exit_code == 0, _output(active)
    assert [p["title"] for p in json.loads(active.output)] == ["Diseño web"]

    tagged = runner.invoke(app, ["ls", "--tag", "salud", "--json"])
    assert [p["title"] for p in json.loads(tagged.output)] == ["Diseño web"]

    found = runner.invoke(app, ["search", "diseno", "--json"])
    assert found.exit_code == 0, _output(found)
    assert [p["title"] for p in json.loads(found.output)] == ["Diseño web"]

    invalid_sort = runner.invoke(app, ["ls", "--sort", "inventado"])
    assert invalid_sort.exit_code != 0


def test_stats_json(data_dir):
    storage.save_project(Project(title="Uno", tags=["salud"], priority=Priority.ALTA))
    storage.save_project(Project(title="Dos", status=Status.ACTIVA, tags=["salud", "web"]))

    result = runner.invoke(app, ["stats", "--json"])

    assert result.exit_code == 0, _output(result)
    data = json.loads(result.output)
    assert data["total"] == 2
    assert data["por_estado"]["cruda"] == 1
    assert data["por_estado"]["activa"] == 1
    assert data["por_prioridad"]["alta"] == 1
    assert data["tags"]["salud"] == 2


def test_open_usa_opening(data_dir, monkeypatch):
    from lazyplan import opening

    folder = data_dir / "demo"
    folder.mkdir()
    storage.save_project(Project(title="Demo", folder_path=str(folder)))
    project_id = storage.load_projects()[0].id
    calls = []

    def fake_open_folder(path, **kwargs):
        calls.append(("folder", path, kwargs))
        return opening.OpenResult(True)

    def fake_open_url(url):
        calls.append(("url", url))
        return opening.OpenResult(True)

    monkeypatch.setattr(opening, "open_folder", fake_open_folder)
    monkeypatch.setattr(opening, "open_url", fake_open_url)

    result = runner.invoke(app, ["open", project_id])
    assert result.exit_code == 0, _output(result)
    assert calls[0][0] == "folder"
    assert calls[0][1] == str(folder)

    storage.save_project(Project(id=project_id, title="Demo", github_url="https://github.com/me/demo"))
    result = runner.invoke(app, ["open", project_id, "--github"])
    assert result.exit_code == 0, _output(result)
    assert calls[-1] == ("url", "https://github.com/me/demo")
