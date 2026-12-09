# Unidad 1: Ciclo de vida de soluciones *big data*

> Diseño validado por el profesor el 2026-11-03. Los seis vídeos están escritos en `videos/` (pendientes de su revisión) y su temporización está en `timing.md`. Siguen la estructura de vídeo validada (apertura, tres bloques de decisión y cierre; ver `slides/CLAUDE.md`).

## Alcance

* Semanas: 1-2 · Vídeos: 6 · Fase del proyecto: ninguna (visión general; se anticipa el caso de fraude).
* Papel en la asignatura: dar el mapa. Cada vídeo plantea una decisión que las unidades 2-5 desarrollan; aquí se motiva y se nombra, no se enseña a fondo.

## Objetivos de aprendizaje

Al terminar la unidad, el estudiante es capaz de:

1. Explicar por qué un modelo que funciona no garantiza una solución que aporte valor, con tres causas: el sistema, la formulación del problema y la operación.
2. Describir las fases del ciclo de vida de una solución *big data*, sus bucles de vuelta atrás y lo que añade la operación (MLOps) a un proceso como CRISP-DM.
3. Identificar los roles, los artefactos y el criterio de «hecho» de cada fase, y usar los artefactos como interfaz entre roles.
4. Distinguir un *notebook* que funciona de un sistema en producción: versionado, automatización y reproducibilidad.
5. Justificar las piezas de una arquitectura de referencia (*medallion*, *feature store*, monitorización) por el problema que resuelve cada una.
6. Situar cada parte del proyecto de fraude (`code/`) en su fase del ciclo de vida.

## Diseño de los vídeos

| Sem. | Vídeo | Pregunta guía | Bloque 1 | Bloque 2 | Bloque 3 | Pregunta de cierre (prepara el cuestionario) |
|---|---|---|---|---|---|---|
| 1 | 1 · Por qué fallan los proyectos *big data* | ¿Por qué un proyecto con un buen modelo puede no aportar valor? | **El modelo funciona, el sistema no:** el código del modelo es una parte pequeña del sistema (Sculley et al., 2015). Decisión: medir el sistema, no solo el modelo | **Problema mal formulado:** optimizar la exactitud en un problema desbalanceado como el fraude. Decisión: la métrica de negocio antes que la técnica | **Nadie es dueño de producción:** sin monitorización, el fallo lo detecta el negocio (línea temporal de un fallo). Decisión: el despliegue no es el final | Ante un caso descrito, ¿cuál de las tres causas explica el fracaso? |
| 1 | 2 · Del problema de negocio al sistema | ¿Qué fases recorre una solución *big data* y por qué no son una secuencia? | **CRISP-DM:** fases y bucles de vuelta atrás (Chapman et al., 2000). Decisión: iterar en ciclos cortos frente a cascada | **Lo que CRISP-DM no cubre:** operar el modelo (despliegue continuo, monitorización, reentrenamiento). Decisión: el ciclo de vida incluye la operación | **El mapa del curso:** las cinco unidades como fases, y las cuatro fases del proyecto `code/` | ¿En qué fase se vuelve atrás ante un hallazgo concreto y por qué? |
| 1 | 3 · Roles, artefactos y entregables | ¿Quién produce qué en cada fase y cómo se pasa el testigo? | **Roles:** negocio, ingeniería de datos, ciencia de datos, ingeniería de ML/MLOps, plataforma y gobierno. Decisión: perfiles en T o especialistas según el tamaño del equipo | **Artefactos como interfaz:** documento de alcance, esquemas y contratos de datos, tablas por capa, experimentos y modelo registrado, *pipeline* de inferencia, monitor y alertas | **Criterio de «hecho» por fase.** Error típico: entregar un *notebook* como si fuera el producto | Dado un artefacto, ¿qué rol lo produce, quién lo consume y cuándo está terminado? |
| 2 | 4 · MLOps: de *notebook* a producción | ¿Qué le falta a un *notebook* que funciona para ser un sistema en producción? | **Niveles de madurez:** de lo manual a los *pipelines* automatizados y la entrega continua. Decisión: qué automatizar primero | **Versionar todo:** código (Git), datos (versiones de tablas Delta) y modelos (registro en Unity Catalog con MLflow) | **Reproducibilidad y automatización:** *jobs* y *bundles* como infraestructura como código (`code/databricks.yml`) | ¿Qué práctica de MLOps resuelve un problema de reproducibilidad descrito? |
| 2 | 5 · Arquitectura de referencia | ¿Cómo se organizan datos y modelos para que el sistema se pueda mantener? | **Medallion:** bronce, plata y oro, y por qué capas (reprocesar, calidad, consumo). Diagrama de flujo | **Feature store:** la misma definición de *features* para entrenar e inferir, frente al desajuste entre entrenamiento y servicio (*training-serving skew*) | **La monitorización como pieza de la arquitectura,** no como añadido: perfiles de datos y alertas | ¿Qué pieza de la arquitectura evita un problema descrito? |
| 2 | 6 · El caso de fraude de principio a fin | ¿Cómo encaja cada parte del proyecto en el ciclo de vida? | **El problema:** detección de fraude con inferencia por lotes cada dos horas y etiquetas que llegan tarde | **Recorrido por `code/`:** cada carpeta y *notebook* en su fase (diagrama, no código) | **Cómo se trabajará:** vídeos, cuestionario y sesión síncrona sobre `code/` cada semana | ¿En qué fase y en qué parte de `code/` se resolvería un requisito descrito? |

