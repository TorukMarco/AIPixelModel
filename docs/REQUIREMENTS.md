# AIPixelModel — Requisitos del MVP 0.1

## Alcance

La aplicación tiene exactamente cuatro elementos funcionales en una única pantalla:

1. Campo «API key de tu IA» (tipo contraseña, obligatorio).
2. Campo «¿Qué quieres crear?» (área de texto, obligatoria, en español).
3. Botón «Crear» (estado de carga, sin solicitudes duplicadas).
4. Lienzo de pixel art con botón «Descargar PNG».

No hay menús, paneles secundarios, cuentas, configuración avanzada, galerías,
capas, historial ni herramientas manuales.

## Restricciones funcionales

- Lienzo máximo: 64 × 64 píxeles. Resoluciones permitidas: 16 × 16, 32 × 32 y 64 × 64.
- El proveedor **no** genera la imagen final: devuelve comandos de dibujo estructurados.
- El backend valida los comandos y Pillow genera una imagen RGBA real.
- Fondo transparente por defecto (`background: null`).
- Escalado visual con `image-rendering: pixelated`; sin suavizado ni interpolación.
- La descarga conserva la resolución lógica y la transparencia.
- Sin base de datos, sin persistencia, sin datos de ejemplo presentados como reales.

## Seguridad y errores

- La clave se envía al backend solo al pulsar «Crear» y se borra del campo al enviarla.
- No se guarda en localStorage, sessionStorage, cookies, archivos ni logs.
- No se incluye ninguna clave real en el código.
- CORS limitado a `http://localhost:3000` y `http://127.0.0.1:3000`.
- Límite de 1000 caracteres para la descripción y de 512 comandos de dibujo.
- Errores comprensibles en español: API key incorrecta, cuota agotada, conexión,
  modelo no disponible, respuesta inválida, comandos inválidos y error de renderizado.
- Ninguna respuesta de error incluye la API key ni el cuerpo de la petición.

## Criterios de aceptación

1. Frontend y backend arrancan.
2. El usuario pega su clave y escribe una instrucción.
3. «Crear» realiza la petición real al proveedor configurado.
4. El proveedor devuelve comandos estructurados y el backend los valida.
5. Pillow genera la imagen real y el frontend la muestra.
6. La imagen mide como máximo 64 × 64 píxeles.
7. «Descargar PNG» funciona y conserva transparencia y resolución.
8. Los errores se comunican correctamente.
9. Las pruebas automáticas pasan (96 pruebas).
