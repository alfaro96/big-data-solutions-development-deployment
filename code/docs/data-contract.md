# Contrato de datos de la *landing zone*

> Versión 1.1. Define lo que el sistema de origen entrega en la *landing zone* y lo que el *pipeline* puede dar por garantizado. El generador de datos produce ficheros que lo cumplen; el *pipeline* lo valida en plata y envía a cuarentena cada fila que lo incumple.

## Principios

* **Ficheros inmutables:** el origen escribe cada fichero una vez y no lo modifica ni lo borra; Auto Loader procesa cada fichero una sola vez.
* **Registros inmutables:** un cambio en un cliente se entrega como una fila nueva con su propio `customer_updated_at`; las transacciones y las etiquetas no se corrigen.
* **Entrega al menos una vez:** un mismo registro puede llegar repetido, idéntico, por reintentos del origen, como máximo `REDELIVERY_MAX_DELAY` después de la entrega original. El *pipeline* deduplica por la clave de registro de cada entidad.
* **Registros completos:** cada fila describe la entidad entera, no solo los campos que cambian.
* **Tiempo en UTC:** todas las marcas temporales están en UTC.
* **Carga histórica:** la primera entrega de cada entidad contiene todo su histórico. Los retrasos máximos de entrega (ver «Parámetros temporales») se aplican a las entregas posteriores.
* **Solo lo entregado:** las carpetas de las entidades contienen únicamente ficheros ya entregados y completos: el origen escribe cada fichero fuera de ellas y lo mueve a su carpeta cuando lo ha terminado.
* **Validación en plata:** bronce guarda lo recibido como texto; plata convierte a los tipos de este contrato (`code/src/medallion_pipeline/schemas.py`) y aplica sus reglas (`code/src/medallion_pipeline/quality_rules/`).

## Ubicación y formato

| Entidad | Carpeta |
|---|---|
| Clientes | `master/customers/` |
| Transacciones | `events/transactions/` |
| Etiquetas | `events/labels/` |

* **Formato:** JSON Lines (un objeto JSON por línea) en UTF-8, el mismo para las tres entidades: cada valor va con el nombre de su campo y un campo nulo se distingue de una cadena vacía.
* **Partición:** subcarpetas `YYYY/MM/DD/` con la fecha de entrega en UTC, como es habitual en una *landing zone*: cada carpeta reúne lo que llegó ese día, sea cual sea la fecha de sus registros.
* **Nombre de fichero:** `batch_YYYYMMDDTHHMMSSZ.jsonl`, con el momento de la entrega en UTC. El origen no hace dos entregas de una misma entidad en el mismo segundo, así que el nombre es único en su carpeta y, ordenadas las rutas, los ficheros quedan en orden de entrega. Los ficheros de entidades distintas con el mismo nombre forman una misma entrega.
* **Valores:** marcas temporales en ISO 8601 con el sufijo `Z` de UTC (`2025-06-30T23:59:33Z`); fechas como `2025-06-30`; importes como número con punto decimal y como máximo dos decimales; booleanos como `true` o `false`; códigos ISO de país y de moneda en mayúsculas; un campo sin valor, ausente o `null`.

## Clientes

Clave del cliente: `customer_id`. Clave de registro: `customer_id` y `customer_updated_at`, porque cada fila es una versión del cliente. Una fila describe el estado completo de un cliente desde `customer_updated_at`.

| Campo | Tipo | Obligatorio | Dominio o regla |
|---|---|---|---|
| `customer_id` | `STRING` | Sí | Identificador único del cliente |
| `customer_updated_at` | `TIMESTAMP` | Sí | Momento desde el que es válido este estado; en el alta, el momento del alta. No es anterior a `join_date` |
| `customer_closed_at` | `TIMESTAMP` | No | Momento de la baja; nulo mientras el cliente está activo. En la fila de la baja coincide con `customer_updated_at` |
| `age` | `INT` | No | 18 a 100 |
| `gender` | `STRING` | No | `M`, `F`, `O` |
| `income_bracket` | `STRING` | No | `<25k`, `25k-50k`, `50k-75k`, `75k-100k`, `100k-150k`, `>150k` |
| `country` | `STRING` | No | ISO 3166-1 alfa-2 |
| `state_region` | `STRING` | No | Texto libre |
| `city_tier` | `INT` | No | 1, 2 o 3 |
| `occupation` | `STRING` | No | Texto no vacío |
| `customer_segment` | `STRING` | No | `standard`, `premium`, `vip`, `student`, `business` |
| `card_type` | `STRING` | No | `visa`, `mastercard`, `amex`, `discover` |
| `credit_score` | `INT` | No | 300 a 850 |
| `join_date` | `DATE` | Sí | Fecha de alta |
| `num_cards_issued` | `INT` | No | Mayor o igual que 0 |
| `two_fa_enabled` | `BOOLEAN` | No | |
| `paperless_billing` | `BOOLEAN` | No | |
| `email_verified` | `BOOLEAN` | No | |
| `phone_verified` | `BOOLEAN` | No | |
| `preferred_channel` | `STRING` | No | `online`, `contactless`, `pos`, `atm`, `swipe` |
| `loyalty_points_balance` | `INT` | No | Mayor o igual que 0 |

