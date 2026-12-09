# Revisión de la fase 1: estructura de carpetas, README, configuración y dependencias

* Fecha de la revisión: 2026-12-09.
* Base revisada: último *commit* que toca `code/` (`29b2e4e`, «refactor: move existing project into code/»). Revisión de solo lectura: no se ha modificado nada en `code/`.
* Alcance: `code/README.md`, `code/.gitignore`, `code/pyproject.toml`, `code/requirements.txt`, `code/LICENSE`, `code/databricks.yml`, `code/resources/credit_card_fraud_etl.pipeline.yml`, `code/resources/Credit Card Fraud Monitoring.lvdash.json` (solo estructura y rutas), `code/src/medallion_pipeline/README.md`, la estructura de carpetas, la instalación de dependencias en los *notebooks* (celdas `%pip` y metadatos `environmentMetadata` de los `.ipynb`) y la visibilidad para los estudiantes.
* Referencia de plataforma: `code/docs/databricks-reference.md`, última verificación 2026-11-03 (hace 36 días). Las citas de este informe remiten a sus entradas con URL y fecha.
* Herramientas: `ruff` no está instalado en esta máquina, así que no se ha ejecutado el *linter*; el recuento de líneas de más de 100 caracteres se ha hecho con `awk`. No se ha ejecutado `databricks bundle validate` (requiere el *workspace*).

## 0. Estado de la referencia para esta fase

La referencia cubre *bundles*, *pipelines* declarativos, versiones del entorno *serverless* (hasta la 6), Feature Engineering y MLflow. No cubre, o puede haber cambiado desde el 2026-11-03, lo siguiente; antes de aplicar la rama de dependencias (sección 5) conviene ejecutar `/research-databricks` sobre estos puntos:

1. Última versión de MLflow publicada y si hay una versión 7 del entorno *serverless* posterior al 2026-11-03 (la referencia registra la 6, con `mlflow-skinny` 3.12.0). **Pendiente de verificar.**
2. Correspondencia entre versión del entorno *serverless* y versión de `databricks-connect` para desarrollo local: la referencia solo registra «versión 6 → Databricks Connect 19». No registra la de la versión 5 ni la versión de Python mínima de Connect 19. **Pendiente de verificar.**
3. Estado del paquete `databricks-dlt` y cómo obtener `pyspark.pipelines` en local (Databricks Connect o PySpark). La referencia solo dice que el módulo `dlt` ha sido sustituido por `pyspark.pipelines`. **Pendiente de verificar.**
4. Campos del recurso `pipeline` de *bundles*: `root_path`, `environment.dependencies` en *pipelines* *serverless*, `configuration`, y si `root_path` se añade a `sys.path` (lo necesita `from rules import get_rules`). **Pendiente de verificar.**
5. Campos de los recursos `job` (entornos *serverless* con `environment_version`), `dashboard` y `alert`, y si el formato `.dbalert.json` de `code/alerts/` encaja con el recurso `alert` (ya figura en «Preguntas abiertas»). **Pendiente de verificar.**
6. Cómo consume un *notebook* *serverless* las dependencias de `pyproject.toml` en una carpeta Git (la referencia solo afirma que «el entorno se gestiona con `pyproject.toml`») y si admite rutas relativas en `environmentMetadata.dependencies`. **Pendiente de verificar.**
7. Si `%pip` en Databricks pasa la línea por un intérprete de órdenes (afecta al hallazgo N-1). **Pendiente de verificar en el *workspace*.**
8. Si `mlflow-skinny` del entorno *serverless* incluye el *flavour* `mlflow.spark` que usan los *notebooks* 07-09. El profesor comprobó que el registro funciona (entrada «MLflow y registro de modelos en UC», 2026-10-27), lo que lo sugiere, pero no está documentado. **Pendiente de verificar.**
9. Si se puede desplegar un *bundle* sin `workspace.host` desde el propio *workspace* y si existen *service principals* en Free Edition (este último ya figura en «Preguntas abiertas»). **Pendiente de verificar.**

## 1. Revisión por fichero

### `code/databricks.yml`

#### 🔴 Errores críticos

**D-1. Datos personales e identificadores del *workspace* visibles para los estudiantes.** Líneas 27 y 34 (`host` con la URL del *workspace* del profesor), 35-36 (`root_path` en la carpeta personal del profesor, que incluye su correo) y 41 (`user_name` con el correo del profesor). Incumple «sin rutas personales» del `CLAUDE.md` y ya está registrado en la referencia («Discrepancias»: «Datos personales en `code/databricks.yml`»). Además, el modo `production` comprueba que las rutas no dependan de un usuario cuando no hay *service principal* (https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes, consultada el 2026-11-03). Corrección propuesta:

```yaml
targets:
  dev:
    mode: development
    default: true
    variables:
      catalog: workspace
      schema: credit_card_fraud
  prod:
    mode: production
    workspace:
      # Fixed path so that only one production copy of the bundle exists.
      root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${bundle.target}
    variables:
      catalog: workspace
      schema: credit_card_fraud_prod
    run_as:
      user_name: ${workspace.current_user.userName}
    permissions:
      - user_name: ${workspace.current_user.userName}
        level: CAN_MANAGE
```

El *host* se toma del perfil de la CLI o del *workspace* desde el que se despliega; que funcione sin `host` desde la interfaz del *workspace* está **pendiente de verificar** (punto 9 de la sección 0). El *host* no es una credencial, así que no hay nada que rotar, pero el correo seguirá en el historial de Git (los estudiantes no lo ven).

**D-2. El esquema del *bundle* no coincide con el que usa todo el código.** Línea 30 (`schema: ${workspace.current_user.short_name}`) y línea 39 (`schema: prod`). El *pipeline* escribe con nombres no cualificados (`code/src/medallion_pipeline/transformations/03_gold_customer_profile.py:71`, `03_gold_customer_aggregations.py:45-51`, `03_gold_fraud_spine.py:24-29`, `02_silver_transformation.py:35,162,242`), que se resuelven en el esquema del *pipeline* (`credit_card_fraud_etl.pipeline.yml:8`), mientras que el resto del proyecto tiene fijado `credit_card_fraud`: `01_bronze_ingestion.py:30` (`/Volumes/workspace/credit_card_fraud`), `notebooks/07_Utils.py:42-43`, `04_Feature_Store_Registration.ipynb` (líneas 120-121 del JSON), `05_Training_Dataset_Generation.ipynb` (129-130), `06_MLlib_Seminar.ipynb` (118-119), los 23 *datasets* del *dashboard* y las dos alertas. Resultado: con `databricks bundle deploy` (*target* `dev` por defecto) las tablas acabarían en `workspace.<usuario>` y los *notebooks* leerían `workspace.credit_card_fraud`, que no existe o está desactualizado. Corrección inmediata: `schema: credit_card_fraud` en `dev` (fragmento de D-1). Corrección de fondo: rama `refactor/centralize-config` (sección 5), pasando catálogo, esquema y ruta del volumen al *pipeline* con `configuration` y a los *jobs* como parámetros.

#### 🟡 Mejoras importantes

