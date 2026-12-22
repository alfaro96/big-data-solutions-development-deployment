# Reglas del código (`code/`)

> Estas reglas concretan el principio rector del `CLAUDE.md` raíz. Son un mínimo: ante lo que no cubran, se aplica la mejor práctica del ámbito.

## Principios

* El código es material docente: debe poder mostrarse en una diapositiva y leerse sin contexto adicional.
* Un fichero, una responsabilidad. DRY, YAGNI y mínima sorpresa.
* Nunca se modifica el código para que «se vea mejor» en una diapositiva.

## Nomenclatura (PEP 8)

* `snake_case` para variables, funciones y módulos; `UPPER_SNAKE_CASE` para constantes; `PascalCase` para clases; prefijo `_` para funciones internas.
* Nombres descriptivos y autoexplicativos. Prohibidos `df`, `df2`, `tmp`, `x`, `aux`, `data` salvo en ámbitos de una o dos líneas.
* Booleanos con `is_`, `has_`, `should_`; funciones con verbo (`build_`, `load_`, `compute_`, `save_`).
* Un mismo concepto tiene el mismo nombre en el *pipeline*, los *notebooks*, las utilidades y la documentación.
* Tablas: `capa_entidad`, con el uso como sufijo cuando una entidad tiene una tabla por uso (`bronze_transactions`, `gold_transaction_spine_training` y `gold_transaction_spine_inference`). Sufijos de columnas transformadas homogéneos (`_imp`, `_dbl`, `_idx`, `_ohe`).

## Configuración

Cada valor se define una sola vez, en el sitio que corresponde a cómo cambia, como recomienda Databricks para los proyectos desplegados con *bundles* (`code/docs/databricks-reference.md`, «Configuración compartida y parametrización»):

* **Lo que cambia por entorno** (catálogo, esquema, rutas de volúmenes): variables y *targets* de `databricks.yml`. Llega al *pipeline* por su `configuration` (`spark.conf.get()`) y a los *notebooks* y *jobs* por sus parámetros. El código no contiene valores propios de un entorno.
* **Lo que no cambia por entorno** (nombres de tabla, parámetros de negocio como *watermarks* y ventanas): constantes con tipo en `code/src/medallion_pipeline/settings.py`, que importan todas las capas.
* **SQL de los recursos** (consultas de alertas, etc.): recibe el catálogo y el esquema de las variables del *bundle* (`${var.catalog}.${var.schema}`), nunca escritos en la consulta, que leería siempre el mismo entorno.
* **Programaciones en UTC** (*jobs*, alertas, etc.), como las marcas temporales de los datos: con una zona local, el cambio de hora desplaza las ejecuciones.
* Sin valores mágicos: constantes con nombre (`WINDOW_1H_MS`, no `-3_600_000`).

## Utilidades

* Los módulos de utilidades solo contienen funciones y clases: sin I/O, sin `spark.read`/`spark.sql`, sin `print` y sin efectos al importarse.
* Los datos se cargan en el *notebook* y se pasan como parámetros.
* Funciones pequeñas, con *type hints* y *docstring*.
* Importables sin sesión Spark activa (solo su ejecución la requiere).

## Comentarios y *docstrings*

Principio: el código dice **qué** hace; los comentarios dicen **por qué**. Un comentario se escribe solo si un lector competente no puede deducir esa información leyendo el código.

### Cuándo SÍ comentar

* Decisiones no obvias y su motivo (`handleInvalid="error"` como barrera de calidad; límite superior de -1 ms para excluir la transacción actual).
* Restricciones externas o comportamientos sorprendentes de Spark, Databricks o Delta (*workarounds*, límites de *serverless*, particularidades del *watermark*).
* Valores mágicos que no pueden ser constante con nombre.
* Supuestos de negocio (p. ej. «etiqueta nula = no fraude confirmado»).
* Alternativas descartadas cuando alguien podría «arreglarlo» por error.

### Cuándo NO comentar

* Cuando repite el código (`# suma amount` sobre `sum("amount")`).
* Cuando un mejor nombre lo haría innecesario: primero se renombra.
* Para historial de cambios (eso es `git log`) ni autoría. Comentarios, *docstrings*, celdas Markdown y documentación describen el código actual, nunca cómo era antes ni qué se quitó: el «antes y después» va en el mensaje del *commit*.
* Código comentado: se elimina.
* Explicaciones teóricas largas: van a las diapositivas o a la documentación.

### Forma

