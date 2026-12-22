# Modelo de fraude

Funciones del modelo que comparten los *notebooks* de generación del conjunto de entrenamiento, búsqueda de hiperparámetros, promoción del modelo, inferencia por lotes, monitorización y servicio en tiempo real. No leen ni escriben datos ni tienen efectos al importarse: reciben `DataFrame` y devuelven `DataFrame`, etapas de Spark ML, métricas, figuras o informes, así que lo que no necesita Spark se prueba en `code/tests/test_fraud_model.py`.

## Estructura

```text
fraud_model/
├── columns.py  # Nombres de las columnas que el modelo y su evaluación leen y escriben
├── feature_lookups.py  # Cruce *point-in-time* de las tablas de características con una *spine*
├── splits.py  # Etiqueta, partición temporal y pesos de clase
├── preprocessing.py  # Características del modelo y etapas del preprocesado
├── training.py  # Pipeline del modelo, sus hiperparámetros y los ejemplos que se registran con él
├── evaluation.py  # Métricas, umbral de decisión, nombres de las características e informes
├── fairness.py  # Métricas de equidad por grupo de clientes
├── figures.py  # Figuras de diagnóstico
├── promotion.py  # Regla que decide si el reentrenamiento del `candidate` pasa a `champion`
├── inference.py  # Transacciones que puntúa la inferencia por lotes y etiquetas que les añade después
├── registry.py  # Etiquetas obligatorias de una versión y carpeta temporal para guardar o cargar el modelo
├── monitoring.py  # Columnas monitorizadas, ventana con etiquetas definitivas y reglas de degradación y de reentrenamiento
├── realtime_export.py  # Parámetros del `champion` para el modelo en tiempo real y comparación de los dos
├── realtime_scoring.py  # Puntuación con esos parámetros, sin Spark
├── realtime_model.py  # Modelo de MLflow que carga el *endpoint*
└── realtime_endpoint.py  # Versión que sirve el *endpoint* y formato de las peticiones
```

## Partición temporal

Una transacción solo tiene su etiqueta definitiva `LABEL_MATURITY` después de ocurrir (`code/src/medallion_pipeline/settings.py`): hasta entonces, una legítima puede seguir sin etiqueta mientras que un fraude ya puede tenerla, así que las transacciones recientes inflarían la tasa de fraude. Por eso `split_boundaries` parte del último `label_available_at` de los datos, retrocede `LABEL_MATURITY` hasta medianoche y, desde ese corte hacia atrás, toma la prueba y la validación (`TEST_WINDOW_MONTHS` y `VALIDATION_WINDOW_MONTHS`); el entrenamiento es todo lo anterior. Con la carga inicial de dos años, el reparto queda en torno al 70 %, 15 % y 15 %.

`split_by_time` aplica esas fronteras como intervalos semiabiertos, así que cada transacción cae en una sola partición.

## Promoción

El modelo registrado tiene dos alias: `candidate`, la mejor configuración de la última búsqueda de hiperparámetros reajustada con entrenamiento y validación, y `champion`, el que usa la inferencia por lotes. `decide_promotion` decide, a partir de la AUC-PR del candidato en la partición de prueba, si se despliega: si es así, se reentrena con todos los datos y ese reentrenamiento pasa a ser `champion`.

* Por debajo de `MIN_TEST_AUC_PR` nunca se promueve, tampoco si aún no hay `champion`.
* Si hay `champion`, el candidato tiene que superarlo en más de `MIN_AUC_PR_IMPROVEMENT`, comparando los dos con las transacciones de prueba con las que el `champion` no se entrenó (`comparison_start`).
* Si el `champion` se entrenó con toda la partición de prueba del candidato, no queda nada que comparar: el candidato no aporta datos más recientes y no se promueve.
* Si en esas transacciones hay menos de `MIN_COMPARISON_FRAUDS` fraudes (`has_enough_frauds`), la comparación no es fiable y solo decide el mínimo.

