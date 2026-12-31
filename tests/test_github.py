import subprocess

from lazyplan import github


class FakeGH:
    """Simula las respuestas de gh/git usadas por create_github_repo."""

    def __init__(self, existing_url="", create_code=0, url="https://github.com/me/demo"):
        self.existing_url = existing_url
        self.create_code = create_code
        self.url = url
        self.created = False
        self.calls = []

    def __call__(self, cmd, **kwargs):
        self.calls.append(cmd)
        if cmd[:2] == ["gh", "--version"]:
            return 0, "gh version 2.45.0", ""
        if cmd[:3] == ["gh", "repo", "view"]:
            if self.created or self.existing_url:
                return 0, f"{self.existing_url or self.url}\n", ""
            return 1, "", "not found"
        if cmd[:3] == ["gh", "repo", "create"]:
            if self.create_code == 0:
                self.created = True
            return self.create_code, self.url if self.create_code == 0 else "", "falló"
        return 0, "", ""


def test_crear_repo_sin_carpeta_no_usa_confirm(monkeypatch):
    fake = FakeGH()
    monkeypatch.setattr(github, "_run", fake)

    result = github.create_github_repo(
        title="Demo",
        description="Desc",
        private=True,
    )

    assert result.success
    assert result.url == "https://github.com/me/demo"
    assert result.error == ""
    create_calls = [call for call in fake.calls if call[:3] == ["gh", "repo", "create"]]
    assert len(create_calls) == 1
    command = create_calls[0]
    assert command == [
        "gh",
        "repo",
        "create",
        "demo",
        "--private",
        "--description",
        "Desc",
    ]
    assert "--confirm" not in command


def test_crear_repo_con_carpeta_usa_source_y_push(monkeypatch, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "README.md").write_text("# Demo\n", encoding="utf-8")
    fake = FakeGH()
    monkeypatch.setattr(github, "_run", fake)
    monkeypatch.setattr(github, "_prepare_local_repo", lambda path: (True, ""))

    result = github.create_github_repo(
        title="Demo",
        folder_path=str(folder),
    )

    assert result.success
    assert result.url == "https://github.com/me/demo"
    create_call = next(
        call for call in fake.calls if call[:3] == ["gh", "repo", "create"]
    )
    assert "--source" in create_call
    assert str(folder.resolve()) in create_call
    assert "--push" in create_call
    assert "--confirm" not in create_call


def test_repo_existente_distinto_falla(monkeypatch):
    fake = FakeGH(existing_url="https://github.com/me/demo")
    monkeypatch.setattr(github, "_run", fake)

    result = github.create_github_repo(title="Demo")

    assert not result.success
    assert "ya existe" in result.error.lower()
    assert not any(call[:3] == ["gh", "repo", "create"] for call in fake.calls)


def test_repo_existente_con_misma_url_reintenta_push(monkeypatch, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    fake = FakeGH(existing_url="https://github.com/me/demo")
    pushed = []
    monkeypatch.setattr(github, "_run", fake)
    monkeypatch.setattr(
        github,
        "_push_existing_remote",
        lambda path, url: (pushed.append((path, url)) or (True, "")),
    )

    result = github.create_github_repo(
        title="Demo",
        folder_path=str(folder),
        existing_url="https://github.com/me/demo",
    )

    assert result.success
    assert result.url == "https://github.com/me/demo"
    assert len(pushed) == 1
    assert not any(call[:3] == ["gh", "repo", "create"] for call in fake.calls)


def test_run_convierte_timeout_en_error(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="gh", timeout=5)

    monkeypatch.setattr(github.subprocess, "run", timeout)

    code, _, error = github._run(["gh", "repo", "view", "x"], timeout=5)

    assert code is None
    assert "tiempo límite" in error
