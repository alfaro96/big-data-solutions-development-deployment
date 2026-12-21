# *Pipeline* *medallion*

Código fuente del *pipeline* que prepara los datos del proyecto: ingiere los ficheros de la *landing zone*, los valida y publica las tablas de características y las *spines* de las que leen el entrenamiento y la inferencia. Es un *pipeline* de Lakeflow Spark Declarative Pipelines (`pyspark.pipelines`): cada fichero declara qué tablas construye y a partir de cuáles, y Databricks resuelve el orden, las ejecuta y las mantiene al día.

El formato de los ficheros de entrada, los tipos y las reglas de cada campo están en el contrato de datos (`code/docs/data-contract.md`).

## Capas

### Bronce

`transformations/01_bronze_ingestion.py` ingiere con Auto Loader los ficheros JSON Lines de clientes, transacciones y etiquetas, de forma incremental. Conserva todos los campos como cadenas, tal como llegan, y añade `ingestion_timestamp` y `source_file` para la trazabilidad; lo que no encaja en el esquema queda en `_rescued_data`.

### Plata

`transformations/02_silver_transformation.py` tipa cada campo según `schemas.py` y lo valida con las reglas de `quality_rules/`:

* **Calidad y cuarentena:** cada registro se evalúa con las reglas de su tabla, que se registran como expectativas del *pipeline*. Los que fallan alguna van a una tabla de cuarentena (`silver_quarantine_*`) con sus cadenas originales en `_raw`, sin detener el *pipeline*.
* **Clientes:** los perfiles válidos forman un historial de tipo SCD2 (`silver_customers_history`) con AUTO CDC, para poder leer cada cliente tal como era en cualquier momento.
* **Transacciones:** `silver_transactions` conserva todas, con `is_valid`, para que la *spine* de inferencia muestre también las que no pasan las reglas; el entrenamiento, la inferencia y el historial de los clientes solo usan las válidas.
* **Etiquetas:** `silver_labels` publica las válidas, y `silver_fraud_events` une cada transacción válida con su etiqueta mediante un *join* entre *streams* con *watermark*, que espera la etiqueta hasta el retraso máximo del contrato.

### Oro

Los ficheros `transformations/03_gold_*.py` publican las tablas de las que leen los *notebooks* de entrenamiento e inferencia:

* **Tablas de características:** `gold_customer_profile`, con cada versión del perfil de los clientes, y `gold_customer_aggregations`, con el comportamiento de cada cliente en la hora, el día, la semana y el mes anteriores a cada transacción. Son vistas materializadas con clave primaria y columna temporal (`TIMESERIES`), lo que las registra en Unity Catalog como tablas de características para el *join* por momento (AS OF) del Feature Store.
* ***Point-in-time*:** cada fila de agregaciones solo usa lo que se sabía justo antes de su transacción: las transacciones válidas anteriores del cliente y las etiquetas de fraude ya disponibles en ese momento.
* ***Spines*:** `gold_transaction_spine_training` contiene las transacciones válidas con su etiqueta, y `gold_transaction_spine_inference`, todas las transacciones en cuanto llegan, con `is_valid`, para puntuar las válidas antes de que exista su etiqueta.

## Estructura

* `transformations/`: un fichero por capa, salvo oro, que tiene uno por tabla o grupo de tablas. El *pipeline* toma todos los ficheros de esta carpeta.
* `settings.py`: nombres de las tablas publicadas y parámetros de negocio, iguales en todos los entornos; lo que cambia por entorno llega del *bundle* por la `configuration` del *pipeline*.
* `schemas.py`: tipos de las columnas que plata garantiza para cada tabla de bronce.
* `features.py`: funciones que calculan las características de comportamiento de los clientes sobre `DataFrame` de Spark, sin leer ni escribir tablas, para poder probarlas fuera del *pipeline*.
* `quality_rules/`: reglas de calidad declarativas. Cada tabla tiene su fichero (`customers.py`, `labels.py` y `transactions.py`) con un diccionario de reglas, y `__init__.py` ofrece `get_rules`, que devuelve las de una tabla, y las funciones que construyen las reglas de esquema y la condición de cuarentena.

## Despliegue y ejecución

El *pipeline* se define en `code/resources/medallion_pipeline.pipeline.yml` y se despliega con el *bundle* del proyecto (`code/databricks.yml`). Con la CLI de Databricks autenticada en el *workspace*, desde `code/`:

```bash
databricks bundle deploy
databricks bundle run medallion_pipeline
```

Sin `-t`, ambos usan el *target* `dev`. El volumen de la *landing zone* del *target* debe existir y contener al menos la carga inicial, que escribe el generador de datos (`code/src/data_generator/README.md`).
