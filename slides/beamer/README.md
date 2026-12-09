# Estilo Beamer

Estilo común a todos los vídeos, de estilo editorial: sin cajas ni fondos en las ideas, con líneas finas de color y mucho aire. Toma de la asignatura de referencia (https://github.com/alfaro96/programming-fundamentals-ii, hecha con reveal.js) la paleta e Inter para el texto, con DM Mono para el código. Qué se hereda, qué no y por qué está en `slides/docs/pedagogical-decisions.md`.

Un vídeo solo contiene sus diapositivas:

```latex
\documentclass[aspectratio=169]{beamer}
\usepackage{style}
```

Se parte de `templates/video-template.tex`, se guarda en `units/<unidad>/videos/week-WW-video-VV.tex` y se compila con `python slides/scripts/build_slides.py` (ver la sección «Build» de `slides/CLAUDE.md`), que añade esta carpeta y `slides/` a las rutas de búsqueda de Tectonic.

## Ficheros

| Fichero | Contenido |
|---|---|
| `style.sty` | Punto de entrada: carga los demás en orden |
| `packages.tex` | Todos los paquetes |
| `colors.tex` | Paleta y roles de color; ningún otro fichero usa un color suelto |
| `fonts.tex` | Familias (Inter, DM Mono) y todos los tamaños |
| `layout.tex` | Márgenes, título y subtítulo, número de diapositiva, listas, agenda y notas del orador |
| `cover.tex` | Curso, autor y titulación, y la portada |
| `commands.tex` | Componentes del catálogo |
| `fonts/` | Inter 4.1 y DM Mono, con su licencia OFL (Tectonic no descarga tipografías) |
| `templates/` | Plantilla de vídeo |
| `units/` | Una carpeta por unidad: `CLAUDE.md`, `videos/` y `quizzes/` |

Las medidas son las de Beamer y LaTeX, no los px de la referencia: tamaños de letra relativos al cuerpo de 11 pt de la clase (`\scriptsize` … `\huge`), espacios en `em` para que escalen con la letra, grosores de línea en `pt` y márgenes de página en `mm`. Para cambiar el aspecto de todos los vídeos se edita solo el fichero de la responsabilidad correspondiente; un vídeo nunca lleva estilo propio.

## Componentes

| Componente | Uso |
|---|---|
| Portada | `\coverframe{nota}`: el curso; la unidad como título («Unidad N: nombre», de `units/<unidad>/unit.tex`, que el estilo carga solo); el título del vídeo (`\title`) debajo; y, más pequeño, `\subtitle` («Semana S · Vídeo V») |
| Pregunta guía | `\guidingquestion{¿…?}` |
| Fuente | `\source{autor (año), título}`, bajo la figura o el dato que respalda |
| Énfasis | `\hl{…}`: las 2-5 palabras que llevan la idea, en el color de acento, una vez por diapositiva (en lugar de la negrita) |
| Frase clave | Un *frame* sin título con `\statement{…}`: la tesis del bloque en una frase grande, en blanco sobre fondo oscuro, justo después de su explicación |
| Recordatorio | `\recap{…}` sobre `\guidingquestion`: lo que dejó el vídeo anterior, en una línea |
| Cifras grandes | `\begin{figurerow}{3} \bigfigure{99,9\,\%}{etiqueta} \bigfigure<2->[error]{0}{etiqueta} \end{figurerow}` |
| Contraste | `\contrast<2->[ok]{Opción A}{Texto}{Opción B}{Texto}`: la que se deja en un panel gris, la que se toma en un panel de su tono |
| Pasos | `\begin{steps}[primer número]{n} \step{Título}{Texto} \step<2->[ok]{…}{…} \end{steps}`: un proceso o una progresión, numerados de izquierda a derecha |
| Lista numerada | `\begin{numbered} \numbereditem{Título}{Texto} \numbereditem<2->[warn]{…}{…} \end{numbered}`: una enumeración de arriba abajo con números grandes |
| Cita | `\quoteblock{Frase literal}{Fuente}`: una frase de una fuente, grande |
| Cierre | `\nextup{Pregunta del cuestionario}{Siguiente vídeo}{Texto}` |
| Calendario de sucesos | `\eventcalendar[primer paso]{meses}{días desde hoy/etiqueta/tono, …}`: meses reales, hoy con un anillo naranja y cada suceso en su día y su tono, con leyenda |
| Calendario del curso | `\rangecalendar{meses}{primera semana/última semana/etiqueta/tono, …}`: rangos de semanas sombreados, contados desde hoy como semana 1 |
| Cuadrícula de proporción | `\proportiongrid[tono]{filas}{columnas}{destacados}`: p. ej., 1 punto rojo de 1000 |
| Pictogramas | `\picto[tono]{person\|database\|document\|model}` y, en fila, `\begin{pictorow}{n} \pictoitem<2->[tono]{icono}{Título}{Texto} \end{pictorow}`; en TikZ, `\pic{database=color}` |
| Curva de tendencia | `\trendchart[primer paso]{valores 0-1}{x/etiqueta/tono, …}`: una curva esquemática sin cifras, con sucesos marcados y el aviso «Curva ilustrativa» |
| Agenda | Un `\section{…}` por bloque y, tras él, un *frame* `{\inserttitle}{Agenda}` con `\agenda` |
| Idea clave al pie | `\keyidea{…}`, al final del *frame*, bajo un trazo corto naranja; admite `\keyidea<2->{…}` |
| Idea (tarjeta) | `\begin{card}<2->[warn]{Título} Frase. \end{card}`: título y frase bajo una línea fina del color de su tono, sin fondo; tonos `info` (por defecto), `ok`, `warn` y `error` |
| Ideas en fila | `\begin{cards}{3} … \end{cards}`, en columnas de la misma altura |
| Pausa para pensar | `\pauseprompt{¿…?}` |
| Tabla de alternativas | `\begin{alternatives}{l *{3}{>{\centering\arraybackslash}X}} … \end{alternatives}`, con `\headrule` tras la cabecera, `\rowrule` entre filas y las valoraciones `\markok` («Sí»), `\markwarn` («Parcial»), `\markerror` («No») y `\marknone` («—»), en palabras y no en símbolos |
| Decisión → consecuencia | `\decisionconsequence<2->[error]{decisión}{consecuencia}` |
| Línea temporal de un fallo | `\incidenttimeline[2]{09:00/Despliegue/ok, 11:30/{Alerta, sin dueño}/warn}`; con `[n]`, un evento por paso desde el paso n |
| Diagrama de flujo | TikZ con los estilos `flow box` (o `flow box=ok`, `warn`, `error`), `flow arrow` y `flow label`; `visible on=<2->` para construirlo por pasos |
| Código | `\snippet[highlightlines={2-3}]{<id>}` o, por pasos, `\snippetsteps{<id>}{2-3\|5}`; la ruta del fichero sale sola encima del bloque y la fase va en el subtítulo del *frame* |

Las fechas de los calendarios se cuentan desde `\bigdatatoday` (en `cover.tex`, ahora `2026-11-03`): al cambiarla se mueven todas. Los tonos son `info`, `ok`, `warn`, `error` y `neutral`.

El código no necesita `[fragile]`: `\VerbatimInput` lo lee de `slides/snippets/`.
