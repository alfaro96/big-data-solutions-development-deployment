---
description: Revisa el código de una fase del proyecto (guiada + abierta) y genera el informe
argument-hint: <1-7>
---

Fase solicitada: $ARGUMENTS

1. Lee `code/docs/code-review-prompt.md` y determina los ficheros de la fase.
2. Delega en el agente `code-reviewer`.
3. Guarda el informe en `code/docs/reviews/phase-$ARGUMENTS.md`, que es local (Git lo ignora).
4. Resume los errores críticos y las decisiones que necesitan validación. **No apliques cambios en `code/` hasta que el responsable del proyecto los apruebe.**
