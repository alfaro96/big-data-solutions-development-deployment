# Desarrollo y Despliegue de Soluciones Big Data

Material de la asignatura del Máster Universitario en Big Data y Computación en la Nube: las diapositivas de los vídeos y el proyecto de referencia en Databricks, un sistema de detección de fraude en tarjetas.

## Contenido

| Carpeta | Contenido |
|---|---|
| `code/` | Proyecto de referencia: código, documentación técnica y configuración de Claude Code. Es lo que los estudiantes abren en Databricks. |
| `slides/` | Diapositivas en Beamer, *scripts* y documentación docente. |
| `.claude/` | Agentes y comandos de Claude Code de la asignatura. |

## Puesta en marcha

* **Proyecto en Databricks:** *Workspace → Create → Git folder* con la URL de este repositorio y *sparse checkout* con el patrón `code`. Los estudiantes tienen acceso de solo lectura al *workspace*.
* **Diapositivas:** se compilan con Tectonic en el entorno de `slides/environment.yml` (ver la sección «Build» de `slides/CLAUDE.md`):

```bash
micromamba create -f slides/environment.yml
micromamba activate latex
python slides/scripts/build_slides.py
```

## Licencia

* `code/`: MIT (`code/LICENSE`).
* Tipografías de `slides/beamer/fonts/`: SIL Open Font License 1.1 (`OFL.txt` de cada una).
* Todo lo demás: Creative Commons Attribution-ShareAlike 4.0 International (`LICENSE`).
