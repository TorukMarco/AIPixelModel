---
trigger: always_on
description: "Protección de la calidad artística de Pixel Forge AI: prompts, comportamiento de generación y de modificación por IA no se cambian sin autorización."
---

# Calidad artística y generación

1. **No cambiar los prompts artísticos** (`backend/app/gemini/prompts.py`,
   `PATCH_SYSTEM_PROMPT`) ni el esquema JSON de salida (`schema.py`) sin
   autorización explícita del usuario.
2. **No alterar el comportamiento de generación** (`POST /api/generate`) ni el
   de modificación por IA (`POST /api/modify`): los patches se aplican sobre la
   imagen existente y **deben preservar las ediciones manuales**; «Recuperar
   estado anterior» debe seguir revirtiendo el patch.
3. **No cambiar la interfaz** del editor (herramientas, zoom, cuadrícula,
   undo/redo, descarga PNG RGBA con resolución lógica original).
4. **Validación técnica ≠ calidad artística.** Las pruebas usan un proveedor
   simulado: no demuestran que el modelo genere mejores dibujos. La evaluación
   con proveedor real está **pendiente** en `docs/ART_EVALUATION.md`; nunca
   afirmes que la calidad artística esté validada sin evidencia registrada
   allí.
5. **No incorporar cambios de versiones posteriores** (0.3/0.4/0.5, beta
   pública) que afecten a prompts, generación o editor sin autorización.
