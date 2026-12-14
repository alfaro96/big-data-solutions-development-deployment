# Asignatura: Desarrollo y Despliegue de Soluciones Big Data

Material docente de la asignatura del Máster Universitario en Big Data y Computación en la Nube: 45 vídeos (3 por semana durante 15 semanas) de unos 20 minutos, cuestionarios semanales y un proyecto de referencia en Databricks (detección de fraude en tarjetas).

Dinámica de la asignatura: durante la semana X los estudiantes ven los vídeos y realizan el cuestionario; en la sesión síncrona de la semana X + 1 se resuelven dudas y se aplica la teoría al proyecto (`code/`).

Este fichero contiene las reglas generales, que se aplican a todo el repositorio, y las propias de la asignatura. Cada carpeta añade las suyas en su `CLAUDE.md`: `code/CLAUDE.md` (proyecto de referencia) y `slides/CLAUDE.md` (diapositivas y cuestionarios).

## Unidades

1. Ciclo de vida de soluciones *big data*.
2. Alcance y viabilidad.
3. Preparación y gestión de datos.
4. Modelado y experimentación.
5. Despliegue y monitorización.

## Principio rector: mejores prácticas en todo

Todo lo que se produzca debe ser lo que un profesional sénior consideraría correcto en su ámbito: código, nombres, comentarios, estructura, configuración, *tests*, *commits*, ramas, documentación, diapositivas, cuestionarios, *scripts* y automatización.

### Cómo decidir

1. Ante cualquier decisión: «¿qué haría un equipo sénior en un proyecto de producción de este ámbito?» y hazlo.
2. Las reglas escritas son un mínimo, no un máximo. Que algo no esté listado nunca es motivo para no aplicar una buena práctica.
3. Lo que ya existe no es correcto por existir: si una práctica es mejorable, se señala y se corrige, aunque no la haya detectado ninguna revisión anterior.
4. Si una regla escrita contradice una buena práctica establecida, no la sigas en silencio: señala el conflicto y propón la corrección.
5. Cantidad adecuada: lo mínimo que hace el artefacto correcto, completo y comprensible. Ni relleno ni carencias.
6. Coherencia: un mismo problema se resuelve siempre del mismo modo en todo el repositorio. Antes de introducir una convención, busca si ya existe.
7. Si dudas de cuál es la mejor práctica, o hay varias válidas con contrapartidas, expón las alternativas brevemente y recomienda una. No inventes ni adivines.

### Verificación (antes de dar algo por terminado)

* Reléelo como revisor externo, no como autor.
* Pasa *linter*, formateador y *tests* si existen.
* Comprueba la consistencia con el resto del repositorio (nombres, configuración, convenciones, idioma).
* Declara qué has verificado y qué no has podido verificar.
* Si no puedes verificar una afirmación técnica, márcala como pendiente de verificación.
* No inventes resultados, métricas ni capturas del proyecto.

## Estructura

* `code/`: proyecto de referencia, con su código, su documentación técnica (`code/docs/`: reglas del código, contrato de datos, referencia de Databricks y *prompt* de revisión; los informes de revisión son locales, en `code/docs/reviews/`, y Git los ignora) y su configuración de Claude Code (`code/CLAUDE.md`, `code/.claude/`). Los estudiantes lo ven en Databricks (carpeta Git con *sparse checkout* de `code/`, solo lectura), incluidas las instrucciones y los agentes de Claude, como ejemplo de buenas prácticas.
* `slides/`: material docente: diapositivas Beamer, cuestionarios (no versionados), *scripts* y documentación docente (`slides/docs/`: plan docente, trazabilidad, decisiones pedagógicas y *prompts*).
* `.claude/`: agentes y comandos de la asignatura. Los del código viven en `code/.claude/` y aquí hay enlaces simbólicos a ellos, para que funcionen tanto abriendo Claude Code en la raíz como en `code/`.
* Rutas: en todos los documentos, relativas a la raíz del repositorio (`code/…`, `slides/…`), salvo las importaciones con `@`, que son relativas al fichero que las contiene.

## Idioma

* Español: README, documentación, `CLAUDE.md`, informes de revisión, diapositivas, notas del orador y cuestionarios.
* Inglés: todo el código (identificadores, comentarios, *docstrings*, *strings*, salidas por pantalla) y todos los mensajes de *commit*.

## Redacción

