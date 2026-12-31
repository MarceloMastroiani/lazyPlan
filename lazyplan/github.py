"""
Integración con GitHub CLI (gh) para LazyPlan.
Permite crear repos y hacer push inicial desde la TUI.
"""

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

GH_TIMEOUT = 15
GIT_TIMEOUT = 15
CREATE_TIMEOUT = 60
PUSH_TIMEOUT = 180

COMMIT_MESSAGE = "Initial commit – LazyPlan 💤"


@dataclass
class GitHubResult:
    success: bool
    url: str = ""
    error: str = ""


def _run(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    timeout: int = 30,
    gh_noninteractive: bool = False,
    git_noninteractive: bool = False,
) -> tuple[int | None, str, str]:
    """Ejecuta un comando sin permitir prompts interactivos ni colgarse."""
    env = os.environ.copy()
    if gh_noninteractive:
        env["GH_PROMPT_DISABLED"] = "1"
    if git_noninteractive:
        env["GIT_TERMINAL_PROMPT"] = "0"

    try:
        result = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            env=env,
        )
    except FileNotFoundError:
        return None, "", f"No se encontró el comando '{cmd[0]}'."
    except subprocess.TimeoutExpired:
        return None, "", f"'{cmd[0]}' superó el tiempo límite de {timeout}s."
    except OSError as exc:
        return None, "", str(exc)

    return result.returncode, result.stdout, result.stderr


def gh_available() -> bool:
    """Devuelve True si gh está instalado y autenticado."""
    code, _, _ = _run(
        ["gh", "auth", "status"],
        timeout=GH_TIMEOUT,
        gh_noninteractive=True,
    )
    return code == 0


def git_available() -> bool:
    """Devuelve True si git está instalado."""
    code, _, _ = _run(["git", "--version"], timeout=GIT_TIMEOUT)
    return code == 0


def gh_username() -> str:
    """Devuelve el username de GitHub autenticado."""
    code, stdout, _ = _run(
        ["gh", "api", "user", "--jq", ".login"],
        timeout=GH_TIMEOUT,
        gh_noninteractive=True,
    )
    return stdout.strip() if code == 0 else ""


def _normalize_repo_url(url: str) -> str:
    """Reduce una URL de GitHub a 'owner/repo' para compararla."""
    value = url.strip().lower().rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]
    match = re.match(
        r"^(?:https?://(?:www\.)?github\.com/|ssh://git@github\.com/|git@github\.com:)(.+)$",
        value,
    )
    if match:
        return match.group(1).strip("/")
    return value


def _same_repo_url(first: str, second: str) -> bool:
    if not first or not second:
        return False
    return _normalize_repo_url(first) == _normalize_repo_url(second)


def _extract_url(text: str) -> str:
    match = re.search(r"https?://github\.com/[\w.-]+/[\w.-]+", text)
    return match.group(0).rstrip(".") if match else ""


def _repo_url(repo_name: str) -> str:
    """Devuelve la URL del repo si existe, o cadena vacía."""
    code, stdout, _ = _run(
        ["gh", "repo", "view", repo_name, "--json", "url", "--jq", ".url"],
        timeout=GH_TIMEOUT,
        gh_noninteractive=True,
    )
    return stdout.strip() if code == 0 else ""


def _has_files(folder: Path) -> bool:
    try:
        return any(path.name != ".git" for path in folder.iterdir())
    except OSError:
        return False


def _remote_url(folder: Path) -> str:
    code, stdout, _ = _run(
        ["git", "remote", "get-url", "origin"],
        cwd=folder,
        timeout=GIT_TIMEOUT,
    )
    return stdout.strip() if code == 0 else ""


def _prepare_local_repo(folder: Path) -> tuple[bool, str]:
    """Deja la carpeta lista para pushear: repo con al menos un commit."""
    if not folder.exists():
        return False, f"La carpeta no existe: {folder}"
    if not folder.is_dir():
        return False, f"La ruta no es una carpeta: {folder}"

    code, _, error = _run(["git", "--version"], timeout=GIT_TIMEOUT)
    if code != 0:
        return False, error or "git no está instalado."

    code, stdout, _ = _run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=folder,
        timeout=GIT_TIMEOUT,
    )
    is_repo = code == 0 and stdout.strip().lower() == "true"

    if not is_repo:
        if not _has_files(folder):
            return False, "La carpeta está vacía; no hay nada para commitear."
        code, _, error = _run(["git", "init"], cwd=folder, timeout=GIT_TIMEOUT)
        if code != 0:
            return False, error or "No se pudo inicializar git."
        return _commit_initial(folder)

    code, _, _ = _run(["git", "rev-parse", "--verify", "HEAD"], cwd=folder, timeout=GIT_TIMEOUT)
    if code == 0:
        return True, ""

    if not _has_files(folder):
        return False, "El repositorio no tiene commits y la carpeta está vacía."
    return _commit_initial(folder)


