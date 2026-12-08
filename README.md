# BioScan

Plataforma web con visión por computador que **cuenta y mide nanopartículas en imágenes SEM/TEM**: segmenta las
partículas, las mide (diámetro equivalente, circularidad, relación de aspecto), separa aglomerados, calcula
estadísticas (media, mediana, D10/D50/D90), guarda el historial y exporta CSV, Excel y PDF. Registra además los
datos del piloto (cronómetros y validación contra una referencia manual) y calcula los indicadores del PMV.

**Versión 1.2.0** · Práctica profesional (Emprendimiento) · Marcos Jesús López Jaimes, Ingeniería de Software,
Corporación Universitaria Iberoamericana.

| | |
|---|---|
| **Sitio desplegado** | _completar con la URL al publicar_ (guía: [docs/06](docs/06_despliegue_y_operacion.md)) |
| **Estado** | PMV desplegable; **piloto con usuarios reales e imágenes reales pendiente** |
| **Documentación** | [docs/](docs/README.md) (requisitos, arquitectura, API, pruebas, manual, despliegue, seguridad, gestión, ADR y [guía de sustentación](docs/09_guia_de_sustentacion.md)) |

## Publicar el sitio (resumen)

El destino principal es **Streamlit Community Cloud** (gratuito, desde GitHub, con HTTPS). Pasos completos y solución de
problemas en la [guía de despliegue](docs/06_despliegue_y_operacion.md).

1. **Genera los códigos de acceso** (uno por grupo y uno de administrador): `python -c "import secrets; print(secrets.token_urlsafe(12))"`.
2. **Sube el proyecto a GitHub** (`git init`, `git add .`, `git commit`, `git push`). Los secretos y los datos ya están en `.gitignore`.
3. En <https://share.streamlit.io> → **Create app** → repositorio, rama `main`, archivo `app.py`; en **Advanced settings → Secrets** pega
   el contenido de [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example) con tus códigos.
4. Comprueba el sitio con la lista de 5 minutos (guía §2.3) y copia la URL en este README.

> **Importante.** El disco de Streamlit Community Cloud es **efímero**: al reiniciar o redesplegar se pierden los datos.
> Descarga el respaldo desde *Administración* al terminar cada sesión, o usa la opción Docker con volumen.
> Si dejas algún código que empiece por `CAMBIAR`, la app **se niega a abrir** (falla cerrada).

## Acceso y roles

Sin códigos configurados la app arranca en **modo abierto** (solo para pruebas locales). Con códigos:

| Rol | Cómo entra | Qué puede hacer |
|---|---|---|
| **Grupo** («Grupo 1», …) | Código del grupo | Procesar lotes, ver, exportar y **borrar solo los suyos** |
| **Administrador** | Código del administrador | Todo lo anterior sobre cualquier grupo, **Indicadores del piloto**, **Administración** (respaldo, restauración, uso de disco) |

## Ejecución local

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # reproducible: requirements.lock.txt (Python 3.12)
streamlit run app.py               # panel en http://localhost:8501
uvicorn bioscan.api:app --port 8000   # API en http://localhost:8000/docs
```

| Qué | Comando |
|---|---|
| Pruebas automáticas (65) | `python -m unittest discover -s tests -t . -v` |
| Indicadores del PMV por consola | `python report.py` |
| Imágenes sintéticas de prueba | `python tools/make_synthetic.py --salida data/sinteticas --n 6` |
| Medir rendimiento | `python tools/medir_rendimiento.py` |
| Marcar la referencia manual (centros) | `python tools/herramienta_ground_truth.py` |

**Con Docker** (persistencia con volumen; ver [docs/06](docs/06_despliegue_y_operacion.md) §3): `cp .env.example .env`, edita los códigos y `docker compose up --build`.

## Configuración (variables de entorno o *Secrets*)

| Variable | Para qué | Por defecto |
|---|---|---|
| `BIOSCAN_CODIGO_ADMIN` | Código del administrador | sin definir (modo abierto) |
| `BIOSCAN_CODIGOS_GRUPOS` | `Grupo 1=codigo1;Grupo 2=codigo2` | sin definir |
| `BIOSCAN_API_KEY` | Clave de la API (cabecera `X-API-Key`); `/health` siempre abierto | sin definir (API abierta) |
| `BIOSCAN_DB` | Archivo SQLite | `data/bioscan.db` |
| `BIOSCAN_RESULTADOS` | Carpeta de imágenes de resultado | `data/resultados` |
| `BIOSCAN_MAX_IMAGENES` | Imágenes por lote en el panel | 20 |
| `BIOSCAN_MAX_MEGAPIXELES` | Tamaño máximo por imagen | 50 |
| `BIOSCAN_RETARDO_FALLO_S` | Espera por cada código incorrecto | 1 |

En Streamlit Cloud los códigos van en *Secrets* (sección `[acceso]`); los códigos deben tener al menos 10 caracteres y ser distintos entre sí.

## Flujo de trabajo del piloto

1. **Procesar lote** (panel o `POST /lotes`): subir imágenes, indicar la escala en nm/px (o calibrarla con la barra de escala) y ajustar los parámetros. Sin imágenes a la mano, marcar «usar 3 imágenes de ejemplo».
2. **Validar** contra la referencia manual: subir el CSV `x,y` de centros; se guardan exactitud, precisión y recall (VP, FP, FN).
3. **Cronómetros:** registrar el tiempo del análisis manual y el del flujo completo con BioScan; el tiempo automático se mide solo.
4. **Indicadores:** página «Indicadores del piloto» o `python report.py`. Si falta un dato, el indicador muestra **SIN DATOS**; el sistema no estima ni rellena.

**Métricas de validación.** VP = detecciones que contienen un centro de referencia; FP = detecciones sin centro; FN = centros sin detección (incluye partículas fusionadas).
Precisión = VP/(VP+FP) · Recall = VP/(VP+FN) · Exactitud = VP/(VP+FP+FN).

## Estructura

```
app.py                    panel Streamlit (acceso por roles, Panel general y páginas)
bioscan/
  pipeline.py             visión por computador (OpenCV + scikit-image)
  service.py              casos de uso: lotes, validación, exportación, respaldo
  db.py                   esquema SQLite
  metrics.py              exactitud, precisión y recall
  indicadores.py          indicadores del PMV desde SQLite
  acceso.py               roles y códigos de acceso
  api.py                  API REST (FastAPI)
  ui.py                   estilo visual (CSS) y componentes HTML del panel