Se aplica a cualquier texto, en cualquier idioma: documentación, diapositivas y notas, cuestionarios, comentarios, *docstrings*, mensajes y salidas del código.

* Las enumeraciones abiertas terminan en «, etc.», también en inglés, nunca en puntos suspensivos. Los puntos suspensivos solo se usan cuando son sintaxis (`f(...)`, `{1, ..., n}`) o marcan texto omitido en una ruta o una cita.
* En español, las comillas son angulares («…») para cualquier cita o texto entrecomillado, incluidas las citas en inglés; dentro de ellas, las curvas (“…”). Las rectas (`"…"`) solo aparecen dentro del código y en los textos en inglés.
* En español, el término español cuando hay uno asentado (característica, partición, umbral, conjunto de datos, etc.); el inglés, en cursiva, solo cuando no lo hay o es el habitual en el ámbito (*pipeline*, *notebook*, *job*, *commit*).

## Formato de los textos en Markdown

* Un párrafo es una sola línea, sin cortarla a un ancho fijo: es el editor quien ajusta el texto. Solo hay salto de línea donde el Markdown lo exige (entre párrafos, en elementos de lista, filas de tabla, encabezados y bloques de código).
* Al editar un fichero existente no se reajustan los párrafos que no se han tocado, para que los *diffs* solo muestren cambios reales.
* No aplica al código: comentarios y *docstrings* respetan el límite de línea de `code/docs/coding-standards.md`.
* Código entre *backticks*: rutas, ficheros, comandos y opciones, identificadores, claves de configuración, nombres de tablas, paquetes, variables de entorno, ramas, agentes y comandos de Claude Code.
* Cursiva en **todas** las apariciones de los términos en inglés que no son nombres propios (*notebook*, *pipeline*, *workspace*, *commit*, *big data*, etc.), salvo dentro de código y de citas literales. Los productos (Databricks, MLflow, Unity Catalog, Lakeflow Jobs, etc.) no van en cursiva; los títulos de obras, sí.
* Negrita solo para la etiqueta que abre un elemento de lista («**Decisión:**», con los dos puntos dentro), para los elementos de la interfaz que se pulsan o se leen en pantalla (**Settings** > **Advanced**) y para avisos clave, nunca para frases enteras. Las siglas van en redonda, sin cursiva (AUC-PR, SQL).
* Líneas en blanco antes y después de encabezados, listas, tablas y bloques de código; viñetas con `*`.

## Git

### Ramas

* `main`: siempre estable. No se hacen *commits* directamente en ella.
* Ramas con prefijo y nombre corto en `kebab-case`: `feat/`, `fix/`, `refactor/`, `docs/`, `chore/`, `test/` (p. ej. `feat/inference-spine`, `refactor/centralize-config`). El nombre del repositorio y de las ramas puede verse desde Databricks: deben ser neutros.
* Una rama = un propósito. Vida corta; se integra en `main` y se borra. No se mezclan en una misma rama cambios de `code/` y de `slides/`: facilita revisar y revertir cada cosa.
* Integrar con *squash merge*: cada rama entra en `main` como un único *commit*, así que `main` tiene una historia lineal con un *commit* por cambio. Se hace en local para poder firmarlo: `git merge --squash <rama>` y `git commit -S` con un mensaje Conventional Commits que resuma la rama. Como Git no marca la rama como fusionada, se borra con `git branch -D <rama>` tras comprobar que `main` contiene sus cambios.
* No reescribir historia ya publicada.

### *Commits* (Conventional Commits)

Formato: `tipo(ámbito): descripción en imperativo, sin punto final`, en inglés.

* Tipos: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `style`, `perf`.
* Asunto de hasta 72 caracteres; cuerpo opcional explicando el **porqué**.
* Un *commit* = un cambio lógico. No mezclar *refactor* y funcionalidad.
* Prohibidos mensajes como `fix`, `update`, `cambios`, `wip`.

Ejemplos:

    refactor(config): move table names to config/settings.yaml
    fix(simulation): use unique batch timestamp for label files
    feat(gold): add inference aggregations table
    docs(readme): describe training-serving split

### Autoría y firma

Todos los *commits* y *pull requests* salen **a nombre del profesor**, con la identidad de Git ya configurada en su máquina.

