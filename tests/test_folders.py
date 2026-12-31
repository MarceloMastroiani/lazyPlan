from pathlib import Path

import pytest

from lazyplan import folders


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAZYPLAN_DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


def test_crear_y_mover_carpeta_a_papelera(tmp_path):
    created = folders.create_project_folders("Demo", base_dir=tmp_path, description="Idea")
    assert created.success
    root = Path(created.path)
    assert (root / "src").is_dir()
    assert (root / "docs").is_dir()
    assert (root / "README.md").is_file()

    result = folders.delete_project_folder(str(root))

    assert result.success
    assert not root.exists()
    trash_path = Path(result.trash_path)
    assert trash_path.is_dir()
    assert trash_path.parent.name == folders.TRASH_DIR_NAME
    assert (trash_path / "README.md").read_text(encoding="utf-8").startswith("# Demo")


def test_no_borra_una_carpeta_inexistente(tmp_path):
    result = folders.delete_project_folder(str(tmp_path / "no-existe"))
    assert not result.success
    assert "no existe" in result.error.lower()


def test_bloquea_rutas_peligrosas():
    assert folders.check_safe_folder_path(Path("/")) != ""
    assert folders.check_safe_folder_path(Path.home()) != ""
    assert folders.check_safe_folder_path(Path.home().anchor and Path.home().anchor) != ""


def test_bloquea_enlaces_simbolicos(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)

    error = folders.check_safe_folder_path(link)

    assert "enlace simbólico" in error.lower()


def test_no_permite_borrar_la_papelera(tmp_path):
    trash = tmp_path / folders.TRASH_DIR_NAME
    trash.mkdir()
    inside = trash / "carpeta-vieja"
    inside.mkdir()

    assert folders.check_safe_folder_path(inside) != ""


def test_no_pisa_una_carpeta_con_contenido(tmp_path):
    root = tmp_path / "demo"
    root.mkdir()
    (root / "archivo.txt").write_text("hola", encoding="utf-8")

    result = folders.create_project_folders("Demo", base_dir=tmp_path)

    assert not result.success
    assert "ya existe" in result.error.lower()