report.py                 tabla de indicadores por consola
tools/                    datos sintéticos, referencia manual, rendimiento
tests/                    65 pruebas automáticas
data/sinteticas/          6 imágenes sintéticas con referencia exacta
docs/                     documentación de ingeniería (ver docs/README.md)
Dockerfile, docker-compose.yml, .github/workflows/ci.yml, .streamlit/, .env.example
```

## Documentación

| | |
|---|---|
| [01 · Requisitos (ERS)](docs/01_ERS_requisitos.md) | Qué debe hacer el sistema y cómo se verifica |
| [02 · Arquitectura y diseño](docs/02_arquitectura_y_diseno.md) | Componentes, pipeline, datos, despliegue |
| [03 · Referencia de la API](docs/03_referencia_api.md) | Rutas y errores (`docs/openapi.json`) |
| [04 · Plan de pruebas](docs/04_plan_de_pruebas.md) | Pruebas, resultados y lo que **no** está validado |
| [05 · Manual de usuario](docs/05_manual_de_usuario.md) | Uso paso a paso |
| [06 · Despliegue y operación](docs/06_despliegue_y_operacion.md) | Publicar, respaldar, resolver problemas |
| [07 · Seguridad y privacidad](docs/07_seguridad_y_privacidad.md) | Amenazas, controles, Ley 1581 de 2012 |
| [08 · Gestión del proyecto](docs/08_gestion_del_proyecto.md) | Ciclo de vida, riesgos, configuración, DoD |
| [09 · Guía de sustentación](docs/09_guia_de_sustentacion.md) | Cómo explicar el sitio, la API, la base de datos y el almacenamiento; guion y preguntas probables |
| [ADR](docs/adr/README.md) · [CHANGELOG](CHANGELOG.md) | Decisiones e historial de versiones |

## Limitaciones conocidas (leer antes de usar los resultados)

- **Las pruebas automáticas usan imágenes sintéticas.** En las 6 imágenes de `data/sinteticas/` (partículas nítidas sobre fondo oscuro, muy fáciles) el pipeline obtiene precisión 1,0 y recall 0,997 (389 de 390), pero eso solo demuestra que el software funciona; **no es una validación con muestras reales y no debe presentarse como resultado del piloto.**
- El pipeline es clásico (umbral + watershed), sin aprendizaje automático. Funciona bien con partículas aisladas o poco solapadas y buen contraste; en imágenes densas, con partículas muy pequeñas o fondo texturizado se degrada (riesgo técnico del Anexo 6). Hay que ajustar polaridad, umbral, sensibilidad y tamaño mínimo con las imágenes reales y reportar lo medido.
- La escala (nm/px) debe ser correcta: de ella dependen todos los diámetros en nm.
- La plataforma no maneja información comercial: la disposición a pagar, los costos y los ingresos pertenecen al modelo de negocio (Anexos 8 y 9).
- Los datos del piloto se registran con códigos anónimos («Grupo 1», «Grupo 2»…), en línea con la Ley 1581 de 2012.
- El acceso es por código de grupo (sin cuentas de persona) y la API no distingue grupos; ver [docs/07](docs/07_seguridad_y_privacidad.md) §6.
- La imagen Docker no se construyó en el entorno de desarrollo; el flujo de GitHub Actions está definido pero aún no se ha ejecutado.

## Licencia y titularidad

**Sin licencia definida.** La titularidad del software con la universidad no está confirmada; hasta decidirla no se agrega una licencia ([docs/08](docs/08_gestion_del_proyecto.md) §10).