* Nunca añadas atribución al agente: ni `Co-Authored-By`, ni «Generated with Claude Code», ni emojis o firmas equivalentes, ni en el asunto, ni en el cuerpo, ni en los *trailers* de los *commits* o de los PR. Antes de dar un *commit* por terminado, comprueba con `git log -1 --format=%B` que no contiene ninguna atribución.
* No cambies la identidad de Git (`git config user.name`, `user.email`) ni uses `--author` o `--reset-author`.
* **Todos los *commits* van firmados** (`git commit -S`), también los de integración, y las etiquetas también (`git tag -s`). No asumas que `commit.gpgsign` está activado. Tras cada *commit*, `git log -1 --format='%G? %GS'` debe mostrar `G` (firma válida); cualquier otro estado es un fallo.
* Si la firma falla (clave no disponible, `ssh-agent` o `gpg-agent` sin desbloquear, *passphrase* pendiente), **detente y avisa al profesor**. Nunca uses `--no-gpg-sign` ni `-c commit.gpgsign=false`, ni cambies la configuración de firma, ni dejes un *commit* sin firmar «para firmarlo luego».
* No reescribas *commits* ya firmados (`rebase`, `commit --amend`) salvo que el profesor lo pida, porque cambiarlos invalida su firma.
* Para que GitHub los marque como *Verified*, la clave pública debe estar añadida a la cuenta del profesor.

### Versionado

* Al cerrar cada fase del proyecto, etiqueta firmada con prefijo `code-` y versión semántica (`code-v0.3.0-medallion`, etc.), registrada en `slides/docs/traceability.md` junto a los vídeos que la usan.

### Antes de cada *push*

* *Linter* y *tests* si existen.
* `git diff --staged`: sin credenciales, datos personales, datos del proyecto ni ficheros temporales.
* `git log origin/main..HEAD --format='%h %G? %s'`: todos los *commits* con `G`, mensajes en el formato anterior y sin atribuciones.
* `.gitignore` cubre artefactos de Python, Databricks y MLflow.

## Seguridad

* Sin credenciales, *tokens*, datos personales ni rutas personales en ningún fichero.
* Si se confirma una credencial, se rota: borrarla del repositorio no basta.
* El repositorio es público: ningún fichero versionado puede contener nada que no deba ver cualquiera, ni los estudiantes (respuestas de los cuestionarios, notas, datos personales).

## Bucle de trabajo por unidad (obligatorio, en este orden)

1. Los pasos del bucle por fase de `code/CLAUDE.md`: referencia de Databricks, revisión (`/review-phase`, pidiendo además los candidatos a fragmentos para los vídeos), mejoras en una rama. El profesor valida el informe antes de cambiar `code/`.
2. Declarar los fragmentos en `slides/snippets.yaml` y extraerlos (`python slides/scripts/extract_snippets.py`).
3. Escribir los vídeos de la unidad (`slide-author`).
4. Revisar coherencia, duración y alineación (`slide-reviewer`).
5. Generar el cuestionario de cada semana (`quiz-writer`).
6. Actualizar `slides/docs/traceability.md`, incluida la etiqueta o el *commit* de `code/` que usa cada vídeo, y `TODO.md`.

No avances de paso sin dejar registrado el anterior.

## Sincronía entre `code/` y `slides/`

* Las diapositivas **nunca** copian código a mano: lo extraen de `code/` según `slides/snippets.yaml` (por símbolo o por anclas). El código NO lleva marcadores ni comentarios pensados para las diapositivas.
* Cualquier cambio en un fichero mostrado exige regenerar los *snippets* y ejecutar `/sync-check` en el mismo turno.
* Si renombras un fichero, función, tabla o parámetro que aparece en un vídeo, actualiza el vídeo, `slides/docs/traceability.md` y el cuestionario.
* Si algo no puede mantenerse sincronizado, dilo explícitamente.
* Cambios de texto, analogías o maquetación en `slides/` no tocan `code/`.
* `code/` no depende de `slides/` ni menciona vídeos, cuestionarios, rúbricas o unidades.

## Autoactualización de criterios

Si el profesor corrige el mismo criterio dos veces, propón añadirlo al `CLAUDE.md` del nivel adecuado antes de continuar (este, si es general; `code/CLAUDE.md`, si es propio del proyecto; `slides/CLAUDE.md`, si es de las diapositivas o los cuestionarios) y registra el motivo en `slides/docs/pedagogical-decisions.md`. El profesor es el revisor final.
