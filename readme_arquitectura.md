# Arquitectura de LazyPlan

> Este documento explica cómo está armado LazyPlan y qué cambió en la última
> refactorización, **sin asumir que ya conocés el código**.
>
> Los diagramas están hechos con Mermaid: se ven como cajas y flechas dibujadas
> a mano, al estilo Excalidraw. GitHub, GitLab, Obsidian y VS Code (con la
> extensión de Mermaid) los dibujan solos. Si tu editor no los renderiza, igual
> se entienden como texto. Más abajo hay una versión ASCII del diagrama
> principal para pegar en cualquier lado.

---

## Lectura rápida

- La base SQLite es la **única fuente de verdad**.
- La CLI y la TUI son dos entradas distintas; las dos usan `storage.py`.
- La app ya no guarda una lista paralela en memoria ni traduce nombres de
  pantallas con `if/elif`.
- La migración importa el JSON viejo, lo respalda y **no lo borra**.
- Producción y desarrollo se separan con `--data-dir` o
  `LAZYPLAN_DATA_DIR`.

## Contenido

1. Qué es LazyPlan
2. La idea de una sola fuente de verdad
3. Mapa general (Mermaid + ASCII)
4. Los archivos, uno por uno
5. Cómo se crea o edita un proyecto
6. Cómo se borra (y el bug que se arregló)
7. Cómo se migra el JSON viejo
8. Producción vs desarrollo
9. Qué cambié exactamente y por qué
10. Qué NO cambié
11. Glosario
12. Cómo probar
13. Árbol de archivos
14. Decisiones de diseño
15. Pendientes
16. Resumen en 10 líneas

---

## 1. Qué es LazyPlan, en una frase

LazyPlan es una agenda de ideas de proyectos.

Podés usarla de dos formas:

1. **Con la TUI**: una pantalla interactiva en la terminal, con listas,
   filtros, formularios y ventanas.
2. **Con la CLI**: comandos de texto como `lazyplan new`, `lazyplan ls` o
   `lazyplan migrate`.

En los dos casos, los proyectos se guardan en un archivo SQLite local. No hay
servidor, no hay cuenta, no hay nube. Todo vive en tu computadora.

---

## 2. La idea más importante: una sola fuente de verdad

Antes la aplicación tenía **dos lugares** donde vivían los proyectos:

- la base SQLite, y
- una lista en memoria dentro de `LazyPlanApp`.

Cada vez que guardabas o borrabas algo, había que actualizar **las dos** cosas a
mano. Si una se actualizaba y la otra no, la pantalla mostraba datos viejos.

Ahora hay **una sola fuente de verdad**: la base SQLite.

- Cuando la pantalla principal arranca, lee la base.
- Cuando volvés a la pantalla principal después de crear, editar o borrar,
  vuelve a leer la base.
- La app ya no guarda una copia paralela de la lista.

Es como tener una única libreta oficial: si querés saber qué proyectos hay,
mirás la libreta. No hay una fotocopia que puede quedar desactualizada.

---

## 3. Mapa general de la aplicación

### 3.1 Diagrama principal (Mermaid, estilo Excalidraw)

```mermaid
flowchart TD
    User([👤 Usuario])

    subgraph Entrada [Dos formas de entrar]
        CLI["⌨️ CLI<br/>new / ls / search / show / edit / rm / open / stats / export / trash / backup / migrate"]
        TUI["🖥️ TUI<br/>pantallas Textual"]
    end

    subgraph Aplicacion [Lógica de la aplicación]
        APP["🧠 LazyPlanApp<br/>punto de entrada de la TUI<br/>cargar / guardar / borrar"]
        MODELS["📦 models.py<br/>Project + Status + Priority"]
    end

    subgraph Persistencia [Persistencia]
        STORAGE["🧾 storage.py<br/>fachada: el mostrador"]
        STORE["🗄️ sqlite_store.py<br/>CRUD y traducción de filas"]
        DB["🔌 db.py<br/>conexión, esquema versionado y backup"]
        SQLITE[("💾 SQLite<br/>lazyplan.db")]
        LEGACY["📜 json_legacy.py<br/>lee el JSON viejo"]
        JSON[("📄 projects.json<br/>solo para migrar")]
    end

    subgraph Configuracion [Configuración]
        CONFIG["🧭 config.py<br/>¿dónde viven los datos?"]
    end

    subgraph Efectos [Efectos externos]
        FOLDERS["📁 folders.py<br/>crear y borrar carpetas"]
        TRASH["🗑️ trash.py<br/>manifiesto y restauración"]
        EXPORT["📝 export.py<br/>salida Markdown"]
        GITHUB["🐙 github.py<br/>habla con gh"]
        FS[("📂 Disco")]
        GH[("🌐 GitHub")]
    end

    User --> CLI
    User --> TUI

    TUI --> APP
    APP --> STORAGE
    CLI --> STORAGE

    APP --> MODELS
    STORAGE --> STORE
    STORE --> DB
    DB --> SQLITE

    STORAGE -. migración .-> LEGACY
    LEGACY --> JSON

    CONFIG --> DB
    CONFIG --> STORE

    APP --> FOLDERS
    APP --> GITHUB
    APP --> TRASH
    CLI --> EXPORT
    FOLDERS --> FS
    FOLDERS --> TRASH
    TRASH --> FS
    GITHUB --> GH

    classDef user fill:#FFE8A3,stroke:#B08900,stroke-width:2px,color:#333
    classDef ui fill:#DDEBFF,stroke:#3B6FB6,stroke-width:2px,color:#123
    classDef core fill:#E8DDFF,stroke:#6B46C1,stroke-width:2px,color:#123
    classDef data fill:#DDF6E1,stroke:#2F855A,stroke-width:2px,color:#123
    classDef effect fill:#FFE1E1,stroke:#B23B3B,stroke-width:2px,color:#123

    class User user
    class CLI,TUI ui
    class APP,MODELS,CONFIG core
    class STORAGE,STORE,DB,SQLITE,LEGACY,JSON data
    class FOLDERS,GITHUB,TRASH,EXPORT,FS,GH effect
```

