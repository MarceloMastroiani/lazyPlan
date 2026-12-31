import sqlite3

import pytest

from lazyplan import db, storage
from lazyplan.models import Priority, Project


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYPLAN_DATA_DIR", str(tmp_path))
    return tmp_path


def test_base_nueva_queda_en_version_2(data_dir):
    storage.save_project(Project(title="Demo"))

    assert db.schema_version() == db.SCHEMA_VERSION == 2


def test_migra_una_base_v1_y_conserva_los_datos(data_dir):
    db_path = data_dir / "lazyplan.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(db._SCHEMA)
        conn.execute(
            """
            INSERT INTO projects (
                id, title, description, stack, status, links,
                github_url, folder_path, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "viejo123",
                "Proyecto viejo",
                "Descripción",
                '["Python"]',
                "activa",
                '["https://ejemplo.com"]',
                "https://github.com/me/viejo",
                "/tmp/viejo",
                "2026-01-01T00:00:00",
                "2026-01-02T00:00:00",
            ),
        )
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
    finally:
        conn.close()

    assert db.schema_version() == 1

    projects = storage.load_projects()

    migration_backups = list((data_dir / "backups").glob("pre-migration-v1-*.db"))
    assert len(migration_backups) == 1
    assert db.schema_version() == 2
    assert len(projects) == 1
    project = projects[0]
    assert project.id == "viejo123"
    assert project.title == "Proyecto viejo"
    assert project.description == "Descripción"
    assert project.stack == ["Python"]
    assert project.links == ["https://ejemplo.com"]
    assert project.github_url == "https://github.com/me/viejo"
    assert project.folder_path == "/tmp/viejo"
    assert project.tags == []
    assert project.priority is Priority.NINGUNA
    assert project.next_action == ""


def test_migra_una_base_v0_existente_y_hace_backup(data_dir):
    db_path = data_dir / "lazyplan.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(db._SCHEMA)
        conn.execute(
            "INSERT INTO projects (id, title, created_at, updated_at) "
            "VALUES ('v0proj01', 'Proyecto v0', '2026-01-01', '2026-01-01')"
        )
        conn.commit()
    finally:
        conn.close()

    projects = storage.load_projects()

    assert db.schema_version() == 2
    assert [p.title for p in projects] == ["Proyecto v0"]
    assert list((data_dir / "backups").glob("pre-migration-v0-*.db"))