Hilado: cada vídeo cierra con la pregunta que abre el siguiente (1 → «entonces, ¿qué fases hay?»; 2 → «¿quién hace cada fase?»; 3 → «¿cómo llegan esos artefactos a producción?»; 4 → «¿cómo se organiza lo que se automatiza?»; 5 → «veámoslo en nuestro caso»; 6 → la unidad 2 empieza por el alcance y la viabilidad).

## Ficheros de `code/` que se enseñan

* Ninguno como código. El vídeo 4 menciona `code/databricks.yml` y el 6 recorre la estructura de `code/` (README y carpetas) con un diagrama.
* Fases del proyecto (README de `code/`): fase 1 = unidad 2, fase 2 = unidad 3, fase 3 = unidad 4 y fase 4 = unidad 5. El subtítulo «Fase X» de las diapositivas de código usa esa numeración.

## Errores típicos y casos reales a incluir

* Confundir un buen modelo con una buena solución (vídeo 1).
* Elegir la exactitud como métrica en un problema desbalanceado (vídeo 1; se desarrolla en la unidad 4).
* Considerar el despliegue como el final del proyecto (vídeos 1 y 4).
* Entregar un *notebook* como producto (vídeo 3).
* No poder reproducir un resultado porque no se versionaron los datos o el entorno (vídeo 4).
* Calcular las *features* de inferencia con código distinto al de entrenamiento (vídeo 5).
* Los casos de fallo son escenarios del dominio del fraude construidos para enseñar y se presentan como tales; no se citan cifras de fracaso de proyectos sin fuente primaria verificada.

## Fuentes (consultadas el 2026-11-03)

* Sculley et al. (2015), *Hidden Technical Debt in Machine Learning Systems*, NeurIPS (vídeo 1): verificada en el PDF (https://proceedings.neurips.cc/paper/2015/file/86df7dcfd896fcaf2674f757a2463eba-Paper.pdf). La leyenda de la figura 1 dice «Only a small fraction of real-world ML systems is composed of the ML code»; la diapositiva reproduce sus nueve componentes traducidos.
* Chapman et al. (2000), *CRISP-DM 1.0* (vídeo 2): las seis fases y que su orden no es rígido, confirmados con fuentes secundarias; el PDF original no se pudo descargar (403). **Pendiente:** comprobar las flechas de vuelta atrás del diagrama con la guía original antes de grabar.
* Google Cloud, *MLOps: Continuous delivery and automation pipelines in machine learning* (vídeo 4): niveles 0, 1 y 2 verificados en https://docs.cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning.
* Databricks (vídeos 4, 5 y 6): todas las afirmaciones están en `code/docs/databricks-reference.md` con su cita (*medallion*, historial de Delta, MLOps y patrones de despliegue, modelos en Unity Catalog, *feature engineering*, *bundles*, *data profiling* y alertas).

## Instrucciones del profesor

* (vídeo NN: ...)

## Decisiones tomadas

* 2026-11-03 · Los seis títulos del plan docente se mantienen. La unidad no muestra código: motiva y nombra lo que las unidades 2-5 desarrollan.
* 2026-11-03 · El vídeo 5 se titula «Arquitectura de referencia» (el plan añadía entre paréntesis sus tres piezas, que ahora son los bloques).
* 2026-11-03 · Las fuentes se citan en la diapositiva con `\source`; las de Databricks, por el título de su página de documentación.
* 2026-11-03 · Los escenarios de fallo son ilustrativos y así lo dicen las notas; los únicos datos del proyecto que se mencionan salen de su README y de sus *notebooks* (inferencia cada dos horas, alerta sobre el F1 de la clase fraude, conjunto de entrenamiento materializado, alertas de `alerts/`).

## No repetir de otras unidades

* Cálculo del ROI y viabilidad (unidad 2): aquí solo se dice que existe la fase.
* Detalle de cada capa *medallion*, *expectations*, SCD y *watermarks* (unidad 3): aquí solo el porqué de las capas.
* Métricas para desbalanceo, MLflow y *champion-challenger* (unidad 4): aquí solo se nombran.
* *Drift*, alertas y orquestación de *jobs* (unidad 5): aquí solo se motiva la monitorización.
