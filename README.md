<p align="center">
  <img src="https://raw.githubusercontent.com/MarceloMastroiani/lazyPlan/main/lazyplan/assets/lazyplan-logo-horizontal.svg" alt="LazyPlan" width="420">
</p>

# 💤 LazyPlan

[![PyPI](https://img.shields.io/pypi/v/lazyplan)](https://pypi.org/project/lazyplan/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/lazyplan/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/MarceloMastroiani/lazyPlan/blob/main/LICENSE)

TUI para capturar y gestionar ideas de proyectos, directo desde la terminal.

Cuando se te ocurre una idea, no necesitás abrir un editor de texto ni un doc en la nube: la anotás en segundos, con stack tecnológico, estado y links, y seguís trabajando. Cuando la idea madura, LazyPlan te ayuda a llevarla a código real: crea la carpeta del proyecto y el repositorio en GitHub sin salir de la TUI.

## ✨ Features

- **Lista de proyectos** con búsqueda tolerante a acentos y filtros por estado, etiqueta y prioridad
- **Vista de detalle** con toda la información del proyecto, próxima acción y atajos para abrir carpeta o GitHub
- **Crear y editar** proyectos con formulario completo (título, descripción, stack, estado, links, etiquetas, prioridad y próxima acción)
- **Captura rápida por CLI** (`lazyplan new`) con sintaxis `#etiqueta !prioridad @Stack`, incluso leyendo desde stdin
- **Scaffolding de carpetas** — crea la estructura del proyecto (`src/`, `docs/`, `README.md`) con un atajo
- **Integración con GitHub CLI** — crea el repositorio (público o privado) y hace el push inicial desde la TUI, con timeouts y recuperación si el push falla
- **Backups automáticos** diarios con rotación, y comandos `backup`, `backups`, `restore` y `doctor`
- **Borrado seguro de carpetas** — pide confirmación y mueve la carpeta a `.lazyplan-trash`; la papelera local permite listar, restaurar o eliminar definitivamente desde la TUI y la CLI
- **Exportación a Markdown** con filtros reutilizados de la búsqueda y salida a archivo o stdout
- **CLI completa**: `new`, `ls`, `search`, `show`, `edit`, `rm`, `open`, `stats`, `export`, `trash`, `backup`, `restore`, `doctor` y `migrate`, con salida `--json`
- **Command palette** (`ctrl+p`) con acciones propias, ayuda (`?`) y filtros con `1`-`5`
- **Tema propio** (Onyx + Violet) sobre Textual
- **Persistencia local** en SQLite, sin backend ni cuenta

## 📦 Instalación

Requisitos: Python 3.11+ y, opcionalmente, [GitHub CLI](https://cli.github.com/) (`gh`) si vas a usar la integración con GitHub.

LazyPlan está publicado en [PyPI](https://pypi.org/project/lazyplan/).

### Con pipx (recomendado)

```bash
pipx install lazyplan
```

### Con pip

```bash
pip install lazyplan
```

### Desde el código fuente

```bash
git clone https://github.com/MarceloMastroiani/lazyPlan
cd lazyPlan

python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate

pip install -e ".[dev]"
```

El extra `dev` instala `pytest` para correr los tests:

```bash
pytest
```

Si vas a crear repositorios desde LazyPlan, autenticá `gh` una sola vez:

```bash
gh auth login
```

## 🚀 Uso

```bash
# Abrir la TUI
lazyplan

# Captura rápida sin abrir la TUI
lazyplan new "App de turnos #salud !alta @TypeScript @FastAPI" --next "Llamar a dos clínicas"
lazyplan new -t "Mi idea" -s "Python, Textual" -d "Descripción breve" --status cruda
pbpaste | lazyplan new --stdin

# Listar, buscar y ver detalle
lazyplan ls
lazyplan ls --status activa --tag salud --json
lazyplan search diseno
lazyplan show <id> --json
lazyplan stats

# Editar, eliminar y abrir
lazyplan edit <id> --priority alta --tags "web, ia" --next "Escribir README"
lazyplan rm <id> --yes
lazyplan open <id>
lazyplan open <id> --github

# Exportar a Markdown
lazyplan export --format md --tag salud --sort titulo -o proyectos.md
lazyplan export --id <id>           # escribe en stdout

# Papelera local de carpetas
lazyplan trash                      # lista entradas
lazyplan trash restore <id|nombre>  # restaura a la ruta original
lazyplan trash purge <id|nombre> --yes

# Ver la carpeta de datos activa
lazyplan where

# Backups de la base
lazyplan backup
lazyplan backups
lazyplan restore --latest --yes

# Revisar salud de la base, backups, gh y git
lazyplan doctor

# Migrar los datos del viejo projects.json a SQLite
lazyplan migrate
```

> El autocompletado de Typer ya viene incluido: `lazyplan --install-completion` o `lazyplan --show-completion`.

### Captura rápida

En `lazyplan new` (o con `--stdin`) podés mezclar el título con tokens simples:

| Token | Efecto |
|---|---|
| `#salud` | Agrega la etiqueta `salud` |
| `!alta` / `!media` / `!baja` | Fija la prioridad |
| `@TypeScript` | Agrega `TypeScript` al stack |

Los tokens reconocidos se sacan del título; el resto queda como título. También podés usar las opciones clásicas `-t`, `-s`, `-d`, `--status`, `--link`, `--tag`, `--priority` y `--next`.

## ⌨️ Atajos de teclado

### Lista de proyectos

| Tecla | Acción |
|---|---|
| `n` | Nuevo proyecto |
| `enter` | Ver detalle |
| `e` | Editar |
| `d` | Eliminar |
| `j` / `k` | Navegar abajo / arriba |
| `ctrl+f` | Buscar (título, descripción, tags, stack, links, próxima acción) |
| `escape` | Limpiar búsqueda |
| `1` / `2` / `3` / `4` / `5` | Filtrar: todos / cruda / activa / pausada / descartada |
| `s` | Cambiar orden: recientes / actualizados / prioridad / título |
| `t` | Abrir la papelera local |
| `?` | Ayuda |
| `ctrl+p` | Command palette con acciones de LazyPlan |
| `q` | Salir |

### Detalle del proyecto

| Tecla | Acción |
|---|---|
| `e` | Editar |
| `d` | Eliminar |
| `f` | Crear carpeta del proyecto |
| `o` | Abrir la carpeta local (`$EDITOR`/`$LAZYPLAN_EDITOR` o gestor de archivos) |
| `ctrl+g` | Crear repositorio en GitHub |
| `g` | Abrir el repositorio en el navegador |
| `?` | Ayuda |
| `escape` | Volver a la lista |

### Editor (crear / editar)

| Tecla | Acción |
|---|---|
| `ctrl+s` | Guardar |
| `escape` | Cancelar |

### Papelera local

| Tecla | Acción |
|---|---|
| `r` / `enter` | Restaurar la carpeta seleccionada a su ruta original |
| `x` | Eliminar definitivamente (pide confirmación) |
| `escape` | Volver a la lista |

### Confirmación de eliminado

| Tecla | Acción |
|---|---|
| `y` | Confirmar |
| `escape` | Cancelar |

## 🗂 Estados de un proyecto

| Estado | Significado |
|---|---|
| 🟡 Cruda | Idea sin desarrollar todavía |
| 🟢 Activa | En desarrollo |
| ⚪ Pausada | En espera |
| 🔴 Descartada | Abandonada |

### Prioridades

| Prioridad | Significado |
|---|---|
| 🔴 Alta | Hacerla pronto |
| 🟡 Media | Cuando haya tiempo |
| ⚪ Baja | Algún día |
| — | Sin prioridad |

## 🏗 Arquitectura

> Para una explicación paso a paso, con analogías y diagramas, mirá
> [`readme_arquitectura.md`](https://github.com/MarceloMastroiani/lazyPlan/blob/main/readme_arquitectura.md).

```
lazyplan/
├── pyproject.toml
├── README.md
└── lazyplan/
    ├── app.py                    # App principal — tema, screens, operaciones de datos
    ├── cli.py                    # Comandos de captura, consulta, edición, backups y diagnóstico
    ├── config.py                 # Rutas de datos (default y override)
    ├── db.py                     # Conexión, esquema versionado, backups y restauración SQLite
    ├── sqlite_store.py           # CRUD de proyectos sobre SQLite
    ├── storage.py                # Fachada pública de persistencia
    ├── json_legacy.py            # Lectura de projects.json para migrar
    ├── models.py                 # Project + Status + Priority
    ├── filtering.py              # Búsqueda sin acentos, filtros y orden compartidos
    ├── quick_capture.py          # Parser de #tags !prioridad @stack
    ├── opening.py                # Abrir carpetas y URLs desde CLI/TUI
    ├── folders.py                # Scaffolding y borrado de carpetas de proyecto
    ├── slugs.py                  # Slugs compartidos por carpetas y GitHub
    ├── trash.py                  # Manifiesto, restauración y purga de la papelera
    ├── export.py                 # Exportación de proyectos a Markdown
    ├── github.py                 # Integración con GitHub CLI (gh)
    ├── lazyplan.tcss              # Estilos (tema Onyx + Violet)
    └── screens/
        ├── base.py               # BaseScreen / LazyPlanModalScreen (acceso tipado a la app)
        ├── main.py                # Lista de proyectos
        ├── detail.py              # Vista de detalle
        ├── editor.py              # Crear / editar proyecto
        ├── confirm_delete.py      # Modal de confirmación de proyecto
        ├── confirm_delete_folder.py # Modal de confirmación de carpeta
        ├── folder_screen.py       # Modal para crear la carpeta del proyecto
        ├── github_screen.py       # Modal para crear el repo en GitHub
        ├── trash.py               # Papelera local: listar, restaurar y purgar
        └── help.py                # Modal de atajos de teclado
```

### Cómo se guardan los datos

Los proyectos se persisten en una base SQLite local:

```
~/.local/share/lazyplan/lazyplan.db
```

Cada proyecto tiene: `id`, `title`, `description`, `stack`, `status`, `links`, `github_url`, `folder_path`, `tags`, `priority`, `next_action`, `created_at` y `updated_at`. `stack`, `links` y `tags` se guardan como JSON dentro de la tabla; `status` y `priority` como texto.

El esquema está versionado con `PRAGMA user_version` y se actualiza con migraciones paso a paso. Antes de aplicar una migración, LazyPlan guarda un backup `pre-migration-v<versión>-*.db` en `backups/`.

La base se crea automáticamente la primera vez que se usa. Si venís de una versión anterior con `projects.json`, migrá una sola vez:

```bash
lazyplan migrate --dry-run   # ver cuántos proyectos se importarían
lazyplan migrate             # importar y respaldar el JSON
lazyplan migrate --from-json ~/projects.json.bak-20261201-120000
lazyplan migrate --replace --yes   # reemplazar la base (respalda la DB)
```

La migración no borra tus datos: renombra `projects.json` a `projects.json.bak-<fecha>` y, con `--replace`, antes respalda `lazyplan.db` como `lazyplan.db.bak-<fecha>`. Para volver atrás, restaurá el backup y usá la versión anterior.

### Backups

LazyPlan crea automáticamente un backup de la base al iniciar la TUI o al crear un proyecto con la CLI si pasó más de un día desde el último. Los backups viven en `~/.local/share/lazyplan/backups/` (o dentro de la carpeta configurada con `--data-dir`) y se rotan los 7 más recientes.

```bash
lazyplan backup              # crear uno ahora
lazyplan backups             # listar backups automáticos
lazyplan restore --latest --yes
lazyplan restore ~/mi-backup.db
lazyplan doctor              # integridad de SQLite, backups, gh y git
```

Antes de restaurar, LazyPlan valida que el archivo sea un SQLite sano con la tabla `projects` y guarda un backup `pre-restore-*.db` de la base actual para poder deshacer.

### Separar datos de producción y desarrollo

Por defecto LazyPlan usa la carpeta del usuario actual, así que cada usuario tiene sus propios datos. Si querés probar cambios sin tocar tus datos reales, apuntá la app a otra carpeta con la variable `LAZYPLAN_DATA_DIR` o con la opción `--data-dir`:

```bash
# Producción: datos reales
lazyplan

# Desarrollo: datos aparte
LAZYPLAN_DATA_DIR=/tmp/lazyplan-dev lazyplan
lazyplan --data-dir /tmp/lazyplan-dev

# Ver qué carpeta está usando la app
lazyplan where
```

La opción `--data-dir` va antes del subcomando (por ejemplo, `lazyplan --data-dir /tmp/lp ls`). Tanto `lazyplan.db` como el `projects.json` legacy viven en esa carpeta, así que una ruta distinta aísla por completo desarrollo de producción.

### Carpetas de proyecto

Por defecto, las carpetas se crean en `~/Proyectos/<slug-del-titulo>/`, con subcarpetas `src/` y `docs/`, y un `README.md` inicial con el título y la descripción del proyecto.

Borrar una carpeta pide confirmación y la mueve a `<carpeta-madre>/.lazyplan-trash/<nombre>-<fecha>/` en vez de eliminarla definitivamente. Se bloquean rutas peligrosas como la raíz, tu carpeta personal, enlaces simbólicos o una carpeta que contenga el directorio actual.

Cada movimiento se registra en `trash.json` dentro de la carpeta de datos. Desde la TUI (`t`) o la CLI (`lazyplan trash`) podés ver las entradas, restaurarlas a su ruta original —revinculando el proyecto si sigue existiendo— o eliminarlas definitivamente con confirmación. Las carpetas movidas por versiones anteriores a `0.4.0` no tienen entrada en el manifiesto y deben recuperarse manualmente desde `.lazyplan-trash`.

### Exportar a Markdown

`lazyplan export` genera un documento Markdown con los proyectos y todos sus campos. Reutiliza los mismos filtros y orden que `ls`/`search`:

```bash
lazyplan export                         # todos, en stdout
lazyplan export --id <id> -o idea.md    # un proyecto
lazyplan export --tag salud --status activa --sort prioridad -o salud.md
```

Si no hay proyectos que coincidan, el comando falla sin crear el archivo.

### Integración con GitHub

Al presionar `ctrl+g` desde el detalle de un proyecto, LazyPlan:

1. Verifica en segundo plano que `gh` esté instalado y autenticado, sin congelar la TUI
2. Te deja elegir si el repo es público o privado
3. Crea el repositorio con `gh repo create` y, si hay carpeta local, usa `--source` + `--push` con `git init`, `commit` y `push` inicial
4. Usa timeouts para `gh` y `git`, y guarda la URL real que devuelve `gh`
5. Si el repo se creó pero el push falló, conserva la URL y permite reintentar el push en vez de volver a crear el repo
6. Guarda la URL del repo en el proyecto

Si `gh` no está instalado o no está autenticado, LazyPlan te muestra cómo instalarlo y autenticarte en vez de fallar silenciosamente.

## 🛠 Stack

- **Python 3.11+**
- **[Textual](https://textual.textualize.io/)** — framework de la TUI
- **[Typer](https://typer.tiangolo.com/)** — CLI (`new`, `ls`, `search`, `show`, `edit`, `rm`, `open`, `stats`, `export`, `trash`, `backup`, `restore`, `doctor`, `migrate`)
- **SQLite** — persistencia local, sin base de datos externa
- **GitHub CLI (`gh`)** — creación de repositorios (opcional)

## 🗺 Roadmap

- [ ] Stack picker visual con categorías (Backend, Frontend, DevOps, DB)
- [ ] Templates de proyecto (NestJS API, React App, etc.)
- [x] Exportar proyectos a Markdown
- [x] Papelera visible y restauración desde la TUI y la CLI
- [x] Abrir el proyecto en el editor (`$EDITOR` / `$LAZYPLAN_EDITOR`) desde el detalle
- [x] Etiquetas, prioridad y próxima acción
- [x] CLI completa con `show`, `edit`, `rm`, `open`, `search`, `stats` y `--json`
- [x] Command palette, ayuda `?`, filtros `1`-`5` y orden con `s`
- [x] Migración a SQLite con esquema versionado
- [x] Backups automáticos de la base
- [x] Borrado recuperable (papelera)

## 📄 Licencia

Distribuido bajo la licencia [MIT](https://github.com/MarceloMastroiani/lazyPlan/blob/main/LICENSE). Podés usarlo, modificarlo y compartirlo libremente, manteniendo el aviso de copyright.
