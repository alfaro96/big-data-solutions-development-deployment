# Desarrollo y Despliegue de Soluciones Big Data

Este repositorio contiene la implementación de referencia para el diseño, desarrollo y despliegue de una arquitectura de datos moderna y escalable, orientada a la **detección de fraude en tarjetas de crédito**.

El proyecto está diseñado para ejecutarse en el ecosistema de **Databricks** (compatible con Free Edition y Premium) y aplica las mejores prácticas de ingeniería de datos y aprendizaje automático a lo largo de todo el ciclo de vida del dato.

---

## Fases del proyecto

El desarrollo de esta solución se divide en las cuatro etapas clave de un proyecto *big data* real:

* **Fase 1: Alcance y viabilidad:** Definición del caso de uso, cálculo del retorno de inversión y justificación de la arquitectura.
* **Fase 2: Preparación y gestión de datos:** Ingesta, limpieza, enriquecimiento y creación del *feature store* utilizando programación declarativa con Lakeflow Spark Declarative Pipelines y la arquitectura *medallion*. [Ver detalles del *pipeline* aquí](./src/medallion_pipeline/README.md).
* **Fase 3: Modelado y experimentación:** Entrenamiento de modelos de aprendizaje automático con Spark MLlib, seguimiento de métricas y gestión del ciclo de vida del modelo mediante MLflow.
* **Fase 4: Despliegue y monitorización:** Puesta en producción del modelo mediante inferencia en *batch* cada dos horas sobre `gold_transaction_spine_inference`, integración continua con el patrón *champion-challenger* y monitorización de degradación (*data drift* y *concept drift*) mediante el *data profiling* de Databricks. Las métricas de rendimiento y equidad se actualizan automáticamente en cada ciclo del *pipeline* y una alerta sobre el *F1-score* de la clase fraude notifica al equipo cuando el modelo requiere reentrenamiento.

---

## Estructura general del repositorio

```text
├── .vscode/  # Configuraciones del entorno visual
├── notebooks/  # *Notebooks* interactivos para análisis, modelado y despliegue
├── alerts/  # Consultas que alimentan las alertas para monitorización del modelo
├── resources/  # Infraestructura como código (definiciones de clústeres, etc.) y dashboards
├── src/  # Código fuente principal del proyecto
│   ├── data_generator/  # Generador de datos que simula el sistema de origen
│   ├── fraud_model/  # Partición, preprocesado, evaluación y promoción del modelo, y columnas monitorizadas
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

### 3. Configurar la *landing zone* (Unity Catalog)

Antes de ejecutar cualquier código, el entorno de ingesta debe estar preparado:

1. Ve a `Catalog` en la barra lateral.
2. Selecciona el catálogo `workspace`.
3. Crea un esquema llamado `credit_card_fraud` (o el correspondiente a tu proyecto).
4. Dentro del esquema, crea un volumen llamado `landing_zone`.
5. Escribe los datos en el volumen con el generador de datos (`code/src/data_generator/README.md`), que simula el sistema de origen y cumple `code/docs/data-contract.md`.

## Comprobaciones antes de cada *commit*

Con las dependencias de desarrollo instaladas (grupo `dev` de `pyproject.toml`; por ejemplo, `pip install --group dev` con pip 25.1 o posterior), ejecuta desde `code/`:

```bash
ruff format .
ruff check .
pytest
```

## Licencia

Este repositorio se comparte con fines educativos y de referencia. Eres libre de usar, adaptar y escalar el código como plantilla base para tus propios proyectos.
