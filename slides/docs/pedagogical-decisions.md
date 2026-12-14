# Decisiones pedagógicas

Registro cronológico de decisiones y su motivo.

## Plantilla de entrada

### AAAA-MM-DD · Título

* **Contexto:**
* **Decisión:**
* **Alternativas descartadas:**
* **Motivo:**

## 2026-11-03 · Beamer en lugar de reveal.js

* **Contexto:** el proyecto estaba planteado con reveal.js, como la asignatura de referencia.
* **Decisión:** las diapositivas se escriben en Beamer y se compilan con Tectonic mediante `slides/scripts/build_slides.py` (dependencias en `slides/environment.yml`). `extract_snippets.py` resalta el código con `Pygments` al extraerlo y la diapositiva lo incluye con `\snippet` (`fvextra`). Las notas del orador van en `\note{…}` y se generan en un PDF aparte (`--notes`) para grabar con `pdfpc`.
* **Alternativas descartadas:** reveal.js (planteamiento inicial). LuaLaTeX con `latexmk` (el entorno del profesor ya usa Tectonic). `minted` en Tectonic: necesita *shell escape* y `Pygments` en el `PATH` de la compilación, y con `-Z shell-escape-cwd` deja los ficheros intermedios junto al fuente; resaltando al extraer, la compilación es pura TeX y el resaltado queda bajo `--check`.
* **Motivo:** decisión del profesor (pendiente de detallar).
* **Consecuencias:** de la referencia solo se hereda la identidad visual (paleta, tipografías, iconografía), que se reproduce en un tema Beamer propio; su *build*, *plugins* (pizarra, *handouts*) y componentes CSS no se heredan. Las diferencias que obliguen a apartarse de la marca visual se registran aquí.

## 2026-11-03 · Análisis de la referencia (validado)

Referencia analizada: `slides/` de https://github.com/alfaro96/programming-fundamentals-ii (rama `main`, consultada el 2026-11-03): `CLAUDE.md`, `README.md`, `reveal-md.json5`, `theme/custom.css`, `theme/cover.js`, `templates/` y `content/unit_3-inheritance.md`.

Es un *deck* de reveal.js para clases presenciales de grado: se proyecta, se dibuja encima desde una tableta, se pregunta a la clase y se exporta a PDF de clase (16:9, una página por paso) y de impresión (4:3).

### Se hereda: identidad visual

Paleta, en `:root` de `custom.css`. Se reproduce con `\definecolor` y los mismos nombres de rol:

| Rol | Color | Contraste sobre blanco | Uso en la referencia |
|---|---|---|---|
| Texto | `#1d242c` | 15,7:1 | Cuerpo |
| Títulos | `#1e4d78` | 8,8:1 | Títulos y tarjetas (fondo al 6 %) |
| Atenuado | `#949494` | 3,0:1 | Subtítulos |
| Rojo | `#c32900` | 5,8:1 | Error, lo que falla |
| Naranja (acento) | `#dd6700` | 3,5:1 | Subrayados, énfasis, «funciona pero con cuidado» |
| Amarillo | `#ffc107` | 1,6:1 | Solo fondos: subrayador de la idea clave (22 %) y línea de código activa (12 %) |
| Verde azulado | `#2f7a6b` | 5,1:1 | Código, enlaces, éxito |
| Panel oscuro | `#1b222c` | — | Mitad oscura de la tarjeta del profesor |

* **Tipografías:** Inter para títulos y cuerpo; JetBrains Mono para el código, sin ligaduras («los estudiantes ven los caracteres que teclean»). Se hereda Inter; para el código se usa DM Mono (ver la entrada «DM Mono para el código»).
* **Geometría:** lienzo de 1920×1080 con letra de 47 px, es decir, un 4,35 % de la altura. En Beamer 16:9 (160×90 mm), el cuerpo de 11 pt da un 4,31 %, así que se conserva la misma densidad sin reescalar. Los márgenes de 75 px equivalen a 6,25 mm en ambos ejes.
* **Lenguaje visual:**
  * Todo sobre fondo blanco, incluido el código.
  * Título con subtítulo de una línea en cada diapositiva.
  * Idea clave al pie, con fondo amarillo suave y barra naranja a la izquierda (`stage-note`).
  * Bloques de código con borde fino y barra verde azulada a la izquierda.
  * Tarjetas azules con variantes de aviso (naranja) y error (rojo), usadas con moderación para que el color siga significando algo.
  * Sin transiciones.