def _commit_initial(folder: Path) -> tuple[bool, str]:
    code_email, email, _ = _run(
        ["git", "config", "user.email"], cwd=folder, timeout=GIT_TIMEOUT
    )
    code_name, name, _ = _run(
        ["git", "config", "user.name"], cwd=folder, timeout=GIT_TIMEOUT
    )
    if code_email != 0 or not email.strip() or code_name != 0 or not name.strip():
        return False, (
            "Git no tiene identidad configurada. Configurá: "
            "git config --global user.name \"Tu Nombre\" y "
            "git config --global user.email \"tu@email\""
        )

    for args, fallback in (
        (["git", "add", "-A"], "No se pudieron agregar los archivos al repo."),
        (["git", "commit", "-m", COMMIT_MESSAGE], "No se pudo crear el commit inicial."),
        (["git", "branch", "-M", "main"], "No se pudo crear la rama main."),
    ):
        code, _, error = _run(args, cwd=folder, timeout=GIT_TIMEOUT)
        if code != 0:
            return False, error or fallback

    return True, ""


def _push_existing_remote(folder: Path, repo_url: str) -> tuple[bool, str]:
    """Configura origin si falta y pushea la rama actual."""
    ok, error = _prepare_local_repo(folder)
    if not ok:
        return False, error

    remote = _remote_url(folder)
    if remote and not _same_repo_url(remote, repo_url):
        return False, f"La carpeta ya tiene 'origin' apuntando a {remote}."
    if not remote:
        code, _, error = _run(
            ["git", "remote", "add", "origin", f"{repo_url}.git"],
            cwd=folder,
            timeout=GIT_TIMEOUT,
        )
        if code != 0:
            return False, error or "No se pudo configurar el remoto origin."

    code, stdout, error = _run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=folder,
        timeout=GIT_TIMEOUT,
    )
    branch = stdout.strip() if code == 0 else ""
    if not branch or branch == "HEAD":
        return False, "La carpeta no tiene una rama actual para pushear."

    code, _, error = _run(
        ["git", "push", "-u", "origin", branch],
        cwd=folder,
        timeout=PUSH_TIMEOUT,
        git_noninteractive=True,
    )
    if code != 0:
        return False, error or "No se pudo hacer push al repositorio."
    return True, ""


def create_github_repo(
    title: str,
    description: str = "",
    private: bool = True,
    folder_path: str = "",
    existing_url: str = "",
    owner: str = "",
) -> GitHubResult:
    """
    Crea un repo en GitHub y hace push inicial si hay carpeta.

    Si el repo ya existe y coincide con ``existing_url`` (por ejemplo, un
    intento anterior donde falló el push), reintenta el push en vez de
    volver a crearlo.
    """
    slug = to_slug(title)
    owner = owner.strip().strip("/")
    repo_name = f"{owner}/{slug}" if owner else slug
    visibility = "--private" if private else "--public"

    code, _, error = _run(
        ["gh", "--version"],
        timeout=GH_TIMEOUT,
        gh_noninteractive=True,
    )
    if code != 0:
        return GitHubResult(False, error=error or "GitHub CLI (gh) no está instalado.")

    folder = Path(folder_path).expanduser() if folder_path else None
    if folder is not None and not folder.is_dir():
        return GitHubResult(
            False,
            error=f"La carpeta configurada no existe: {folder}",
        )

    existing = _repo_url(repo_name)
    if existing:
        if existing_url and _same_repo_url(existing, existing_url):
            if folder is None:
                return GitHubResult(True, url=existing)
            pushed, push_error = _push_existing_remote(folder, existing)
            if pushed:
                return GitHubResult(True, url=existing)
            return GitHubResult(
                True,
                url=existing,
                error=f"El repo ya existía y el push falló: {push_error}",
            )
        return GitHubResult(
            False,
            error=f"El repositorio ya existe: {existing}",
        )

    if folder is not None:
        ok, prep_error = _prepare_local_repo(folder)
        if not ok:
            return GitHubResult(False, error=prep_error)

    cmd = ["gh", "repo", "create", repo_name, visibility]
    if description.strip():
        cmd += ["--description", description.strip()[:255]]
    if folder is not None:
        cmd += ["--source", str(folder.resolve()), "--push"]

    code, stdout, stderr = _run(
        cmd,
        cwd=folder,
        timeout=PUSH_TIMEOUT if folder is not None else CREATE_TIMEOUT,
        gh_noninteractive=True,
        git_noninteractive=True,
    )

    url = _repo_url(repo_name) or _extract_url(f"{stdout}\n{stderr}")
    if not url:
        username = gh_username()
        if username:
            url = f"https://github.com/{repo_name if owner else f'{username}/{repo_name}'}"

    if code == 0:
        return GitHubResult(
            True,
            url=url,
            error="" if url else "Repo creado, pero no se pudo obtener la URL.",
        )

    # Si el repo llegó a crearse pero el push falló, intentamos recuperarlo.
    created_url = _repo_url(repo_name)
    if created_url:
        if folder is not None:
            pushed, push_error = _push_existing_remote(folder, created_url)
            if pushed:
                return GitHubResult(True, url=created_url)
            return GitHubResult(
                True,
                url=created_url,
                error=f"Repo creado pero push falló: {push_error}",
            )
        return GitHubResult(
            True,
            url=created_url,
            error=stderr.strip() or "El repo existe, pero gh devolvió un error.",
        )

    return GitHubResult(
        False,
        error=stderr.strip() or stdout.strip() or "Error al crear el repositorio",
    )


def to_slug(title: str) -> str:
    """Convierte un título a slug válido para GitHub."""
    slug = title.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "mi-proyecto"
