# 02 · Arquitectura y diseño

Producto: **BioScan v1.2.0**

## 1. Visión general

BioScan es un **monolito modular** en Python: una capa de servicio única (`bioscan/service.py`) contiene
toda la lógica y la comparten dos interfaces —el panel web (Streamlit) y la API REST (FastAPI)—. Los datos
viven en SQLite y las imágenes de cada paso del análisis, en disco. Se eligió esta forma por el alcance
(desarrollo individual, 12 semanas, piloto pequeño) y para poder desplegarlo con un solo proceso o un solo contenedor
(ver [ADR-001](adr/ADR-001-monolito-modular.md)).

### 1.1 Contexto del sistema

```mermaid
flowchart LR
    U([Usuario piloto<br/>navegador]) -->|HTTPS| D
    A([Administrador<br/>navegador]) -->|HTTPS| D
    I([Integrador<br/>script / app]) -->|HTTPS + X-API-Key| API
    subgraph BioScan
      D[Panel web<br/>Streamlit :8501]
      API[API REST<br/>FastAPI :8000]
      S[[Capa de servicio<br/>bioscan/service.py]]
      D --> S
      API --> S
      S --> P[Pipeline de visión<br/>OpenCV + scikit-image]
      S --> DB[(SQLite<br/>bioscan.db)]
      S --> FS[(Imágenes de resultado<br/>resultados/)]
    end
```

### 1.2 Módulos

| Módulo | Responsabilidad | Depende de |
|---|---|---|
| `app.py` | Panel Streamlit: acceso, páginas (Panel general, Procesar, Historial, Indicadores, Administración), límites de carga | `service`, `acceso`, `indicadores`, `ui` |
| `bioscan/ui.py` | Estilo visual del prototipo (CSS) y componentes HTML (chips, barras, tablas, tarjetas); escapa todo texto de usuario; no importa Streamlit | — (solo biblioteca estándar) |
| `bioscan/acceso.py` | Roles y autenticación por código; lee secretos de Streamlit o variables de entorno | — (solo biblioteca estándar) |
| `bioscan/api.py` | API REST, clave de API, límites de carga, traducción de errores a HTTP | `service`, `indicadores` |
| `bioscan/service.py` | Casos de uso: analizar lote, consultar, validar, cronómetros, exportar, borrar, respaldar, restaurar | `pipeline`, `metrics`, `db` |
| `bioscan/pipeline.py` | Visión por computador: de imagen a partículas medidas y a las cinco imágenes del paso a paso | OpenCV, scikit-image, SciPy, NumPy |
| `bioscan/metrics.py` | VP/FP/FN, exactitud, precisión y recall frente a la referencia manual | NumPy |
| `bioscan/indicadores.py` | Indicadores del PMV a partir de SQLite (con «SIN DATOS») | `db`, pandas |
| `bioscan/db.py` | Esquema y conexión SQLite (claves foráneas, espera ante bloqueos) | `sqlite3` |
| `report.py` | Tabla de indicadores por consola | `indicadores` |
| `tools/` | Imágenes sintéticas con referencia exacta; marcador de *ground truth*; medición de rendimiento | — |

Regla de dependencias: **la interfaz (`app.py`, `api.py`) no ejecuta el análisis ni consulta SQLite por su cuenta**: pide todo a `service`
(y a `indicadores`, que lee de SQLite). Del `pipeline` solo importa el tipo `Parametros` y la función `calibrar_escala`, que son configuración, no análisis.
Así el panel y la API no pueden divergir.

Diagramas complementarios en Graphviz: [`01_flujo_procesamiento`](diagramas/01_flujo_procesamiento.png),
[`02_flujo_piloto`](diagramas/02_flujo_piloto.png), [`03_pipeline_vision`](diagramas/03_pipeline_vision.png),
[`04_arquitectura`](diagramas/04_arquitectura.png), [`05_modelo_datos`](diagramas/05_modelo_datos.png).

## 2. Flujo de «Procesar lote»

```mermaid
sequenceDiagram
    actor U as Usuario
    participant UI as Panel (app.py)
    participant S as service.analizar_lote
    participant P as pipeline.analizar_imagen
    participant DB as SQLite
    participant FS as Disco (resultados/)
    U->>UI: imágenes + escala + configuración
    UI->>UI: valida límites (nº, MB)
    UI->>S: grupo, nombre, [(archivo, bytes)], parámetros
    S->>S: valida texto y escala
    loop por cada imagen
        S->>S: decodifica y verifica megapíxeles
        S->>P: imagen, nm/px, parámetros
        P-->>S: Resultado (partículas, estadísticas, pasos, avisos)
    end
    alt todas fallaron
        S-->>UI: error (no se guarda nada)
    else al menos una válida
        S->>DB: lote + análisis + partículas (una transacción)
        S->>FS: 5 PNG por análisis + etiquetas.npz
        S-->>UI: id del lote
        UI-->>U: resultado, paso a paso, histograma
    end
```