**D-3. *Target* `prod` no funcional y sin `run_as`.** Problema: aunque se corrija D-1, el *target* `prod` despliega el *pipeline* en otro esquema mientras los *notebooks* siguen fijados a `credit_card_fraud`, así que «prod» no es un entorno real; tampoco define `run_as`, que el modo `production` pide cuando no hay *service principal* (https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes, 2026-11-03). Por qué importa: el vídeo S2-V4 (*deploy code*, `slides/docs/traceability.md` línea 10) usa este fichero como ejemplo de separación de entornos; Free Edition solo permite separarlos por catálogo o esquema dentro de un único *workspace* (referencia, «MLOps: flujo recomendado», inferencia a partir de FE-lim). Alternativas: (a) mantener `dev` y `prod` como esquemas distintos, con `run_as` y la configuración parametrizada (requiere D-2 de fondo); (b) dejar solo `dev` hasta centralizar la configuración (YAGNI). **Decisión del profesor**; recomiendo (a) porque es lo que se enseña en S2-V4, pero solo cuando exista `refactor/centralize-config`. Recordar el límite de un *pipeline* activo por tipo en Free Edition (FE-lim, actualizada el 2026-10-18): los *pipelines* de `dev` y `prod` no pueden estar activos a la vez.

#### 🟠 Arquitectura y estructura

