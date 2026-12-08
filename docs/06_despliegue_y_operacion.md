# 06 · Guía de despliegue y operación

Producto: **BioScan v1.2.0**. Esta guía deja el sitio publicado en internet (no solo en tu computador) y explica cómo operarlo.

| Opción | Para qué | Costo | Persistencia de datos | Publica la API |
|---|---|---|---|---|
| **A · Streamlit Community Cloud** (recomendada para el piloto) | Un enlace público al panel en minutos, directo desde GitHub | Gratuito | **No garantizada** → usar respaldos | No |
| **B · Docker en un host con volumen** | Piloto con datos que deben conservarse; panel **y** API | Según el proveedor | Sí (volumen `/data`) | Sí |

> **Qué está verificado y qué no.** El código se probó en Python 3.12 y 3.13, y el servidor real se recorrió con un navegador
> (ver [04](04_plan_de_pruebas.md) §4). La **imagen Docker no se construyó** en el entorno de desarrollo (no había demonio Docker) y el
> **despliegue en Streamlit Community Cloud lo hace quien tiene la cuenta**; los pasos de abajo están pensados para que sea de un solo recorrido.

## 1. Antes de publicar (aplica a A y B)

1. **Prepara los códigos de acceso.** Genera uno por grupo y uno de administrador (≥ 10 caracteres, todos distintos):
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(12))"
   ```
   Guárdalos en un gestor de contraseñas. Entrégale a cada grupo **solo** el suyo.
2. **Sube el código a GitHub** (ver §2.1). El `.gitignore` ya excluye `data/bioscan.db`, `data/resultados/`, `.streamlit/secrets.toml` y `.env`: **verifica que no se suban**.
3. **Decide quién es el titular del software** antes de elegir una licencia (ver [08](08_gestion_del_proyecto.md) §6). El repositorio no incluye licencia hasta que eso se confirme con la universidad.

## 2. Opción A · Streamlit Community Cloud

### 2.1 Subir el proyecto a GitHub (una vez)

Con Git instalado, desde la carpeta del proyecto (en Windows: PowerShell o Git Bash):

```bash
git init -b main
git add .
git status                      # revisa: NO deben aparecer bioscan.db, data/resultados, secrets.toml ni .env
git commit -m "BioScan v1.2.0: interfaz del prototipo y guía de sustentación"
# crea un repositorio vacío en https://github.com/new (privado o público) y copia su URL:
git remote add origin https://github.com/TU_USUARIO/bioscan.git
git push -u origin main
```

Si el proyecto ya tiene repositorio, copia los archivos nuevos encima, y usa `git add . && git commit -m "…" && git push`.

### 2.2 Crear la app

1. Entra a **https://share.streamlit.io** e inicia sesión con GitHub (autoriza el acceso al repositorio si es privado).
2. Pulsa **Create app** (arriba a la derecha) → **Yup, I have an app**.
3. Completa: **Repository** = `TU_USUARIO/bioscan`, **Branch** = `main`, **Main file path** = `app.py`.
4. Opcional: en **App URL** elige un subdominio fácil de recordar (p. ej. `bioscan-piloto`).
5. Abre **Advanced settings**:
   - **Python version:** 3.12 (por defecto; es la versión con la que se probó el archivo de bloqueo).
   - **Secrets:** pega el contenido de abajo con tus códigos reales.
6. Pulsa **Deploy** y espera a que termine la instalación (varios minutos la primera vez: instala OpenCV, SciPy, scikit-image…).

**Contenido de *Secrets*** (formato TOML; es el mismo de `.streamlit/secrets.toml.example`):

```toml
[acceso]
admin = "CAMBIAR-codigo-del-administrador"