## 3. Pipeline de visión por computador

Método clásico, determinista y explicable (por eso es posible mostrar cada etapa). Parámetros en `pipeline.Parametros`.

| Etapa | Qué hace | Funciones | Parámetros que influyen |
|---|---|---|---|
| 1. Grises y recorte | Convierte a escala de grises (normaliza si no es 8 bits) y recorta la banda inferior del microscopio | `cv2.cvtColor` | `recorte_inferior_px` |
| 2. Preprocesado | Invierte si las partículas son oscuras; suavizado gaussiano; resta de fondo (gaussiana grande) para iluminación irregular; CLAHE (`clip=2.0`, mosaico 8×8) | `cv2.GaussianBlur`, `cv2.createCLAHE` | `particulas_claras`, `sigma` (1,5), `sigma_fondo` (40) |
| 3. Segmentación | Umbral de Otsu o adaptativo (bloque ≥ 31 px); apertura y cierre morfológicos (elipse 3×3); relleno de huecos; elimina objetos pequeños | `cv2.threshold`/`adaptiveThreshold`, `scipy.ndimage`, `skimage.morphology` | `metodo_umbral`, `area_min_px` (30) |
| 4. Transformada de distancia | Distancia de cada píxel al fondo; sus máximos señalan los centros de partículas | `cv2.distanceTransform` | — |
| 5. Separación y medición | Marcadores = h-máximas de la distancia suavizada; *watershed* sobre `-distancia`; `regionprops` por etiqueta | `morphology.h_maxima`, `segmentation.watershed`, `measure.regionprops` | `separar_aglomerados`, `sensibilidad_separacion` (h: 3,0 baja · 2,0 media · 1,0 alta), `excluir_bordes` |

**Medidas por partícula:** diámetro equivalente (`equivalent_diameter_area`), circularidad
`min(1, 4π·A/P²)`, relación de aspecto (eje mayor/eje menor), centroide, área y marcas «de aglomerado» y «toca el borde».
**Estadísticas por imagen:** media, mediana, D10/D50/D90 (percentiles 10/50/90), circularidad media y relación de aspecto media.
**Unidad:** nm si hay escala (nm/px conocido o calibrado con la barra), píxeles en caso contrario.

### 3.1 Controles de calidad (no inventar resultados)

| Situación detectada | Constante | Comportamiento |
|---|---|---|
| Imagen casi uniforme (σ < 2,0) | `STD_MIN` | Resultado vacío con aviso |
| Segmentación sin regiones | — | Resultado vacío con aviso (revisar polaridad o tamaño mínimo) |
| Primer plano > 90 % de la imagen | `FRACCION_MAX_PRIMER_PLANO` | Resultado vacío con aviso (polaridad o umbral inadecuados) |
| Separación primer plano/fondo < 0,4 σ | `SEPARACION_BLOQUEO` | Se bloquea: no hay estructura distinguible del ruido |
| Separación entre 0,4 y 0,8 σ | `SEPARACION_AVISO` | Se entrega el resultado con aviso de revisar a ojo |

### 3.2 Limitaciones del método
Se degrada con imágenes **densas**, partículas muy pequeñas, bajo contraste o fondo texturizado. Es el riesgo técnico
previsto en el Anexo 6; la mitigación es validar contra referencia manual (R3) y ajustar parámetros con imágenes reales.
La alternativa de modelos de aprendizaje profundo queda fuera del alcance actual ([ADR-003](adr/ADR-003-pipeline-clasico-sin-aprendizaje.md)).

## 4. Modelo de datos

```mermaid
erDiagram
    LOTES ||--o{ ANALISIS : contiene
    ANALISIS ||--o{ PARTICULAS : detecta
    LOTES {
        int id PK
        text grupo "código anónimo"
        text nombre
        text creado "AAAA-MM-DD HH:MM:SS"
        real nm_por_px
        int n_imagenes
        real tiempo_proceso_s "medido por el sistema"
        real tiempo_manual_s "cronómetro manual"
        real tiempo_bioscan_usuario_s "cronómetro con BioScan"
        text parametros_json
    }
    ANALISIS {
        int id PK
        int lote_id FK
        text archivo
        text unidad "nm o px"
        int n_particulas
        int n_aglomerados
        real diametro_medio
        real diametro_mediano
        real d10
        real d50
        real d90
        real circularidad_media
        real relacion_aspecto_media
        real tiempo_proceso_s
        text advertencias
        int vp
        int fp
        int fn
        real exactitud
        real precision_
        real recall
        text validado_en
    }
    PARTICULAS {
        int id PK
        int analisis_id FK
        int etiqueta
        real x
        real y
        int area_px
        real diametro_px
        real diametro_nm
        real circularidad
        real relacion_aspecto
        int de_aglomerado
        int toca_borde
    }
```

