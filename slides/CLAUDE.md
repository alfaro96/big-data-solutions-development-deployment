# Diapositivas (Beamer)

> Las pautas de este fichero son un mínimo. Aplica las mejores prácticas de diseño instruccional, de presentación y de accesibilidad aunque no estén listadas, y justifica en `slides/docs/pedagogical-decisions.md` cualquier decisión que se aparte de ellas.

Antes de escribir nada, lee `slides/docs/teaching-plan.md` y el `CLAUDE.md` de la unidad (`beamer/units/XX-nombre/CLAUDE.md`).

## Relación con el repositorio de referencia

Referencia: https://github.com/alfaro96/programming-fundamentals-ii (Java, primer ciclo de grado). Se separa lo que se hereda de lo que NO.

### Se hereda: identidad visual

* Paleta de colores y tipografías. El aspecto de los componentes ya no es el de la referencia: es editorial, por decisión del profesor (ver `slides/docs/pedagogical-decisions.md`).
* La referencia está hecha con reveal.js y esta asignatura con Beamer, así que el tema no se copia: se **reproduce** en un estilo Beamer propio (`slides/beamer/`, ver su `README.md`) con los mismos colores y tipografías. Cada diferencia inevitable entre ambos (componentes CSS sin equivalente directo, animaciones, pizarra, *handouts*) se documenta en `slides/docs/pedagogical-decisions.md`. Misma marca visual.
* La parte técnica (*build*, exportación, *plugins* de reveal.js) **no** se hereda: la define la sección «Build» de este fichero.
* Se pueden **añadir** componentes nuevos dentro de la paleta y del estilo editorial.
* Sin emoticonos ni iconos decorativos: las valoraciones se escriben con palabras y el énfasis se hace con tipografía y color.

### NO se hereda: la forma de enseñar

* Estructura de diapositivas, componentes y orden pedagógico se diseñan desde cero. No copiar por inercia patrones como tarjetas de concepto o bloques de «cómo se hace» pensados para aprender sintaxis.
* Contraste de públicos:
  * Referencia: grado, primer contacto con Java, vienen de C. Se enseña la mecánica del lenguaje con ejemplos cortos.
  * Aquí: profesionales de máster con base técnica, vídeo asíncrono y sesión síncrona de aplicación. Se enseña criterio de ingeniería, decisiones de diseño, compromisos (*trade-offs*) y fallos en producción.

| Referencia (grado, Java) | Esta asignatura (máster, *big data*) |
|---|---|
| Sintaxis y «cómo se hace» | Decisión de diseño y su porqué |
| Comparativa con C | Comparativa entre alternativas de arquitectura |
| Ejemplo pequeño → código | Fallo real → diagnóstico → solución |
| Tarjetas con conceptos | Diagramas de flujo de datos, tablas de *trade-offs* |
| El código es el contenido | El código es la evidencia de una decisión |

Componentes candidatos (a validar): diagrama de arquitectura, comparativa de alternativas, línea temporal de un fallo, «decisión → consecuencia», fragmento de código anotado, pregunta guía.

### Primera tarea obligatoria

1. Analizar la referencia y escribir en `slides/docs/pedagogical-decisions.md` qué se hereda y qué se descarta, con justificación.
2. Proponer la estructura de diapositivas y el catálogo de componentes, y **esperar mi validación** antes de producir los 45 vídeos.
3. Crear el estilo Beamer en `slides/beamer/` (hecho; ver `slides/beamer/README.md`).
4. Producir un **vídeo piloto** con el tema heredado y la nueva forma de enseñar, para revisión del profesor.

## Público y formato

* Cada vídeo dura ~20 minutos (orientativamente 15-20 diapositivas), con un único objetivo, un cierre que enlaza con el siguiente y una pregunta que prepara el cuestionario.
* Los 45 vídeos están separados pero hilados: cada uno retoma brevemente el anterior.

## Estructura de un vídeo (validada)

Tres bloques de 5-6 minutos, cada uno un ciclo completo de decisión. El detalle, el motivo y el catálogo de componentes están en `slides/docs/pedagogical-decisions.md` («Análisis de la referencia»).