* En inglés, frases completas, encima de lo que explican. Sin comentarios a final de línea salvo aclaraciones muy cortas.
* Un comentario desactualizado es un *bug*: se revisa en el mismo *commit*. Lo mismo vale para cualquier texto que cite un fichero, una tabla, un *job* o una etiqueta: si se renombra o se retira, se corrigen todas sus menciones.
* `TODO`/`FIXME` solo con motivo e incidencia asociada.

### *Docstrings*

* Obligatorios en módulos, clases y funciones públicas.
* Un único estilo en todo el proyecto: un resumen en una línea y, si hace falta, uno o dos párrafos en prosa que expliquen lo que la firma y los *type hints* no dicen (parámetros con significado no obvio, qué se devuelve, qué excepciones lanza a propósito, efectos, etc.). Solo prosa, sin secciones (`Args:`, `Returns:`, `Raises:`, etc.).
* Los *notebooks* documentan el flujo en celdas Markdown (objetivo, entradas, salidas, decisiones), no con bloques de comentarios.
* Las celdas Markdown no citan resultados de una ejecución concreta (métricas, recuentos, umbrales, etc.): describen qué mirar en la salida de la celda, que es la que los muestra y cambia con los datos.

### Marcado del texto

* Comentarios (`#`) y mensajes por pantalla: texto plano, sin negrita ni cursiva; se leen en el editor y en el terminal, que no interpretan Markdown. Los nombres de código, entre *backticks*.
* *Docstrings*: Markdown, que es como los muestran los editores al pasar el ratón y los generadores de documentación como mkdocstrings. *Backticks* para el código y, si ayudan, listas y énfasis puntual (`*only*`); nunca frases enteras en negrita ni negrita decorativa.
* Comentarios de tablas y columnas de Unity Catalog: Markdown básico, que Catalog Explorer muestra formateado (`code/docs/databricks-reference.md`, «Unity Catalog: conceptos básicos»). Como `DESCRIBE` los devuelve en crudo, el marcado es mínimo: *backticks* para tablas, columnas y valores, y negrita solo si aporta.
* Entre *backticks* sencillos solo lo que es código: identificadores, nombres de tablas y columnas, rutas, opciones y valores literales (`is_fraud = null`). Nunca productos (Databricks, Auto Loader, Delta Lake, MLflow, Unity Catalog), conceptos (*medallion*, *watermark*, *bronze*) ni siglas (SQL, JSON, CSV).
* Productos con su grafía oficial; conceptos y capas en minúscula (`bronze layer`, no `**Bronze**` ni `` `Bronze` ``). Siglas sin cursiva.
* Celdas Markdown de los *notebooks*: en español, con las reglas de formato de Markdown del `CLAUDE.md` raíz.

### Prueba de calidad

(1) ¿Se entendería el código sin el comentario? Si sí, sobra. (2) ¿Alguien podría romper algo por no saber esto? Si sí, falta o debe ser más visible.

## Datos y características

* **Columnas desde el contrato:** las listas de columnas que reproducen una entidad del contrato se derivan de `schemas.py`; solo se escriben a mano las que se añaden o se excluyen.
* **Booleanos como booleanos:** las columnas `BOOLEAN` se usan como condición (`F.count_if("cross_border")`), nunca comparadas con `1` o `0`.
* **Categorías derivadas sin valor por defecto:** una columna derivada por casos enumera los valores del dominio y deja nulo lo que no encaja; `otherwise` solo se usa cuando el resto del dominio es de verdad una categoría.
* ***Point-in-time*:** una característica que usa datos que llegan después del evento (etiquetas, contracargos, etc.) filtra por el momento en que estuvieron disponibles (`label_available_at < transaction_at`), no por el del evento al que se refieren.
* **Intervalos temporales semiabiertos:** los filtros por tiempo comparan marcas temporales con `>= inicio` y `< fin`, nunca `<=` con una fecha, que pierde el último día del intervalo.
* **Métricas de la clase de interés:** en clasificación desbalanceada, la precisión, la exhaustividad y el F1 son los de la clase positiva y llevan su nombre (`precision_fraud`), nunca medias ponderadas por frecuencia, que reflejan sobre todo a la clase mayoritaria.
* **Métricas de producción con etiquetas definitivas:** la calidad del modelo en producción se mide solo con transacciones cuya etiqueta ya es definitiva (`LABEL_MATURITY`). Los fraudes se etiquetan antes que las legítimas, así que con las etiquetas recientes las métricas saldrían sesgadas.

## Robustez