[acceso.grupos]
"Grupo 1" = "CAMBIAR-codigo-del-grupo-1"
"Grupo 2" = "CAMBIAR-codigo-del-grupo-2"
"Grupo 3" = "CAMBIAR-codigo-del-grupo-3"
```

**Reemplaza cada `CAMBIAR-…` por un código propio**, distinto para cada grupo y de al menos 10 caracteres. Una forma de generarlos:

```bash
python -c "import secrets; print(secrets.token_urlsafe(12))"
```

> Si dejas algún código que empiece por `CAMBIAR`, BioScan **se niega a abrir la pantalla de entrada** y muestra «Configuración de acceso incompleta»: así un código público nunca protege el sitio por descuido.

> Si **no** defines `[acceso]`, la app arranca en **modo abierto**: cualquiera con el enlace ve todos los lotes. Las apps de Streamlit Community Cloud
> son accesibles por enlace público, así que **configura siempre los códigos antes de compartir el enlace**.

### 2.3 Comprobar que quedó bien (5 minutos)

1. Abre el enlace en una ventana de incógnito: debe pedir el **código de acceso**.
2. Entra con el código del Grupo 1 → *Procesar lote* → marca las imágenes de ejemplo → *Analizar lote*: debe mostrar el lote.
3. Sal, entra con el código del Grupo 2 → *Historial*: **no** debe ver el lote del Grupo 1.
4. Sal, entra con el de administrador → *Administración* → *Preparar respaldo* → *Descargar respaldo*.
5. Copia el enlace final en el Anexo/informe donde se pida «URL del sitio desplegado».

### 2.4 Operación en Streamlit Community Cloud

| Tema | Qué hacer |
|---|---|
| **Disco efímero** | No se garantiza que el disco persista entre reinicios, reposos o redespliegues. **Descarga un respaldo (.zip) al terminar cada sesión del piloto**; para recuperar, usa *Administración → Restaurar* |
| **Reposo** | Tras 12 horas sin visitas la app se duerme; quien entre verá un aviso con el botón «Yes, get this app back up!». Abre el enlace unos minutos antes de cada sesión |
| **Logs y reinicio** | *Manage app* (esquina inferior derecha de la app) → logs; en el menú de la app en el espacio de trabajo: *Reboot* si se llena la memoria |
| **Cambiar códigos** | *Manage app → Settings → Secrets*; la app se reinicia sola |
| **Actualizar el código** | Cada `git push` a la rama configurada redespliega la app (los datos del disco pueden perderse: respalda antes) |
| **Límites de recursos** | La plataforma impone límites de memoria y CPU (publicados en su documentación y sujetos a cambio). El panel limita a 20 imágenes por lote y 50 MP por imagen para mantenerse dentro |
| **API** | No se publica en esta opción; usa la opción B si necesitas la API |

### 2.5 Si algo falla

| Síntoma | Causa probable | Solución |
|---|---|---|
| El despliegue falla instalando paquetes | Versión de Python distinta a la probada | En *Advanced settings* elige Python 3.12; si persiste, mira el log y sustituye `requirements.txt` por `requirements.lock.txt` |
| «This app has gone over its resource limits» | Lote demasiado grande o muchas sesiones | *Reboot*; procesa lotes más pequeños |
| Entra directo sin pedir código | No hay `[acceso]` en *Secrets* | Pega los secretos y reinicia; verifica que el bloque empiece por `[acceso]` |
| «Código no válido» con el código correcto | Espacios sobrantes o código distinto al de *Secrets* | Copia de nuevo desde el gestor; los códigos distinguen mayúsculas |
| Se perdieron los lotes | Reinicio/redespliegue | *Administración → Restaurar* con el último respaldo |
| El sitio tarda en abrir | La app estaba dormida | Pulsar «Yes, get this app back up!» |

## 3. Opción B · Docker con volumen persistente

Sirve para cualquier host que ejecute contenedores con un volumen (un VPS, Render, Fly.io, Railway, un servidor de la universidad…).
Los datos viven en `/data` (base `bioscan.db` y carpeta `resultados/`).

### 3.1 Con Docker Compose (panel + API)

```bash
cp .env.example .env            # y edita: códigos de acceso y clave de la API
docker compose up -d --build
```

- Panel: `http://SERVIDOR:8501` · API: `http://SERVIDOR:8000/docs`
- Volumen compartido `bioscan-data` (los dos servicios ven los mismos datos).
- Para exponerlo a internet **usa HTTPS** (proxy inverso como Caddy o Nginx, o la terminación TLS de tu proveedor).