* **Portada:** curso, título, subtítulo, autor y titulación, definidos una sola vez (`cover.js`). En Beamer van en el tema.
* **Reglas de implementación que se trasladan al tema:**
  * Una sola fuente de verdad para el estilo.
  * Colores por rol, nunca sueltos.
  * Sin números mágicos.
  * El texto nunca en el estilo.
  * Maquetación real (columnas, TikZ), no espaciados ajustados a mano.
* **Accesibilidad:** el naranja (3,5:1) y el atenuado (3,0:1) no llegan a 4,5:1 (WCAG AA para texto normal); solo valen para texto grande, gráficos y bordes. En el tema el naranja no se usará para texto de cuerpo, y el subtítulo atenuado se mantendrá en tamaño grande. Si el subtítulo sale pequeño, se oscurece y se documenta aquí.

### No se hereda: técnica

* **Herramientas de reveal.js:** `reveal-md`, Puppeteer, la versión web y GitHub Pages. No aplican: el repositorio es privado y la salida es un PDF que se graba.
* **Pizarra (*chalkboard*):** es para la tableta en el aula. Para anotar mientras se graba, `pdfpc` tiene modo lápiz (pendiente de comprobar en la versión instalada).
* **PDF de impresión 4:3:** se sustituye por la opción `handout` de Beamer, en 16:9 (todos los pasos de un *frame* en una página), que es el PDF que se entrega al estudiantado (`build_slides.py --handout`).
* **Componentes construidos con JS/CSS:** se rehacen en Beamer/TikZ solo los que se usen; ver el catálogo.

### Se descarta: la forma de enseñar

| Referencia | Motivo para descartarlo aquí |
|---|---|
| Comparativa C ↔ Java, recorrido emparejado | El público no aprende un lenguaje nuevo frente a otro conocido; la comparación útil es entre alternativas de arquitectura |
| Teléfonos, memoria, jerarquía de clases, palabras reservadas, conversión de tipos, explorador de ficheros | Son metáforas de la mecánica de Java para quien empieza a programar |
| Ejercicio en clase con la solución debajo | En vídeo asíncrono no hay clase a la que preguntar; se sustituye por la pausa para pensar (abajo) y por la sesión síncrona |
| Lista de ejercicios enlazados a `code/` | Los estudiantes ven `code/` en Databricks y no tienen ejercicios propios; el puente con el proyecto se hace en la sesión síncrona |
| Ejemplo pequeño → código (el código es el contenido) | Aquí el código es la evidencia de una decisión: se llega a él desde un problema, no al revés |
| Notas del orador como ampliación opcional | En vídeo las notas son el guion de grabación, con tiempos |

### Se conserva de la forma de enseñar

Se conserva porque son buenas prácticas de diseño multimedia, no por inercia:

* **Una idea por diapositiva, sin listas largas, con la idea clave al pie:** principio de coherencia de Mayer y señalización de lo importante.
* **Revelado progresivo:** líneas de código resaltadas por pasos y tarjetas que aparecen con lo que explican. Equivale a la segmentación y la señalización de Mayer, y en vídeo marca el ritmo de la narración.
* **Un ejemplo hilado en toda la unidad:** aquí es el caso de fraude con tarjetas, que recorre los 45 vídeos.

### Estructura de un vídeo (validada)

Punto de partida de `slides/CLAUDE.md`: objetivo → problema → ejemplo → concepto → código → error típico → resumen. Propongo mantener esas piezas, pero organizar los 20 minutos en **tres bloques de 5 a 6 minutos**, cada uno un ciclo completo de decisión.

Motivo: en vídeos educativos, la mediana de tiempo de visionado no supera los 6 minutos, sea cual sea la duración del vídeo (Guo, Kim y Rubin, *How video production affects student engagement*, L@S 2014). Un vídeo de 20 minutos lineal pierde la atención en la segunda mitad; tres ciclos cortos la reinician y permiten parar entre bloques. El principio de segmentación de Mayer va en la misma dirección.

