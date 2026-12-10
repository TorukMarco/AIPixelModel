# Lenguaje de comandos de dibujo — 0.2

> Versión de referencia: commit `dc02f6e9548d4b79604c0b4cf61d03e22eac0d19`
> (tag `v0.2.0`). Este es el contrato que debe preservarse; cambiarlo requiere
> autorización y sincronizar los cinco archivos indicados en `docs/KNOWN_ISSUES.md`.

El proveedor devuelve **únicamente** un objeto JSON con forma de `Drawing`. No hay
imágenes, Markdown, explicaciones ni campos adicionales.

## Estructura general

```json
{
  "width": 32,
  "height": 32,
  "background": null,
  "palette": ["#1B2A20", "#3E6B45", "#78A85C", "#D8E8A0"],
  "art_direction": {
    "resource_type": "árbol",
    "silhouette": "copa redondeada y tronco corto",
    "lighting": "luz desde la izquierda"
  },
  "commands": [
    { "type": "rect", "x": 14, "y": 20, "width": 4, "height": 10, "color": "#3E6B45" },
    { "type": "ellipse", "x": 16, "y": 12, "radius_x": 9, "radius_y": 8, "color": "#3E6B45" }
  ]
}
```

| Campo | Tipo | Reglas |
| --- | --- | --- |
| `width`, `height` | entero | Deben ser iguales y pertenecer a `{16, 32, 64}` |
| `background` | `#RRGGBB` o `null` | `null` = fondo transparente |
| `palette` | lista opcional | 1–16 colores `#RRGGBB`; si se envía, todos los comandos deben usarlos |
| `art_direction` | objeto opcional | `resource_type`, `silhouette`, `proportions`, `composition`, `materials`, `lighting`, `shadows`, `details` |
| `commands` | lista | Entre 1 y 512 elementos, ejecutados en orden |

Cuando el usuario elige una resolución, `width` y `height` deben coincidir
exactamente con ella; el backend rechaza cualquier otra respuesta.

Todas las coordenadas son enteros. Los colores son cadenas hexadecimales
exactas de 6 dígitos (`#RRGGBB`). Cada comando debe tener exactamente los campos
indicados: los campos desconocidos se rechazan.

## Comandos heredados del MVP

### `pixel`
```json
{ "type": "pixel", "x": 12, "y": 7, "color": "#FFFFFF" }
```

### `line`
```json
{ "type": "line", "x1": 4, "y1": 4, "x2": 12, "y2": 9, "color": "#336699" }
```

### `rect`
Rectángulo **relleno** desde la esquina superior izquierda.
```json
{ "type": "rect", "x": 2, "y": 3, "width": 10, "height": 6, "color": "#8B4513" }
```

### `circle`
Círculo **relleno** centrado en `(x, y)`.
```json
{ "type": "circle", "x": 32, "y": 16, "radius": 8, "color": "#F2C078" }
```

### `polygon`
Polígono **relleno** de 3 a 24 puntos `[x, y]` ordenados.
```json
{ "type": "polygon", "points": [[10, 20], [20, 8], [30, 20]], "color": "#224422" }
```

### `fill`
Relleno por inundación 4-conectado desde `(x, y)`.
```json
{ "type": "fill", "x": 0, "y": 0, "color": "#101010" }
```

## Comandos nuevos en 0.2

### `rect_outline`
Rectángulo de **solo contorno**, mismos parámetros que `rect`.

```json
{ "type": "rect_outline", "x": 2, "y": 3, "width": 10, "height": 6, "color": "#000000" }
```

### `ellipse`
Elipse **rellena** centrada en `(x, y)` con radios horizontales y verticales.

```json
{ "type": "ellipse", "x": 16, "y": 12, "radius_x": 9, "radius_y": 6, "color": "#78A85C" }
```

### `ellipse_outline`
Elipse de **solo contorno**, mismos parámetros que `ellipse`.

```json
{ "type": "ellipse_outline", "x": 16, "y": 12, "radius_x": 9, "radius_y": 6, "color": "#1B2A20" }
```

### `polygon_outline`
Polígono de **solo contorno**, mismos parámetros que `polygon`.

```json
{ "type": "polygon_outline", "points": [[10, 20], [20, 8], [30, 20]], "color": "#000000" }
```

### `cluster`
Grupo intencional de 1 a 128 píxeles del mismo color. Útil para hojas, vetas,
reflejos y texturas controladas sin recurrir a píxeles aislados aleatorios.

```json
{ "type": "cluster", "points": [[4, 4], [5, 4], [5, 5]], "color": "#D8E8A0" }
```

## Rechazos

Se rechaza la respuesta completa (sin imagen parcial) cuando ocurre cualquiera de
estos casos:

- Tipo de comando desconocido o campo extra.
- Coordenadas fuera del lienzo, negativas, decimales, booleanas o como texto.
- Figuras que se salen del lienzo.
- Colores inválidos o fuera de la paleta declarada.
- Dimensiones fuera de `{16, 32, 64}`, no cuadradas o distintas de la solicitada.
- Más de 512 comandos, más de 24 puntos en un polígono o más de 128 en un cluster.
- JSON malformado, lista en lugar de objeto, campos ausentes o `commands` vacío.

La ejecución nunca interpreta código: el renderer solo conoce estos tipos y usa
Pydantic + Pillow, sin `eval`/`exec`.