### 3.2 El mismo mapa en ASCII (para cualquier editor)

```text
┌──────────────────────────────────────────────────────────────┐
│                         👤 USUARIO                           │
└───────────────────────────┬──────────────────────────────────┘
                            │
          ┌─────────────────┴─────────────────┐
          │                                   │
   ┌──────▼───────┐                   ┌───────▼────────┐
   │  ⌨️  CLI      │                   │  🖥️  TUI        │
   │ new / ls     │                   │  MainScreen    │
   │ export/trash │                   │  DetailScreen  │
   └──────┬───────┘                   │  EditorScreen  │
          │                           └───────┬────────┘
          │                                   │
          │                           ┌───────▼────────┐
          │                           │  LazyPlanApp   │
          │                           │  intermediario │
          │                           └───────┬────────┘
          │                                   │
          └─────────────────┬─────────────────┘
                            │
                    ┌───────▼────────┐
                    │  storage.py    │  "el mostrador"
                    │  API pública   │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │ sqlite_store.py│  "el empleado SQL"
                    │  CRUD          │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │     db.py      │  "la conexión"
                    │ esquema/backup │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │    SQLite      │
                    │  lazyplan.db   │
                    └────────────────┘

   Al costado, como cajas aparte:
   🧭 config.py   → decide en qué carpeta están los datos
   📁 folders.py  → crea/borra carpetas reales del disco
   🗑️ trash.py    → registra y restaura entradas de la papelera
   📝 export.py   → convierte proyectos en Markdown
   🐙 github.py   → ejecuta gh y git para crear repos
```

---

## 4. Los archivos, uno por uno

Pensá en la app como un edificio con distintos mostradores. Cada archivo tiene
un trabajo claro.

| Archivo | Nombre fácil | Qué hace | Qué NO hace |
|---|---|---|---|
| `models.py` | La ficha | Define qué es un proyecto (`Project`) y sus estados (`Status`) | No guarda nada |
| `config.py` | El GPS | Decide en qué carpeta viven la base y el JSON viejo | No lee ni escribe proyectos |
| `db.py` | La caja fuerte | Abre SQLite, crea la tabla, hace backups | No sabe qué es un proyecto |
| `sqlite_store.py` | El empleado SQL | Traduce `Project` a filas y filas a `Project`; hace CRUD | No dibuja pantallas |
| `storage.py` | El mostrador | Es la API pública de persistencia; esconde el SQL | No tiene lógica de pantallas |
| `json_legacy.py` | El traductor | Lee el `projects.json` del formato viejo | No migra por sí solo |
| `cli.py` | La ventanilla de texto | Comandos de captura, consulta, edición, exportación, papelera, backups y migración | No abre la TUI |
| `app.py` | El punto de entrada | Prepara el tema, abre la pantalla principal y presta operaciones de datos y papelera | No sabe SQL |
| `screens/*.py` | Las pantallas | Muestran la lista, el detalle, el editor, la papelera y los modales | No saben SQL |
| `folders.py` | El carpintero | Crea carpetas reales de proyectos y las mueve a la papelera | No toca la base |
| `slugs.py` | El normalizador | Convierte títulos en slugs para carpetas y GitHub | No toca la base |
| `trash.py` | El archivo de la papelera | Mantiene `trash.json`, restaura y elimina definitivamente | No toca la base |
| `export.py` | El redactor | Renderiza proyectos como Markdown | No toca la base |
| `github.py` | El ayudante de GitHub | Ejecuta `gh` y `git` para crear repositorios | No toca la base |

### 4.1 `models.py`: la ficha del proyecto

Un proyecto es un objeto con estos datos:

- `id`: un código corto único.
- `title`: el nombre.
- `description`: la descripción.
- `stack`: una lista de tecnologías.
- `status`: cruda, activa, pausada o descartada.
- `links`: una lista de enlaces.
- `github_url`: la URL del repositorio, si tiene.
- `folder_path`: la carpeta local, si tiene.
- `tags`: lista de etiquetas.
- `priority`: ninguna, baja, media o alta.
- `next_action`: próxima acción concreta.
- `created_at` y `updated_at`: fechas.

`Status` es una lista cerrada de opciones. Eso evita que alguien guarde un
estado inventado como `"en llamas"`.

### 4.2 `config.py`: el GPS

Siempre hay una pregunta de fondo: **¿en qué carpeta están mis datos?**

Por defecto:

```text
~/.local/share/lazyplan/
├── lazyplan.db       ← la base nueva
├── trash.json        ← manifiesto de carpetas en la papelera
├── backups/          ← backups automáticos y pre-restore
└── projects.json     ← el archivo viejo, si venís de una versión anterior
```

