# Evaluación artística — 0.2

## Estado

**Pendiente de evaluación artística real.** No hay API key de IA en este entorno.
Las pruebas visuales se realizaron con un proveedor **simulado local** que genera
comandos deterministas (árbol con tronco, copa, capa de luz y cluster de brillo).
Eso valida el pipeline, **no demuestra que la calidad artística del modelo haya mejorado**.

Actualización 2026-12-09: la verificación **técnica** de la base recuperada
(`recovery/0.2`, commit `dc02f6e`) se repitió con éxito — 122 pruebas backend +
6 frontend, typecheck y build correctos (detalles en `docs/TESTING.md`). La
evaluación artística de abajo sigue **pendiente**: no ha cambiado su estado.

## Instrucciones de referencia

1. Árbol antiguo de fantasía.
2. Roca con cristales luminosos.
3. Arbusto con flores.
4. Pozo de piedra.
5. Casa pequeña de fantasía.

Cada una debe probarse en 16 × 16, 32 × 32 y 64 × 64 con una clave real del
proveedor configurado (`AI_PROVIDER=openai-compatible` para OpenRouter, o el que
elija el usuario).

### Nota sobre el modo local (FASE 7A, 2026-12-13)

Las cinco instrucciones anteriores **no son ejecutables en modo local**
(`fallback: "local"`): ese modo no tiene modelo, solo compone patrones
existentes de la biblioteca, así que no puede interpretar las descripciones.
Por eso la evaluación de arriba sigue **pendiente de una clave real** y no se
ha modificado su planteamiento. Como línea base visual alternativa se creó un
benchmark local con `pixel-art-forge` (8 assets, `audit` 64/64 PASS,
compatibilidad Godot verificada) documentado en
`docs/LOCAL_ART_BENCHMARK.md`.

## Criterios a evaluar

| Criterio | Qué revisar |
| --- | --- |
| Silueta | ¿Se reconoce el recurso de inmediato? ¿Proporciones equilibradas? |
| Paleta | ¿Colores limitados, coherentes y organizados por material? |
| Contraste | ¿Se separan tronco/copa, sombra/luz y detalles? |
| Iluminación | ¿Dirección de luz coherente y sombras consecuentes? |
| Agrupaciones | ¿Formas intencionales frente a píxeles aislados? |
| Limpieza | ¿Ausencia de ruido, desenfoque o antialiasing? |
| Resolución | ¿El detalle es apropiado para 16/32/64? |

## Resultados técnicos obtenidos (sin IA real)

Con el proveedor simulado se verificó:

- Generación a 16, 32 y 64 píxeles: el canvas adopta exactamente esas dimensiones.
- Paleta devuelta por el proveedor y mostrada como swatches en el editor.
- Dirección artística estructurada incluida en la respuesta.
- Edición manual: píxel pintado con el color seleccionado; borrado y cuentagotas.
- Deshacer y rehacer: el píxel vuelve a transparente y se restaura.
- Modificación por IA: el patch añade raíces y **conserva** el píxel pintado a mano.
- Recuperar estado anterior: elimina el patch pero mantiene la edición manual.
- Zoom: 8× → 9× cambia el tamaño CSS a 288 px en un lienzo de 32 px sin alterar `canvas.width`.
- Cuadrícula: se activa/desactiva con tamaño de celda igual al zoom.
- Descarga: PNG RGBA de 32 × 32, transparencia conservada, edición manual incluida.

Esto demuestra que 0.2 es funcional y editable; **no sustituye la evaluación artística**.

## Comparación MVP → 0.2 (capacidades, no calidad)

| Aspecto | MVP 0.1 | 0.2 |
| --- | --- | --- |
| Resolución | elegida por el modelo | selector 16/32/64, obligatoria en la respuesta |
| Comandos | 6 | 11 (contornos, elipses, cluster) |
| Paleta | solo mención en el prompt | campo validado + swatches en UI |
| Dirección artística | no estructurada | `art_direction` en la respuesta |
| Edición | ninguna | lápiz, borrador, cuentagotas, zoom, grid, undo/redo |
| Modificación IA | no | `/api/modify` con patches preservando ediciones |
| Descarga | PNG del backend | PNG desde el buffer editado |

## Cómo completar la evaluación

1. Arrancar backend con la configuración del proveedor y una clave real.
2. Generar las cinco instrucciones en las tres resoluciones. Puede usarse el
   script local `backend/scripts/eval_quality.py` (FASE 5b), que produce los
   PNG y los comandos en `docs/evaluation/` con la tabla pendiente de rellenar:

   ```powershell
   cd backend
   python scripts/eval_quality.py --confirm --api-key TU_CLAVE
   # o con la variable de entorno PIXEL_EVAL_API_KEY
   ```

   El script **requiere `--confirm`** (gasta cuota real), nunca guarda ni
   imprime la clave, y **no se ejecuta en las pruebas**. Solo genera
   materiales: no valida calidad por sí mismo.
3. Capturar capturas de pantalla y rellenar la tabla anterior con observaciones reales.
4. Comparar con el mismo prompt en el tag `v0.1.0-mvp`.
5. Registrar aquí los resultados; no marcar la mejora artística como verificada sin evidencia.

---

## 0.4 — Arnés reproducible + estado honesto

**Calidad artística NO validada automáticamente.** El correcto funcionamiento
técnico no implica calidad artística; las métricas estadísticas y las
representaciones ASCII **no** sustituyen la revisión visual. Este modelo no
puede inspeccionar imágenes; los artefactos se preparan para **revisión humana**.

### Arnés

`backend/scripts/art_eval.py` (sin proveedor nuevo; mismas validaciones + Pillow):

```powershell
cd backend
python -m scripts.art_eval --out ..\artifacts\art-eval                 # modo real; requiere clave válida
python -m scripts.art_eval --out ..\artifacts\art-eval --dry-run       # solo estructura; mocked; NO pixel art real
python -m scripts.art_eval --categories personajes,armas --sizes 16,32
```

Genera:

- **10 categorías × 16/32/64**: personajes, criaturas, objetos RPG, armas,
  entornos/naturaleza, iconos pequeños, transparencia, paleta pedida,
  composición, complejidad (con prompts reproducibles).
- PNG organizados `artifacts/art-eval/<categoria>/<slug>-<tamano>.png`.
- `contact-sheet.png`, `manifest.json`, `SCORING_TEMPLATE.md`.
- `manifest.json` incluye `artistic_quality_validated: false`, `dry_run`,
  `real_provider_used`, métricas técnicas y `failures` (no se ocultan).
- `--dry-run` usa un proveedor simulado **claramente etiquetado**; no produce
  arte real. Modo real requiere clave válida (no se incluye; no se escribe en disco).

### Criterios a evaluar (revisión humana 1–5)

Silueta reconocible; legibilidad a tamaño real; coherencia de paleta; contraste;
iluminación coherente; agrupaciones intencionales; limpieza sin ruido/AA;
resolución adecuada; fidelidad a la instrucción; transparencia correcta;
diferenciación de objetos; pixel art auténtico. (Ver `SCORING_TEMPLATE.md`.)

### Verificación previa con clave real (temporal, sin concluir calidad)

En una ronda previa con OpenRouter (modelo de texto gratuito), 14/15
generaciones fueron técnicamente válidas y conservaban tamaño; 1 fallo
`invalid_commands (palette: list_type)`; 3× `429`. **Eso no es una evaluación
artística.** No se marca mejora artística sin revisión visual humana.
