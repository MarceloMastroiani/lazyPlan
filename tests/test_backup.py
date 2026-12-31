import sqlite3

import pytest

from lazyplan import db, storage
from lazyplan.models import Project


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYPLAN_DATA_DIR", str(tmp_path))
    return tmp_path


def test_crear_backup_y_rotar(data_dir):
    storage.save_project(Project(title="Demo"))

    first = db.create_backup(keep=2)
    second = db.create_backup(keep=2)
    third = db.create_backup(keep=2)

    assert first is not None and second is not None and third is not None
    backups = db.list_backups()
    assert len(backups) == 2
    assert first not in backups
    assert third in backups


def test_backup_automatico_una_vez_por_dia(data_dir):
    storage.save_project(Project(title="Demo"))

    first = db.maybe_auto_backup()
    second = db.maybe_auto_backup()

    assert first is not None
    assert first.exists()
    assert second is None


def test_backup_sin_base_no_hace_nada(data_dir):
    assert db.create_backup() is None
    assert db.maybe_auto_backup() is None


def test_restaurar_backup_conserva_datos_y_respalda_lo_actual(data_dir):
    original = Project(title="Original")
    storage.save_project(original)
    backup = db.create_backup()
    assert backup is not None

    storage.save_project(Project(title="Agregado"))
    assert len(storage.load_projects()) == 2

    pre_restore = db.restore_db(backup)

    assert pre_restore is not None
    assert pre_restore.exists()
    assert [p.title for p in storage.load_projects()] == ["Original"]

    conn = sqlite3.connect(pre_restore)
    try:
        count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    finally:
        conn.close()
    assert count == 2


def test_restaurar_archivo_invalido_falla(data_dir):
    storage.save_project(Project(title="Demo"))
    bad = data_dir / "roto.db"
    bad.write_text("esto no es sqlite", encoding="utf-8")

    with pytest.raises(sqlite3.DatabaseError):
        db.restore_db(bad)

    assert [p.title for p in storage.load_projects()] == ["Demo"]


def test_restaurar_la_misma_base_falla(data_dir):
    storage.save_project(Project(title="Demo"))

    with pytest.raises(ValueError):
        db.restore_db(data_dir / "lazyplan.db")
