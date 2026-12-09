# Desarrollo y Despliegue de Soluciones Big Data

Material de la asignatura del Máster Universitario en Big Data y Computación en la Nube: 45 vídeos, 15 cuestionarios y el proyecto de referencia en Databricks.

El repositorio es **privado** y tiene dos partes. Los estudiantes solo ven `code/`, en Databricks (*sparse checkout*, solo lectura), y los ficheros de esta raíz.

## Contenido

| Carpeta | Contenido | Visibilidad |
|---|---|---|
| `code/` | Proyecto de detección de fraude: código, documentación técnica (`code/docs/`) y configuración de Claude Code (`code/CLAUDE.md`, `code/.claude/`) | Estudiantes, en Databricks |
| `slides/` | Vídeos en Beamer, cuestionarios, *scripts* y documentación docente (`slides/docs/`) | Privado |
| `.claude/` | Agentes y comandos de la asignatura, con enlaces a los de `code/.claude/` | Privado |

## Puesta en marcha

Ver `slides/docs/getting-started.md` (repositorio, carpeta Git de Databricks, compilación de las diapositivas y primer uso).

## Comandos del agente

| Comando | Función |
|---|---|
| `/research-databricks [tema]` | Investiga en la documentación oficial qué permite la edición y las buenas prácticas |
| `/review-phase <n>` | Revisa el código de la fase n (guiada + abierta) |
| `/build-videos <unidad> [--video n]` | Genera los vídeos de una unidad |
| `/sync-check` | Comprueba que los *snippets* siguen alineados con `code/` |
| `/build-quiz <semana>` | Genera el cuestionario de una semana |

## Documentación

* `CLAUDE.md`: reglas generales (principio rector, idioma, redacción, formato, Git y seguridad) y de la asignatura.
* `code/docs/coding-standards.md`: reglas del código.
* `code/docs/databricks-reference.md`: capacidades, límites y buenas prácticas de la plataforma.
* `code/docs/code-review-prompt.md` y `code/docs/reviews/`: criterios e informes de revisión por fase.
* `slides/docs/teaching-plan.md`: mapa de 45 vídeos y 15 semanas.
* `slides/docs/traceability.md`: vídeo → ficheros de `code/` → cuestionario.
* `slides/docs/pedagogical-decisions.md`: decisiones docentes y su motivo.
