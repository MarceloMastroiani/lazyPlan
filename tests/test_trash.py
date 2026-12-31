from pathlib import Path

import pytest

from lazyplan import folders, trash


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYPLAN_DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


def test_mover_registra_entrada_y_restaurar_la_devuelve(tmp_path, data_dir):
    created = folders.create_project_folders("Demo", base_dir=tmp_path)
    root = Path(created.path)

    moved = folders.delete_project_folder(
        str(root), project_id="proj0001", project_title="Demo"
    )

    assert moved.success
    entries = trash.load_entries()
    assert len(entries) == 1
    entry = entries[0]
    assert entry.project_id == "proj0001"
    assert entry.project_title == "Demo"
    assert entry.original_path == str(root)
    assert entry.trash_path == moved.trash_path
    assert entry.exists

    restored = trash.restore(entry)

    assert restored.success
    assert root.is_dir()
    assert (root / "README.md").is_file()
    assert trash.load_entries() == []


def test_restaurar_falla_si_el_original_ya_existe(tmp_path, data_dir):
    created = folders.create_project_folders("Demo", base_dir=tmp_path)
    root = Path(created.path)
    folders.delete_project_folder(str(root), project_title="Demo", manifest_path=data_dir / "trash.json")
    entry = trash.load_entries()[0]
    root.mkdir()

    result = trash.restore(entry)

    assert not result.success
    assert "ya existe" in result.error.lower()
    assert len(trash.load_entries()) == 1


def test_restaurar_falla_si_la_carpeta_ya_no_esta(tmp_path, data_dir):
    entry = trash.register_deleted(
        tmp_path / "Demo",
        tmp_path / trash.TRASH_DIR_NAME / "Demo-1",
        project_title="Demo",
    )

    result = trash.restore(entry)

    assert not result.success
    assert "ya no existe" in result.error.lower()
    assert len(trash.load_entries()) == 1


def test_buscar_por_id_prefijo_titulo_y_carpeta(tmp_path, data_dir):
    entry = trash.register_deleted(
        tmp_path / "Mi Carpeta",
        tmp_path / trash.TRASH_DIR_NAME / "Mi Carpeta-1",
        project_title="Mi Proyecto",
    )

    assert trash.find_entries(entry.id[:4]) == [entry]
    assert trash.find_entries("mi proyecto") == [entry]
    assert trash.find_entries("Mi Carpeta") == [entry]
    assert trash.find_entries("no-existe") == []


def test_purge_elimina_definitivamente_y_quita_entrada(tmp_path, data_dir):
    source = tmp_path / "Demo"
    source.mkdir()
    (source / "archivo.txt").write_text("hola", encoding="utf-8")
    moved = folders.delete_project_folder(str(source), project_title="Demo")
    entry = trash.load_entries()[0]

    result = trash.purge(entry)

    assert result.success
    assert not Path(moved.trash_path).exists()
    assert trash.load_entries() == []


def test_purge_rechaza_rutas_fuera_de_la_papelera(tmp_path, data_dir):
    outside = tmp_path / "importante"
    outside.mkdir()
    entry = trash.TrashEntry(
        id="abc12345",
        project_id="",
        project_title="Importante",
        original_path=str(tmp_path / "original"),
        trash_path=str(outside),
        deleted_at="2026-01-01T00:00:00",
    )

    result = trash.purge(entry)
    assert not result.success
    assert outside.exists()


def test_manifiesto_corrupto_no_se_sobrescribe(tmp_path, data_dir):
    manifest = data_dir / "trash.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("{no es json", encoding="utf-8")

    with pytest.raises(trash.TrashError):
        trash.load_entries()

    with pytest.raises(trash.TrashError):
        trash.register_deleted(tmp_path / "a", tmp_path / ".lazyplan-trash" / "a")
    assert manifest.read_text(encoding="utf-8") == "{no es json"