1. **Apertura (1-2 min):** portada, «dónde estamos» (el vídeo anterior en una línea), pregunta guía y agenda.
2. **Bloques 1-3 (5-6 min cada uno):** situación o fallo → pausa para pensar → alternativas y compromisos → decisión y porqué → evidencia (código del proyecto en las unidades 3-5; artefacto en las 1-2) y error típico.
3. **Cierre (1-2 min):** respuesta a la pregunta guía en tres ideas, pregunta que prepara el cuestionario y enlace con el siguiente vídeo y con la sesión síncrona.

Un vídeo puede tener dos bloques si el tema no da para tres, nunca un único bloque de 20 minutos.

## Código en las diapositivas

* Nunca se escribe a mano: se declara en `slides/snippets.yaml` y se extrae con `python slides/scripts/extract_snippets.py` a `slides/snippets/`.
* Nunca se modifica `code/` para que «se vea mejor». Si un fragmento necesita explicación, se explica en la diapositiva (anotaciones y notas del orador).
* El *script* también los tokeniza con `Pygments` (`snippets/<id>.tex`), y la diapositiva los incluye con `\snippet[highlightlines={…}]{<id>}` o, por pasos, `\snippetsteps{<id>}{2-3|5}` (sin `[fragile]`). Se tokeniza al extraer, no al compilar, para no necesitar *shell escape* (`minted`); los colores los pone el estilo.
* Fragmentos cortos (idealmente ≤ 15 líneas y de líneas que quepan, unos 80 caracteres), con las líneas relevantes resaltadas (`highlightlines`). El tema parte las líneas largas por los espacios, pero no dentro de una expresión sin espacios: si no cabe, se elige otro fragmento.
* El código se compone en DM Mono, la tipografía de Databricks para el código (motivo en `slides/docs/pedagogical-decisions.md`).
* Cada diapositiva con código lleva el nombre del fichero (lo pone `\snippet` solo) y la fase (en el subtítulo del *frame*).
* Si el código mostrado cambia, ejecutar `/sync-check` en el mismo turno.

## Estilo

* Español técnico. Términos estándar en inglés, en cursiva en todas sus apariciones (*watermark*, *feature store*), en las diapositivas y en las notas; no en el código ni en los nombres de producto.
* Una idea por diapositiva. Sin párrafos largos.
* Títulos que afirman la idea de la diapositiva («El código del modelo es la parte más pequeña»), no títulos de tema («Qué medir»); el subtítulo indica el bloque y su paso.
* Énfasis con `\hl{…}` (2-5 palabras, una vez por diapositiva), no con negrita.
* Cada bloque termina con su frase clave (`\statement`, ≤ 15 palabras, un `\hl`) justo después de la decisión. El resumen del cierre repite literalmente las tres frases clave y responde con ellas a la pregunta guía.
* Notas del orador en cada diapositiva (`\note{…}`): el guion que se narra, en segunda persona (tú) y frases cortas, con «Clic:» exactamente en cada paso de *overlay* (ninguno en el estado inicial), el contexto que no cabe en pantalla y una transición al final. Empiezan por su duración (ver «Build»).
* Unidades 3-5: un ejemplo concreto del caso de fraude (una transacción o un cliente) que reaparece en varios vídeos y se «rompe» al añadir un dato (una etiqueta tardía, una fuga temporal) para hacer visible el problema. Las salidas reales de `code/` se muestran solo si el profesor las ha ejecutado, etiquetadas con `\source{Nuestro ejemplo: …}`.
* Fuera del vídeo grabado: votaciones, debates en directo, demos largas en vivo y códigos QR. Su sitio es la sesión síncrona.
* Cada diapositiva usa el formato que mejor muestra lo que explica, y dos diapositivas seguidas de contenido no usan el mismo formato salvo que haya un motivo:
  * sucesos con fecha (días o semanas), en un calendario real (`\eventcalendar`); si la escala es de meses, en una línea temporal;
  * una proporción, en una cuadrícula de puntos;
  * la evolución de algo en el tiempo, en una curva esquemática (siempre marcada como ilustrativa si no hay datos reales);
  * personas, datos, documentos o modelos, con sus pictogramas;
  * un dato que sorprende, en cifras grandes;
  * dos opciones enfrentadas, en contraste o en «decisión → consecuencia»;
  * varias opciones con varios criterios, en una tabla de alternativas;
  * un proceso o una progresión, en pasos;
  * una enumeración que se lee de arriba abajo, en lista numerada;
  * ideas paralelas de igual peso, en columnas de ideas;
  * un flujo o una arquitectura, en un diagrama;
  * una frase literal de una fuente, en cita.

  Se repiten los formatos que dan ritmo: agenda, pausa, frase clave sobre fondo oscuro y cierre.
