# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado semántico (`MAYOR.MENOR.PARCHE`).

## [1.1.0] — 2026-11-30 · Listo para despliegue

Objetivo: dejar el sitio **publicable** (no solo local) y con documentación de ingeniería completa.

### Agregado
- **Acceso por código con roles** (grupo, administrador y modo abierto), configurable por *Secrets* de Streamlit o variables de entorno (`bioscan/acceso.py`). Falla cerrada si algún código es el de la plantilla (`CAMBIAR…`).
- **Aislamiento por grupo**: cada grupo ve, exporta y borra solo sus lotes; Indicadores y Administración son solo del administrador.
- **Página Administración**: uso de disco, respaldo (.zip con la base y las imágenes) y restauración validada.
- **Clave opcional para la API** (`X-API-Key`; `/health` abierto) y `GET /health` con la versión.
- **Borrado de lotes** desde el panel (derecho de supresión).
- **Límites de carga**: 20 imágenes por lote en el panel, 60 MB y 50 megapíxeles por imagen, 200 MB por carga.
- **Imágenes de ejemplo** (3 sintéticas) para probar el sitio sin material propio.
- **Aviso de tratamiento de datos** en la pantalla de acceso y en «Procesar lote».
- **Despliegue**: `requirements.txt` con rangos y `requirements.lock.txt` (Python 3.12.3), `.streamlit/config.toml`, plantilla de secretos, `Dockerfile` (usuario sin privilegios, volumen `/data`, comprobación de salud), `docker-compose.yml`, `.env.example`, `.gitignore`, `.dockerignore`.
- **Integración continua** con GitHub Actions (Python 3.12 y 3.13).
- **Documentación de ingeniería** en `docs/`: requisitos, arquitectura, API (`openapi.json`), plan de pruebas, manual, despliegue y operación, seguridad y privacidad, gestión del proyecto, seis ADR y generador del Word consolidado.
- 27 pruebas nuevas (de 23 a **50**), incluidas las del panel con `streamlit.testing`.

### Cambiado
- `opencv-python` → `opencv-python-headless` (sin dependencias gráficas en el servidor).
- SQLite se abre con `timeout=30` s.
- README reescrito para el despliegue.

### Seguridad
- Las exportaciones CSV y Excel **neutralizan fórmulas** en nombres de lote, grupo y archivo que empiezan por `=`, `+`, `-` o `@` (inyección de fórmulas).
- La cabecera del lote en el panel escapa el grupo y la fecha (`html.escape`).
- La restauración de respaldos rechaza rutas fuera de la carpeta, archivos ajenos, bases corruptas o con esquema ajeno y expansiones de más de 2 GB, sin tocar los datos actuales.
- Comparación de códigos y de la clave de la API en tiempo constante; espera creciente tras cada código incorrecto.

### Limitaciones conocidas
- La imagen Docker no se construyó en el entorno de desarrollo (sin demonio Docker).
- El flujo de GitHub Actions está definido pero no se ha ejecutado.
- El disco de Streamlit Community Cloud es efímero: el respaldo es manual.
- El pipeline solo se validó con imágenes sintéticas; la validación con imágenes reales sigue pendiente.

## [1.0.0] — MVP (fecha de la versión no registrada)

### Agregado
- Pipeline de visión clásico: escala de grises y recorte, preprocesado (gaussiano, resta de fondo, CLAHE), umbral de Otsu o adaptativo con morfología, transformada de distancia, h-máximas y *watershed*, y propiedades por región.
- Calibración de escala (nm/px conocido o con barra de escala).
- API REST (FastAPI) y panel (Streamlit) sobre una capa de servicio común, con historial en SQLite.
- Vista paso a paso de las cinco etapas del pipeline.
- Validación contra referencia manual (VP/FP/FN, exactitud, precisión y recall).
- Exportación a CSV, Excel y PDF.
- Cronómetros del análisis manual y del flujo con BioScan, e indicadores del PMV con estado «SIN DATOS» cuando falta información.
- Herramientas: generador de imágenes sintéticas con referencia exacta, marcador de referencia manual y medición de rendimiento.
- 23 pruebas automáticas.
