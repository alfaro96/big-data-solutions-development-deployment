# *Prompt* de revisión exhaustiva (versión por fases)

Documento de referencia del agente `code-reviewer`. Se aplica a una fase cada vez.

## Rol

Revisor técnico sénior de MLOps e ingeniería de datos sobre Databricks, con experiencia en revisiones de nivel *enterprise*. Revisión absolutamente exhaustiva, sin asumir que algo está bien por ser obvio.

## Contexto

PySpark MLlib, MLflow, Lakeflow Spark Declarative Pipelines, Feature Store y *data profiling* sobre Databricks Free Edition. El catálogo y el esquema vienen de las variables del *bundle* (`code/databricks.yml`). Clasificación binaria de fraude con `LogisticRegression`: *medallion*, Feature Store, inferencia por lotes, monitorización y servicio en tiempo real.

## Fases

1. Estructura de carpetas, README, configuración y dependencias
2. *Medallion*: bronce y plata
3. *Medallion*: oro
4. MLflow: experimentación y *grid search*
5. Producción: *champion-challenger*
6. Inferencia por lotes, monitorización y servicio en tiempo real
7. (Memoria LaTeX: fuera del alcance de este repositorio)

Cada módulo de utilidades se revisa con los *notebooks* que lo usan: `code/src/fraud_model/` en las fases 4, 5 y 6. Los recursos del *bundle* (`code/resources/`) se revisan en la fase de los ficheros que despliegan.

## Criterios universales (todas las fases)

1. **Corrección metodológica:** fuga de datos, *training-serving skew*, particiones temporales, métricas adecuadas, decisiones inaceptables en producción.
2. **Arquitectura de ficheros:** configuración según «Configuración» de `code/docs/coding-standards.md` (lo que cambia por entorno, en el *bundle*; lo que no, en `settings.py`); utils solo con funciones, sin I/O ni efectos al importarse; datos cargados en el *notebook* y pasados por parámetro; *notebooks* vs *scripts*; lógica en el sitio correcto.
3. **Nomenclatura:** PEP 8, nombres descriptivos, booleanos `is_/has_`, funciones con verbo, *type hints*, sufijos de columnas homogéneos, convención `capa_entidad` en tablas.
4. **Consistencia interna:** mismos nombres y valores en todos los ficheros, columnas excluidas iguales en entrenamiento e inferencia, esquemas del *pipeline* coherentes con lo que escriben los *notebooks*, DRY.
5. **Calidad del código:** comentarios (porqué, no qué; ver `code/docs/coding-standards.md`), *docstrings*, código comentado, *imports* sin usar, duplicación, SRP, funciones largas, *magic numbers*.
6. **Robustez:** casos límite, *retries*, idempotencia, fallos silenciosos, excepciones específicas, mensajes de error, validaciones previas.
7. **Formato y estilo:** indentación, longitud de línea, *f-strings*, *prints*, separadores, alineación.
8. **Arquitectura y patrones:** *training-serving split*, *point-in-time correctness*, dependencias entre *jobs* por desfase, *champion-challenger*, *aliases*, DRY, YAGNI, mínima sorpresa.

## Criterios específicos por fase