Pero podés cambiar la carpeta con:

- la variable de entorno `LAZYPLAN_DATA_DIR`, o
- la opción `lazyplan --data-dir /otra/carpeta`.

`config.py` es el único lugar que decide eso. El resto de la app le pregunta a
`config.py` y no arma rutas por su cuenta.

### 4.3 `db.py`: la caja fuerte

`db.py` sabe seis cosas:

1. **Abrir** una conexión a SQLite.
2. **Crear** la tabla `projects` si no existe.
3. **Migrar** el esquema paso a paso con `PRAGMA user_version` (versión 2:
   etiquetas, prioridad y próxima acción), respaldando antes con
   `pre-migration-v<versión>-*.db`.
4. **Respaldar** la base antes de una operación peligrosa.
5. **Rotar** backups automáticos (uno por día, los 7 más recientes).
6. **Restaurar** un backup validando integridad y guardando antes un
   `pre-restore-*.db` de la base actual.

La tabla se ve así, en simple:

| Columna | Qué guarda |
|---|---|
| `id` | código único |
| `title` | nombre |
| `description` | descripción |
| `stack` | lista de tecnologías, guardada como texto JSON |
| `status` | estado como texto |
| `links` | lista de enlaces, guardada como texto JSON |
| `github_url` | URL de GitHub |
| `folder_path` | carpeta local |
| `tags` | lista de etiquetas, guardada como texto JSON |
| `priority` | prioridad como texto (`ninguna`, `baja`, `media`, `alta`) |
| `next_action` | próxima acción concreta |
| `created_at` | cuándo se creó |
| `updated_at` | cuándo se editó por última vez |

SQLite es una base de datos que vive en **un solo archivo**. No necesitás
instalar un servidor. Es como un archivador que ya viene incluido con Python.

El backup no se hace copiando el archivo a mano. Se usa la API de backup de
SQLite porque la base trabaja en modo WAL, que escribe parte de los cambios en
archivos auxiliares. Copiar a mano podría dejar una copia incompleta.

### 4.4 `sqlite_store.py`: el empleado SQL

Este archivo es el que realmente habla con la base.

Sus tareas:

- `load_projects()`: trae todos los proyectos, del más nuevo al más viejo.
- `get_project(id)`: trae uno solo.
- `save_project(project)`: inserta o actualiza.
- `delete_project(id)`: borra.
- `import_projects(lista)`: importa varios, por ejemplo en una migración.
- `needs_migration()`: mira si hay un JSON viejo esperando ser migrado, sin
  modificar nada.

La parte importante es la **traducción**:

```text
Project (Python)  →  fila de la tabla (SQLite)
fila de la tabla  →  Project (Python)
```

Por eso `stack` y `links`, que en Python son listas, en la base se guardan como
texto JSON. Cuando se leen, se vuelven a convertir en listas.

### 4.5 `storage.py`: el mostrador

`storage.py` es una **fachada**. Una fachada es un mostrador amable que te
atiende sin que veas la cocina.

La CLI y la TUI no llaman directamente a `sqlite_store.py`. Le hablan a
`storage.py`, que ofrece nombres simples:

```python
storage.load_projects()
storage.save_project(project)
storage.delete_project(id)
storage.import_projects(projects)
storage.needs_migration()
```

Si algún día cambia la forma de guardar, se toca `sqlite_store.py` y el resto
de la app sigue igual. Es como cambiar los motores de un auto sin cambiar el
volante.

### 4.6 `json_legacy.py`: el traductor del formato viejo

Antes LazyPlan guardaba todo en `projects.json`. Este archivo sabe leer ese
formato y convertirlo a objetos `Project`.

Se usa **solo durante la migración**. La app normal no lee el JSON viejo.

### 4.7 `cli.py`: la ventanilla de texto

Comandos disponibles:

```bash
lazyplan new "App de turnos #salud !alta @TypeScript" --next "Llamar clínica"
pbpaste | lazyplan new --stdin
lazyplan ls --status activa --tag salud --sort prioridad --json
lazyplan search diseno
lazyplan show <id> --json
lazyplan edit <id> --priority alta --tags "web, ia" --next "Escribir README"
lazyplan rm <id> --yes
lazyplan open <id> [--folder | --github]
lazyplan stats [--json]
lazyplan export --format md --tag salud --sort titulo -o proyectos.md
lazyplan export --id <id>
lazyplan trash
lazyplan trash restore <id|nombre>
lazyplan trash purge <id|nombre> --yes
lazyplan where
lazyplan migrate
lazyplan backup
lazyplan backups
lazyplan restore --latest --yes
lazyplan doctor
```

`new` acepta captura rápida (`#etiqueta`, `!alta|!media|!baja`, `@Stack`),
opciones clásicas y stdin. `ls`/`search` comparten filtros y búsqueda sin
acentos. `show`/`edit`/`rm` resuelven el proyecto por ID o prefijo único.
`open` abre la carpeta local o GitHub con `opening.py`. `stats` resume el
estado de la base y `--json` está disponible en los comandos de lectura.
`export` reutiliza los filtros y el orden de `ls`/`search` para generar
Markdown en stdout o en un archivo. `trash` lista el manifiesto, restaura
carpetas a su ruta original (revinculando el proyecto) y permite purgarlas con
confirmación. `where` muestra qué carpeta está usando. `migrate` pasa los datos del JSON
viejo a SQLite. `backup`/`backups`/`restore` manejan copias seguras de la base y
`doctor` revisa integridad, esquema, migración pendiente y las herramientas
`gh` y `git`.

