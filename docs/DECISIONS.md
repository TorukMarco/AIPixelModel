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

## D10. Clave única por sesión, solo en memoria

La clave se captura en un `useRef` del componente (memoria de la pestaña). El
campo visible se vacía tras el primer envío; las siguientes generaciones y
modificaciones reutilizan la clave en memoria sin volver a pegarla. Escribir una
clave nueva la reemplaza. No se usa localStorage, sessionStorage, cookies ni
archivos, y al cerrar o recargar la página la clave desaparece.

## D9. Pruebas sin cuota

Todas las pruebas automáticas usan generadores simulados y transportes HTTP simulados. La evaluación artística real queda condicionada a una clave proporcionada por el usuario fuera del repositorio.

## D11. Texto → comandos, no modelos de imagen (0.3)

Se conserva el pipeline actual tras verificar la documentación oficial de los
cinco proveedores. Los modelos de imagen (OpenRouter Images API, GPT Image,
Nano Banana, Stability, Hugging Face text-to-image) devuelven raster a resolución
fija y no pueden garantizar un lienzo exacto de 16/32/64 ni preservar ediciones
manuales como comandos. Los modelos de texto siguen siendo la opción correcta
para "dibujar píxel a píxel"; `capabilities.py` rechaza explícitamente los IDs
de modelos de imagen para que nunca se presenten como generadores de pixel art.

## D12. Credenciales por proveedor y clave de demo (0.3)

Cada proveedor tiene su propia variable (`GEMINI_API_KEY`, `OPENAI_API_KEY`,
`OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`). En local, una clave pegada en la UI
tiene prioridad; si no hay clave, se usa la del entorno del servidor. En la demo
pública se ignora cualquier clave del visitante y se usa únicamente
`DEMO_API_KEY` (o la clave del proveedor demo). Ninguna clave se envía al
frontend, se escribe en SQLite ni aparece en logs.

## D13. Errores de facturación del proveedor separados de la cuota del visitante (0.3)

HTTP 402 y 403 con marcador de límite de gasto se traducen a
`ProviderQuotaError` ("temporalmente indisponible", sin consumir usos). HTTP
429 sigue siendo `QuotaExceededError` en local; en la demo se reclasifica como
error del proveedor. El límite de 10 usos de Pixel Forge AI tiene códigos
propios (`demo_limit_reached`, `rate_limited`) y nunca se mezcla con la cuota
del proveedor.

## D14. Identidad anónima y concurrencia (0.3)

El visitante se identifica con una cookie aleatoria firmada (HMAC derivado de
`DEMO_API_KEY`); no se acepta un ID enviado por el cliente. La cookie se envía
incluso en respuestas de error para que un primer fallo no cambie de visitante.
Un `Lock` por visitante envuelve comprobación, llamada al proveedor y descuento,
de modo que 16 peticiones simultáneas no pueden superar 10 usos. La IP se
guarda solo como hash y los límites por IP se aplican antes de llamar al
proveedor. Las modificaciones con IA también consumen un uso porque efectúan
una llamada de pago al proveedor.

## D15. Secretos de demostración independientes (0.5)

`DEMO_COOKIE_SECRET` firma la cookie y `DEMO_IP_SALT` hashea la IP; ninguno se
deriva de `DEMO_API_KEY` ni tiene fallback. En modo demo, longitud < 32, valores
de ejemplo o igualdad con la clave hacen que la demo falle cerrada: no se
emiten cookies predecibles y `/api/config` informa `demo_available: false`.

## D16. API de mismo origen mediante rewrite de Next.js (0.5)

El navegador solo llama a `/api/*` en el origen del frontend; `next.config.ts`
redirige a `BACKEND_URL`. Así la cookie HttpOnly funciona sin `credentials`
cruzadas ni CORS permisivo. Se mantiene la opción de dos orígenes con CORS
exacto + credenciales, y `X-Forwarded-For` solo se acepta desde
`DEMO_TRUSTED_PROXY_IPS`.

## D17. Reservas de cuota en base de datos (0.5)

La comprobación y el descuento ya no son dos operaciones separadas protegidas
por un lock de proceso: `reserve()` inserta una reserva con `BEGIN IMMEDIATE`,
`confirm()` la convierte en uso y `release()` la libera si falla la generación.
Las reservas caducan solas. Dos stores que comparten archivo no pueden superar
el límite, incluso sin compartir locks en memoria. El rate limit por IP también
es una única transacción.

## D18. Dos interfaces, un motor (0.5)

`PixelForgeApp` elige `LocalStudio` o `DemoStudio` según `/api/config`. Ambos
comparten `usePixelForge`, `GenerationForm`, `EditorPanel`, `PixelCanvas` y
`EditorToolbar`. La separación es de presentación: no hay backend, render ni
contratos duplicados.
## D19. Recuperación de la 0.2 como base (2026-12)

Se recupera la versión 0.2 como base de desarrollo nuevo en la rama local
`recovery/0.2`, partiendo exactamente del commit de cierre
`dc02f6e9548d4b79604c0b4cf61d03e22eac0d19` (tag `v0.2.0`). Los respaldos permanecen
intactos. Los cambios de 0.3/0.4/0.5 no se incorporaban sin autorización
explícita; el 2026-12-21 el usuario autorizó push, README y la unificación
a `master` (ver D21). Prioridad: estabilizar la experiencia de 0.2 antes de añadir
funcionalidades.

## D20. Documentación y reglas para Antigravity (2026-12)

`AGENTS.md` en la raíz es el contexto permanente de los agentes (sin
frontmatter, siempre activo). Las reglas modulares viven en
`.agents/rules/*.md` con frontmatter YAML (`trigger` + `description`),
formato descubierto automáticamente por Google Antigravity. La documentación
de `docs/` sigue siendo la fuente de verdad técnica; `AGENTS.md` no duplica
los detalles, solo contexto y restricciones.


## D21. Unificación a `master` con autorización explícita (2026-12-21)

El usuario autorizó en un solo encargo: push de `feature/pattern-engine`,
README unificado que explica el programa, unificación a `master` y rama
limpia. La fusión se hizo con la rama de seguridad
`backup/pre-unificacion-7e-2026-12-21`, resolviendo los conflictos uniendo
la línea 0.2 + Pattern/Learning/Importadores con la evolución 0.3/0.4/0.5
(demo, robustez, estudios) sin descartar ninguno de los dos lados.
