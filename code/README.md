# Desarrollo y Despliegue de Soluciones Big Data

Este repositorio contiene la implementación de referencia para el diseño, desarrollo y despliegue de una arquitectura de datos moderna y escalable, orientada a la **detección de fraude en tarjetas de crédito**.

El proyecto está diseñado para ejecutarse en el ecosistema de **Databricks** (compatible con Free Edition y Premium) y aplica las mejores prácticas de ingeniería de datos y aprendizaje automático a lo largo de todo el ciclo de vida del dato.

---

## Fases del proyecto

El desarrollo de esta solución se divide en las cuatro etapas clave de un proyecto *big data* real:

* **Fase 1: Alcance y viabilidad:** Definición del caso de uso, cálculo del retorno de inversión y justificación de la arquitectura.
* **Fase 2: Preparación y gestión de datos:** Ingesta, limpieza, enriquecimiento y creación del *feature store* utilizando programación declarativa con Lakeflow Spark Declarative Pipelines y la arquitectura *medallion*. [Ver detalles del *pipeline* aquí](./src/medallion_pipeline/README.md).
* **Fase 3: Modelado y experimentación:** Entrenamiento de modelos de aprendizaje automático con Spark MLlib, seguimiento de métricas y gestión del ciclo de vida del modelo mediante MLflow.
* **Fase 4: Despliegue y monitorización:** Puesta en producción del modelo con el patrón *champion-challenger*, inferencia por lotes sobre las transacciones válidas de `gold_transaction_spine_inference`, a cuyas predicciones se añaden las etiquetas cuando llegan, inferencia en tiempo real con un *endpoint* de Model Serving y monitorización de la degradación (*data drift* y *concept drift*) mediante el *data profiling* de Databricks.

---

## Estructura general del repositorio

```text
├── .vscode/  # Configuraciones del entorno visual
├── notebooks/  # *Notebooks* interactivos para análisis, modelado y despliegue
├── resources/  # Recursos del *bundle*: *pipeline*, *jobs*, volúmenes, modelos registrados y alerta
├── src/  # Código fuente principal del proyecto
│   ├── data_generator/  # Generador de datos que simula el sistema de origen
│   ├── fraud_model/  # Partición, preprocesado, evaluación, promoción y versión en tiempo real del modelo, y columnas monitorizadas
│   └── medallion_pipeline/  # Pipeline de carga, extracción y transformación
├── tests/  # Tests del código que no necesita Spark
├── docs/  # Reglas del código, contrato de datos y referencia de Databricks
├── .gitignore  # Reglas de exclusión para el gestor de control de versiones
├── databricks.yml  # Configuración del Declarative Automation Bundle
├── LICENSE  # Información sobre la licencia del repositorio
├── pyproject.toml  # Configuración y dependencias
└── README.md  # Esta documentación principal
```

---

## Requisitos previos y configuración inicial

### 1. Espacio de trabajo

* Disponer de una cuenta activa en **Databricks**.

### 2. Clonar el repositorio

1. En la barra lateral izquierda de Databricks, pulsa en `Workspace`.
2. Navega hasta tu carpeta de trabajo (`Home` o `Shared`).
3. Pulsa `New` &rarr; `More` &rarr; `Git Folder`.
4. Pega la dirección de este repositorio y pulsa `Create Git folder`.

### 3. Preparar Unity Catalog y desplegar el *bundle*

1. Ve a `Catalog` en la barra lateral, selecciona el catálogo `workspace` y crea el esquema del *target* que vayas a desplegar: `credit_card_fraud` para `dev` y `prod` para `prod`. El *bundle* no declara el esquema, así que debe existir antes del despliegue.
2. Despliega el *bundle* (`code/databricks.yml`) desde el panel **Deployments** de la carpeta Git o, con la CLI de Databricks autenticada, desde `code/` con `databricks bundle deploy`. Además del *pipeline* y los *jobs*, el despliegue crea los volúmenes `landing_zone` y `ml_artifacts` y los modelos registrados `fraud_classifier` y `fraud_classifier_realtime`, que en el *target* `dev` llevan el prefijo `dev_<usuario>_`.
3. Si los volúmenes ya existían en el esquema porque se crearon a mano, vincúlalos con la CLI antes del primer despliegue, para que el *bundle* los gestione sin intentar crearlos de nuevo:

   ```bash
   databricks bundle deployment bind landing_zone workspace.credit_card_fraud.landing_zone
   databricks bundle deployment bind ml_artifacts workspace.credit_card_fraud.ml_artifacts
   ```