### 4.8 `app.py`: el punto de entrada de la TUI

`LazyPlanApp` hace tres cosas:

1. Configura el tema visual y crea el backup automático diario.
2. Abre `MainScreen`.
3. Presta cuatro operaciones de datos:
   - `load_projects()`
   - `get_project(id)` (para refrescar el detalle)
   - `save_project(project)`
   - `delete_project(id)`
4. Expone `restore_trash_entry()` y `purge_trash_entry()` para la papelera.
5. Extiende el command palette (`ctrl+p`) con `get_system_commands()`:
   nuevo proyecto, buscar, filtros por estado, cambiar orden, papelera, backup
   y ayuda.

Esas operaciones de datos son delegados: simplemente llaman a `storage.py` o
`trash.py`. La app no tiene SQL ni sabe cómo se guarda un proyecto.

### 4.9 `screens/`: las pantallas

Cada pantalla tiene una responsabilidad:

- `main.py`: la lista principal, con búsqueda sin acentos, filtros (`1`-`5`)
  y orden (`s`).
- `detail.py`: el detalle de un proyecto, con próxima acción y apertura de
  carpeta (`o`) o GitHub (`g`).
- `editor.py`: el formulario para crear o editar, incluyendo etiquetas,
  prioridad y próxima acción.
- `help.py`: modal de ayuda con los atajos (`?`).
- `trash.py`: la papelera local, con restauración (`r`/`enter`) y purga
  confirmada (`x`).
- `confirm_delete.py`: el modal que pregunta “¿seguro?” antes de borrar un proyecto.
- `confirm_delete_folder.py`: el modal que pregunta “¿seguro?” antes de mandar la carpeta a la papelera.
- `folder_screen.py`: el modal para crear o mandar la carpeta local a la papelera.
- `github_screen.py`: el modal para crear el repositorio en GitHub.
- `base.py`: clases base para acceder a la app de forma tipada.

Las pantallas **no hablan con SQLite**. Le piden los datos a la app, y la app se
los pide a `storage.py`.

### 4.10 `folders.py`, `trash.py`, `export.py`, `slugs.py`, `github.py` y `opening.py`

Estos archivos hacen cosas por fuera de la base:

- `opening.py`: abre carpetas con `LAZYPLAN_EDITOR`/`VISUAL`/`EDITOR` o el
  gestor de archivos del sistema, y abre URLs con el navegador. En la TUI usa
  `app.suspend()` cuando hay un editor interactivo.
- `filtering.py`, `quick_capture.py` y `export.py` no tocan la base: resuelven
  búsqueda, filtros, orden, captura rápida y renderizado Markdown.
- `slugs.py`: única implementación de `to_slug()`, compartida por carpetas y
  GitHub para que ambos generen el mismo nombre.
- `folders.py`: crea la carpeta del proyecto en `~/Proyectos/<slug>/` con
  subcarpetas `src/` y `docs/`, y un `README.md`. Para borrarla no usa
  `rmtree`: valida que la ruta sea segura, la mueve a `.lazyplan-trash/`
  dentro de la misma carpeta madre y registra la entrada en `trash.py`. Si el
  manifiesto no se puede actualizar, intenta devolver la carpeta a su lugar.
- `trash.py`: lee y escribe `trash.json` de forma atómica, resuelve entradas
  por ID, título o carpeta, restaura a la ruta original sin pisar nada y purga
  solo rutas que estén directamente dentro de `.lazyplan-trash`. Un
  manifiesto corrupto no se sobrescribe.
- `github.py`: ejecuta `gh repo create` (con `--source` y `--push` si hay
  carpeta local), prepara `git init`, `commit` y `push`, usa timeouts,
  desactiva prompts interactivos y reintenta el push si el repo ya existía
  por un intento anterior.

Todos devuelven objetos de resultado (`FolderResult`, `TrashResult`,
`GitHubResult`, etc.) con `success`, `path`/`url` y `error`. Así la pantalla
puede mostrar un mensaje claro en vez de romperse.

---

## 5. Cómo viaja un proyecto cuando lo creás o editás

```mermaid
sequenceDiagram
    autonumber
    actor U as 👤 Usuario
    participant M as MainScreen
    participant E as EditorScreen
    participant A as LazyPlanApp
    participant S as storage.py
    participant Q as sqlite_store.py
    participant D as SQLite

    U->>M: presiona "n" o "e"
    M->>E: abre EditorScreen
    U->>E: completa el formulario y presiona ctrl+s
    E->>A: save_project(project)
    A->>S: save_project(project)
    S->>Q: save_project(project)
    Q->>D: INSERT ... ON CONFLICT
    D-->>Q: ok
    E-->>M: pop_screen()
    M->>A: load_projects() al reanudar
    A->>S: load_projects()
    S->>Q: load_projects()
    Q->>D: SELECT ...
    D-->>Q: filas
    Q-->>M: lista de Project
    M->>M: vuelve a pintar la tabla
```

En palabras simples:

