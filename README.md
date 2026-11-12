# BioScan · MVP funcional

Plataforma web (API + dashboard) que automatiza la caracterización de nanopartículas en
imágenes SEM/TEM: segmenta las partículas, las mide (diámetro equivalente, circularidad,
relación de aspecto), calcula estadísticas (media, mediana, D10/D50/D90), guarda el historial
en SQLite y exporta CSV, Excel y PDF. Además registra los datos del piloto (cronómetros,
validación contra referencia manual, disposición a pagar) y calcula los indicadores del PMV
directamente desde la base de datos.

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Uso

| Qué | Comando | Dirección |
|---|---|---|
| Dashboard (Streamlit) | `streamlit run app.py` | http://localhost:8501 |
| API REST (FastAPI) | `uvicorn bioscan.api:app --reload --port 8000` | http://localhost:8000/docs |
| Indicadores del PMV | `python report.py` | tabla en Markdown |
| Pruebas automáticas | `python -m unittest discover -s tests -t . -v` | 23 pruebas |
| Imágenes sintéticas de prueba | `python tools/make_synthetic.py --salida data/sinteticas --n 6` | |

El dashboard y la API usan la misma capa de servicio (`bioscan/service.py`) y la misma base
(`data/bioscan.db`; se puede cambiar con la variable `BIOSCAN_DB`). Las imágenes de cada paso
del pipeline se guardan en `data/resultados/` (variable `BIOSCAN_RESULTADOS`).

## Flujo de trabajo del piloto

1. **Procesar lote** (dashboard o `POST /lotes`): subir imágenes, indicar la escala en nm/px
   (o calibrarla con la barra de escala: longitud en px y valor en nm) y ajustar los parámetros.
2. **Validar** contra la referencia manual: el CSV `x,y` (centros de partículas) que genera
   `herramienta_ground_truth.py` se sube en la validación del dashboard o con
   `POST /analisis/{id}/validar`. Se guardan exactitud, precisión y recall (VP, FP, FN).
3. **Cronómetros**: registrar el tiempo del análisis manual del mismo lote y el tiempo del flujo
   completo con BioScan (`PUT /lotes/{id}/tiempos` o el formulario del dashboard). El tiempo de
   procesamiento automático se mide solo.
4. **Disposición a pagar** (`POST /wtp` o formulario del dashboard): monto en COP por año, un
   registro por grupo.
5. **Indicadores**: `python report.py` o la página «Indicadores del piloto». Si falta un dato,
   el indicador sale como **SIN DATOS**; el sistema no estima ni rellena.

### Definición de las métricas de validación

Se comparan las partículas detectadas con la referencia manual (centros marcados a mano):
VP = detecciones que contienen un centro de referencia; FP = detecciones sin centro;  
FN = centros sin detección (incluye partículas fusionadas por la segmentación).

- Precisión = VP / (VP + FP)
- Recall = VP / (VP + FN)
- Exactitud = VP / (VP + FP + FN)

## Estructura

```
app.py                  dashboard Streamlit
bioscan/pipeline.py     visión por computador (OpenCV + scikit-image)
bioscan/metrics.py      exactitud, precisión y recall
bioscan/db.py           esquema SQLite
bioscan/service.py      lógica común (lotes, validación, exportación)
bioscan/indicadores.py  indicadores del PMV desde SQLite
bioscan/api.py          API REST (FastAPI)
report.py               tabla de indicadores por consola
tools/make_synthetic.py generador de imágenes sintéticas con referencia exacta
tools/herramienta_ground_truth.py  marcar a mano los centros de las partículas (genera el CSV de referencia)
tests/                  pruebas automáticas
docs/diagramas/         diagramas de flujo, pipeline, arquitectura y modelo de datos (.dot, .png, .svg)
docs/capturas/          capturas del dashboard funcionando con datos sintéticos de prueba
```

## Limitaciones conocidas (leer antes de usar los resultados)

- **Las pruebas automáticas usan imágenes sintéticas.** En las 6 imágenes de `data/sinteticas/`
  (partículas nítidas sobre fondo oscuro, muy fáciles) el pipeline obtiene precisión 1,0 y recall
  0,997 (389 de 390 partículas), pero eso solo demuestra que el software funciona; **no es una
  validación con muestras reales y no debe presentarse como resultado del piloto.**
- El pipeline es clásico (umbral + watershed), sin aprendizaje automático. Funciona bien con
  partículas aisladas o con poco solapamiento y buen contraste. En imágenes densas, con partículas
  muy pequeñas o con fondo texturizado la segmentación se degrada: es el riesgo técnico previsto
  en el Anexo 6. Hay que ajustar polaridad, umbral (Otsu o adaptativo), sensibilidad de separación
  y tamaño mínimo con las imágenes reales del laboratorio, y reportar los resultados medidos.
- La escala (nm/px) debe ser correcta; de ella dependen todos los diámetros en nm.
- El indicador «Costos frente a ingresos» no se calcula en el sistema (las horas y los costos de
  operación se registran aparte).
- Los datos de los usuarios piloto se registran con códigos anónimos («Grupo 1», «Grupo 2»…),
  en línea con la Ley 1581 de 2012.