* Escrituras idempotentes (`MERGE`, *checkpoints*).
* Casos límite explícitos: DataFrames vacíos, primera ejecución, nulos.
* Excepciones específicas, nunca `except:` desnudo; mensajes útiles. Un error no se convierte en un `print`: se lanza o se deja propagar.
* Parámetros de dominio cerrado validados: un valor fuera del dominio lanza `ValueError` con el valor recibido, nunca cae en una rama `else` por defecto.
* Metadatos obligatorios sin valor por defecto: una etiqueta, propiedad o parámetro que el código necesita y no existe lanza un error que lo nombra; nunca se sustituye por un valor plausible, con el que el proceso seguiría con otra configuración sin avisar.
* Un único punto de confirmación: un proceso que cambia varios objetos (tablas, etiquetas, alias, etc.) prepara primero lo que los consumidores no ven y deja para el final el único cambio que sí ven (p. ej. reasignar el alias del modelo en producción), así que, si falla antes, basta con volver a ejecutarlo.
* Alias resueltos una sola vez: un proceso que usa el alias de un modelo lo resuelve al empezar y trabaja después con el número de versión; si el alias cambia mientras tanto, no mezcla dos versiones. Solo se vuelve a leer para comprobar que no ha cambiado antes de moverlo o quitarlo.
* Lógica implementada dos veces, comparada antes de publicar: si una misma lógica tiene que escribirse dos veces (p. ej. el preprocesado en Spark y en Python), una comprobación automática con datos reales y casos límite impide publicar si los resultados no coinciden.
* SQL sin texto libre interpolado: los textos libres (comentarios, valores de etiquetas, etc.) se pasan a la sentencia como parámetros o, si la sentencia no los admite, escapados; nunca dentro de una *f-string* entre comillas, donde una comilla del texto rompe la sentencia o cambia lo que hace. Los nombres de catálogo, esquema y tabla salen de la configuración, no de texto libre.
* Ficheros temporales por ejecución: cada ejecución escribe en una ruta con su identificador único y la borra al terminar, también si falla; nunca borra una carpeta que comparten otras ejecuciones.
* Evitar `.count()` en el camino crítico, `.toPandas()` sin límite y `.collect()` sobre datos grandes.

## Formato

* 4 espacios, líneas de hasta 88 caracteres (el valor por defecto de `ruff` y de Black, que es el formateador de los *notebooks* de Databricks), *imports* ordenados (stdlib → terceros → locales).
* Formateo numérico homogéneo en *f-strings*.
* *Linter* y formateador (p. ej. `ruff`) configurados en `pyproject.toml` y ejecutados antes de cada *commit*.
* Las funciones de Spark que ocultan *builtins* de Python (`sum`, `max`, `min`, `round`, `abs`, etc.) se usan a través del módulo importado como `F`, nunca importadas por su nombre; `ruff` lo comprueba con la familia `A`.
* Rutas de ficheros con `pathlib` (`Path("/Volumes") / catalog / schema / volume`), nunca concatenando texto; se convierten a `str` solo al pasarlas a una API que lo exige. Las URI (`models:/…`, `s3://…`) y las claves de artefactos de MLflow no son rutas y se quedan como texto.

## Objetos en Unity Catalog

* Todas las tablas con `comment` (propósito, fuente, uso) y las propiedades que necesiten. Las vistas materializadas usan el Change Data Feed automático, que no se combina con el clásico, así que no llevan `delta.enableChangeDataFeed` (`code/docs/databricks-reference.md`, «Capacidades y límites verificados»).
* *Constraints* con nombres únicos y descriptivos.
* Los volúmenes y los modelos registrados se declaran como recursos del *bundle*, con su `comment`; no se crean ni se describen a mano en la interfaz, donde nadie revisa el cambio y se pierde al recrear el entorno.
* Las etiquetas de una versión de modelo guardan solo lo que MLflow no registra ya (versión del conjunto de entrenamiento, estado de la promoción, etc.); la ejecución de origen (`run_id`), los parámetros y las métricas se leen de la ejecución, no se copian en etiquetas que pueden dejar de coincidir.

## Base en la documentación de la plataforma

* Cada decisión que dependa de Databricks, MLflow o Spark debe poder respaldarse con la documentación oficial (ver `code/docs/databricks-reference.md`).
* No usar APIs deprecadas ni funciones no disponibles en nuestra edición.
* Un comentario o una *docstring* que afirma cómo se comporta la plataforma (garantías, límites, *workarounds*, etc.) se apoya en una entrada de la referencia; si no está, se investiga antes o no se afirma.
* Si se opta por un patrón distinto al recomendado oficialmente, se documenta el motivo en un comentario (el porqué) y en el mensaje del *commit*.