- **Integridad:** `PRAGMA foreign_keys = ON`; `ON DELETE CASCADE` desde `lotes` hasta `particulas`: borrar un lote elimina todo lo derivado.
- **Índices:** `ix_analisis_lote (lote_id)` e `ix_particulas_analisis (analisis_id)`.
- **Campos de validación** (`vp`, `fp`, `fn`, `exactitud`, `precision_`, `recall`, `validado_en`) son `NULL` hasta que se sube una referencia: así los indicadores saben si hay datos.
- **Imágenes en disco:** `resultados/lote_<id>/analisis_<id>/{1_original…5_segmentacion}.png` y `etiquetas.npz` (matriz de etiquetas para recalcular la validación sin reprocesar).
- **Ubicación:** variables `BIOSCAN_DB` y `BIOSCAN_RESULTADOS` (por defecto `data/bioscan.db` y `data/resultados/`).

### 4.1 Métricas de validación
VP = detecciones que contienen un centro de referencia · FP = detecciones sin centro · FN = centros sin detección (incluye partículas fusionadas).
Precisión = VP/(VP+FP) · Recall = VP/(VP+FN) · Exactitud = VP/(VP+FP+FN).

## 5. Control de acceso (diseño)

```mermaid
flowchart TD
    A[Petición al panel] --> B{¿Hay códigos configurados?}
    B -- No --> M[Modo abierto: ve todo<br/>aviso visible en la barra lateral]
    B -- Sí --> C{¿Sesión iniciada?}
    C -- No --> F[Formulario de código]
    F --> G{hmac.compare_digest<br/>contra admin y cada grupo}
    G -- coincide --> H[Sesión con rol y grupo]
    G -- no --> R[Espera creciente + «Código no válido»]
    C -- Sí --> H
    H --> I{Rol}
    I -- admin --> J[Todo: lotes de todos, Indicadores, Administración]
    I -- grupo --> K[Solo sus lotes: Procesar e Historial]
```

Los códigos viven en **secretos** (Streamlit `[acceso]`) o variables de entorno (`BIOSCAN_CODIGO_ADMIN`,
`BIOSCAN_CODIGOS_GRUPOS="Grupo 1=…;Grupo 2=…"`), nunca en el repositorio. Largo mínimo de 10 caracteres y advertencia si se repiten.
El detalle de amenazas y controles está en [07](07_seguridad_y_privacidad.md).

## 6. Despliegue

```mermaid
flowchart LR
    subgraph Opcion_A[Opción A · Streamlit Community Cloud - piloto]
      GH[(Repositorio GitHub)] -->|despliegue automático| SC[Streamlit Cloud<br/>app.py]
      SEC[Secretos: códigos] --> SC
      SC --- EF[(Disco efímero<br/>SQLite + resultados)]
    end
    subgraph Opcion_B[Opción B · Contenedor con volumen persistente]
      IMG[Imagen Docker<br/>python:3.12-slim] --> C1[dashboard :8501]
      IMG --> C2[api :8000]
      C1 --- V[(Volumen /data)]
      C2 --- V
    end
    NAV([Navegador]) --> SC
    NAV --> C1
```

| | A · Streamlit Community Cloud | B · Docker (cualquier host con volumen) |
|---|---|---|
| Costo | Gratuito | Según el proveedor |
| Persistencia | **No garantizada**: usar el respaldo del administrador | Sí, en el volumen `/data` |
| API REST | No se publica (solo el panel) | Sí, servicio `api` (`:8000`) |
| Cuándo | Piloto corto, demostración, sustentación | Piloto con datos que deben conservarse |

Pasos exactos en [06](06_despliegue_y_operacion.md). Decisión en [ADR-004](adr/ADR-004-estrategia-de-despliegue.md).

## 7. Calidad, errores y escalabilidad

- **Manejo de errores:** el servicio lanza `ValueError` (entrada inválida) y `NoEncontrado`; la API los traduce a 400/404/422 y el panel los muestra como mensajes. Una imagen defectuosa no detiene el lote.
- **Concurrencia:** SQLite con espera de 30 s ante bloqueos; adecuado para pocos usuarios simultáneos.
- **Rendimiento:** el análisis es síncrono por imagen. Una optimización del pipeline redujo el caso límite (2048×1536 con fondo texturizado) de 15,6 s a 4,5 s; las mediciones se repiten con `tools/medir_rendimiento.py`.
- **Límites de recursos:** 20 imágenes por lote en el panel (100 en la API), 60 MB por imagen, 50 megapíxeles, 2 GB expandidos al restaurar.
- **Para crecer:** (1) sustituir SQLite por PostgreSQL y las imágenes por almacenamiento de objetos; (2) cola de trabajos (p. ej. Celery/RQ) para lotes grandes; (3) autenticación por usuario en vez de códigos de grupo; (4) pipeline con modelos de aprendizaje profundo para imágenes densas.