Variables (`.env`):

| Variable | Obligatoria | Descripción |
|---|:-:|---|
| `BIOSCAN_CODIGO_ADMIN` | recomendada | Código del administrador |
| `BIOSCAN_CODIGOS_GRUPOS` | recomendada | `Grupo 1=codigo1;Grupo 2=codigo2` |
| `BIOSCAN_API_KEY` | recomendada | Clave de la API (`X-API-Key`); sin ella la API queda abierta |
| `BIOSCAN_DB`, `BIOSCAN_RESULTADOS` | no | Rutas de datos (en la imagen: `/data/…`) |
| `BIOSCAN_MAX_IMAGENES` | no | Imágenes por lote en el panel (20) |
| `BIOSCAN_MAX_MEGAPIXELES` | no | Megapíxeles por imagen (50) |
| `BIOSCAN_RETARDO_FALLO_S` | no | Segundos de espera por código incorrecto (1) |

### 3.2 Un solo contenedor (solo el panel)

```bash
docker build -t bioscan .
docker run -d --name bioscan -p 8501:8501 -v bioscan-data:/data --env-file .env bioscan
```

Plataformas que asignan el puerto (Render, Fly, Railway): la imagen respeta la variable `PORT`. Monta un disco persistente en `/data`.

### 3.3 Respaldo y salud

```bash
# respaldo del volumen
docker run --rm -v bioscan_bioscan-data:/data -v "$PWD":/copia alpine tar czf /copia/respaldo_bioscan.tgz -C /data .
# salud
curl http://SERVIDOR:8501/_stcore/health      # panel → "ok"
curl http://SERVIDOR:8000/health              # API  → {"estado":"ok",...}
```

La imagen corre con un usuario sin privilegios (`uid 1000`) y define `HEALTHCHECK`. El respaldo desde *Administración* también funciona en esta opción.

## 4. Ejecución local (desarrollo)

```bash
python -m venv .venv
source .venv/bin/activate                # Windows: .venv\Scripts\activate
pip install -r requirements.txt          # o requirements.lock.txt para reproducir las versiones probadas
streamlit run app.py                     # panel  → http://localhost:8501
uvicorn bioscan.api:app --port 8000      # API    → http://localhost:8000/docs
```

Sin secretos ni variables, el panel arranca en modo abierto (solo para desarrollo). Para probar los códigos en local copia
`.streamlit/secrets.toml.example` a `.streamlit/secrets.toml`.

## 5. Dependencias y reproducibilidad

- `requirements.txt`: rangos compatibles (para desarrollo y para Streamlit Community Cloud).
- `requirements.lock.txt`: versiones exactas probadas en **Python 3.12.3** (la imagen Docker las usa).
- Se usa `opencv-python-headless` (sin interfaz gráfica), necesario en servidores.
- CI en GitHub Actions: ejecuta las 65 pruebas en Python 3.12 y 3.13 en cada *push*.

## 6. Lista de verificación de «listo para el piloto»

- [ ] Códigos generados, guardados y entregados por grupo
- [ ] `Secrets` (o `.env`) configurados: al abrir el enlace pide código
- [ ] Prueba del §2.3 completa (acceso, lote de ejemplo, aislamiento entre grupos, respaldo)
- [ ] Respaldo de prueba descargado y restauración probada al menos una vez
- [ ] Enlace del sitio registrado en el informe
- [ ] Usuarios informados: datos anonimizados, no subir información sensible o confidencial sin autorización
- [ ] Calendario de respaldos acordado (al final de cada sesión)