| Parte | Diapositivas | Tiempo | Contenido |
|---|---|---|---|
| Apertura | 2-3 | 1-2 min | Portada. «Dónde estamos»: el vídeo anterior en una línea. Pregunta guía del vídeo. Agenda con los tres bloques |
| Bloque 1-3 (×3) | 4-5 cada uno | 5-6 min cada uno | 1. **Situación:** un fallo o escenario del caso de fraude, con consecuencia concreta. 2. **Pausa para pensar:** «¿qué harías?». 3. **Alternativas** y sus compromisos. 4. **Decisión y porqué.** 5. **Evidencia:** código del proyecto (unidades 3-5) o artefacto (unidades 1-2: KPI, estimación de ROI, riesgo); cierra con el error típico |
| Cierre | 2 | 1-2 min | Respuesta a la pregunta guía en tres ideas (una por bloque). Pregunta que prepara el cuestionario y enlace con el siguiente vídeo y con la sesión síncrona |

Total: 15-19 diapositivas, dentro del rango de `slides/CLAUDE.md`. Un vídeo puede tener dos bloques si el tema no da para tres, pero nunca un solo bloque de 20 minutos.

### Catálogo de componentes (validado)

Todos usan la paleta heredada. Cada uno se implementa una sola vez en el tema, como entorno o macro, y nunca con estilo suelto en un vídeo.

| Componente | Para qué | Equivalente en la referencia |
|---|---|---|
| Portada | Curso, título del vídeo, semana y vídeo, autor, titulación | Portada (`cover.js`) |
| Pregunta guía | Abre el vídeo; se responde en el cierre | Nuevo |
| Agenda | Los bloques del vídeo, con el actual resaltado al empezar cada uno | Índice (`contents.js`) |
| Idea clave al pie | La conclusión de la diapositiva | `stage-note` |
| Tarjetas (normal, aviso, error) | Ideas sueltas, una por tarjeta | `rule`, `rule-warn`, `rule-error` |
| Línea temporal de un fallo | Qué pasó, cuándo se detectó, qué costó | Nuevo |
| Diagrama de flujo de datos o arquitectura | *Medallion*, *feature store*, inferencia; se construye por pasos | Diagrama de flujo (`flow`) |
| Tabla de alternativas | Opciones × criterios, con ✓ / ! / ✗ en los colores de veredicto | Tabla de veredictos |
| Decisión → consecuencia | Dos columnas: lo que se decide y lo que provoca | Nuevo |
| Código anotado | *Snippet* con fichero y fase en la cabecera, líneas resaltadas por pasos y tarjetas al lado | Código con tarjetas |
| Pausa para pensar | Invita a parar el vídeo antes de ver la respuesta | Sustituye al ejercicio en clase |
| Resumen | Tres tarjetas que responden a la pregunta guía | Resumen (`summary.md`) |

### Respuestas del profesor (2026-11-03)

1. **Estructura y catálogo:** validados tal como están arriba.
2. **Portada:** curso «Desarrollo y Despliegue de Soluciones Big Data»; titulación «Máster Universitario en Big Data y Computación en la Nube».
3. **PDF para el estudiantado:** sí. Se genera con `python slides/scripts/build_slides.py --handout`.
4. **Grabación:** con `pdfpc` y las notas en la segunda pantalla (`--notes`).
5. **Tarjeta del profesor:** se deja aparte por ahora.

## 2026-11-03 · DM Mono para el código

