# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado semántico (`MAYOR.MENOR.PARCHE`).

## [1.2.0] — 2026-12-06 · Interfaz del prototipo y guía de sustentación

Objetivo: acercar la interfaz al prototipo de Figma (solo el aspecto; las cifras salen siempre de datos reales) y documentar el sistema para la sustentación final.

### Agregado
- **Panel general** (página inicial): lotes, imágenes analizadas, partículas medidas y tiempo ahorrado, más los lotes recientes con su estado de validación. Un grupo ve solo lo suyo; el administrador, todo. «Tiempo ahorrado» muestra **SIN DATOS** si ningún lote tiene los dos cronómetros (`service.resumen_panel`).
- **Acceso en dos paneles** (presentación de BioScan + formulario) con el aviso de tratamiento de datos.
- **Cola de procesamiento** del lote (archivo, avance, partículas, tiempo, estado y validación por imagen) y **vista comparativa** original / segmentación con las estadísticas de la imagen (D10/D50/D90, circularidad, relación de aspecto).
- Columna **clasificación** en las mediciones (aislada, separada de aglomerado, toca el borde).
- `bioscan/ui.py`: CSS y componentes HTML (chips, barras, tablas, tarjetas); todo texto de usuario se escapa.
- **Guía de sustentación** (`docs/09`): flujo completo, arquitectura, base de datos, API (ejemplos probados), almacenamiento, guion de demostración, preguntas probables y afirmaciones que no se deben hacer.
- 15 pruebas nuevas (de 50 a **65**): resumen del panel, componentes de interfaz, Panel general, botón de navegación, cierre de sesión y orden del histograma.

### Cambiado
- Barra lateral azul marino con el usuario de la sesión; el menú arranca en «Panel general» y se recuerda en `st.session_state["pagina"]`.
- Tema (`.streamlit/config.toml`) con la paleta del prototipo: azul `#2563EB`, fondo `#F6F8FC`.
- Capturas de la documentación regeneradas; la prueba de extremo a extremo con navegador pasó a **13 comprobaciones**.

### Corregido
- **El histograma de diámetros salía desordenado**: Vega ordenaba los intervalos como texto («107,6» antes que «67,3»). Ahora conserva el orden numérico (`sort=None`); hay una prueba de regresión.

### Limitaciones conocidas
- Las mismas de la 1.1.0: imagen Docker sin construir, flujo de GitHub Actions sin ejecutar, disco efímero en Streamlit Community Cloud y validación solo con imágenes sintéticas.
- El estilo depende de selectores del HTML de Streamlit (el menú lateral cubre el HTML actual y el anterior); una actualización mayor de Streamlit podría requerir retocar `ui.css()`.
- La interfaz se verificó con Streamlit 1.67 y Chromium; no se probó en otros navegadores ni en pantallas pequeñas.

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