1. Apretás `n` (nuevo) o `e` (editar).
2. Se abre el formulario.
3. Completás y apretás `ctrl+s`.
4. El formulario le pasa el proyecto a la app.
5. La app se lo pasa al mostrador (`storage.py`).
6. El mostrador se lo pasa al empleado SQL (`sqlite_store.py`).
7. El empleado abre la caja fuerte (`db.py`) y guarda en SQLite.
8. El formulario se cierra.
9. La lista vuelve a leer la base y se dibuja de nuevo.

`INSERT ... ON CONFLICT` significa: “si el proyecto no existe, insertalo; si ya
existe, actualizalo”. Así el mismo método sirve para crear y para editar.

---

## 6. Cómo se borra un proyecto (y el bug que arreglamos)

### 6.1 El problema anterior

Cuando estabas en el detalle de un proyecto y lo borrabas:

1. El modal borraba el proyecto de la base.
2. El modal se cerraba.
3. Pero la pantalla de detalle **seguía abierta**, mostrando el proyecto que
   ya no existía.

Era como arrancar una hoja de la libreta y dejar la fotocopia sobre la mesa. Si
después editabas esa fotocopia, podías “resucitar” el proyecto.

### 6.2 El flujo nuevo

```mermaid
sequenceDiagram
    autonumber
    actor U as 👤 Usuario
    participant D as DetailScreen
    participant C as ConfirmDeleteScreen
    participant A as LazyPlanApp
    participant S as storage.py
    participant DB as SQLite
    participant M as MainScreen

    U->>D: presiona "d"
    D->>C: abre el modal con un callback
    U->>C: presiona "y"
    C->>A: delete_project(id)
    A->>S: delete_project(id)
    S->>DB: DELETE FROM projects
    C-->>D: dismiss(True) y callback
    D->>D: al reanudar ve _deleted=True
    D-->>M: pop_screen()
    M->>DB: load_projects()
    DB-->>M: lista sin el proyecto
```

La idea:

- El modal ahora **devuelve un resultado**: `True` si se borró, `False` si se
  canceló.
- El detalle recibe ese resultado con un **callback**.
- Si el resultado es `True`, cuando el detalle vuelve a estar activo se cierra
  solo.
- La pantalla principal vuelve a leer la base y muestra la lista actualizada.

`dismiss(True)` significa “cerrame y devolvé `True`”. Es el mecanismo nativo de
Textual para que una ventana modal devuelva una respuesta.

---

## 7. Cómo se migra el JSON viejo

El comando `lazyplan migrate` hace una mudanza: agarra los proyectos del
archivo viejo y los pasa a la base nueva.

```mermaid
flowchart TD
    Start([lazyplan migrate]) --> Exists{¿Existe el JSON?}
    Exists -- no --> Error[❌ Error: no existe el archivo]
    Exists -- sí --> Read[Leer y convertir con json_legacy]
    Read --> Dry{¿--dry-run?}

    Dry -- sí --> Count[Mostrar cuántos se importarían]
    Count --> EndDry([Fin sin escribir nada])

    Dry -- no --> Replace{¿--replace?}

    Replace -- no --> Import[Importar a SQLite]

    Replace -- sí --> Confirm{¿--yes?}
    Confirm -- no --> Ask[Preguntar al usuario]
    Ask -- no --> Cancel[❌ Cancelar]
    Ask -- sí --> Backup[Respaldar lazyplan.db]
    Confirm -- sí --> Backup

    Backup --> Import
    Import --> Rename[Renombrar projects.json a .bak-fecha]
    Rename --> End([✅ Fin])
```

### 7.1 Las tres formas de migrar

```bash
# 1. Ver qué pasaría, sin escribir nada
lazyplan migrate --dry-run

# 2. Migrar el projects.json de la carpeta de datos
lazyplan migrate

# 3. Migrar desde otro archivo, sin renombrar el original
lazyplan migrate --from-json ~/backup.json

# 4. Reemplazar la base actual (con confirmación)
lazyplan migrate --replace

# 5. Reemplazar sin preguntar (para scripts)
lazyplan migrate --replace --yes
```

### 7.2 Qué es seguro

- `--dry-run` **no escribe nada**. Solo cuenta.
- `migrate` **no borra** el JSON: lo renombra a
  `projects.json.bak-<fecha>`.
- `--replace` **respalda la base** antes de reemplazarla, como
  `lazyplan.db.bak-<fecha>`.
- Si la importación falla, el JSON no se renombra y la base conserva lo que
  tenía.
- Si el JSON está corrupto, el comando muestra un error y no toca nada.

Las fechas de los backups incluyen microsegundos para que no se pisen si corrés
el comando dos veces seguidas.

---

## 8. Producción vs desarrollo

LazyPlan no tiene un “modo dev” escondido. Lo que tiene es la posibilidad de
apuntar a otra carpeta de datos.

```mermaid
flowchart LR
    ENV["🌱 LAZYPLAN_DATA_DIR"] --> CFG["🧭 config.py"]
    FLAG["⚙️ --data-dir"] --> ENV
    CFG --> PROD[("🏠 ~/.local/share/lazyplan")]
    CFG --> DEV[("🧪 /tmp/lazyplan-dev")]
    PROD --> PRODDATA["lazyplan.db<br/>projects.json viejo"]
    DEV --> DEVDATA["lazyplan.db<br/>projects.json viejo"]
```

Ejemplos:

