# Seguimiento

*Definition of done* por fase: revisión hecha · informe registrado · mejoras integradas en `code/` · *snippets* regenerados · vídeos escritos · `/sync-check` limpio · cuestionario generado · trazabilidad actualizada.

| Fase | Unidad | Revisión | Código | *Snippets* | Vídeos | Cuestionarios |
|---|---|---|---|---|---|---|
| 0. Preparación (análisis de la referencia, estructura pedagógica, piloto) | — | ☐ | — | — | ☐ | — |
| 1. Estructura, config y utils | 3 | ☐ | ☐ | ☐ | ☐ | ☐ |
| 2. *Medallion* bronce/plata | 3 | ☐ | ☐ | ☐ | ☐ | ☐ |
| 3. *Medallion* oro | 3 | ☐ | ☐ | ☐ | ☐ | ☐ |
| 4. MLflow y experimentación | 4 | ☐ | ☐ | ☐ | ☐ | ☐ |
| 5. *Champion-challenger* | 4 | ☐ | ☐ | ☐ | ☐ | ☐ |
| 6. Inferencia, simulación y monitor | 5 | ☐ | ☐ | ☐ | ☐ | ☐ |
| 7. Unidades 1 y 2 (sin código propio) | 1-2 | — | — | — | ☐ | ☐ |

## Vídeos del plan sin respaldo en el código

Detectado el 2026-12-09 al contrastar `slides/docs/teaching-plan.md` con `code/`. En la revisión de cada fase se decide si se mejora el código o, justificándolo, se ajusta el vídeo.

* Vídeo 14 (particionado y organización del dato): solo hay un `cluster_by` en una tabla oro.
* Vídeo 15 (orquestación declarativa): depende de la revisión del *pipeline*; los README aún hablan de DLT.
* Vídeo 34 (aislamiento y reproducibilidad): solo semillas y parámetros dispersos.
* Vídeo 35 (utilidades, configuración y facilidad de prueba): no hay configuración centralizada ni *tests*.
* Vídeos 41 y 42 (*data profiling*): no hay código que cree el monitor.
* Vídeo 44 (orquestación de *jobs* y cadencias): el *bundle* no declara ningún *job*.
