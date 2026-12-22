# Proyecto: detección de fraude en tarjetas sobre Databricks

Proyecto de referencia de un sistema de ML en producción: *pipeline* *medallion*, *feature store*, experimentación y registro con MLflow, *champion-challenger*, inferencia por lotes, monitorización y servicio en tiempo real. Estas instrucciones las sigue Claude Code al trabajar en el proyecto y sirven también como guía de buenas prácticas para cualquier persona que lo mantenga.

Completan las reglas generales del `CLAUDE.md` de la raíz del repositorio (principio rector, idioma, redacción, formato, Git y seguridad), que también se aplican aquí.

## Fundamento técnico: documentación oficial de Databricks

Todo el código debe basarse en lo que la plataforma permite en **nuestra edición** y en lo que su documentación oficial recomienda.

* Fuente de verdad: `code/docs/databricks-reference.md`, mantenida por el agente `databricks-researcher` (`/research-databricks`).
* Las *skills* del *plugin* oficial de Databricks (`databricks@claude-plugins-official`) orientan, pero no son fuente de verdad: son genéricas y no garantizan lo que permite Free Edition. Lo que se use en el código debe estar en la referencia con su cita; si el *plugin* sugiere algo que no está, se investiga antes con `databricks-researcher`.
* Antes de revisar o modificar el código de una fase, comprueba que la referencia cubre sus capacidades, límites y buenas prácticas; si no, investiga primero.
* Edición: **Databricks Free Edition**. Community Edition está retirada: no uses su documentación ni asumas características de otra edición.
* Fuentes: para el código (APIs, patrones, buenas prácticas), la documentación general de Databricks para AWS (`docs.databricks.com/aws/en/`); para cómputo, permisos, cuotas y límites, la de Free Edition. Que algo no aparezca en las páginas de la edición no impide usarlo si la documentación general lo describe.
* Cita siempre URL y fecha. Si no puedes verificar algo, regístralo en «Preguntas abiertas»; no lo afirmes. Lo que requiera comprobarse en el *workspace* real se marca así.
* Ante conflicto entre una práctica genérica y la documentación oficial de la plataforma, prevalece la documentación, y se deja constancia.

## Bucle de trabajo por fase

1. Verificar o actualizar `code/docs/databricks-reference.md` para la fase (`/research-databricks`).
2. Revisar el código de la fase (`/review-phase <n>`, con el *prompt* de `code/docs/code-review-prompt.md`). El informe queda en `code/docs/reviews/phase-<n>.md`, solo en local (Git lo ignora): es la lista de trabajo de la fase y lo valida el responsable del proyecto antes de cambiar nada.
3. Aplicar las mejoras en una rama, con *commits* pequeños que expliquen qué cambia y por qué: son el registro de lo aplicado.

## Configuración de despliegue

* La configuración que depende de quien despliega (*host* del *workspace*, usuario) no se escribe en el repositorio: se toma del perfil de la CLI de Databricks o de las sustituciones del *bundle* (`${workspace.current_user.userName}`).

## Reglas del código

@docs/coding-standards.md