```bash
# Datos reales
lazyplan

# Datos de prueba, en otra carpeta
LAZYPLAN_DATA_DIR=/tmp/lazyplan-dev lazyplan
lazyplan --data-dir /tmp/lazyplan-dev

# Ver qué carpeta está usando
lazyplan where
```

La opción `--data-dir` va **antes** del subcomando:

```bash
lazyplan --data-dir /tmp/lp ls
```

Tanto la base como el JSON viejo viven en esa carpeta. Por eso una ruta
distinta aísla por completo desarrollo de producción.

---

## 9. Qué cambié exactamente y por qué

### 9.1 La CLI estaba a medio terminar

**Antes:**

- `cli.py` importaba `save_projects`, una función que ya no existía.
- Llamaba `storage.save_project()` sin argumentos.
- No existía el comando `migrate`, aunque el README y los tests lo usaban.
- Los tests ni siquiera podían empezar: fallaba el import.

**Ahora:**

- `new` usa `Status` como tipo enum, valida el título y guarda una sola vez.
- `ls` avisa si hay un JSON pendiente de migrar.
- `where` muestra carpeta, base y JSON viejo.
- `migrate` existe y soporta `--dry-run`, `--from-json`, `--replace` y
  `--yes`.
- La migración respalda la base y renombra el JSON.

**Por qué:** sin esto, la app documentada no coincidía con la app real.

### 9.2 La navegación tenía “magia”

**Antes:**

```python
self.lazyplan.push_screen("editor", project)
```

Y en `app.py` había un `if/elif` gigante que traducía nombres a clases:

```text
"editor"          → EditorScreen(project)
"detail"          → DetailScreen(project)
"confirm_delete"  → ConfirmDeleteScreen(project)
...
```

**Ahora:**

```python
self.lazyplan.push_screen(EditorScreen(project))
```

**Por qué:** es más directo. No hay que mantener una lista de nombres, no hay
que pasar argumentos por una tuerca, y se ve en la pantalla qué pantalla se
abre.

### 9.3 La app guardaba una copia de la lista

**Antes:**

- `LazyPlanApp` tenía `self._projects`.
- Al guardar, actualizaba la base **y** la lista en memoria.
- Después recorría las pantallas para encontrar `MainScreen` y refrescarla.

**Ahora:**

- `LazyPlanApp` no guarda la lista.
- `MainScreen` lee la base cuando arranca y cuando vuelve a estar activa.
- La base es la única fuente de verdad.

**Por qué:** menos estado duplicado, menos bugs de datos viejos.

### 9.4 La pantalla principal no recargaba al volver

**Antes:** al volver de un formulario, la lista dependía de que la app se
acordara de refrescarla.

**Ahora:** `MainScreen` tiene `on_screen_resume`, que se ejecuta cuando la
pantalla vuelve a estar activa. Ahí vuelve a leer la base.

También:

- Al arrancar, el foco queda en la tabla (no en el buscador). Así `n`, `e`, `d`
  funcionan de entrada.
- Al recargar, se intenta conservar la fila seleccionada.
- La búsqueda y el filtro se mantienen.

**Por qué:** la lista siempre refleja la base, sin depender de que alguien se
acuerde de llamar a un método.

### 9.5 Borrar desde el detalle dejaba un proyecto fantasma

**Antes:** el modal se cerraba solo; el detalle quedaba abierto con un proyecto
que ya no existía.

**Ahora:** el modal devuelve `True`/`False` con `dismiss`, el detalle lee ese
resultado y, si corresponde, se cierra.

**Por qué:** no se puede editar ni resucitar un proyecto borrado.

### 9.6 `storage.py` hacía dos trabajos

**Antes:** además de persistir, tenía helpers para modificar listas en memoria
(`upsert_project`, `remove_from_list`, `find_project`).

**Ahora:** `storage.py` solo persiste. Los helpers de listas desaparecieron
porque la lista en memoria también desapareció.

**Por qué:** cada archivo tiene una sola responsabilidad.

### 9.7 `config.py` tenía `db_file()` duplicado

**Antes:** la misma función estaba definida dos veces. Python usaba la última,
pero era ruido.

**Ahora:** hay una sola definición. Además, `data_file()` pasó a llamarse
`legacy_json_file()`.

**Por qué:** `data_file` ya no era claro: ahora el dato principal es la base.
El nombre nuevo dice exactamente qué es: el JSON viejo.

### 9.8 Bugs menores

- **GitHub:** el timer de “cerrar en 2 segundos” se ejecutaba inmediatamente.
  Ahora espera de verdad y verifica que el modal siga abierto antes de
  cerrarlo.
- **GitHub:** si el repo se crea pero el push falla, se muestra una advertencia
  en vez de decir que todo salió perfecto.
- **Carpeta:** el botón decía “Eliminar d”, pero no existía la tecla `d`.
  Ahora dice simplemente “Eliminar”.
- **Slug:** `github._to_slug` pasó a ser `github.to_slug`; ya no es una función
  privada usada desde una pantalla.

### 9.9 Repositorio

- Los archivos `__pycache__` estaban trackeados en git. Ahora están ignorados y
  destrackeados. Son copias compiladas de Python, no código fuente.
- Los tests nuevos viven en `tests/`.

### 9.10 Tests

Antes había 17 tests, pero la CLI rota impedía ejecutarlos. Después de reparar
la CLI, volvieron a pasar. En la base de la Fase 0 eran **20**; en la 0.4.0 son **91**:

- `tests/test_cli.py`: comandos, migración, exportación, papelera y aislamiento de datos.
- `tests/test_sqlite_store.py`: guardar, leer, borrar, ordenar, importar y detectar migraciones pendientes.
- `tests/test_screens.py`: borrar, crear/editar, filtros, búsqueda, papelera, command palette interactivo y snapshot SVG básico.
- `tests/test_folders.py`, `tests/test_trash.py` y `tests/test_slugs.py`:
  carpetas, manifiesto/restauración/purga y slugs compartidos.

Los tests usan una carpeta temporal (`tmp_path`), así que **no tocan tus datos
reales**.

---

## 10. Alcance de las fases 1 y 2

### Fase 1 (0.3.0)

Para que quede claro qué cambió y qué se mantuvo:

- **Esquema v2 con migración automática.** Se agregaron `tags`, `priority` y
  `next_action`; las bases v1 se migran conservando todos los datos y con
  backup previo.
- **Formato compatible.** `stack`, `links` y `tags` siguen siendo JSON dentro
  de la tabla; `status` y `priority` se guardan como texto.
- **CLI ampliada sin romper lo anterior.** `new`, `ls`, `where` y `migrate`
  siguen funcionando, y se suman `show`, `edit`, `rm`, `open`, `search`,
  `stats`, `--json` y captura rápida por texto o stdin.
- **Atajos y pantallas nuevas.** Se mantienen los atajos clásicos y se suman
  filtros `1`-`5`, orden `s`, ayuda `?`, command palette y apertura de
  carpeta/GitHub con `o`/`g`.
- **Sin dependencias nuevas.** Se sigue usando `sqlite3`, `webbrowser` y
  `subprocess` de la biblioteca estándar.
- **Datos de producción intactos.** Todas las pruebas se hicieron en carpetas
  temporales.

### Fase 2 (0.4.0)

- **Papelera visible.** Manifiesto `trash.json` en la carpeta de datos, CLI
  `trash` / `trash restore` / `trash purge` y modal en la TUI (`t`) con
  restauración (`r`/`enter`) y eliminación definitiva confirmada (`x`).
  Restaurar revincula el proyecto si todavía existe y no tiene carpeta.
- **Exportación Markdown.** `lazyplan export` acepta `--format md`, `--id`
  repetible, los mismos filtros/orden que `ls` y salida a archivo o stdout.
- **Deuda técnica.** `needs_migration()` ahora también avisa cuando la base
  tiene datos pero `projects.json` contiene IDs ausentes o es inválido;
  `to_slug()` vive en `slugs.py`.
- **Tests.** Se suman pruebas de papelera, exportación, slugs, migración
  conservadora, command palette interactivo y snapshot SVG básico.

---

## 11. Glosario para principiantes

| Palabra | Qué significa acá |
|---|---|
| **SQLite** | Una base de datos que vive en un solo archivo. No necesita servidor. |
| **Tabla** | Como una hoja de cálculo con filas y columnas. |
| **CRUD** | Crear, Leer, Actualizar y Borrar (Create, Read, Update, Delete). |
| **Fachada** | Un mostrador simple que esconde algo más complejo. `storage.py` es la fachada. |
| **Adaptador** | Un traductor entre dos formatos. `sqlite_store.py` traduce objetos a filas. |
| **Fuente de verdad** | El único lugar donde están los datos reales. Acá: SQLite. |
| **Screen** | Una pantalla completa de la TUI. |
| **Modal** | Una ventana que se abre encima de otra y bloquea el fondo. |
| **Callback** | Una función que se ejecuta cuando algo termina. |
| **`dismiss`** | Cerrar un modal devolviendo un resultado. |
| **Migración** | Mudar datos de un formato viejo a uno nuevo. |
| **Backup** | Una copia de seguridad antes de cambiar algo. |
| **WAL** | Un modo de SQLite que escribe cambios en archivos auxiliares; por eso el backup se hace con la API, no copiando el archivo. |
| **Enum** | Una lista cerrada de opciones válidas. `Status` es un enum. |
| **Dataclass** | Una clase de Python pensada para guardar datos. `Project` es una dataclass. |
| **`on_screen_resume`** | Un evento de Textual que se dispara cuando una pantalla vuelve a estar activa. |

---

## 12. Cómo probar todo

Desde la raíz del proyecto:

```bash
# Ejecutar los tests sin generar archivos .pyc
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider

# Ver la versión
.venv/bin/lazyplan --version

# Ver la carpeta de datos
.venv/bin/lazyplan where

# Probar la CLI en una carpeta temporal, sin tocar producción
.venv/bin/lazyplan --data-dir /tmp/lp-dev new -t "Prueba" -s "Python, SQLite"
.venv/bin/lazyplan --data-dir /tmp/lp-dev ls
```

Para probar una migración sin riesgo:

```bash
mkdir -p /tmp/lp-mig
cp ~/.local/share/lazyplan/projects.json /tmp/lp-mig/  # si todavía existe
.venv/bin/lazyplan --data-dir /tmp/lp-mig migrate --dry-run
.venv/bin/lazyplan --data-dir /tmp/lp-mig migrate
```

Nunca corras `migrate --replace` sobre tus datos reales sin mirar antes el
`--dry-run`.