4. Escribe los datos en el volumen `landing_zone` con el generador de datos (`code/src/data_generator/README.md`), que simula el sistema de origen y cumple `code/docs/data-contract.md`.

Los volúmenes y los modelos están protegidos con `lifecycle.prevent_destroy`: `databricks bundle destroy` falla en lugar de borrar los datos de origen, los artefactos de los experimentos o las versiones de los modelos.

### 4. Entrenar y promover el modelo

El *job* `model_retraining` (`code/resources/model_retraining.job.yml`) encadena la generación del conjunto de entrenamiento, la búsqueda de hiperparámetros, la evaluación y promoción del candidato y el servicio del `champion` en tiempo real, y les pasa el catálogo, el esquema y los nombres de los modelos de cada *target*. En `prod` se ejecuta cada trimestre y, además, cuando el ciclo diario detecta que el `champion` se ha degradado; en `dev` su programación queda en pausa y se lanza a mano, después de que el *pipeline* haya actualizado las tablas de oro:

```bash
databricks bundle run model_retraining
```

### 5. Puntuar las transacciones nuevas

`code/notebooks/07_Batch_Inference.ipynb` puntúa con el modelo `champion` las transacciones válidas que aún no tienen predicción y añade a `gold_fraud_predictions_inference` las etiquetas que hayan llegado. Recibe los mismos parámetros que el *job* `model_retraining` (`catalog`, `schema` y `model_name`, el nombre completo del modelo que despliega el *bundle*, `dev_<usuario>_fraud_classifier` en `dev`) y se ejecuta después de cada actualización del *pipeline*.

### 6. Monitorizar el modelo

`code/notebooks/08_Model_Monitoring.ipynb`, con los mismos parámetros, mide la calidad del `champion` con las transacciones cuya etiqueta ya es definitiva, decide si se ha degradado y, en ese caso, si hay un mes nuevo de etiquetas definitivas desde la última versión entrenada para reentrenarlo. También crea o actualiza el perfil de inferencia de `gold_fraud_predictions_inference`, con `gold_fraud_predictions_reference` como referencia, y lo refresca. Se ejecuta después de cada inferencia por lotes. El perfil crea su propio *dashboard* de deriva y calidad en la carpeta `data_profiling/` del usuario.

### 7. Ejecutar el ciclo diario

El *job* `scoring_cycle` (`code/resources/scoring_cycle.job.yml`) encadena lo que ocurre cada día en producción: lanza el *job* `data_generator` para entregar las horas nuevas (`hours`, variable del *bundle*, 24 por defecto), actualiza el *pipeline*, ejecuta la inferencia por lotes y la monitorización y evalúa la alerta `score_drift` (`code/resources/score_drift.alert.yml`), que avisa por correo si la distribución de la probabilidad de fraude se aleja de la de referencia (PSI mayor que 0,25). Si la monitorización decide reentrenar, lanza el *job* `model_retraining` y espera a que termine. En `prod` se ejecuta cada día; en `dev` su programación queda en pausa y se lanza a mano, por ejemplo con más horas para avanzar el tiempo simulado un mes:

```bash
databricks bundle run scoring_cycle --params hours=720
```

### 8. Consultar el modelo en tiempo real

`code/notebooks/09_Realtime_Serving.ipynb`, la última tarea del *job* `model_retraining`, exporta el `champion` a un modelo de Python equivalente, comprueba que los dos predicen lo mismo y lo despliega en un *endpoint* con el nombre del modelo (`dev_<usuario>_fraud_classifier_realtime` en `dev`). También se ejecuta a mano, con los parámetros `catalog`, `schema`, `model_name` y `realtime_model_name`.

El *endpoint* no pertenece al *bundle*, así que `databricks bundle destroy` no lo borra: para borrarlo, ejecuta el *notebook* con el parámetro `endpoint_action` en `delete`. El siguiente reentrenamiento lo vuelve a crear.

## Comprobaciones antes de cada *commit*

Con Python 3.12 y las dependencias de desarrollo instaladas (grupo `dev` de `pyproject.toml`; por ejemplo, `pip install --group dev` con pip 25.1 o posterior), ejecuta desde `code/`:

```bash
ruff format .
ruff check .
pytest
```

## Licencia

Este repositorio se comparte con fines educativos y de referencia. Eres libre de usar, adaptar y escalar el código como plantilla base para tus propios proyectos.