**D-4. El *bundle* solo declara el *pipeline*.** El README (línea 16) describe inferencia cada dos horas, alertas y monitorización, y los criterios de la fase hablan de cuatro *jobs* con sus cadencias, pero no hay ningún recurso `job`, `dashboard`, `alert`, `quality_monitor`, `schema` ni `volume`: los *jobs* existen solo en la interfaz del *workspace* y no son reproducibles. Los *bundles* admiten todos esos tipos (referencia, «Bundles», https://docs.databricks.com/aws/en/dev-tools/bundles/resources, actualizada el 2026-10-28). El *dashboard* está en `resources/` pero no se despliega, porque `include` (líneas 7-9) solo recoge `*.yml`. Propuesta: `resources/credit_card_fraud_jobs.job.yml` (o un fichero por *job*), `resources/credit_card_fraud_monitoring.dashboard.yml` que apunte al `.lvdash.json`, recursos `schema` y `volume` que sustituyan los pasos manuales del README (líneas 57-60), y recursos `alert` para `code/alerts/`. Los campos exactos de `dashboard`, `alert` y de los entornos de `job` están **pendientes de verificar** (sección 0, punto 5). Las cadencias se revisan en la fase 7.

**D-5. `include: resources/*/*.yml` (línea 9) no tiene uso:** no hay subcarpetas en `resources/`. Eliminar (YAGNI).

#### 🟢 Estilo y convenciones (comentarios)

* Líneas 1-2: nombre y URL antiguos. Sustituir por: `# Declarative Automation Bundle for the credit card fraud project.` y `# Docs: https://docs.databricks.com/aws/en/dev-tools/bundles/`.
* Línea 11 (`# Variable declarations. These variables are assigned in the dev/prod targets below.`): redundante con la estructura. Eliminar y documentar cada variable en su `description`: `description: Unity Catalog catalog that holds the project schema.` y `description: Schema for every table, volume and model of the project.`
* Líneas 20-23: comentario de plantilla. Sustituir por una línea: `# Development mode prefixes resources with "[dev <user>]" and pauses schedules.`
* Línea 35: desaparece con D-1; el porqué queda en el comentario del fragmento propuesto.

#### ✅ Aspectos correctos

* Uso de `mode: development` y `mode: production`, como recomienda la documentación (https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes, 2026-11-03).
* Catálogo y esquema como variables del *bundle*, aunque no se propaguen al código (D-2).
* `uuid` del *bundle* presente.

### `code/resources/credit_card_fraud_etl.pipeline.yml`

#### 🔴 Errores críticos

**P-1. Rutas a una carpeta inexistente.** Líneas 10 y 14 apuntan a `../src/credit_card_fraud_etl`, pero el código está en `src/medallion_pipeline/` (ya registrado en «Discrepancias»: «Rutas del pipeline en el bundle»). El *bundle* no puede desplegar el *pipeline*. Corrección:

```yaml
      root_path: ../src/medallion_pipeline

      libraries:
        - glob:
            include: ../src/medallion_pipeline/transformations/**
```

`02_silver_transformation.py:20` hace `from rules import get_rules`, que solo funciona si `root_path` se añade a `sys.path`: **pendiente de verificar** (sección 0, punto 4) con `databricks bundle validate` y una ejecución en el *workspace*.

#### 🟡 Mejoras importantes

**P-2. `environment.dependencies: --editable ${workspace.file_path}` (líneas 16-20) instala un paquete roto y no necesario.** El *pipeline* solo importa `pyspark` y el paquete local `rules`; la instalación editable construye el `pyproject.toml`, que declara `packages = ["src"]` y un *script* `credit_card_fraud.main:main` inexistente (ver PY-3). Por qué importa: añade tiempo de arranque y un punto de fallo sin aportar nada. Alternativa: eliminar el bloque `environment`; recuperarlo solo si las utilidades pasan a ser un paquete real (rama de la fase 2).

**P-3. Sin `configuration`: la ruta del volumen está fijada en el código.** `01_bronze_ingestion.py:30-31` construye `/Volumes/workspace/credit_card_fraud/landing_zone` a mano. Alternativa (se aplica en la fase 3, se anota aquí por ser configuración):

```yaml
      configuration:
        landing_zone_path: /Volumes/${var.catalog}/${var.schema}/landing_zone
```

y en el código, `spark.conf.get("landing_zone_path")`. El campo `configuration` no está en la referencia: **pendiente de verificar**.

#### 🟠 Arquitectura y estructura

**P-4. Un concepto, tres nombres.** Recurso y *pipeline* `credit_card_fraud_etl` (líneas 5-6), carpeta `src/medallion_pipeline/` y README «Pipeline Medallion». La regla «un mismo concepto tiene el mismo nombre» pide alinearlos. Propuesta: clave y nombre `medallion_pipeline` (el `development` *mode* ya añade el prefijo `[dev <usuario>]`) y fichero `resources/medallion_pipeline.pipeline.yml`. Afecta a S2-V6 (`slides/docs/traceability.md` línea 12).

#### 🟢 Estilo y convenciones (comentarios)

* Línea 1 (`# The main pipeline for credit_card_fraud`): no dice nada que no diga el nombre. Sustituir por `# Medallion pipeline (bronze, silver, gold) that feeds the feature tables.`
* Líneas 18-19: desaparecen con P-2.

#### ✅ Aspectos correctos

* `serverless: true`, coherente con Free Edition (solo *serverless*; FE-lim, 2026-10-18).
* Catálogo y esquema tomados de las variables del *bundle* (`${var.catalog}`, `${var.schema}`).
* Modo *triggered* por defecto (sin `continuous: true`), que es lo recomendado cuando un *job* orquesta el *pipeline* (referencia, «Pipelines declarativos», https://docs.databricks.com/aws/en/ldp/pipeline-mode, 2026-11-03).

### `code/pyproject.toml`

#### 🔴 Errores críticos

**PY-1. Correo personal como nombre de autor.** Línea 4: `authors` con el correo del profesor en el campo `name`. Visible para los estudiantes y, además, mal formado (el correo va en `email`, no en `name`). Corrección: eliminar `authors` (es opcional en los metadatos del proyecto y la autoría ya figura en `LICENSE`), o usar un nombre neutro. **Decisión del profesor.**

#### 🟡 Mejoras importantes

**PY-2. Dependencias de desarrollo obsoletas o desalineadas con *serverless*.**

* Línea 19, `databricks-connect>=15.4,<15.5`: corresponde a una generación muy anterior a la del entorno *serverless* actual (versión 6 → Databricks Connect 19; referencia, «Versiones del entorno serverless», https://docs.databricks.com/aws/en/release-notes/serverless/environment-version/six, actualizada el 2026-10-23). Si se adopta la versión 6, fijar `databricks-connect>=19,<20`; la versión exacta compatible y la de la versión 5 están **pendientes de verificar** (sección 0, punto 2).
* Línea 18, `databricks-dlt`: el código usa `pyspark.pipelines` (`01_bronze_ingestion.py:20` y los demás `transformations/*.py`), no `dlt`, que está sustituido (referencia, «Lakeflow Spark Declarative Pipelines», https://docs.databricks.com/aws/en/ldp/developer/python-ref, 2026-10-25). Eliminar. Cómo tener `pyspark.pipelines` en local: **pendiente de verificar** (sección 0, punto 3).
* Línea 5, `requires-python = ">=3.10,<3.13"`: la versión 6 usa Python 3.12.3 (misma fuente). Propuesta: `requires-python = ">=3.12,<3.13"` para que el entorno local reproduzca el remoto.
* Sin versiones en `pytest`, `ruff` ni `ipykernel` (líneas 16-20): en un proyecto de referencia, fijar al menos cotas inferiores verificadas o usar un fichero de bloqueo (`uv.lock`) si se adopta `uv` (el formato `[dependency-groups]` ya lo sugiere). **Decisión del profesor.**

**PY-3. Empaquetado roto.** Líneas 23-24: `main = "credit_card_fraud.main:main"` apunta a un módulo que no existe; líneas 30-31: `packages = ["src"]` empaqueta `src/` como paquete llamado `src`, que contiene ficheros con prefijo numérico no importables (`01_bronze_ingestion.py`). Alternativas: (a) si no se distribuye ninguna *wheel*, eliminar `[project.scripts]`, `[build-system]` y `[tool.hatch.build.targets.wheel]`; (b) si en la fase 2 las utilidades de `notebooks/*_Utils.py` pasan a ser un paquete (`src/credit_card_fraud/`), `packages = ["src/credit_card_fraud"]`. Recomiendo decidir junto con la fase 2; mientras tanto, (a).

**PY-4. Dependencias de ejecución vacías mientras los *notebooks* instalan paquetes por su cuenta.** Líneas 6-12: `dependencies = []`, pero 04, 05 y 09 instalan `databricks-feature-engineering` con `%pip` (ver N-1 a N-4) y `requirements.txt` repite la misma especificación. La referencia indica que en proyectos de varios ficheros en carpetas Git o *bundles* el entorno se gestiona con `pyproject.toml` («Cómputo serverless para notebooks», https://docs.databricks.com/aws/en/compute/serverless/notebooks, 2026-10-22). Propuesta: una sola fuente de verdad con versión exacta (ver sección 3, «Dependencias y versiones»).

#### 🟢 Estilo y convenciones

* Línea 34, `line-length = 120`: contradice `code/docs/coding-standards.md` («líneas de hasta 100 caracteres»). Hay líneas de más de 100 caracteres en `notebooks/08_Utils.py` (11), `07_Utils.py` (5), `02_silver_transformation.py` (4), `03_gold_customer_aggregations.py` (5), `rules/transactions.py` (5) y `rules/customers.py` (4). Configuración propuesta (las reglas `D` con convención Google aplican el estilo de *docstrings* del proyecto):

```toml
[tool.ruff]
line-length = 100
target-version = "py312"
extend-include = ["*.ipynb"]

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "UP", "N", "D"]

[tool.ruff.lint.pydocstyle]
convention = "google"
```

* Líneas 7-11: comentario de plantilla con una URL sin prefijo `aws/en` y una «LIMITATION» que deja de aplicar con P-2. Eliminar; si se mantiene alguna dependencia, el porqué va en una línea: `# Runtime dependencies shared by notebooks and jobs; versions match serverless environment 6.`
* Línea 3, `version = "0.0.1"`: el flujo de Git etiqueta con `code-vX.Y.Z` (`CLAUDE.md`, sección «Git», «Versionado»). Alinear la versión del paquete con la etiqueta de cierre de cada fase o no declarar versión hasta que se distribuya.
* `pytest` (línea 16) sin carpeta `tests/`: o se añaden *tests* (lo razonable para `rules/` y las utilidades, fase 2) o se elimina (YAGNI).

#### ✅ Aspectos correctos

* Uso de `[dependency-groups]` para separar dependencias de desarrollo (PEP 735).
* `ruff` como *linter* y formateador, como pide `code/docs/coding-standards.md`.

### `code/requirements.txt`

#### 🟡 Mejoras importantes

**R-1. Especificación duplicada y sin versión exacta.** Línea 1: `databricks-feature-engineering>=0.13.0`. La misma cadena aparece en las celdas `%pip` de 04, 05 y 09 y en `environmentMetadata` de 04; 05 la referencia con una ruta personal (N-2). Una cota inferior abierta no es reproducible: cada sesión puede instalar una versión distinta. La versión documentada en el entorno base de ML de *serverless* es `0.13.0.1` (versiones 5 y 6; referencia, «Feature Store / Feature Engineering en UC», 2026-11-03). Alternativas: (a) eliminar `requirements.txt` y declarar la dependencia en `pyproject.toml` (lo que indica la referencia para carpetas Git), con `databricks-feature-engineering==0.13.0.1`; (b) mantener `requirements.txt` como única lista, con versión exacta, y que los *notebooks* la referencien con ruta relativa. Cómo consumen los *notebooks* *serverless* cada opción está **pendiente de verificar** (sección 0, punto 6). Recomiendo (a) si la verificación lo confirma; si no, (b).

### *Notebooks*: instalación de dependencias (transversal)

#### 🔴 Errores críticos

**N-1. Especificador de versión sin comillas en `%pip`.** Celda 2 de `04_Feature_Store_Registration.ipynb`, `05_Training_Dataset_Generation.ipynb` y `09_Inference_And_Label_Enrichment.ipynb`:

```python
%pip install databricks-feature-engineering>=0.13.0
```

Si la línea pasa por un intérprete de órdenes, `>` redirige la salida a un fichero llamado `=0.13.0` y se instala la última versión sin restricción, en silencio. Cómo trata Databricks esta línea está **pendiente de verificar en el workspace** (tras ejecutar la celda, comprobar si aparece un fichero `=0.13.0` en la carpeta del *notebook* y qué versión queda con `%pip show databricks-feature-engineering`). Corrección, válida en ambos casos:

```python
%pip install "databricks-feature-engineering==0.13.0.1"
dbutils.library.restartPython()
```

(o la referencia a la lista única de R-1).

**N-2. Ruta personal y obsoleta en los metadatos de 05.** `05_Training_Dataset_Generation.ipynb`, `metadata.application/vnd.databricks.v1+notebook.environmentMetadata.dependencies` (línea 1020 del JSON): un `-r` a un `requirements.txt` de la carpeta personal del profesor, cuya ruta incluye su correo. Expone el correo, apunta a una carpeta que ya no es la del proyecto y falla para cualquier otro usuario. Corrección: vaciar `dependencies` en los metadatos (desde el panel *Environment* del *notebook*) y dejar la instalación en un único sitio (R-1).

#### 🟡 Mejoras importantes

**N-3. Versiones del entorno *serverless* distintas entre *notebooks*.** `environment_version` es `"4"` en 04 y `"5"` en 05, 06, 07_*, 08, 09 y 10. La más reciente documentada es la 6: Python 3.12.3, `mlflow-skinny` 3.12.0 y `databricks-sdk` 0.122.0, este último necesario para la API vigente `w.data_quality` (SDK >= 0.68.0; la versión 5 trae 0.67.0). Referencia: «Versiones del entorno serverless» y «Data profiling», https://docs.databricks.com/aws/en/release-notes/serverless/environment-version/six (2026-10-23) y https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-quality-monitoring/data-profiling/create-monitor-api (2026-10-09). Propuesta: fijar la versión 6 en todos los **notebooks** y en los entornos de los **jobs** del **bundle**. Si el *workspace* ofrece la 6 y el entorno base de ML: **pendiente de verificar en el workspace** (ya en «Preguntas abiertas»).

**N-4. MLflow sin versión explícita.** Ningún fichero fija MLflow: los *notebooks* usan el `mlflow-skinny` preinstalado (3.8.1 en la versión 5; 3.12.0 en la 6). El profesor pide estar en la última versión de MLflow. Alternativas: (a) fijar `environment_version: "6"` y usar su `mlflow-skinny` 3.12.0 sin reinstalar: la versión queda determinada por el entorno, que es soportado y reproducible; (b) instalar `mlflow` completo con versión exacta encima del entorno: más reciente, pero sustituye paquetes preinstalados y puede chocar con `databricks-feature-engineering`. Recomiendo (a) y, si `/research-databricks` encuentra una versión de entorno posterior con un MLflow más reciente, subir el entorno, no el paquete. La última versión de MLflow publicada está **pendiente de verificar** (sección 0, punto 1). En cualquier caso, registrar `mlflow.__version__` en cada *run* para la trazabilidad.

**N-5. Instalación duplicada en 04:** `environmentMetadata.dependencies = ["databricks-feature-engineering>=0.13.0"]` y además `%pip install` en la celda 2. Quedarse con uno (DRY).

#### 🟠 Arquitectura y estructura

**N-6. Las utilidades se cargan con `exec(open("07_Utils.py").read(), globals())`** (`07_Evaluation_Job.ipynb`, `07_Training_Job.ipynb`, `07_MLflow_Experimentation.ipynb`, `08_Production.ipynb`, `09_Inference_And_Label_Enrichment.ipynb`, `10_Simulation.ipynb`). Depende del directorio de trabajo, vuelca todo en el espacio de nombres global y no permite importar las funciones en *tests*. Se revisa en la fase 2; aquí afecta a la estructura y a `pyproject.toml` (PY-3): la alternativa estándar es un paquete en `src/` importado con `import`.

#### 🟢 Estilo y convenciones (texto Markdown de los *notebooks*)

* `04_Feature_Store_Registration.ipynb`, celda 1: «que debe ejecutarse al inicio de cada sesión del clúster» → «que hay que instalar al inicio de cada sesión, porque el cómputo serverless no conserva los paquetes instalados con `%pip` entre sesiones». La segunda parte de la frase está **pendiente de verificar** antes de afirmarla; si no se verifica, basta con «al inicio de cada sesión». En el mismo párrafo, «las credenciales del clúster activo» → «las credenciales de la sesión»: en Free Edition no hay clústeres (FE-lim).

#### ✅ Aspectos correctos

* Ningún `.ipynb` tiene salidas guardadas (comprobado: 0 celdas con `outputs` en los 9 *notebooks*), así que no se filtran datos ni rutas en resultados.
* `dbutils.library.restartPython()` justo después de `%pip`, como corresponde.

### `code/.gitignore`

#### 🟡 Mejoras importantes

**G-1. Negación mal escrita.** Línea 6: `**/!explorations/README.md` no niega nada (la `!` solo tiene efecto al principio del patrón). Si se conservan las carpetas de exploración, `!**/explorations/README.md`; como no existen (`scratch/` y `explorations/` son restos de plantilla), propongo eliminar las líneas 3-6 (YAGNI).

**G-2. Falta `.env`.** Líneas 22-23 ignoran el directorio `.env/` y `.env.*`, pero no el fichero `.env`, que es donde suelen acabar los *tokens* de Databricks Connect. El `.gitignore` de la raíz sí lo cubre, pero `code/.gitignore` es el que se enseña y debe ser completo por sí mismo. Añadir `.env`.

#### 🟢 Estilo y convenciones

* Faltan cachés de las herramientas declaradas en `pyproject.toml`: `.ruff_cache/`, `.pytest_cache/`.
* Duplicados y entradas sin sentido aquí: `*.egg-info/` y `*.egg-info` (líneas 14-15); `*.pyc`, `*.pyo`, `*.pyd` → `*.py[cod]`; `*.pdb` (depuración de Windows, no aplica).
* Línea 27 (`*.ipynb~ `): espacio final.
* Línea 1 (`# Databricks asset bundles`) → `# Declarative Automation Bundles: local deployment state`.
* Línea 38 ignora `.vscode/`, pero `code/README.md` (línea 23) lo lista en la estructura. Ver README-3.

#### ✅ Aspectos correctos

* Ignora `.databricks/`, entornos virtuales, `mlruns/` y `mlartifacts/`, y no ignora ficheros del proyecto.

### `code/README.md`

#### 🟡 Mejoras importantes

**README-1. Nombres de producto desactualizados.** Línea 14 «Delta Live Tables» → «Lakeflow Spark Declarative Pipelines (antes Delta Live Tables)» (referencia, «Lakeflow Spark Declarative Pipelines», https://docs.databricks.com/aws/en/ldp/, 2026-10-22); línea 16 «`Databricks Lakehouse Monitoring`» → «*data profiling* de Databricks (antes Lakehouse Monitoring)» (referencia, «Data profiling», 2026-09-11); línea 30 «Databricks Asset Bundle» → «Declarative Automation Bundle» (referencia, «Bundles», 2026-09-11).

**README-2. No es fiel a la arquitectura real.** Falta: el orden de ejecución de los *notebooks* (04 a 10) y qué hace cada uno; los *jobs* y sus cadencias (solo menciona la inferencia cada dos horas); las tablas de inferencia (`gold_fraud_inference_enriched`, que alimenta el *dashboard* y las alertas, no aparece); el despliegue con el *bundle* (`databricks bundle deploy`/`run`); las dos alertas (solo cita la del F1, no la de PSI). Además, línea 16 llama «integración continua» al patrón *champion-challenger*, que es promoción de modelos, no CI. Texto propuesto para ese fragmento: «puesta en producción con el patrón *champion-challenger* (alias de modelo en Unity Catalog)».

**README-3. Árbol de directorios incorrecto (líneas 22-35).** Incluye `.vscode/` (no existe en `code/` y está ignorado), escribe `pyproject.toml.` con un punto de más (línea 32), cierra dos veces con `└──` (líneas 33-34), describe `resources/` como «definiciones de clústeres» (línea 26; no hay clústeres en Free Edition) y no menciona `notebooks/*_Utils.py`. Corregir con el árbol real tras aplicar la sección 5.

**README-4. Instrucciones que no funcionan tal como están.** Línea 59: «Crea un esquema llamado `credit_card_fraud` (o el correspondiente a tu proyecto)»: cualquier otro nombre rompe el proyecto, porque el esquema está fijado en el código (D-2). Quitar el paréntesis hasta centralizar la configuración. Línea 44: depende de un «*script* generador de datos proporcionado en la asignatura» que no está en `code/`, así que el proyecto no es reproducible desde lo que ven los estudiantes. **Decisión del profesor**: incluir el generador en `code/` (p. ej. `code/data_generator/`) o documentar en el README de dónde se obtiene, sin mencionar material privado. Pasos 2 a 4 (líneas 48-51): piden clonar el repositorio, pero los estudiantes acceden en solo lectura a la carpeta Git del profesor y no tienen acceso a GitHub (`CLAUDE.md`, «Separación»); cómo trabajan en su propia cuenta está en «Preguntas abiertas» de la referencia («Usuarios en Free Edition»). **Decisión del profesor.**

**README-5. «Compatible con `Free Edition` y `Premium`» (línea 5).** No hay verificación para Premium; la referencia solo cubre Free Edition. Sustituir por «Probado en Databricks Free Edition (cómputo serverless)».

#### 🟢 Estilo y convenciones

* Líneas 9-16: «Fase 1-4» choca con la numeración del temario (cinco unidades; «Alcance y viabilidad» es la unidad 2) y con las «fases» de revisión. Propuesta: encabezados por etapa sin número («Alcance y viabilidad», «Preparación y gestión de datos», etc.).
* Línea 13: la etapa de alcance no tiene ningún artefacto en `code/`. Si es intencionado, decirlo («se trabaja fuera del código»); si no, enlazar el documento correspondiente.
* Separadores `---` entre secciones (líneas 7, 18, 37): no aportan en Markdown renderizado por Databricks; opcional.

#### ✅ Aspectos correctos

* En español, como fija `CLAUDE.md` para la documentación; un párrafo por línea.
* Pasos de creación del volumen `landing_zone` coherentes con `01_bronze_ingestion.py:31` y `10_Simulation.ipynb`.

### `code/src/medallion_pipeline/README.md`

#### 🟡 Mejoras importantes

**SRC-1. Describe carpetas que no existen:** `explorations/` (línea 42) y `utilities/` (línea 45). Eliminar.

**SRC-2. Instrucciones de ejecución contradictorias con el *bundle* (líneas 49-57).** Propone crear el *pipeline* a mano desde la interfaz y seleccionar «la raíz del repositorio `Git`», mientras que el *bundle* lo define con otra raíz (`root_path`). No indica que el esquema de destino tiene que ser `credit_card_fraud` (D-2), así que un estudiante que siga los pasos puede elegir otro y romper los *notebooks*. La línea 51 manda ir a `transformations` y ningún paso lo usa. Propuesta: describir un único camino (el *bundle*: `databricks bundle deploy` y `databricks bundle run medallion_pipeline`, o el equivalente desde el *workspace*) y, como alternativa manual, indicar la carpeta exacta y el esquema.

**SRC-3. Contenido desactualizado o impreciso.**

* Línea 3 y 57: «Delta Live Tables (DLT)», «motor de DLT» → «Lakeflow Spark Declarative Pipelines». `01_bronze_ingestion.py:5` usa otra variante («Databricks Lakeflow Declarative Pipelines»): tres nombres para lo mismo.
* Línea 16: «Almacenamiento exacto e inmutable de los archivos crudos» no es cierto si bronce infiere tipos con `cloudFiles.inferColumnTypes` (referencia, «Discrepancias»: «Bronce con inferencia de tipos»). Sustituir por «Ingesta incremental de los archivos crudos con metadatos de origen» hasta decidir esa discrepancia en la fase 3.
* Línea 25: «*Slowly Change Dimension*» → «*Slowly Changing Dimension*».
* Línea 30: «*scripts* particionados» → «tres ficheros».
* Línea 34: «características en tiempo real durante la fase de entrenamiento» es contradictorio y omite que hay dos *spines* (`gold_fraud_spine` para entrenamiento y `gold_fraud_inference_spine` para inferencia; `03_gold_fraud_spine.py:99`). Texto propuesto: «*Spines*: `gold_fraud_spine` (transacciones etiquetadas, para entrenamiento) y `gold_fraud_inference_spine` (transacciones nuevas, para inferencia); ambas se enriquecen con las *features* mediante *point-in-time joins*.»

#### ✅ Aspectos correctos

* Explica la arquitectura *medallion* por capas y cita AUTO CDC y `@dp.expect_all`, que son las API vigentes (referencia, «Buenas prácticas»: AUTO CDC y expectativas, 2026-11-03).

### `code/resources/Credit Card Fraud Monitoring.lvdash.json` (solo estructura y rutas)

#### 🟠 Arquitectura y estructura

* No se despliega con el *bundle* (D-4): falta su recurso `dashboard`.
* Los 23 *datasets* fijan `` `workspace`.`credit_card_fraud`.`gold_fraud_inference_enriched_profile_metrics` `` y `..._drift_metrics`: mismo problema que D-2. Si se pasa a recurso del *bundle*, parametrizar catálogo y esquema (mecanismo **pendiente de verificar**).
* Los nombres de los *datasets* coinciden con los del *dashboard* que el *data profiling* crea automáticamente (referencia, «Data profiling y alertas»: «un dashboard creado automáticamente», 2026-09-11). **Decisión del profesor**: si es una copia del automático, no versionarlo (duplica algo que la plataforma regenera); si está personalizado, mantenerlo y documentar qué añade.

#### 🟢 Estilo y convenciones

* Nombre con espacios y mayúsculas, distinto de la convención del otro recurso (`credit_card_fraud_etl.pipeline.yml`). Propuesta: `credit_card_fraud_monitoring.lvdash.json`. Lo mismo para `code/alerts/*.dbalert.json` (se revisan en la fase 7).

#### ✅ Aspectos correctos

* Sin `warehouse_id`, rutas de usuario ni correos.

### `code/LICENSE`

#### ✅ Aspectos correctos

* Licencia MIT estándar. El nombre del titular del *copyright* es un dato personal, pero es el uso legítimo y esperado en una licencia. **Decisión del profesor** si lo prefiere así o a nombre de la institución.

## 2. Estructura de carpetas (visión de conjunto)

#### 🟠 Arquitectura y estructura

* **E-1. No hay `config/`.** `code/docs/coding-standards.md` exige configuración centralizada y sobrescribible por entorno. Catálogo y esquema están repetidos en al menos 8 ficheros (`01_bronze_ingestion.py:30`, `07_Utils.py:42-43`, *notebooks* 04, 05, 06 y 10, *dashboard* y dos alertas), además de las variables del *bundle*. Es la causa de D-2. Propuesta (rama `refactor/centralize-config`, transversal a las fases 2-4): el *bundle* como fuente de catálogo y esquema, que los pasa al *pipeline* (`configuration`) y a los *jobs* (parámetros); los parámetros de negocio, en `config/` (YAML) leídos por una función de utilidades.
* **E-2. Numeración de los *notebooks*.** Los pasos 01-03 viven en `src/medallion_pipeline/transformations/` y los *notebooks* empiezan en 04; hay cuatro ficheros con prefijo `07_` y dos `_Utils` intercalados. El prefijo mezcla «paso del flujo» con «agrupación». Propuesta: numerar solo los *notebooks* de orquestación y mover las utilidades a un paquete (N-6).
* **E-3. `06_MLlib_Seminar.ipynb` es didáctico y está junto a los *notebooks* de producción.** Su propia celda Markdown (línea 2091 del JSON) lo presenta como seminario de la asignatura. Propuesta: carpeta `notebooks/explorations/` o documentarlo en el README como *notebook* fuera del flujo. **Decisión del profesor.**
* **E-4. *Notebooks* en `.ipynb`.** El formato JSON dificulta la revisión de *diffs* y obliga a buscar el código dentro de cadenas. Databricks también admite *notebooks* en formato fuente `.py`. **Decisión del profesor**; las salidas, en cualquier caso, ya se guardan vacías.
* **E-5. Sin `tests/`** pese a declarar `pytest` (PY «Estilo»).

## 3. Temas transversales

### Dependencias y versiones (prioridad del profesor)

| Elemento | Estado actual | Plataforma hoy (referencia) | Propuesta |
|---|---|---|---|
| Entorno *serverless* | `"4"` en 04, `"5"` en el resto | Versiones 1-6; la 6 es la más reciente (2026-09-03) | `"6"` en todos los *notebooks* y *jobs* (N-3); confirmar en el *workspace* |
| MLflow | Sin fijar; `mlflow-skinny` del entorno (3.8.1 con la versión 5) | 3.12.0 con la versión 6 | Fijar por versión de entorno (N-4); última versión de MLflow pendiente de verificar |
| `databricks-feature-engineering` | `>=0.13.0`, en 4 sitios, sin comillas en `%pip` | 0.13.0.1 en el entorno base de ML (versiones 5 y 6) | `==0.13.0.1` en una única fuente (R-1, N-1) |
| `databricks-sdk` | Sin fijar (0.67.0 con la versión 5) | 0.122.0 con la versión 6 (estándar) | Sube con la versión 6; necesario para `w.data_quality` (>= 0.68.0) |
| `databricks-connect` (dev) | `>=15.4,<15.5` | Connect 19 con la versión 6 | `>=19,<20`, pendiente de verificar (PY-2) |
| `databricks-dlt` (dev) | Declarado | Módulo `dlt` sustituido por `pyspark.pipelines` | Eliminar (PY-2) |
| Python | `>=3.10,<3.13` | 3.12.3 con la versión 6 | `>=3.12,<3.13` (PY-2) |

Fuentes: https://docs.databricks.com/aws/en/release-notes/serverless/environment-version/ (actualizada el 2026-10-18) y .../six (actualizada el 2026-10-23), consultadas el 2026-11-03; https://docs.databricks.com/aws/en/ldp/developer/python-ref (actualizada el 2026-10-25).

### Visibilidad para los estudiantes

| Hallazgo | Ubicación | Severidad |
|---|---|---|
| *Host* del *workspace* | `code/databricks.yml:27,34` | 🔴 D-1 |
| Correo del profesor y ruta personal | `code/databricks.yml:35,36,41` | 🔴 D-1 |
| Correo del profesor | `code/pyproject.toml:4` | 🔴 PY-1 |
| Correo y ruta personal en metadatos | `code/notebooks/05_Training_Dataset_Generation.ipynb` (línea 1020 del JSON) | 🔴 N-2 |
| Nombre del profesor | `code/LICENSE:3` | Uso legítimo; decisión del profesor |
| Referencia a material externo («proporcionado en la asignatura») | `code/README.md:44`; `06_MLlib_Seminar.ipynb` (línea 2091 del JSON, «flujo principal de la asignatura») | 🟡 README-4 / E-3: no apunta a material privado concreto, pero sí a algo fuera de `code/` |
| Ficheros de la raíz visibles por el *sparse checkout* (`CLAUDE.md`, `README.md`, `TODO.md`, `.gitignore`; el `.gitignore` raíz menciona `slides/` y Claude Code) | Raíz del repositorio (fuera de `code/`) | Ya registrado en «Discrepancias» de la referencia; el profesor lo gestionará |

Falsos positivos descartados: las coincidencias `dbc-` de `06_MLlib_Seminar.ipynb` (línea 1624) y `07_MLflow_Experimentation.ipynb` (línea 367) son fragmentos de identificadores `nuid` de celda, no hosts. No se han encontrado *tokens*, contraseñas ni claves (búsqueda textual de `dapi…`, `token=`, `password`, `secret`, `api_key`).

### Inconsistencias entre ficheros

| Inconsistencia | Fichero A | Fichero B |
|---|---|---|
| Esquema del *pipeline* frente a esquema del código | `databricks.yml:30,39` | `01_bronze_ingestion.py:30`, `07_Utils.py:42-43`, *notebooks* 04/05/06 |
| Carpeta del *pipeline* | `credit_card_fraud_etl.pipeline.yml:10,14` (`credit_card_fraud_etl`) | Carpeta real `src/medallion_pipeline/` |
| Nombre del *pipeline* | `credit_card_fraud_etl.pipeline.yml:5-6` | `src/medallion_pipeline/README.md:1` («Pipeline Medallion») |
| Nombre del producto de *pipelines* | `README.md:14` y `src/medallion_pipeline/README.md:3,57` («Delta Live Tables») | `01_bronze_ingestion.py:5` («Databricks Lakeflow Declarative Pipelines»); referencia: «Lakeflow Spark Declarative Pipelines» |
| Forma de desplegar el *pipeline* | `databricks.yml` + `resources/*.pipeline.yml` | `src/medallion_pipeline/README.md:49-57` (creación manual) |
| Límite de línea | `pyproject.toml:34` (120) | `code/docs/coding-standards.md` (100) |
| Versión del entorno *serverless* | `04_*.ipynb` (`"4"`) | Resto de *notebooks* (`"5"`) |
| Carpetas descritas | `src/medallion_pipeline/README.md:42,45`; `README.md:23` | Árbol real (no existen `explorations/`, `utilities/`, `code/.vscode/`) |
| Dependencia de Feature Engineering | `requirements.txt:1` | `%pip` en 04/05/09, metadatos de 04 y 05, `pyproject.toml` vacío |

### Decisiones deliberadas

* *Training-serving split*: el README solo menciona `gold_fraud_inference_spine` (línea 16); la separación existe en el código (`03_gold_fraud_spine.py:24-29` frente a `:99-124`), pero los README no la explican (SRC-3). La implementación se verifica en la fase 4.
* `asm_handle_invalid="error"` y *batch* para *rolling windows*: no se tocan en esta fase; se verifican en las fases 4-5.

## 4. Pasada abierta: lo que rechazaría en un PR

1. El *bundle* no despliega (P-1) y, si desplegara, rompería el flujo de datos (D-2). Un `databricks bundle validate` en CI lo habría detectado.
2. Restos de plantilla de `databricks bundle init` en cuatro ficheros: comentarios de `databricks.yml:20-23`, `pyproject.toml:7-11` y `:23-24`, `.gitignore:3-6`, carpetas `explorations/` y `utilities/` del README del *pipeline*. En material de referencia, cada línea debe estar justificada.
3. Datos del autor en tres ficheros distintos (D-1, PY-1, N-2).
4. Tres maneras de instalar la misma dependencia, ninguna con versión exacta (R-1, N-1, N-5).
5. Documentación que describe un proyecto distinto del que hay (README-2, README-3, SRC-1, SRC-2).
6. No hay ninguna comprobación automática (ni `ruff` ejecutado, ni *tests*, ni `bundle validate`) que impida volver a introducir lo anterior.

### Reglas nuevas propuestas para `code/docs/coding-standards.md`

Hallazgos que se repiten en varios ficheros:

1. **Nombres vigentes de la plataforma.** «En código, comentarios y documentación se usa el nombre vigente del producto según `code/docs/databricks-reference.md` (Lakeflow Spark Declarative Pipelines, Declarative Automation Bundles, data profiling, Lakeflow Jobs); el nombre anterior solo entre paréntesis la primera vez.» (README-1, SRC-3, `01_bronze_ingestion.py:5`).
2. **Sin identificadores de usuario ni de *workspace*.** «`code/` no contiene hosts de workspace, correos fuera de la autoría ni rutas `/Workspace/Users/...`; se usan variables del bundle (`${workspace.current_user.userName}`) o rutas relativas. También en los metadatos de los notebooks.» (D-1, PY-1, N-2).
3. **Una única fuente de dependencias.** «Cada dependencia se declara una sola vez, con versión exacta, y la versión del entorno serverless se fija igual en todos los notebooks y jobs.» (R-1, N-1, N-3, N-5).
4. **Sin restos de plantilla.** «Al generar un proyecto con una plantilla, se elimina todo lo que no se usa (comentarios, entradas de configuración, carpetas descritas).» (pasada abierta, punto 2).
5. **La documentación describe lo que existe.** «Toda ruta, carpeta o fichero citado en un README o YAML debe existir; se comprueba antes de cada commit (`databricks bundle validate` y revisión del árbol).» (P-1, README-3, SRC-1).

## 5. Cambios propuestos, priorizados y agrupados por rama

Todas las ramas tocan solo `code/` y son independientes de `slides/` y `docs/`, como pide `CLAUDE.md` (sección «Git»).

1. **`fix/bundle-pipeline-paths`** (crítico). P-1 (rutas), D-2 (esquema `credit_card_fraud` en `dev`), P-2 (quitar `environment`), D-5. *Commits*: `fix(bundle): point pipeline to src/medallion_pipeline`, `fix(bundle): deploy dev target to the credit_card_fraud schema`, `chore(bundle): drop unused editable environment from pipeline`. Verificación: `databricks bundle validate` y una ejecución del *pipeline* en el *workspace* (comprobar `from rules import get_rules`).
2. **`chore/remove-personal-identifiers`** (crítico). D-1, PY-1, N-2. *Commits*: `chore(bundle): derive prod paths and permissions from current user`, `chore(project): remove author email from pyproject`, `chore(notebooks): remove user-specific environment dependency`. Requiere la decisión sobre `prod` (D-3) y sobre `authors`.
3. **`fix/pip-install-specs`** (crítico, pequeño). N-1 y N-5: comillas y versión exacta en 04, 05 y 09; un solo mecanismo en 04. Antes: verificar en el *workspace* el comportamiento de N-1.
4. **`chore/serverless-environment-6`** (prioridad del profesor; tras `/research-databricks`, puntos 1, 2 y 6 de la sección 0). N-3, N-4, R-1, PY-4: versión 6 en todos los *notebooks*, dependencias en una sola fuente con versión exacta. Comprobar en el *workspace* `mlflow.__version__`, `databricks.sdk.version.__version__` y que 07-09 siguen funcionando (MLflow 3.8.1 → 3.12.0).
5. **`chore/dev-tooling`**. PY-2, PY-3 (opción a), configuración de `ruff` a 100 caracteres. Ejecutar `ruff check` y `ruff format --check`; los cambios de formato del código que produzca van en ramas de sus fases, no aquí.
6. **`chore/gitignore-cleanup`**. G-1, G-2 y estilo.
7. **`docs/readme-architecture`**. README-1 a README-5 y SRC-1 a SRC-3 (después de 1-4, para describir el estado real). Requiere las decisiones de README-4.
8. **`refactor/centralize-config`** (transversal, se planifica con las fases 2-4). E-1, P-3, P-4 y D-3 (opción a).
9. **`feat/bundle-jobs-dashboard-alerts`** (se planifica con la fase 7). D-4: *jobs* con cadencias en UTC si dependen de horas absolutas (referencia, «Lakeflow Jobs», https://docs.databricks.com/aws/en/jobs/scheduled, 2026-09-11), *dashboard*, alertas, esquema y volumen como recursos.

## 6. Candidatos a fragmentos para los vídeos

Según `slides/docs/traceability.md` (líneas 7-12). Ninguno debe extraerse antes de aplicar las ramas 1-4, porque hoy contienen datos personales o errores:

* `code/databricks.yml`, bloque `targets` y `variables` (S2-V4 *deploy code*, S2-V6). Selección por anclas `start: '^targets:'`.
* `code/resources/credit_card_fraud_etl.pipeline.yml` (o su nombre nuevo, P-4), completo (S2-V6 y unidad 3).
* `code/pyproject.toml`, bloques de dependencias y `[tool.ruff]` (reproducibilidad del entorno; unidad 1 o 2).
* `code/README.md`, sección «Fases del proyecto» (S1-V2) y la frase de la alerta (S1-V1). Si se renombran las etapas (README «Estilo»), actualizar los vídeos y `slides/docs/traceability.md`.
* No candidatos: `.gitignore`, `requirements.txt` y `LICENSE`.

## 7. Resumen ejecutivo

* **Errores críticos (7).** El *bundle* apunta a una carpeta inexistente y no puede desplegar el *pipeline* (P-1); el *target* `dev` lo desplegaría en un esquema distinto del que leen todos los *notebooks*, el *dashboard* y las alertas (D-2); hay datos personales visibles para los estudiantes en `databricks.yml` (D-1), `pyproject.toml` (PY-1) y los metadatos de `05_Training_Dataset_Generation.ipynb` (N-2); y los `%pip install` de 04, 05 y 09 tienen el especificador de versión sin comillas, lo que probablemente instala la última versión en silencio (N-1, pendiente de verificar en el *workspace*).
* **Problemas de arquitectura.** No hay configuración centralizada: catálogo y esquema están fijados en al menos 8 ficheros (E-1). El *bundle* solo declara el *pipeline*: *jobs*, *dashboard*, alertas, esquema y volumen no son reproducibles (D-4). Las utilidades se cargan con `exec` en lugar de ser un paquete (N-6), lo que deja `pyproject.toml` sin un empaquetado coherente (PY-3).
* **Inconsistencias entre ficheros.** Nueve, en la tabla de la sección 3; las más graves son el esquema (*bundle* frente a código) y las dos formas de desplegar el *pipeline*.
* **Decisión metodológica más arriesgada.** No fijar versiones: entornos *serverless* distintos entre *notebooks* (4 y 5), MLflow sin fijar y `databricks-feature-engineering` con cota abierta. Un mismo *notebook* puede comportarse distinto entre sesiones, lo que contradice la reproducibilidad que se enseña en el curso.
* **Actualización de versiones (prioridad del profesor).** Pasar a la versión 6 del entorno *serverless* (Python 3.12.3, `mlflow-skinny` 3.12.0, `databricks-sdk` 0.122.0), fijar `databricks-feature-engineering==0.13.0.1`, quitar `databricks-dlt` y subir `databricks-connect` a la generación 19. Si hay un MLflow o un entorno posterior al 2026-11-03 está pendiente de verificar con `/research-databricks`.
* **Decisiones que requieren al profesor.** D-3 (mantener o no el *target* `prod`), PY-1 (`authors`), PY-2 (fichero de bloqueo), PY-3 (empaquetado, junto con la fase 2), R-1 (`pyproject.toml` frente a `requirements.txt`), N-4 (MLflow por entorno o instalado), README-4 (generador de datos y cómo acceden los estudiantes), E-3 (seminario MLlib), E-4 (`.ipynb` frente a `.py`), *dashboard* versionado o automático, y titular de `LICENSE`.
* **Orden de corrección.** Ramas 1 → 2 → 3 → 4 (tras `/research-databricks`) → 5 → 6 → 7; las 8 y 9 se planifican con las fases 2-4 y 7.
* **Impacto en otras fases.** La fase 2 depende de PY-3 y N-6 (paquete de utilidades); la fase 3, de P-3 (ruta del volumen por `configuration`) y de la discrepancia de `inferColumnTypes`; las fases 5-7, de la subida a MLflow 3.12.0 y `databricks-sdk` 0.122.0 (`w.data_quality`) y de los recursos de *jobs*, *dashboard* y alertas (D-4). Los vídeos S1-V1, S1-V2, S2-V4 y S2-V6 muestran ficheros de esta fase y deben esperar a las ramas 1-4 y 7.

## 8. Registro de cambios

Las fases que citan las secciones anteriores siguen la numeración vigente al escribir este informe. Desde el 2026-12-09 las fases son: 2, *medallion* bronce y plata; 3, oro; 4, MLflow; 5, *champion-challenger*; 6, inferencia, simulación y monitor. Cada `*_Utils.py` se revisa con su *notebook* (ver `code/docs/code-review-prompt.md`).

### Aplicado

* **`fix/bundle-pipeline-paths`**, junto con la parte de `databricks.yml` de `chore/remove-personal-identifiers` (en `main`, *commit* `5d04134`): P-1, P-2, D-1, D-2 y D-5. P-4, en parte: el recurso se llama `medallion_pipeline`, como su carpeta; falta alinear los README (rama 7). D-3, en parte, por decisión del profesor de mantener `prod`: rutas, permisos y `run_as` salen del usuario que despliega; que los *notebooks* lean el esquema de cada entorno queda para `refactor/centralize-config`.
* **`chore/remove-personal-identifiers`**: PY-1 (se elimina `authors`, donde el correo estaba en `name`), y N-2 (el entorno del *notebook* 05 ya no instala nada; la dependencia se instala con `%pip`, como en el resto).

* **`fix/pip-install-specs`**: N-1, con comillas en el especificador de 04, 05 y 09. La versión exacta propuesta (`0.13.0.1`) no se aplica: el 2026-12-09 la última en PyPI es la 0.19.0 y las recientes exigen `databricks-sdk>=0.173.0`, por encima del que trae el entorno *serverless* 6 (0.122.0). Qué versión fijar se decide en `chore/serverless-environment-6`, junto con N-5 y R-1.

* **`chore/restore-project-author`**: PY-1, cerrado por decisión del profesor de hacer pública su autoría. `authors` vuelve a `pyproject.toml` con el nombre en `name` y el correo en `email`, y la cabecera «Autor» de los *notebooks* añade el correo.

* **`chore/project-config-cleanup`**, revisado con el profesor:
  * PY-3, opción (a): se quitan `[project.scripts]`, `[build-system]` y `[tool.hatch.build.targets.wheel]`. Si las utilidades pasan a ser un paquete, se añade de nuevo con la configuración correcta.
  * PY-2, en parte: se quitan `databricks-dlt` y `pytest`. `requires-python` y `databricks-connect` se deciden con la versión del entorno *serverless*.
  * Estilo: se quita el comentario de plantilla de `dependencies` y `authors` pasa a un autor por línea.
  * Límite de línea: por decisión del profesor es **88**, no 100 como proponía este informe. Es el valor por defecto de `ruff` y de Black, el formateador de los *notebooks* de Databricks (https://docs.databricks.com/aws/en/notebooks/notebooks-code, consultada el 2026-12-09), así que se quita `[tool.ruff]` y se actualiza `code/docs/coding-standards.md`. Los comentarios de `databricks.yml` y del recurso del *pipeline* se ajustan a 88; el código Python se ajusta al revisar cada fichero.
  * Pendiente para su momento: la configuración completa de `ruff` y `version`.

* **`chore/remove-requirements-file`**: R-1, en parte. Se borra `code/requirements.txt`, que nadie usaba desde N-2, y su línea del árbol de `code/README.md`. Dónde se declara `databricks-feature-engineering` y con qué versión exacta se decide al revisar los *notebooks*, con la versión del entorno *serverless*.

* **`chore/gitignore-fixes`**: G-1 (se quitan `scratch/` y `explorations/`, restos de la plantilla, incluida la negación mal escrita) y G-2 (se ignora el fichero `.env`, en un bloque propio de variables de entorno locales). Los detalles de estilo del `.gitignore` se dejan como están, por decisión del profesor.

### Pendiente de verificar en el *workspace*

* `databricks bundle validate`, `deploy` y una ejecución del *pipeline*, incluido que funcione `from rules import get_rules` (sección 0, punto 4).