* **Contexto:** la referencia usa JetBrains Mono para el código. El código de este curso es código de Databricks.
* **Decisión:** el código de las diapositivas se compone en DM Mono, la monoespaciada de la marca Databricks. La guía de marca (https://brand.databricks.com/typography, consultada el 2026-11-03) dice: «DM Mono is the monospaced font of choice when crafting visuals or graphics that involve depictions of code». Títulos y cuerpo siguen en Inter, como en la referencia; no se adopta DM Sans, la tipografía principal de Databricks, para no romper la identidad heredada.
* **Detalles comprobados:**
  * Licencia OFL (https://github.com/google/fonts/tree/main/ofl/dmmono).
  * Pesos 300, 400 y 500 con cursivas, sin negrita: el tema usará Medium (500) como negrita, porque el estilo de `Pygments` pone en negrita las palabras clave.
  * Sin ligaduras (no tiene `liga` ni `calt`), así que se cumple el criterio de la referencia sin configurar nada.
  * Tiene `ñ` y vocales acentuadas; no tiene ✓, ✗ ni →, que van en la tipografía del texto.
  * Tectonic la carga con `fontspec` desde una carpeta del tema y la incrusta en el PDF (probado).
* **Lo que no se ha podido verificar:** la tipografía del editor de *notebooks* de Databricks. Su documentación solo describe cómo cambiar el tamaño de letra (https://docs.databricks.com/aws/en/notebooks/notebook-ui, consultada el 2026-11-03); comprobarlo requiere inspeccionar el CSS en el *workspace* real.
* **Alternativas descartadas:** JetBrains Mono (la de la referencia: válida, pero sin relación con la plataforma que se enseña).
* **Motivo:** que el código de las diapositivas se reconozca como de Databricks, según la recomendación de su propia marca.

## 2026-11-03 · Anchura del código en las diapositivas

* **Contexto:** al probar el tema con código real de `code/` (líneas de hasta 100-120 caracteres), las líneas se salían de la diapositiva sin que TeX avisara: `fancyvrb` compone cada línea en una caja de ancho natural.
* **Decisión:** el tema activa `breaklines` de `fvextra`, que parte las líneas largas por los espacios con una marca de continuación y hace que TeX avise de lo que sigue sin caber. `build_slides.py` convierte ese aviso en un error. Los fragmentos se eligen de líneas cortas; partir líneas es la red de seguridad, no la norma.
* **Limitación:** el *bundle* que usa Tectonic 0.17 en el entorno del profesor trae LaTeX 2021-11-15, Beamer 3.66 y un `fvextra` sin `breaknonspaceingroup`. Por eso no se puede partir dentro de una expresión sin espacios (`Window.partitionBy(...).orderBy(...)`): si una línea así no cabe, se elige otro fragmento o se reduce el tamaño de letra del código en esa diapositiva.

## 2026-11-03 · Estilo Beamer

* **Contexto:** paso 3 de la primera tarea de `slides/CLAUDE.md`: reproducir en Beamer la identidad visual heredada, con el catálogo de componentes validado.
* **Decisión:**
  * **Estructura:** a petición del profesor, el estilo es modular: `slides/beamer/style.sty` carga `packages.tex`, `colors.tex`, `fonts.tex`, `layout.tex`, `cover.tex` y `commands.tex`, y cada vídeo solo contiene sus diapositivas (`\usepackage{style}`). Las unidades están en `slides/beamer/units/`. Uso en `slides/beamer/README.md`.
  * **Medidas:** las propias de Beamer, a petición del profesor: tamaños de letra relativos al cuerpo de 11 pt (`\scriptsize` … `\huge`), espacios en `em`, grosores en `pt` y márgenes en `mm`. De la referencia se conservan las proporciones (título mayor que subtítulo, componentes más pequeños que el cuerpo, márgenes estrechos), no sus px; el texto de los componentes queda algo mayor que en ella, lo que favorece la lectura en vídeo.
  * **Tipografías:** Inter 4.1 (versión estática de su *release* oficial, porque XeTeX no maneja bien la variable de Google Fonts) y DM Mono, incluidas en `slides/beamer/fonts/` con su licencia OFL.
  * **Resaltado:** colores como en la referencia (palabras clave y números en azul, cadenas y nombres de función en verde azulado, decoradores en naranja, comentarios en gris cursiva). Las *docstrings* de Python van como comentarios, porque son documentación. `Pygments` solo marca los tipos de *token*; los colores los pone `commands.tex`, así que la paleta se define una sola vez.
  * **Ruta del fichero:** encima de cada bloque de código la escribe `extract_snippets.py` en `<id>.source.tex`, para que no se escriba a mano ni se desincronice. La fase va en el subtítulo del *frame*.
* **Comprobado:** un *deck* de prueba con todos los componentes, pasos de *overlay* y notas compila sin errores ni desbordamientos en sus tres versiones (diapositivas, notas y *handout*), y se ha revisado renderizado página a página.
* **Ajustes respecto a la referencia:** el texto de tarjetas e idea clave va alineado a la izquierda, como en la referencia (`tcolorbox` justifica por defecto). La idea clave se ajusta a su texto, también como en la referencia.

## 2026-11-03 · Estilo editorial en lugar de las tarjetas de la referencia

* **Contexto:** al revisar la unidad 1, al profesor no le gustan las tarjetas heredadas (fondo tintado y barra lateral) y pide un estilo más moderno, sin emoticonos.
* **Decisión:** estilo editorial, elegido por el profesor entre tres propuestas:
  * **Ideas:** título y frase bajo una línea fina del color de su tono, sin fondo, en columnas con más espacio.
  * **Idea clave, pregunta guía y pausa:** un trazo corto naranja encima, sin recuadro amarillo ni icono de pausa.
  * **Agenda:** números grandes («01») en lugar de discos.
  * **Código y diagramas:** paneles de color suave sin bordes.
  * **Valoraciones de las tablas:** con palabras en color («Sí», «Parcial», «No»), también elegidas por el profesor, en lugar de ✓, ! y ✗. El naranja del texto «Parcial» se oscurece (`bigdataWarnText`, 5,7:1 sobre blanco) para cumplir WCAG AA.
* **Alternativas descartadas:** números grandes por idea y bloques de color sólido (para las ideas); puntos de color y texto explicativo (para las valoraciones).
* **Motivo:** preferencia del profesor; las palabras, además, se leen sin depender del color.
* **Consecuencias:** de la referencia se mantienen la paleta, la tipografía, la portada y las proporciones, pero ya no el aspecto de sus componentes. `slides/CLAUDE.md` lo refleja.

## 2026-11-03 · Pautas de explicación tomadas de la charla «LLM in AI»

* **Contexto:** el profesor propuso como referencia de estilo, no de aspecto, su proyecto de Overleaf «LLM in AI, Ethics, Regulation and Innovation». Se analizaron completos sus dos `main.tex` (solo lectura; la parte 2 de «The Age of Generative AI» es un borrador y se tomó como contraejemplo).
* **Decisión (aprobada por el profesor):**
  * Títulos que afirman la idea.
  * `\hl` en el color de acento en lugar de negrita. Se usa un naranja oscurecido (`bigdataAccentText`, 4,65:1) para cumplir WCAG AA en cualquier tamaño; también lo usa la valoración «Parcial».
  * Una frase clave (`\statement`) al cerrar cada bloque.
  * Un resumen que repite literalmente las tres frases clave.
  * Notas como guion narrado con «Clic:» en cada paso.
  * Para las unidades 3-5, un ejemplo del caso de fraude que reaparece y se rompe al añadir un dato, y salidas reales de `code/` etiquetadas como «Nuestro ejemplo» solo si el profesor las ha ejecutado.
* **Descartado para vídeo grabado:** votaciones, debates en grupo, demos largas en directo y códigos QR (requieren público o envejecen mal), y diapositivas fijas con notas muy largas (en vídeo se reparten en pasos).
* **Consecuencias:** la temporización se mantiene en unos 20 minutos por vídeo, porque las decisiones de los bloques se acortan a 0,5 min al cerrarlas la frase clave. `slides/CLAUDE.md` («Estilo») y el agente `slide-author` recogen las pautas; el vídeo 1 de la unidad 1 es el modelo.

## 2026-11-03 · Elementos visuales en lugar de texto

* **Contexto:** el profesor pide un estilo más moderno y menos textual, con elementos visuales acordes a lo que se explica, por ejemplo un calendario real para las fechas.
* **Decisión:** nuevos componentes, todos dibujados con TikZ en la paleta y sin emoticonos:
  * calendario de sucesos y calendario del curso, con meses reales en español y el día de hoy marcado;
  * cuadrícula de proporción;
  * pictogramas planos (persona, base de datos, documento y modelo);
  * curva de tendencia esquemática.

  Se usan donde representan el contenido; las líneas temporales por meses se mantienen.
* **Fechas:** se calculan desde `\bigdatatoday` (`cover.tex`), fijado en la fecha de hoy (2026-11-03) a petición del profesor, que lo cambiará. El calendario del curso supone semanas consecutivas desde esa fecha, sin festivos.
* **No inventar datos:** la curva no lleva cifras y siempre muestra «Curva ilustrativa: importa su forma, no sus valores».
* **Leyenda del calendario del curso:** solo el nombre de cada unidad; las semanas las da la nota y las fechas, la cuadrícula.

## 2026-11-03 · Portada por unidad y diapositivas diseñadas a medida

* **Contexto:** el profesor pide:
  * la unidad como título de la portada, con el título del vídeo como subtítulo;
  * empezar el curso desde lo que el estudiantado ya ha hecho (un modelo en un *notebook* no sirve para nada);
  * que cada diapositiva sea única para lo que enseña, no siempre tarjetas.
* **Decisión:**
  * **Portada:** «Unidad N: nombre» (de `units/<unidad>/unit.tex`, cargado por `style.sty` desde la carpeta de la unidad, que `build_slides.py` añade a las rutas de búsqueda), el título del vídeo debajo y «Semana S · Vídeo V» más pequeño.
  * **Apertura:** el vídeo 1 abre con «Hasta ahora, el modelo vive en tu *notebook*».
  * **Diseño:** el vídeo 1 se rediseña a medida, con un visual por diapositiva: *notebook*, iceberg, orden de pasos, ciclo de operación, línea con el despliegue como hito y resumen con miniaturas.
* **Pendiente:** validación del profesor del vídeo 1 antes de rehacer los vídeos 2-6 con el mismo enfoque.

## 2026-12-09 · `code/` autocontenido y visible con sus instrucciones de Claude

* **Contexto:** el repositorio tenía tres carpetas de contenido (`code/`, `slides/`, `docs/`) y una regla que prohibía que `code/` apuntase a material privado, incluidas las instrucciones y los agentes de Claude Code.
* **Decisión del profesor:** dos carpetas principales. `code/` contiene todo lo del proyecto (código, reglas, referencia de Databricks, *prompt* e informes de revisión, `CLAUDE.md` y agentes) y el estudiantado lo ve entero, como ejemplo de cómo se trabaja con buenas prácticas y con un asistente de IA. `slides/` contiene todo lo docente (diapositivas, cuestionarios, *scripts*, plan, trazabilidad y estas decisiones).
* **Consecuencias:** `code/CLAUDE.md` tiene las reglas generales y el `CLAUDE.md` raíz lo importa y añade solo lo del curso. `code/` no depende de `slides/` ni menciona vídeos o cuestionarios. Los agentes del código viven en `code/.claude/` y la raíz los enlaza con enlaces simbólicos. El *sparse checkout* de Databricks no cambia (`code`).

## 2026-12-09 · Cursiva en todas las apariciones de los términos en inglés

* **Contexto:** la regla era poner en cursiva los términos en inglés solo la primera vez que aparecían. En los documentos, el mismo término quedaba en cursiva en unos sitios y sin ella en otros, y el profesor lo corrigió dos veces.
* **Decisión del profesor:** cursiva en todas las apariciones, en los documentos Markdown (`code/CLAUDE.md`, sección «Formato de los textos en Markdown») y en las diapositivas y sus notas (`slides/CLAUDE.md`), salvo en código, citas literales y nombres de producto.
* **Consecuencias:** los documentos ya cumplen la regla. Los vídeos de la unidad 1 están escritos con la regla anterior y se adaptarán cuando se retomen las diapositivas.

## 2026-12-09 · Reglas generales en el `CLAUDE.md` raíz

* **Contexto:** las reglas generales (principio rector, idioma, redacción, formato y flujo de Git) estaban en `code/CLAUDE.md` y `code/docs/git-workflow.md`, y el `CLAUDE.md` raíz las importaba. El motivo era que `code/` fuera autocontenido, pero los estudiantes también ven los ficheros de la raíz con el *sparse checkout*, y Claude Code carga el `CLAUDE.md` raíz aunque se abra en `code/`.
* **Decisión del profesor:** un único criterio. Lo que vale para todo el repositorio está en el `CLAUDE.md` raíz, incluido el flujo de Git; `code/CLAUDE.md` solo tiene lo propio del proyecto (documentación de Databricks, bucle por fase, configuración de despliegue y reglas del código) y `slides/CLAUDE.md`, lo de las diapositivas y los cuestionarios.
* **Consecuencias:** desaparece `code/docs/git-workflow.md` y el `CLAUDE.md` raíz ya no importa `code/CLAUDE.md`. Sustituye a la parte de la entrada «`code/` autocontenido» que situaba las reglas generales en `code/CLAUDE.md`.

## 2026-12-09 · Repositorio público

* **Contexto:** el repositorio era privado y los estudiantes solo veían `code/` en Databricks.
* **Decisión del profesor:** hacer público el repositorio entero, con su historial tal como está.
* **Consecuencias:**
  * Los cuestionarios llevan las respuestas, así que Git ignora su contenido y solo viven en local y en Moodle.
  * Ningún fichero versionado puede contener nada que no deba ver cualquiera.
  * Las diapositivas y la documentación necesitan su propia licencia, además de la MIT de `code/`.
  * Antes de publicar se ha comprobado que el historial no contiene credenciales; el correo del profesor (autor de los *commits*) y la URL del *workspace* (en *commits* antiguos) quedan visibles, y el profesor lo acepta.

## 2026-12-09 · La referencia ya es Beamer

* **Contexto:** la asignatura de referencia (https://github.com/alfaro96/programming-fundamentals-ii, consultada el 2026-12-09) ha pasado de reveal.js a Beamer con XeLaTeX. Su paleta (`slides/beamer/palette.tex`) mantiene los colores que se heredan aquí y añade dos para su temario; el texto sigue en Inter y el código está en JetBrains Mono NL.
* **Decisión del profesor:** quitar de las guías vigentes (`slides/CLAUDE.md`, `slides/beamer/README.md` y los comentarios del estilo) las referencias a reveal.js.
* **Consecuencias:** se sigue heredando lo mismo (paleta y tipografía del texto) y el estilo de esta asignatura sigue siendo propio. Las entradas anteriores de este fichero describen la referencia tal como era cuando se escribieron.

## 2026-12-14 · *Docstrings* en prosa, sin `Args` ni `Returns`

* **Contexto:** `code/docs/coding-standards.md` admitía las secciones `Args`, `Returns` y `Raises` del estilo Google «solo si aportan», y las instrucciones de revisión pedían «*docstrings* completos». Al crear el paquete `code/src/fraud_model/`, esa lectura llevó a secciones que repetían la firma, en contra del criterio del resto del código, y el profesor lo corrigió.
* **Decisión del profesor:** los *docstrings* se escriben en prosa (un resumen en una línea y, si hace falta, uno o dos párrafos con lo que la firma y los *type hints* no dicen), sin `Args` ni `Returns`; `Raises` solo para las excepciones que la función lanza de forma deliberada. La regla está en `code/docs/coding-standards.md` y las instrucciones de revisión (`code/docs/code-review-prompt.md` y el agente `code-reviewer`) remiten a ella (`d752610`).
* **Alternativas descartadas:** el estilo Google completo, con `Args` y `Returns` en todas las funciones públicas, habitual en bibliotecas con documentación generada: aquí repite los *type hints* y alarga el código que se muestra en los vídeos.
* **Motivo:** el código es material docente y debe leerse en una diapositiva; los *type hints* ya documentan los tipos, y la prosa se reserva para lo que no se deduce de la firma.

## 2026-12-14 · Términos en español cuando hay uno asentado

* **Contexto:** la documentación y los *notebooks* usaban términos en inglés con un equivalente español habitual (*features*, *splits*, *datasets*, *baseline*, *drift*, etc.), y el profesor lo corrigió dos veces.
* **Decisión del profesor:** en español se usa el término español cuando hay uno asentado (característica, partición, umbral, conjunto de datos, etc.); el inglés, en cursiva, solo cuando no lo hay o es el habitual en el ámbito (*pipeline*, *notebook*, *job*, *commit*, *feature store*). La regla está en el `CLAUDE.md` raíz, sección «Redacción» (`49fcdf6`).
* **Consecuencias:** `code/` ya la cumple. En `slides/` se han adaptado los títulos del plan docente y las instrucciones de las unidades 1 y 4 que no la cumplían (características, ingeniería de características, búsqueda en cuadrícula, equidad, conjunto de entrenamiento, tabla de referencia, deriva de datos y de concepto). Los vídeos de la unidad 1 se revisarán cuando se retomen las diapositivas.

## 2026-12-14 · *Docstrings* solo en prosa, sin ninguna sección

* **Contexto:** la regla de la entrada «*Docstrings* en prosa, sin `Args` ni `Returns`» aún admitía `Raises` para las excepciones deliberadas. Al usarla en `select_features`, el profesor la corrigió: era la segunda vez que corregía la forma de los *docstrings*.
* **Decisión del profesor:** los *docstrings* no llevan ninguna sección de estilo Google (`Args`, `Returns`, `Raises`, etc.); las excepciones que una función lanza a propósito se cuentan en la prosa. La regla está en `code/docs/coding-standards.md` y los dos *docstrings* que tenían `Raises` ya la cumplen (`5901a48`).
* **Consecuencias:** sustituye a la excepción de `Raises` de la entrada anterior, que describe la regla tal como era entonces.
