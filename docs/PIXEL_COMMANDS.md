# Lenguaje de comandos de dibujo

El proveedor devuelve **únicamente** un objeto JSON con forma de `Drawing`. No hay
imágenes, Markdown, explicaciones ni campos adicionales.

## Estructura general

```json
{
  "width": 64,
  "height": 64,
  "background": null,
  "commands": [
    { "type": "rect", "x": 20, "y": 20, "width": 24, "height": 30, "color": "#8B4513" },
    { "type": "circle", "x": 32, "y": 16, "radius": 10, "color": "#F2C078" }
  ]
}
```

| Campo | Tipo | Reglas |
| --- | --- | --- |
| `width`, `height` | entero | Deben ser iguales y pertenecer a `{16, 32, 64}` |
| `background` | `#RRGGBB` o `null` | `null` = fondo transparente |
| `commands` | lista | Entre 1 y 512 elementos |

Todas las coordenadas son enteros. Los colores son cadenas hexadecimales
exactas de 6 dígitos (`#RRGGBB`); se rechazan formatos cortos, nombres de color,
enteros y cualquier otro valor. Cada comando debe tener exactamente los campos
indicados: los campos desconocidos se rechazan.

## Comandos

### `pixel`

Un píxel.

```json
{ "type": "pixel", "x": 12, "y": 7, "color": "#FFFFFF" }
```

### `line`

Línea recta de un píxel de grosor entre dos puntos.

```json
{ "type": "line", "x1": 4, "y1": 4, "x2": 12, "y2": 9, "color": "#336699" }
```

### `rect`

Rectángulo **relleno**. `(x, y)` es la esquina superior izquierda; `width` y
`height` deben ser positivos y la caja completa debe caber en el lienzo.

```json
{ "type": "rect", "x": 2, "y": 3, "width": 10, "height": 6, "color": "#8B4513" }
```

### `circle`

Círculo **relleno** centrado en `(x, y)`. La circunferencia completa debe caber
en el lienzo (`x ± radius`, `y ± radius`).

```json
{ "type": "circle", "x": 32, "y": 16, "radius": 8, "color": "#F2C078" }
```

### `polygon`

Polígono **relleno** definido por 3 a 24 puntos `[x, y]` en orden.

```json
{
  "type": "polygon",
  "points": [[10, 20], [20, 8], [30, 20]],
  "color": "#224422"
}
```

### `fill`

Relleno por inundación de la región 4-conectada que contiene `(x, y)` y tiene el
mismo color que ese píxel (incluida la transparencia).

```json
{ "type": "fill", "x": 0, "y": 0, "color": "#101010" }
```

## Rechazos

Se rechaza la respuesta completa (sin imagen parcial) cuando ocurre cualquiera de
estos casos:

- Tipo de comando desconocido o campo extra.
- Coordenadas fuera del lienzo, negativas, decimales, booleanas o como texto.
- Rectángulos, círculos o polígonos que se salen del lienzo.
- Colores inválidos.
- Dimensiones fuera de `{16, 32, 64}` o no cuadradas.
- Más de 512 comandos o más de 24 puntos en un polígono.
- JSON malformado, lista en lugar de objeto, campos ausentes o `commands` vacío.

La ejecución nunca interpreta código: el renderer solo conoce estos seis tipos y
usa Pydantic + Pillow, sin `eval`/`exec`.