* Revelado progresivo con *overlays* (`\pause`, `<2->`) solo cuando aporta al razonamiento, no como decoración.
* Accesibilidad: buen contraste, fuente legible en vídeo.
* No inventar resultados, métricas ni capturas del proyecto.

## Cuestionarios

* Uno por semana (15), en `beamer/units/XX-nombre/quizzes/week-WW.md`.
* Preguntas ligadas a vídeos concretos (con vídeo y diapositiva de origen); evalúan comprensión y criterio, no memorización. Con respuesta correcta y justificación.
* Formato Markdown (pendiente decidir exportación a GIFT/XML de Moodle).

## Nomenclatura de ficheros

* Estilo común de Beamer: `beamer/` (`style.sty` y sus ficheros; ver `beamer/README.md`).
* Vídeos: `beamer/units/XX-nombre/videos/week-WW-video-VV.tex` (plantilla en `beamer/templates/video-template.tex`).
* Cuestionarios: `beamer/units/XX-nombre/quizzes/week-WW.md`.

## Build

* Motor Tectonic (XeTeX), con las dependencias declaradas en `slides/environment.yml` (Tectonic, `PyYAML` y `Pygments`).
* `python slides/scripts/build_slides.py` compila todos los vídeos; con rutas de `.tex` como argumentos, solo esos. Todo se genera en `slides/build/` (ignorado por Git).
* Versión para grabar con `pdfpc`, con las notas del orador en la segunda pantalla: `python slides/scripts/build_slides.py --notes [<vídeo>.tex …]` genera `<vídeo>-notes.pdf`. El tema activa las notas solo si `\withnotes` está definido.
* Versión para el estudiantado (modo `handout` de Beamer: todos los pasos de cada diapositiva en una página): `--handout` genera `<vídeo>-handout.pdf`.
* Temporización: la nota de cada diapositiva empieza por su duración (`\note{[1,5 min] …}`; la portada, `\coverframe{[0,5 min] …}`). `python slides/scripts/video_timing.py` genera con ellas `beamer/units/XX-nombre/timing.md` (una tabla por vídeo con el minuto de inicio, la duración y el total) y falla si alguna diapositiva no la tiene. El profesor graba siguiendo esa tabla; no se edita a mano.
* Un vídeo se da por compilado solo si el *script* termina sin errores: falla si Tectonic falla o si el *log* contiene *overfull boxes* o referencias sin resolver.

## Instrucciones del profesor (se ampliarán)

* Los números de vídeo y de semana se escriben sin ceros a la izquierda en el texto («Vídeo 1», «Semana 1»); los ceros solo están en los nombres de fichero, para ordenarlos.
* Portada: «Unidad N: nombre de la unidad» como título, el título del vídeo como subtítulo y «Semana S · Vídeo V» debajo, más pequeño. El nombre de la unidad está una sola vez, en `beamer/units/XX-nombre/unit.tex`.
* Cada diapositiva de contenido tiene un visual diseñado para lo que enseña (un iceberg, un ciclo, una línea de tiempo con un hito, etc.), no una plantilla de tarjetas o columnas de texto. Los componentes del estilo son piezas para construirlo, no el diseño.
* El primer vídeo parte de lo que el estudiantado ya ha hecho: un modelo en un *notebook*, que por bueno que sea no le sirve a nadie.
* *Big data* va siempre en cursiva en las diapositivas y en las notas (`\textit{big data}`; en `\title` y `\section`, con `\texorpdfstring` para los marcadores del PDF).