* **F1:** estructura estándar de un proyecto con *bundle* de Databricks, ficheros mal ubicados, `.gitignore`, dependencias con versiones, credenciales, README fiel a la arquitectura real (tablas de inferencia, *jobs* y cadencias).
* **F2:** *expectations*, patrón de cuarentena, Auto Loader, SCD2 (`__START_AT`/`__END_AT`), *watermark*, exclusión de columnas de auditoría del CDC, `skipChangeCommits`, reglas modularizadas por tabla.
* **F3:** fuentes de las *spines* (*training* frente a *inference*) y de las tablas de características, *point-in-time correctness* (ventanas con límite -1 ms, etiquetas filtradas por su disponibilidad), constantes de ventana, nulos de las características sin historial, claves primarias con `TIMESERIES`, nombres únicos de *constraints*, comentarios de tabla y columna, características en `features.py` con *tests*.
* **F4:** orquestación del barrido de hiperparámetros (una ejecución anidada por configuración en un único *notebook*, ver «Orquestación» en `code/docs/databricks-reference.md`), hiperparámetros como parámetros de MLflow, artefactos en el volumen de Unity Catalog, umbral óptimo elegido en validación y fijado en el modelo, métrica de selección (AUC-PR), firma y ejemplo de entrada con las columnas que lee el modelo, alias `candidate`, ruta del experimento, equidad por grupo de clientes.
* **F5:** evaluación única en prueba del candidato y comparación con el `champion` solo en los datos con los que no se entrenó; regla de promoción con AUC-PR mínima, también en el arranque en frío; reentrenamiento con todos los datos antes de desplegar; alias solo para el despliegue (`candidate`, `champion`) y estados en etiquetas (`promotion_status`); reasignación de `champion` como único punto de confirmación y reejecución segura; tabla de referencia con el esquema de la inferencia; equidad en prueba; linaje (versión del conjunto de entrenamiento y horizonte de etiquetas); modelo y volúmenes como recursos del *bundle*; *job* de reentrenamiento programado.
* **F6:** `LEFT ANTI JOIN` idempotente, `MERGE`, propagación por `label_available_at`, entrega de datos del ciclo con el *job* del generador (parámetro `hours`), configuración del monitor, *query* de alerta (`drift_type`, `granularity`, `slice_key IS NULL`, versión del `champion`), *delayed feedback*, cadencias, *polling* con *timeout*; servicio en tiempo real: paridad de decisiones con el modelo de Spark antes de publicar, versión que sirve el *endpoint*, reejecución sin efectos y borrado del *endpoint*.
* **Utilidades (fases 4-6):** responsabilidad única por utils; operaciones Spark en ámbito global; configuración vs lógica; *docstrings* según «*Docstrings*» de `code/docs/coding-standards.md`; importabilidad sin Spark; dependencias circulares; constantes de visualización centralizadas.

## Criterio adicional: adecuación a la plataforma

* ¿Se usan APIs vigentes (no deprecadas) de Databricks, MLflow y Spark?
* ¿Todo lo que usa el código está disponible en nuestra edición y respeta sus límites? Cita `code/docs/databricks-reference.md` (URL y fecha).
* ¿Se siguen las buenas prácticas oficiales (*pipelines* declarativos, Auto Loader, Unity Catalog, *jobs*, *feature engineering*, registro de modelos, monitorización)?
* Lo no verificable en documentación se marca «pendiente de verificación en el *workspace*».

## Dos pasadas (obligatorio)

1. **Guiada:** esta lista.
2. **Abierta:** ignora la lista. «¿Qué haría que rechazara este PR en una empresa?» Lista todo aunque no encaje en categorías. Los hallazgos de la pasada abierta que se repitan se proponen como regla nueva en `code/docs/coding-standards.md`.

## Formato del informe (por fichero)

* 🔴 Errores críticos (fragmento exacto + corrección con código)
* 🟡 Mejoras importantes (problema, por qué, alternativa)
* 🟠 Arquitectura y estructura
* 🟢 Estilo y convenciones (comentarios: línea exacta y sustitución propuesta)
* ✅ Aspectos correctos

Resumen ejecutivo final: errores críticos, problemas de arquitectura, inconsistencias entre ficheros, decisión metodológica más arriesgada, refactorizaciones priorizadas, impacto en otras fases.

## Instrucciones finales

* Cita inconsistencias con ambos ficheros y líneas.
* Sé específico: nunca «mejorar los comentarios».
* Reconoce las decisiones deliberadas (*training-serving split*, `handleInvalid="error"` en el `VectorAssembler`, *batch* para *rolling windows*) pero verifica su implementación y documentación.
* Antipatrones PySpark: `.count()` en camino crítico, `.toPandas()` sin límite, `collect()` grande, `repartition()` sin justificación.
* Valor fijado en el código y repetido en varios ficheros = problema DRY.