## Transacciones puntuadas

La monitorización compara las predicciones de las transacciones nuevas con una tabla de referencia, y las dos tablas deben tener el mismo esquema. `build_monitored_predictions` lo define una sola vez (`MONITORED_COLUMNS`): identificadores, entradas del modelo, grupos de equidad, probabilidad y predicción de fraude, etiqueta (nula hasta que llega), versión del modelo y momento de la puntuación. La predicción y la etiqueta son booleanas, como la etiqueta del contrato de datos.

La inferencia por lotes solo puntúa las transacciones válidas posteriores al corte por madurez del `champion`, las que no forman parte de su entrenamiento, y que todavía no tienen predicción (`select_transactions_to_score`). La etiqueta se añade después, cuando llega, a partir de una fila por transacción (`select_labels`).

## Monitorización

La calidad del `champion` en producción se mide con las transacciones cuya etiqueta ya es definitiva: el último mes (`MONITORING_WINDOW_MONTHS`) antes del corte por madurez de las etiquetas que han llegado (`monitoring_window`). Con las etiquetas que llegan antes, casi todas de fraude, las métricas saldrían sesgadas. `decide_degradation` aplica la misma regla que la promoción exige a todo `champion`: se ha degradado si su AUC-PR queda por debajo de `MIN_TEST_AUC_PR`, y solo se juzga con al menos `MIN_MONITORING_FRAUDS` fraudes confirmados.

Un `champion` degradado solo lanza el reentrenamiento cuando el horizonte de las etiquetas ha avanzado `MIN_RETRAINING_INTERVAL_MONTHS` desde el de la versión más reciente (`decide_retraining`): así cada reentrenamiento aprende de etiquetas definitivas nuevas, y un `champion` que sigue degradado porque ningún candidato lo supera no reentrena en cada ciclo con casi los mismos datos.

`wait_until` consulta una operación, como el refresco del perfil, hasta que termina o se agota su tiempo máximo.

## Tiempo real

El *endpoint* de Model Serving no puede ejecutar Spark ML, así que sirve una versión del `champion` en Python. `export_params` reduce las etapas ajustadas a un peso por característica numérica y por categoría, los valores imputados y el umbral, y `score_transactions` los aplica con NumPy y pandas.

`realtime_scoring.py` repite las características derivadas y el tratamiento de los nulos de `preprocessing.py`: un cambio en uno obliga a cambiar el otro. `compare_predictions` lo comprueba con transacciones reales y con casos límite (`build_edge_cases`), y el modelo solo se registra si toma las mismas decisiones y sus probabilidades difieren menos de `REALTIME_PARITY_TOLERANCE`.

`realtime_model.py`, `realtime_scoring.py` y `columns.py` viajan dentro del modelo, así que no pueden importar PySpark ni otros módulos del proyecto.

## Uso desde los *notebooks*

Los módulos se importan por su nombre (`from splits import split_by_time`), con `code/src/fraud_model/` y `code/src/medallion_pipeline/` en `sys.path`, igual que el *pipeline* importa los suyos. Dependencias: PySpark, NumPy, pandas, `python-dateutil` y `scikit-learn`; además, `matplotlib` para `figures.py`, Fairlearn para `fairness.py` y `databricks-feature-engineering` para `feature_lookups.py`. El entorno *serverless* 6 incluye `scikit-learn` 1.7.2 (`code/docs/databricks-reference.md`, «Versiones del entorno *serverless*»), y la ejecución de `code/notebooks/05_MLflow_Experimentation.ipynb` en el *workspace* comprobó que también incluye los demás salvo Fairlearn y `databricks-feature-engineering`, que instalan con la versión fijada los *notebooks* que los usan (0.15.0 y 0.16.1). `realtime_model.py` necesita el paquete `mlflow` completo, que instala `code/notebooks/09_Realtime_Serving.ipynb`.
