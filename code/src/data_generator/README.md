# Generador de datos

Simula el sistema de origen de un emisor de tarjetas y escribe sus entregas en la *landing zone* tal como fija el contrato de datos (`code/docs/data-contract.md`): clientes, transacciones y etiquetas de fraude en ficheros JSON Lines, en entregas horarias y con los retrasos, reintentos y errores que el contrato permite y que el *pipeline* debe tratar.

## Qué simula

* **Clientes:** unos 5.000 clientes iniciales y altas diarias. Cada cambio del cliente (puntuación de crédito, segmento, tarjetas, 2FA, domicilio, ocupación, cumpleaños, bajas y reactivaciones) es una versión nueva con su `customer_updated_at`.
* **Transacciones:** unos 3.000 pagos al día, sobre todo en los comercios habituales de cada cliente, con importes, horarios y medios de pago propios de cada categoría. Los pagos con tarjeta presente no tienen dispositivo, IP ni 3-D Secure.
* **Fraude:** episodios sobre tarjetas comprometidas que acaban cuando se detecta el fraude: pruebas con importes mínimos seguidas de compras grandes en línea, tarjetas clonadas usadas en el extranjero y robos de cuenta con transferencias. Alrededor del 1 % de las transacciones son fraude, más en noviembre y diciembre y con tendencia creciente.
* **Etiquetas:** el fraude se confirma días después de detectarse; las transacciones legítimas, entre 45 y 59 días después, al cerrarse el plazo de reclamación. Un 2 % nunca se confirma.
* **Sesgos:** la exposición al fraude crece con la edad y es mayor con ingresos bajos y sin 2FA, como ocurre en los datos reales, lo que permite medir la equidad del modelo por grupos.
* **Deriva:** desde marzo del año de la simulación aumentan los pagos sin contacto y desde el móvil, suben los importes y aparece un patrón de fraude nuevo (micropagos en el extranjero que parecen legítimos), de modo que un modelo entrenado antes se degrada.
* **Entrega:** la mayoría de los registros llega en minutos y algunos hasta un día después; un 0,1 % se entrega dos veces y un 0,05 % incumple el contrato (valores fuera de dominio, formatos incorrectos o campos obligatorios ausentes), así que plata tiene duplicados que descartar y registros que poner en cuarentena.

## Cómo funciona

La simulación es determinista: cada día y cada cliente tienen su propio generador aleatorio con semilla, así que un periodo produce siempre los mismos registros. Por eso el generador no guarda estado: cada ejecución busca la última entrega en la *landing zone* y escribe las siguientes.

## Calendario

Todo el calendario se deriva de `INITIAL_LOAD_AT` (`source_system.py`), el momento de la carga inicial, que se adelanta un año en cada curso:

| Periodo | Con `INITIAL_LOAD_AT` = 1 de enero de 2027 | Uso |
|---|---|---|
| Carga inicial: los dos años anteriores | Del 1 de enero de 2025 al 31 de diciembre de 2026 | Entrenamiento, validación y prueba del modelo |
| Entregas horarias: los tres primeros trimestres | Del 1 de enero al 30 de septiembre de 2027 | Inferencia y monitorización |
| Deriva | Desde el 1 de marzo de 2027 | Degradación del modelo que debe detectar la monitorización |

Si la *landing zone* está vacía, la primera ejecución escribe la carga inicial; después, cada ejecución añade `--hours` entregas horarias. Pasado el 30 de septiembre ya no hay transacciones nuevas, y las entregas terminan cuando llegan las últimas etiquetas, unos dos meses después.

Cada ejecución escribe sus ficheros en una carpeta propia dentro de `_staging/`, en la *landing zone* pero fuera de las carpetas que lee el *pipeline*, los mueve a su sitio cuando están completos y borra la carpeta al terminar, también si falla. Las etiquetas de cada entrega se publican las últimas, así que una entrega solo cuenta como hecha cuando están sus tres ficheros: si una ejecución se interrumpe, la siguiente completa la entrega que quedó a medias sin tocar lo ya publicado.

## Estructura

* `source_system.py`: la simulación del emisor (comercios, clientes y sus versiones, transacciones, episodios de fraude y etiquetas), sin escribir nada.
* `deliveries.py`: cuándo llega cada registro a la *landing zone*, los reintentos, los incumplimientos del contrato y el formato de los ficheros.
* `generate_data.py`: el punto de entrada; escribe las entregas pendientes.

Solo usa la biblioteca estándar de Python.

## Ejecución

En Databricks, con el *job* `data_generator` del *bundle* (`code/resources/data_generator.job.yml`), desde `code/`:

```bash
databricks bundle deploy
databricks bundle run data_generator
databricks bundle run data_generator --params hours=24
```

La primera orden de ejecución escribe la carga inicial; la segunda, las 24 entregas horarias siguientes. El despliegue crea el volumen de la *landing zone* (`code/resources/landing_zone.volume.yml`) antes que el *job*.

En local, desde `code/src/data_generator/`, escribe en una carpeta local que después se puede subir al volumen:

```bash
python generate_data.py --landing-zone-path /tmp/landing_zone --hours 24
databricks fs cp -r /tmp/landing_zone dbfs:/Volumes/workspace/credit_card_fraud/landing_zone
```

La carga inicial ocupa unos 1,2 GB y tarda alrededor de un minuto.
