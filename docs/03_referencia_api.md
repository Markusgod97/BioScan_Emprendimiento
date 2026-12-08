# 03 · Referencia de la API REST

Servicio: **BioScan API v1.2.0** (FastAPI). Especificación máquina-legible: [`openapi.json`](openapi.json).
Documentación interactiva al ejecutarla: `/docs` (Swagger UI) y `/redoc`.

```bash
uvicorn bioscan.api:app --host 0.0.0.0 --port 8000
```

> **Nota de despliegue.** En Streamlit Community Cloud solo se publica el panel. La API requiere un host que ejecute
> contenedores o procesos propios (ver [06](06_despliegue_y_operacion.md), opción B, servicio `api`).

## 1. Autenticación

| Configuración | Comportamiento |
|---|---|
| `BIOSCAN_API_KEY` **sin definir** | La API es abierta (úsala solo en local o en una red privada) |
| `BIOSCAN_API_KEY` definida | Toda ruta, salvo `GET /health`, exige la cabecera `X-API-Key: <clave>`; si falta o no coincide → `401` con `WWW-Authenticate: ApiKey`. Si la clave configurada es la de la plantilla (empieza por `CAMBIAR`) → `503` en todas las rutas salvo `/health` |

La clave se compara en tiempo constante (`hmac.compare_digest`). **La clave de API da acceso a todos los lotes de todos los grupos** (equivale al rol administrador):
no la compartas con usuarios de grupo ni la incluyas en código del lado del cliente.

## 2. Convenciones

- Cuerpos de entrada: `multipart/form-data` para subir archivos; `application/json` para `PUT /lotes/{id}/tiempos`.
- Salida: JSON (UTF-8), salvo exportaciones (`text/csv`, `.xlsx`, `application/pdf`) e imágenes (`image/png`).
- Errores: `{"detail": "mensaje en español"}` con `400` (entrada inválida), `401` (clave), `503` (clave de plantilla sin cambiar), `404` (no existe), `422` (formato del cuerpo o de la ruta).
- Límites: 100 archivos por petición, 60 MB por archivo, 50 megapíxeles por imagen (`BIOSCAN_MAX_MEGAPIXELES`).

## 3. Endpoints

| Método | Ruta | Descripción | Respuestas |
|---|---|---|---|
| GET | `/health` | Estado del servicio y versión (abierto) | 200 |
| POST | `/lotes` | Analiza un lote de imágenes y lo guarda | 201, 400, 401, 422 |
| GET | `/lotes` | Lista los lotes | 200 |
| GET | `/lotes/{lote_id}` | Detalle del lote con sus análisis | 200, 404 |
| DELETE | `/lotes/{lote_id}` | Elimina el lote, sus mediciones y sus imágenes | 204, 404 |
| PUT | `/lotes/{lote_id}/tiempos` | Registra cronómetros (manual y flujo con BioScan) | 200, 400, 422 |
| GET | `/lotes/{lote_id}/exportar/{formato}` | Exporta (`csv`, `xlsx` o `pdf`) | 200, 400, 404 |
| GET | `/analisis/{analisis_id}` | Estadísticas de una imagen | 200, 404 |
| GET | `/analisis/{analisis_id}/particulas` | Mediciones por partícula | 200, 404 |
| GET | `/analisis/{analisis_id}/imagen/{paso}` | PNG del paso (`1_original`, `2_preprocesada`, `3_binaria`, `4_distancia`, `5_segmentacion`) | 200, 400, 404 |
| POST | `/analisis/{analisis_id}/validar` | Compara con una referencia manual (CSV `x,y`) | 200, 400, 404 |
| GET | `/indicadores` | Indicadores del PMV (con «SIN DATOS» donde falte información) | 200 |

### 3.1 `POST /lotes`

Campos del formulario:

