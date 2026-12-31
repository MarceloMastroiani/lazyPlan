from lazyplan import opening


def test_editor_command_prioriza_lazyplan_editor(monkeypatch):
    monkeypatch.setenv("LAZYPLAN_EDITOR", "code --wait")
    monkeypatch.setenv("EDITOR", "nano")

    assert opening.editor_command() == ["code", "--wait"]


def test_folder_command_usa_editor_configurado(monkeypatch, tmp_path):
    monkeypatch.setenv("LAZYPLAN_EDITOR", "zed")
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.delenv("EDITOR", raising=False)

    command, is_editor = opening.folder_command(tmp_path / "demo")

    assert is_editor is True
    assert command == ["zed", str(tmp_path / "demo")]


def test_open_folder_inexistente_falla(tmp_path):
    result = opening.open_folder(tmp_path / "no-existe")

    assert not result.success
    assert "no existe" in result.error.lower()


def test_open_folder_usa_suspend_cuando_es_editor(monkeypatch, tmp_path):
    monkeypatch.setenv("LAZYPLAN_EDITOR", "true")
    called = []

    class Suspend:
        def __enter__(self):
            called.append("enter")

        def __exit__(self, *args):
            called.append("exit")

    result = opening.open_folder(tmp_path, wait=True, suspend=lambda: Suspend())

    assert result.success
    assert called == ["enter", "exit"]


def test_open_url_valida_esquema(monkeypatch):
    monkeypatch.setattr(opening.webbrowser, "open", lambda url, new=2: True)

    assert opening.open_url("https://github.com/me/demo").success
    assert not opening.open_url("javascript:alert(1)").success
    assert not opening.open_url("").success


def test_open_url_informa_si_no_puede_abrir(monkeypatch):
    monkeypatch.setattr(opening.webbrowser, "open", lambda url, new=2: False)

    result = opening.open_url("https://github.com/me/demo")

    assert not result.success
    assert "no se pudo abrir" in result.error.lower()
