# Puesta en marcha

## 1. Crear el repositorio

Crea un único repositorio **privado** en GitHub y sube esta carpeta con tu código actual dentro de `code/` (licencia, README en español y `.gitignore`). Pon un nombre neutro: puede verse desde Databricks.

## 2. Mostrar `code/` a los estudiantes en Databricks

1. En tu workspace: *Workspace → Create → Git folder*, URL del repositorio privado, **activando sparse checkout** con el patrón `code`.
2. Da a los estudiantes acceso de solo lectura al workspace.

Verificado por el profesor: los estudiantes ven y leen `code/`, no ven nada más del repositorio, no pueden cambiar la configuración de Git ni operar con su credencial y no tienen permisos de ejecución (el código se ejecuta solo en las sesiones del profesor). Los nombres exactos de los botones pueden variar según la versión de la interfaz.

## 3. Preparar la compilación de las diapositivas

Las diapositivas son Beamer y se compilan con Tectonic (ver la sección "Build" de `slides/CLAUDE.md`). Las dependencias (Tectonic, PyYAML y Pygments) están en `slides/environment.yml`:

```bash
micromamba create -f slides/environment.yml        # entorno nuevo, "slides"
micromamba install -n latex -f slides/environment.yml  # o sobre uno existente
```

Para grabar, `pdfpc` (`brew install pdfpc`), que muestra las notas del orador en la segunda pantalla. Las tipografías van incluidas en `slides/beamer/fonts/`.

La primera compilación descarga los paquetes de LaTeX que falten (Tectonic los guarda en caché). Comprobación, cuando existan el tema y el vídeo piloto: `python slides/scripts/build_slides.py` compila todos los vídeos en `slides/build/` sin errores.

## 4. Primer uso con Claude Code

Abre Claude Code en la raíz y pide, en este orden:

0. `/research-databricks` (edición, límites y buenas prácticas). Revisa `docs/databricks-reference.md` y confirma la edición.
1. "Lee `CLAUDE.md` y ejecuta la primera tarea de `slides/CLAUDE.md` (análisis de la referencia). No generes vídeos todavía."
2. Valida `docs/pedagogical-decisions.md` y el catálogo de componentes.
3. "Genera el vídeo piloto" (ver `slides/CLAUDE.md`) y revísalo.
4. `/review-phase 3` sobre la fase que mejor conozcas, y sigue el bucle.

## 5. Comprobaciones

- `python slides/scripts/extract_snippets.py --check` (alineación de snippets).
- `git log -- code` (mensajes de commit descriptivos, en inglés y sin referencias al curso).
