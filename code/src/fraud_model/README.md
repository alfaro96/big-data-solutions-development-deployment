# Modelo de fraude

Funciones del modelo que comparten los *notebooks* de entrenamiento, evaluación y producción. No leen ni escriben datos ni tienen efectos al importarse: reciben `DataFrame` y devuelven `DataFrame`, etapas de Spark ML, métricas o figuras, así que lo que no necesita Spark se prueba en `code/tests/test_fraud_model.py`.

## Estructura

```text
fraud_model/
├── columns.py  # Nombres de las columnas que el modelo lee y escribe
├── splits.py  # Etiqueta, partición temporal y pesos de clase
├── preprocessing.py  # Características del modelo y etapas del preprocesado
├── training.py  # Pipeline del modelo: preprocesado y clasificador
├── evaluation.py  # Métricas, umbral de decisión y nombres de las características
├── fairness.py  # Métricas de equidad por grupo de clientes
├── figures.py  # Figuras de diagnóstico
└── promotion.py  # Regla de promoción del `candidate` a `champion`
```

## Partición temporal

Una transacción solo tiene su etiqueta definitiva `LABEL_MATURITY` después de ocurrir (`code/src/medallion_pipeline/settings.py`): hasta entonces, una legítima puede seguir sin etiqueta mientras que un fraude ya puede tenerla, así que las transacciones recientes inflarían la tasa de fraude. Por eso `split_boundaries` parte del último `label_available_at` de los datos, retrocede `LABEL_MATURITY` hasta medianoche y, desde ese corte hacia atrás, toma la prueba y la validación (`TEST_WINDOW_MONTHS` y `VALIDATION_WINDOW_MONTHS`); el entrenamiento es todo lo anterior. Con la carga inicial de dos años, el reparto queda en torno al 70 %, 15 % y 15 %.

`split_by_time` aplica esas fronteras como intervalos semiabiertos, así que cada transacción cae en una sola partición.

## Promoción

El modelo registrado tiene dos alias: `candidate`, el mejor de la última búsqueda de hiperparámetros, y `champion`, el que usa la inferencia por lotes. `decide_promotion` decide si el candidato pasa a ser `champion` a partir de su AUC-PR en la partición de prueba:

* Por debajo de `MIN_TEST_AUC_PR` nunca se promueve, tampoco si aún no hay `champion`.
* Si hay `champion`, el candidato tiene que superarlo en más de `MIN_AUC_PR_IMPROVEMENT`, comparando los dos con las transacciones de prueba con las que el `champion` no se entrenó (`comparison_start`).
* Si en esas transacciones hay menos de `MIN_COMPARISON_FRAUDS` fraudes, la comparación no es fiable y solo decide el mínimo.

## Uso desde los *notebooks*

Los módulos se importan por su nombre (`from splits import split_by_time`), con `code/src/fraud_model/` y `code/src/medallion_pipeline/` en `sys.path`, igual que el *pipeline* importa los suyos. Dependencias: PySpark, NumPy, pandas y `python-dateutil`; además, `matplotlib` y `scikit-learn` para `figures.py`, y Fairlearn y `scikit-learn` para `fairness.py`. El entorno *serverless* 6 incluye `scikit-learn` 1.7.2 (`code/docs/databricks-reference.md`, «Versiones del entorno *serverless*»), y la ejecución de `code/notebooks/05_MLflow_Experimentation.ipynb` en el *workspace* comprobó que también incluye los demás salvo Fairlearn, que ese *notebook* instala con la versión fijada (0.15.0).
