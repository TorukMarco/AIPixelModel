# Decisiones técnicas — 0.2

## D1. Evolucionar, no reconstruir

Se mantiene el repositorio y el commit base `v0.1.0-mvp`. La 0.2 se implementa sobre el código existente con commits incrementales.

## D2. Conservar el proveedor configurado

No se integra de nuevo Gemini ni se cambia de proveedor. Se mantiene `AI_PROVIDER` con tres adaptadores (`gemini`, `openai-compatible`, `anthropic`). El proveedor verificado por el usuario es OpenRouter mediante `AI_PROVIDER=openai-compatible`; el valor por defecto del código sigue siendo `gemini` y no se modifica.

## D3. Un estado editable basado en `Drawing` + píxeles

- El backend sigue siendo dueño del renderizado y del contrato `Drawing` (`width`, `height`, `background`, `commands`).
- Se añaden campos opcionales `palette` y `art_direction` sin romper respuestas antiguas.
- El frontend mantiene un buffer RGBA real para edición inmediata y conserva `commands` + `background` + ediciones manuales como estado serializable.
- El PNG descargado se genera desde el buffer editado del canvas; el backend sigue entregando el PNG original en `/api/generate`.

## D4. Dirección artística en una sola llamada

No se harán dos llamadas al proveedor. La respuesta estructurada incluirá la dirección artística y los comandos en el mismo JSON, para reducir coste, latencia y riesgo de inconsistencia.

## D5. Patches de IA sobre la imagen actual

Las modificaciones mediante IA se modelan como comandos absolutos que se aplican **sobre** el buffer actual (`render_over`), no como una nueva generación. El proveedor recibe como contexto el `Drawing` actual, la paleta y el registro de ediciones manuales. El resto del recurso permanece intacto porque el patch no borra el lienzo.

## D6. DSL aditivo

Los seis comandos del MVP se conservan con su semántica exacta. Se añaden variantes con esquema validado: `rect_outline`, `ellipse`, `ellipse_outline`, `polygon_outline` y `cluster`. La unión discriminada por `type` y `extra="forbid"` se mantienen.

## D7. Resolución controlada por el usuario

El selector envía `size` en la request. El backend obliga a que el `Drawing` devuelto tenga exactamente esa resolución. Si no se envía `size`, se conserva el comportamiento del MVP (el modelo elige entre 16/32/64).

## D8. Seguridad sin cambios

La clave sigue viajando solo en la petición, se borra del campo al enviar y no se guarda ni se registra. La validación estricta continúa ejecutándose antes de cualquier renderizado. No se añaden dependencias exclusivas del proveedor al motor de dibujo.

## D9. Pruebas sin cuota

Todas las pruebas automáticas usan generadores simulados y transportes HTTP simulados. La evaluación artística real queda condicionada a una clave proporcionada por el usuario fuera del repositorio.

## D10. Recuperación de la 0.2 como base (2026-12)

Se recupera la versión 0.2 como base de desarrollo nuevo en la rama local
`recovery/0.2`, partiendo exactamente del commit de cierre
`dc02f6e9548d4b79604c0b4cf61d03e22eac0d19` (tag `v0.2.0`). `master` (0.5) y
los respaldos permanecen intactos y no se les incorpora trabajo; no se
hacía push. Los cambios de 0.3/0.4/0.5 no se incorporan sin autorización
explícita. Prioridad: estabilizar la experiencia de 0.2 antes de añadir
funcionalidades.

## D11. Documentación y reglas para Antigravity (2026-12)

`AGENTS.md` en la raíz es el contexto permanente de los agentes (sin
frontmatter, siempre activo). Las reglas modulares viven en
`.agents/rules/*.md` con frontmatter YAML (`trigger` + `description`),
formato descubierto automáticamente por Google Antigravity. La documentación
de `docs/` sigue siendo la fuente de verdad técnica; `AGENTS.md` no duplica
los detalles, solo contexto y restricciones.