---

## 13. Árbol de archivos

```text
lazyplan/
├── pyproject.toml
├── README.md
├── readme_arquitectura.md        ← este documento
├── lazyplan/
│   ├── __init__.py
│   ├── app.py                    # LazyPlanApp: tema, MainScreen, datos
│   ├── cli.py                    # captura, consulta, edición, backups y diagnóstico
│   ├── config.py                 # rutas de datos
│   ├── db.py                     # conexión, esquema versionado, backups y restauración
│   ├── sqlite_store.py           # CRUD SQLite
│   ├── storage.py                # fachada pública
│   ├── json_legacy.py            # lectura del JSON viejo
│   ├── models.py                 # Project + Status + Priority
│   ├── filtering.py              # búsqueda sin acentos, filtros y orden
│   ├── quick_capture.py          # parser de #tags !prioridad @stack
│   ├── opening.py                # abrir carpetas y URLs
│   ├── folders.py                # crear/mover carpetas
│   ├── slugs.py                  # slugs compartidos
│   ├── trash.py                  # manifiesto, restauración y purga
│   ├── export.py                 # exportación Markdown
│   ├── github.py                 # gh + git
│   ├── lazyplan.tcss             # estilos
│   └── screens/
│       ├── base.py
│       ├── main.py
│       ├── detail.py
│       ├── editor.py
│       ├── confirm_delete.py
│       ├── confirm_delete_folder.py
│       ├── folder_screen.py
│       ├── github_screen.py
│       ├── trash.py
│       └── help.py
├── .github/workflows/ci.yml     # tests en Python 3.11, 3.12 y 3.13
└── tests/
    ├── test_cli.py
    ├── test_sqlite_store.py
    ├── test_screens.py
    ├── test_folders.py
    ├── test_backup.py
    ├── test_github.py
    ├── test_capture.py
    ├── test_migrations.py
    ├── test_opening.py
    ├── test_trash.py
    └── test_slugs.py
```

---

## 14. Decisiones de diseño (y por qué no hay más capas)

### 14.1 ¿Por qué no hay un `Repository` o un `Protocol`?

Porque hoy hay **un solo** backend: SQLite.

Agregar una interfaz abstracta, un repositorio y una inyección de dependencias
sumaría archivos, clases y saltos mentales sin resolver ningún problema real.
La fachada `storage.py` ya cumple el papel de interfaz pública.

Si algún día hay un segundo backend (por ejemplo, sincronización con la nube),
ahí sí conviene introducir un `Protocol` o un repositorio. Hoy sería
sobreingeniería.

### 14.2 ¿Por qué el modal devuelve un resultado?

Porque es el mecanismo nativo de Textual y evita que una pantalla modifique el
estado de otra a escondidas. El modal dice “esto pasó”; la pantalla que lo abrió
decide qué hacer.

### 14.3 ¿Por qué la base es la única fuente de verdad?

Porque cualquier copia en memoria puede quedar vieja. Leer la base al arrancar y
al volver a la pantalla principal es barato para una app local y elimina toda
una familia de bugs.

### 14.4 ¿Por qué los módulos siguen planos?

Porque el proyecto es chico. Mover todo a carpetas `domain/`, `application/`,
`infrastructure/` haría el árbol más “de libro”, pero también más difícil de
seguir. La separación por archivos ya alcanza:

```text
models + config
      ↓
db + sqlite_store + json_legacy
      ↓
storage
      ↓
app + screens + cli
      ↓
folders + github
```

---

## 15. Cosas que quedan para después

No son urgentes, pero están anotadas:

1. **Fechas en UTC**: los timestamps actuales usan hora local ISO; unificarlos
   requiere decidir compatibilidad con datos existentes.
2. **Papelera histórica**: las carpetas movidas por versiones anteriores a
   0.4.0 no tienen entrada en `trash.json` y solo pueden recuperarse a mano.
3. **Snapshots visuales completos**: hay un snapshot SVG básico, pero faltan
   comparaciones visuales estables de todas las pantallas.
4. **Fase 3 de producto**: stack picker visual y templates de proyecto.

La fase 0 quedó resuelta en la versión 0.2.1. La fase 1 quedó en 0.3.0 y la
fase 2 (papelera visible, exportación Markdown, `needs_migration` más
conservador, slug unificado y tests de TUI) quedó en 0.4.0.

---

## 16. Resumen en 10 líneas

1. La base SQLite es la única fuente de verdad.
2. La CLI cubre captura rápida, listado, búsqueda, detalle, edición, borrado, apertura, estadísticas, exportación Markdown, papelera, migración, backups y diagnóstico.
3. `migrate` importa el JSON viejo, lo respalda y nunca lo borra.
4. La TUI recarga la lista y el detalle desde la base al volver a pantalla.
5. Las pantallas se abren directamente, sin nombres mágicos.
6. Borrar un proyecto o mandar una carpeta a la papelera pide confirmación; la papelera se ve y se restaura desde la TUI o la CLI.
7. `storage.py` solo persiste; no maneja listas en memoria.
8. Los datos de producción y desarrollo se separan con `--data-dir`.
9. Hay backups automáticos diarios con rotación, `backup`, `restore`, `doctor` y exportación Markdown.
10. El esquema está versionado (v2), los slugs están unificados, GitHub corre con timeouts y hay CI con 91 tests que pasan.