Entrega:

* **Carga inicial:** una entrega con todos los clientes.
* **Cargas incrementales:** entregas periódicas con solo los clientes nuevos o modificados desde la anterior, cada uno con un `customer_updated_at` posterior al de su estado previo.
* **Bajas:** una baja es una modificación más, con `customer_closed_at` relleno; una reactivación, otra modificación con `customer_closed_at` nulo. Un cliente nunca desaparece del origen: sus transacciones antiguas siguen necesitando su perfil.
* **Integridad:** un cliente se entrega en una entrega anterior a la de su primera transacción o en la misma.

## Transacciones

Clave de registro: `transaction_id`, único en todo el histórico.

| Campo | Tipo | Obligatorio | Dominio o regla |
|---|---|---|---|
| `transaction_id` | `STRING` | Sí | Identificador único de la transacción |
| `customer_id` | `STRING` | Sí | Cliente existente |
| `merchant_id` | `STRING` | Sí | Identificador del comercio |
| `transaction_at` | `TIMESTAMP` | Sí | Momento de la transacción |
| `amount` | `DECIMAL(18,2)` | Sí | Mayor que 0 y menor que 1.000.000 |
| `currency` | `STRING` | Sí | ISO 4217 |
| `mcc_code` | `STRING` | Sí | ISO 18245: cuatro dígitos |
| `mcc_category` | `STRING` | No | `grocery`, `restaurant`, `fuel`, `travel`, `ecommerce`, `electronics`, `healthcare`, `entertainment`, `utilities`, `atm_withdrawal`, `money_transfer` |
| `merchant_country` | `STRING` | No | ISO 3166-1 alfa-2; obligatorio si `cross_border` es verdadero |
| `cross_border` | `BOOLEAN` | No | |
| `payment_method` | `STRING` | No | `chip`, `contactless`, `online`, `swipe`, `atm`, `manual_entry` |
| `device_type` | `STRING` | No | `mobile`, `desktop`, `pos_terminal`, `atm`, `unknown` |
| `ip_country_match` | `BOOLEAN` | No | |
| `device_fingerprint_known` | `BOOLEAN` | No | |
| `is_tor_or_vpn` | `BOOLEAN` | No | |
| `three_ds_result` | `STRING` | No | `success`, `failed`, `not_attempted`, `bypass` (en minúsculas) |

Entrega:

* Cada transacción se entrega una vez, salvo reintentos (ver «Principios»).
* Una transacción llega a la *landing zone* como máximo `TRANSACTIONS_MAX_LATENESS` después de su `transaction_at`. Dentro de una entrega, los registros pueden venir en cualquier orden.

## Etiquetas

Clave de registro: `transaction_id`. Cada transacción recibe como máximo una etiqueta, y es definitiva.

| Campo | Tipo | Obligatorio | Dominio o regla |
|---|---|---|---|
| `transaction_id` | `STRING` | Sí | Transacción existente |
| `is_fraud` | `BOOLEAN` | Sí | Verdadero si se confirma el fraude; falso si se confirma que es legítima |
| `label_available_at` | `TIMESTAMP` | Sí | Posterior al `transaction_at` de la transacción y como máximo `LABEL_MAX_DELAY` después |

Entrega:

* La etiqueta se entrega cuando está disponible, como máximo `LABELS_MAX_LATENESS` después de su `label_available_at`.
* **Integridad:** una etiqueta se entrega en una entrega posterior a la de su transacción o en la misma.
* Una transacción cuya etiqueta no ha llegado `LABEL_MAX_DELAY` más `LABELS_MAX_LATENESS` después de su `transaction_at` se considera sin confirmar: no se sabe si es fraude.

## Parámetros temporales

Son parámetros de negocio y de entrega: el generador los respeta y el *pipeline* los usa en su ventana de etiquetas y, con un margen, en sus *watermarks* y en su deduplicación.

| Parámetro | Valor | Significado |
|---|---|---|
| `LABEL_MAX_DELAY` | 60 días | Plazo máximo para confirmar un fraude (supuesto de negocio del proyecto) |
| `TRANSACTIONS_MAX_LATENESS` | 1 día | Retraso máximo entre una transacción y su entrega |
| `LABELS_MAX_LATENESS` | 1 día | Retraso máximo entre la disponibilidad de una etiqueta y su entrega |
| `REDELIVERY_MAX_DELAY` | 1 día | Retraso máximo entre una entrega y su reintento |

El comportamiento de los *watermarks* con la carga histórica, en la que llegan a la vez años de registros, está **pendiente de verificación** en el *workspace*.

## Evolución del contrato

* **Cambios compatibles:** añadir un campo opcional. Suben la versión menor; Auto Loader incorpora la columna nueva al esquema de bronce y plata la ignora hasta que se añade a `schemas.py`.
* **Cambios incompatibles:** quitar o renombrar un campo, cambiar su tipo, hacerlo obligatorio o cambiar los valores de un dominio cerrado, también para añadir uno. Suben la versión mayor y exigen adaptar el *pipeline* antes de entregar datos con la versión nueva.