| Campo | Tipo | Obligatorio | Descripción |
|---|---|:-:|---|
| `grupo` | texto | sí | Código anónimo del grupo piloto («Grupo 1») |
| `nombre` | texto | sí | Nombre del lote |
| `archivos` | archivo(s) | sí | Imágenes PNG/JPG/TIFF (repetir el campo por cada una) |
| `nm_por_px` | número | no | Escala conocida |
| `barra_px`, `barra_nm` | número | no | Calibración con barra de escala (se usan si no hay `nm_por_px`) |
| `particulas_claras` | `true`/`false` | no | Polaridad (por defecto `true`) |
| `metodo_umbral` | `otsu`/`adaptativo` | no | Método de umbral (por defecto `otsu`) |
| `separar_aglomerados` | `true`/`false` | no | Por defecto `true` |
| `sensibilidad_separacion` | número > 0 | no | `h` de las h-máximas: menor = separa más (3,0 · 2,0 · 1,0) |
| `area_min_px` | entero ≥ 1 | no | Tamaño mínimo (px²), por defecto 30 |
| `recorte_inferior_px` | entero ≥ 0 | no | Banda inferior a recortar |
| `excluir_bordes` | `true`/`false` | no | Por defecto `false` |
| `tiempo_manual_s` | número | no | Cronómetro manual del mismo lote |

Respuesta `201`:

```json
{
  "lote_id": 1,
  "analisis_ids": [1, 2, 3],
  "n_imagenes": 3,
  "tiempo_proceso_s": 1.73,
  "errores": []
}
```

`errores` lista las imágenes que no se pudieron analizar (`{"archivo", "error"}`); el resto del lote sí se guarda.
Si ninguna se puede analizar → `400` y no se guarda nada.

### 3.2 `POST /analisis/{id}/validar`

Sube `referencia` (CSV con columnas `x,y`, con o sin encabezado). Los centros fuera del área analizada se ignoran. Devuelve (y guarda en el análisis) —los valores del ejemplo son ilustrativos—:

```json
{"vp": 55, "fp": 0, "fn": 0, "n_referencia": 55, "n_detectadas": 55,
 "precision": 1.0, "recall": 1.0, "exactitud": 1.0}
```

### 3.3 `PUT /lotes/{id}/tiempos`

```json
{"manual_s": 5400, "bioscan_usuario_s": 900}
```
Ambos campos son opcionales y deben ser > 0; solo se modifican los enviados. Respuesta: `{"lote_id", "tiempo_manual_s", "tiempo_bioscan_usuario_s"}`.

## 4. Ejemplo completo (curl)

```bash
API=http://localhost:8000
KEY="mi-clave"                      # omitir -H si no se configuró BIOSCAN_API_KEY

# 1) analizar un lote con escala conocida
curl -s -X POST "$API/lotes" -H "X-API-Key: $KEY" \
  -F grupo="Grupo 1" -F nombre="Lote A" -F nm_por_px=2.5 \
  -F archivos=@muestra1.png -F archivos=@muestra2.png

# 2) leer el resultado y las mediciones
curl -s -H "X-API-Key: $KEY" "$API/lotes/1"
curl -s -H "X-API-Key: $KEY" "$API/analisis/1/particulas"

# 3) validar contra la referencia manual
curl -s -X POST "$API/analisis/1/validar" -H "X-API-Key: $KEY" -F referencia=@referencia_muestra1.csv

# 4) exportar
curl -s -H "X-API-Key: $KEY" "$API/lotes/1/exportar/xlsx" -o lote1.xlsx
```

## 5. Ejemplo en Python

```python
import httpx

api, cab = "http://localhost:8000", {"X-API-Key": "mi-clave"}
with httpx.Client(base_url=api, headers=cab, timeout=120) as c:
    r = c.post("/lotes", data={"grupo": "Grupo 1", "nombre": "Lote A", "nm_por_px": "2.5"},
               files=[("archivos", ("m1.png", open("muestra1.png", "rb"), "image/png"))])
    r.raise_for_status()
    lote = r.json()["lote_id"]
    print(c.get(f"/lotes/{lote}").json())
```

## 6. Versionado y compatibilidad

La versión se publica en `/health` y en `openapi.json` (`info.version`) y sigue el versionado semántico ([CHANGELOG](../CHANGELOG.md)).
Mientras la versión mayor sea 1, los cambios que rompen la compatibilidad se anuncian en el CHANGELOG antes de aplicarse.
