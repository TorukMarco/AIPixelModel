---
trigger: always_on
description: "Forma de trabajar en Pixel Forge AI: revisión previa del estado, cambios pequeños y no adelantar tareas no solicitadas."
---

# Desarrollo paso a paso

1. **Revisa el estado antes de tocar nada.** Ejecuta `git status` y
   `git log --oneline -5`; anota rama y HEAD. Lee `docs/CURRENT_TASK.md`
   (tarea activa y punto de continuidad), `docs/DECISIONS.md` y
   `docs/KNOWN_ISSUES.md`. Contexto completo en `AGENTS.md`.
2. **Solo la tarea solicitada.** No adelantes tareas no pedidas: sin
   funcionalidades nuevas, sin refactorizaciones, sin actualizar dependencias,
   sin renombrar proyectos ni cambiar la interfaz.
3. **Cambios pequeños y verificables.** Un paso a la vez; tras cada paso,
   verifica con las pruebas/typecheck correspondientes cuando el cambio lo
   requiera. Commits descriptivos en español (`tipo(alcance): descripción`).
4. **Sin inventar resultados.** Lo que no se ejecutó queda como pendiente;
   distingue siempre validación técnica de calidad artística real
   (`docs/ART_EVALUATION.md`).
5. **Si hay riesgo de pérdida de trabajo, detente** y explícalo antes de
   continuar.
