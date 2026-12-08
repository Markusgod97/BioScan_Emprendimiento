# 09 · Guía para explicar BioScan en la sustentación

Producto: **BioScan v1.2.0**. Esta guía no agrega funciones: te ayuda a **entender y explicar con tus palabras** cómo funcionan el sitio,
la API, la base de datos y el almacenamiento, y qué responder si te preguntan. Todo lo que dice está comprobado contra el código y
contra una ejecución real del sistema; donde algo **no** está validado, lo dice (§10).

> **Cómo usarla.** Lee §1 y §2 hasta poder decirlas sin mirar. Después practica el guion de demostración (§8) dos veces. Las preguntas
> probables (§9) y las cosas que **no** debes afirmar (§10) son lo que más te va a servir el día de la sustentación.

---

## 1. La idea en una frase y en 30 segundos

**En una frase.** BioScan es una página web a la que subes imágenes de microscopio (SEM/TEM) y que, con visión por computador, **cuenta y mide
las nanopartículas** (tamaño, forma), guarda el resultado y te deja descargarlo.

**En 30 segundos.**

1. Una persona entra con un **código de su grupo** y sube las imágenes de un **lote**.
2. El sistema procesa cada imagen en cinco pasos: la limpia, separa lo que es partícula de lo que es fondo, separa las que están pegadas, las
   mide una por una y calcula estadísticas (media, D10/D50/D90, circularidad).
3. Todo se guarda en una **base de datos** (cifras) y en una **carpeta** (imágenes de cada paso). Así el historial no se pierde al cerrar la página.
4. La persona ve el resultado, lo **valida** contra un conteo manual, anota cuánto tardó a mano y con BioScan, y descarga CSV, Excel o PDF.
5. Con esos datos reales el sistema calcula los **indicadores del PMV** (tiempo ahorrado, exactitud, uso). Si falta un dato, dice «SIN DATOS»: no inventa.

---

## 2. El mapa del sistema (lo que tienes que poder dibujar en el tablero)

```mermaid
flowchart LR
    U["Persona usuaria<br/>(navegador)"] --> P["Panel web<br/>app.py (Streamlit)"]
    X["Otro sistema o script"] --> A["API REST<br/>bioscan/api.py (FastAPI)"]
    P --> S["Servicio<br/>bioscan/service.py<br/>(las reglas del negocio)"]
    A --> S
    S --> V["Visión por computador<br/>bioscan/pipeline.py"]
    S --> D[("SQLite<br/>data/bioscan.db<br/>cifras e historial")]
    S --> F[/"Carpeta data/resultados/<br/>imágenes de cada paso"/]
```

Cómo leerlo:

| Pieza | Qué es, en palabras simples | Archivo |
|---|---|---|
| **Panel web** | Lo que ve el usuario: pantallas, botones, tablas. Hecho con **Streamlit** (una librería de Python que convierte un script en una página web). | `app.py`, estilo en `bioscan/ui.py` |
| **API REST** | Una «puerta» para que **otros programas** (no personas) usen BioScan enviando y pidiendo datos por internet. Hecha con **FastAPI**. | `bioscan/api.py` |
| **Servicio** | El «cerebro» común: recibir un lote, llamar a la visión, guardar, validar, exportar, respaldar. El panel y la API **no duplican reglas**: los dos llaman a esta capa. | `bioscan/service.py` |
| **Visión por computador** | Los cinco pasos que cuentan y miden partículas (§3). No usa inteligencia artificial entrenada: son técnicas clásicas. | `bioscan/pipeline.py` |
| **SQLite** | La base de datos: **un solo archivo** con tres tablas. | `bioscan/db.py` |
| **Carpeta de resultados** | Las imágenes de cada paso, guardadas como archivos PNG. | `data/resultados/` |

**Idea clave para defender el diseño:** es un *monolito modular* (ADR-001): una sola aplicación, pero con capas separadas (pantalla → servicio → visión/base de datos).
Para un piloto con pocos grupos es lo más simple de desplegar y de mantener; si el proyecto crece, las capas permiten separar piezas sin reescribir todo.

### Cómo funciona Streamlit (te lo pueden preguntar)

Cada vez que el usuario hace clic o escribe algo, Streamlit **vuelve a ejecutar `app.py` de arriba abajo**. Lo que debe «recordarse» entre clics (quién entró,
qué lote está abierto, en qué página está) vive en `st.session_state`, que es la memoria **de esa sesión del navegador**. Por eso, si cierras la pestaña, se pierde la sesión
(hay que volver a poner el código), pero **no** los datos del piloto, que están en la base.

---

## 3. Qué le pasa a una imagen (el pipeline)

Entrada: una imagen (PNG/JPG/TIF) y, si se conoce, la escala en **nm por píxel**. Salida: la lista de partículas con sus medidas.

| Paso | Qué hace | Para qué | Imagen que se guarda |
|---|---|---|---|
| 1 | Convierte a grises y recorta la banda inferior de información del microscopio | Trabajar solo con la imagen útil | `1_original` |
| 2 | Suaviza (gaussiano), **resta el fondo** y mejora el contraste local (CLAHE) | Que partículas y fondo se distingan aunque la iluminación no sea pareja | `2_preprocesada` |
| 3 | **Umbral** (Otsu o adaptativo) + limpieza morfológica | Decidir qué píxeles son «partícula» y cuáles «fondo» | `3_binaria` |
| 4 | **Transformada de distancia** | Cada píxel de partícula recibe su distancia al borde: el centro de una partícula redonda es un «pico» | `4_distancia` |
| 5 | **h-máximas + watershed** y medición (regionprops) | Separar partículas pegadas (aglomerados) y medir cada una | `5_segmentacion` |

Qué se mide de cada partícula:

- **Diámetro equivalente**: el diámetro del círculo que tendría la misma área que la partícula. En píxeles (`diametro_px`) y, si hay escala, en nanómetros (`diametro_nm = diametro_px × nm/px`).
- **Circularidad** = 4π·área / perímetro². Vale 1 para un círculo perfecto y baja cuanto más irregular es la forma.
- **Relación de aspecto** = eje mayor / eje menor. Vale 1 si es redonda y sube si es alargada.
- **Pertenece a aglomerado** y **toca el borde** (marcas, para que el usuario decida si las cuenta).

Y por imagen: número de partículas, media y mediana del diámetro, **D10/D50/D90** (el 10 %, 50 % y 90 % de las partículas son más pequeñas que ese valor), circularidad media y relación de aspecto media.

**La escala.** El microscopio entrega píxeles; los nanómetros salen de la escala: `nm por píxel = valor de la barra (nm) / largo de la barra (px)`. Si la escala está mal, **todos** los diámetros en nm salen mal. Sin escala, el sistema reporta en píxeles y lo avisa.

**Si algo sale mal** el sistema no inventa: devuelve cero partículas con una advertencia (imagen uniforme, segmentación que cubre toda la imagen, polaridad probablemente invertida…).

---

## 4. Recorrido completo de un lote: qué se escribe y dónde

```mermaid
sequenceDiagram
    participant U as Usuario
    participant P as Panel
    participant S as Servicio
    participant V as Visión
    participant D as SQLite
    participant F as Carpeta
    U->>P: código, imágenes, escala
    P->>S: analizar_lote(...)
    loop cada imagen
        S->>V: analizar_imagen
        V-->>S: partículas, estadísticas, 5 pasos
    end
    S->>D: una transacción:<br/>lote, análisis, partículas
    S->>F: 5 PNG + etiquetas.npz
    S-->>P: id del lote
    P-->>U: resultados
```

Detalles que conviene saber:

- Un lote se guarda **en una transacción**: o se guardan el lote, sus análisis y todas sus partículas, o no se guarda nada. Nunca queda un lote a medias en la base.
- Si **una** imagen del lote no se puede leer, no se cae todo: esa imagen se reporta en `errores` y el resto sigue. Si **ninguna** se puede analizar, no se guarda nada.
- El archivo que subió el usuario **no se conserva tal cual**. Se guarda una copia en grises, recortada, como «paso 1». Esto importa para la privacidad (§6).
- Los tiempos: `tiempo_proceso_s` lo mide el sistema solo; los cronómetros «manual» y «con BioScan» los escribe el usuario después.

---

## 5. La base de datos

**Qué es:** SQLite, una base de datos relacional que vive en **un solo archivo** (`data/bioscan.db`, o el que indique la variable `BIOSCAN_DB`).
No hay servidor de base de datos que instalar o pagar: la aplicación abre el archivo directamente. Es una decisión consciente para el piloto (ADR-002).

### 5.1 Las tres tablas

```mermaid
erDiagram
    LOTES ||--o{ ANALISIS : "tiene"
    ANALISIS ||--o{ PARTICULAS : "tiene"
    LOTES {
        int id PK
        text grupo
        text nombre
        text creado
        real nm_por_px
        int n_imagenes
        real tiempo_proceso_s
        real tiempo_manual_s
        real tiempo_bioscan_usuario_s
        text parametros_json
    }
    ANALISIS {
        int id PK
        int lote_id FK
        text archivo
        text unidad
        int n_particulas
        int n_aglomerados
        real d10_d50_d90
        real circularidad_media
        int vp_fp_fn
        real exactitud_precision_recall
    }
    PARTICULAS {
        int id PK
        int analisis_id FK
        int etiqueta
        real x_y
        real diametro_px
        real diametro_nm
        real circularidad
        real relacion_aspecto
        int de_aglomerado
        int toca_borde
    }
```

> El diagrama resume algunas columnas en una sola línea (por ejemplo `d10_d50_d90`) para que quepa; en la base real son columnas separadas (`d10`, `d50`, `d90`, `vp`, `fp`, `fn`, `exactitud`, `precision_`, `recall`…).

| Tabla | Una fila es… | Ejemplo de contenido |
|---|---|---|
| `lotes` | un **lote** que subió un grupo | grupo «Grupo 1», nombre, fecha, escala, parámetros usados, cronómetros |
| `analisis` | **una imagen** del lote, con sus estadísticas y, si se validó, sus métricas | archivo, n.º de partículas, D10/D50/D90, VP/FP/FN, exactitud, precisión, recall |
| `particulas` | **una partícula** medida en esa imagen | posición (x, y), área, diámetro (px y nm), circularidad, relación de aspecto, si toca el borde |

Cómo se relacionan: un lote tiene muchas imágenes; una imagen tiene muchas partículas. La relación se guarda con **claves foráneas** (`lote_id`, `analisis_id`).

Reglas que la base hace cumplir (y que puedes mencionar):

- **Integridad referencial:** `PRAGMA foreign_keys = ON`; no puede existir un análisis sin lote ni una partícula sin análisis.
- **Borrado en cascada** (`ON DELETE CASCADE`): al borrar un lote desaparecen sus análisis y sus partículas. Es lo que usa el botón «Borrar lote» (el derecho de supresión de datos). El servicio además borra la carpeta de imágenes de ese lote.
- **Índices** en `analisis(lote_id)` y `particulas(analisis_id)` para que abrir un lote sea rápido.
- **Espera ante escritura simultánea:** `timeout = 30` s. SQLite permite **una escritura a la vez**; si otra sesión está escribiendo, la siguiente espera hasta 30 s en lugar de fallar. Para un piloto con pocos grupos es suficiente (§9, pregunta 13).
- **Parámetros reproducibles:** `parametros_json` guarda exactamente con qué configuración se procesó el lote (polaridad, método de umbral, sensibilidad…). Así un resultado se puede explicar y repetir.

### 5.2 Consultas para mostrar en vivo

Abre el archivo con **DB Browser for SQLite** (programa gratuito) o con el comando `sqlite3`. Estas consultas están probadas contra el esquema real:

```sql
-- ¿Qué lotes hay?
SELECT id, grupo, nombre, n_imagenes, nm_por_px FROM lotes;

-- Resultado de cada imagen de un lote
SELECT archivo, n_particulas, d50 FROM analisis WHERE lote_id = 1;

-- Las primeras partículas de una imagen
SELECT etiqueta, diametro_nm, circularidad FROM particulas WHERE analisis_id = 1 LIMIT 5;

-- Partículas totales por lote (une las tres tablas)
SELECT l.nombre, COUNT(p.id) AS particulas
FROM lotes l
JOIN analisis a   ON a.lote_id = l.id
JOIN particulas p ON p.analisis_id = a.id
GROUP BY l.id;

-- ¿Qué imágenes se validaron contra el conteo manual?
SELECT archivo, vp, fp, fn, ROUND(recall, 3) FROM analisis WHERE exactitud IS NOT NULL;
```

> **Ojo con la nube.** Con el sitio en Streamlit Community Cloud no puedes abrir el archivo directamente (está en el servidor). Para enseñarlo: entra como **administrador**, página
> **Administración → Preparar respaldo (.zip)**, descarga el zip, descomprímelo y abre `bioscan.db`. Haz esto **antes** de la sustentación y deja el archivo listo.

### 5.3 Dónde viven los indicadores

No hay una tabla de «indicadores»: se **calculan al vuelo** (`bioscan/indicadores.py`) a partir de `lotes` y `analisis`. Así nunca quedan desactualizados ni mezclados con datos inventados (ADR-006).
Reducción de tiempo = (promedio manual − promedio con BioScan) / promedio manual, solo con los lotes que tienen **los dos** cronómetros. (El «Tiempo ahorrado» del Panel general es otra cuenta: la **suma** de las diferencias de esos mismos lotes.) Exactitud, precisión y recall salen de las imágenes validadas.

---

## 6. Cómo se almacena la información (tabla resumen)

| Qué información | Dónde | Formato | Quién puede verla | ¿Se pierde si la app se reinicia en Streamlit Cloud? |
|---|---|---|---|---|
| Lotes, imágenes (estadísticas), partículas, validaciones, cronómetros | `data/bioscan.db` | SQLite | Cada grupo, lo suyo; el administrador, todo | **Sí**, si no hay respaldo |
| Imágenes de cada paso (original en grises, preprocesada, binaria, distancia, segmentación) | `data/resultados/lote_N/analisis_M/` | PNG | Igual | **Sí** |
| Etiquetas de segmentación de cada imagen | `etiquetas.npz` en la misma carpeta | NumPy comprimido | Igual | **Sí** |
| Códigos de acceso | *Secrets* de Streamlit (o variables de entorno) | Texto en la configuración de la plataforma | Solo quien administra la app | No (no están en el repositorio) |
| Código fuente | GitHub | Git | Público (el repositorio es público) | No |
| Respaldo | Archivo `.zip` que descarga el administrador | ZIP (base + imágenes) | Quien lo descargue | No: es la copia de seguridad |

Por qué **las imágenes van en disco y no dentro de la base:** la base se mantiene pequeña y rápida (solo números y texto), y las imágenes son archivos grandes que se sirven directamente. Es una práctica común.

### Lo más importante que tienes que decir con honestidad: el disco es efímero

En **Streamlit Community Cloud** (el plan gratuito) el disco de la app **no es permanente**: cuando la app se reinicia o se vuelve a desplegar, `data/` puede borrarse.
Por eso el sistema incluye **respaldo y restauración** (página Administración): se descarga un `.zip` con la base y las imágenes y, si hace falta, se restaura.
Es una **limitación conocida del piloto**, no un error. La solución de producción es una base y un almacenamiento externos (§9, pregunta 3).

El respaldo se restaura con validaciones: rechaza rutas fuera de la carpeta, archivos ajenos, bases corruptas o con otro esquema, y expansiones de más de 2 GB, **sin tocar los datos actuales** si algo falla.

---

## 7. La API

### 7.1 Qué es y para qué sirve

Una **API REST** permite que un programa use BioScan sin abrir la página. Por ejemplo, un script del laboratorio podría enviar cada día las imágenes nuevas y descargar el CSV.
En BioScan la API y el panel usan **la misma capa de servicio y la misma base de datos**, así que un lote creado por la API aparece en el panel y viceversa (si corren sobre la misma base).

Se ejecuta con:

```bash
uvicorn bioscan.api:app --port 8000
```

y en `http://localhost:8000/docs` aparece una página interactiva (**Swagger**) donde se ve y se prueba cada ruta. Esa documentación se genera automáticamente del código (también está en `docs/openapi.json`).

### 7.2 Las rutas

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | Dice si el servicio está vivo y su versión (siempre abierta) |
| POST | `/lotes` | **Sube imágenes, las analiza y guarda el lote** |
| GET | `/lotes` y `/lotes/{id}` | Lista los lotes / detalle de uno con sus análisis |
| PUT | `/lotes/{id}/tiempos` | Registra los cronómetros |
| DELETE | `/lotes/{id}` | Borra el lote, sus mediciones y sus imágenes |
| GET | `/lotes/{id}/exportar/{formato}` | Descarga `csv`, `xlsx` o `pdf` |
| GET | `/analisis/{id}` | Estadísticas de una imagen |
| GET | `/analisis/{id}/particulas` | Medidas de cada partícula |
| GET | `/analisis/{id}/imagen/{paso}` | La imagen PNG de un paso (`1_original` … `5_segmentacion`) |
| POST | `/analisis/{id}/validar` | Compara contra una referencia manual (CSV con columnas `x,y`) |
| GET | `/indicadores` | Indicadores del PMV |

Los verbos significan: **GET** = pedir datos, **POST** = crear, **PUT** = actualizar, **DELETE** = borrar. Las respuestas son JSON; los errores traen un mensaje en español y un código (`400` entrada inválida, `401` falta la clave, `404` no existe, `422` formato incorrecto).

### 7.3 Ejemplo para enseñar (probado)

En Windows PowerShell usa `curl.exe` (no `curl`, que en PowerShell es otro comando). Con la API arrancada y una clave de prueba:

```powershell
# 1) ¿Está viva?  (no pide clave)
curl.exe http://localhost:8000/health
# -> {"estado":"ok","servicio":"BioScan","version":"1.2.0"}

# 2) Sin clave: la API se niega
curl.exe http://localhost:8000/lotes
# -> {"detail":"Falta la clave de API o no es válida (cabecera X-API-Key)."}   (código 401)

# 3) Crear un lote con una imagen
curl.exe -H "X-API-Key: TU_CLAVE" -F "grupo=Grupo 1" -F "nombre=Prueba API" -F "archivos=@muestra.png" -F "nm_por_px=4.1667" http://localhost:8000/lotes
# -> {"lote_id":1,"analisis_ids":[1],"n_imagenes":1,"tiempo_proceso_s":0.348,"errores":[]}

# 4) Ver los resultados
curl.exe -H "X-API-Key: TU_CLAVE" http://localhost:8000/analisis/1
curl.exe -H "X-API-Key: TU_CLAVE" -o lote.csv http://localhost:8000/lotes/1/exportar/csv
```

(La clave se define con la variable `BIOSCAN_API_KEY` antes de arrancar la API. Si no se define, la API queda abierta: solo para pruebas locales.)

### 7.4 Seguridad de la API y sus límites

- Si hay clave configurada, **toda** ruta menos `/health` exige la cabecera `X-API-Key`; se compara en tiempo constante (`hmac.compare_digest`).
- Si la clave configurada es la de la plantilla (`CAMBIAR…`), la API responde `503`: se niega a trabajar con una clave de ejemplo.
- **Límite que debes reconocer:** la clave de la API da acceso a **todos** los lotes de **todos** los grupos (equivale al administrador). La API **no distingue grupos**; el aislamiento por grupo existe en el panel.
- **La API no está publicada en Streamlit Community Cloud**: allí solo corre el panel. Para publicar la API hace falta un servicio que ejecute procesos o contenedores propios (guía de despliegue, opción B). Para la sustentación puedes mostrarla corriendo en tu computador.

---

## 8. Guion de demostración (8–10 minutos)

**Antes (30 minutos antes, no el día anterior):**

1. Abre el sitio y entra; si estuvo inactivo más de 12 horas aparecerá «Yes, get this app back up!» y tarda en despertar.
2. Ten **una copia local** funcionando (`streamlit run app.py`) y las capturas de `docs/capturas/` por si falla internet.
3. Descarga un respaldo y deja `bioscan.db` abierto en DB Browser for SQLite.
4. Ten un código de grupo y el de administrador a mano (no los muestres en pantalla).

**Durante:**

| Min | Qué haces | Qué dices |
|---|---|---|
| 0:00 | Pantalla de acceso | «El acceso es por código de grupo anónimo; así se separan los datos de cada grupo y no se guardan datos personales.» |
| 1:00 | **Panel general** | «Estas cifras salen de la base. Los lotes, imágenes y partículas son conteos; el tiempo ahorrado dice SIN DATOS si faltan los cronómetros: no se estima.» |
| 2:00 | **Procesar lote**: sube imágenes (o las 3 de ejemplo), indica la escala, **Analizar lote** | «Aquí se aplican los cinco pasos; el tiempo de cómputo lo mide el sistema.» |
| 4:00 | **Paso a paso** | Recorre los cinco pasos con las imágenes: original → preprocesada → binaria → distancia → segmentación (§3). |
| 5:00 | Resultado: original vs segmentación, histograma, D10/D50/D90, **Mediciones** | «Cada fila es una partícula; verde aislada, naranja separada de un aglomerado.» |
| 6:00 | **Validación**: sube el CSV de centros (referencia manual) | «Se comparan detecciones contra el conteo manual: VP, FP, FN → exactitud, precisión, recall.» |
| 7:00 | **Exportar** (CSV/Excel/PDF) y cronómetros | «Con los dos cronómetros se calcula el tiempo ahorrado.» |
| 8:00 | **Base de datos** (DB Browser) | Muestra las tres tablas y una consulta de §5.2: «Esto es lo que se guarda, y de aquí salen los indicadores.» |
| 9:00 | **API**: `/docs` o los `curl` de §7.3 | «Misma lógica y misma base, pero para que otros programas lo usen.» |
| 10:00 | Cierra con las limitaciones (§10) | Decirlas tú primero te da credibilidad. |

---

## 9. Preguntas probables y cómo responderlas

**1. ¿Por qué SQLite y no MySQL o PostgreSQL?**
Porque el piloto es pequeño (pocos grupos y lotes) y SQLite no necesita servidor, ni costo, ni administración: es un solo archivo. Está documentado como decisión revisable (ADR-002). Si crece, se migra: las consultas SQL están concentradas en `db.py`, `service.py` e `indicadores.py`, así que el cambio de motor afecta a esos tres archivos y no al resto.

**2. ¿Dónde se guardan las imágenes y por qué no en la base?**
En disco, en `data/resultados/lote_N/analisis_M/`, como PNG. En la base solo van números y texto: la base queda ligera y las imágenes se sirven como archivos.

**3. ¿Qué pasa con los datos si la app se reinicia?**
En el plan gratuito de Streamlit Cloud el disco es efímero y se pueden perder. Para eso existe el respaldo/restauración en Administración. Para producción: base gestionada (por ejemplo PostgreSQL) y almacenamiento externo de archivos; es el siguiente paso, no algo que ya esté hecho.

**4. ¿Para qué la API si ya existe la página?**
La página es para personas; la API es para programas (automatizar subidas, integrar con otros sistemas). Las dos usan el mismo servicio y la misma base, así que no hay lógica duplicada. La API no está desplegada en la nube gratuita; se demuestra en local.

**5. ¿Cómo protegen el acceso y los datos?**
Códigos por grupo (guardados en *Secrets*, no en el código), con espera creciente si se falla; aislamiento por grupo en el panel; solo el administrador ve indicadores, respaldo y todos los grupos; clave opcional en la API; límites de tamaño por imagen y por lote; el texto que escribe el usuario se escapa antes de mostrarse y las exportaciones neutralizan fórmulas maliciosas en CSV/Excel; la app se niega a abrir si los códigos son los de la plantilla. Hay 16 amenazas analizadas en `docs/07`.

**6. ¿Cómo saben que las mediciones son correctas?**
Se comparan contra una referencia manual (centros marcados por una persona): VP, FP, FN → exactitud, precisión y recall. **Hasta hoy eso solo se probó con 6 imágenes sintéticas** (precisión 1,0 y recall 0,997: 389 de 390) y demuestra que el software funciona, **no** que sirva con muestras reales. La validación con imágenes reales es la tarea pendiente del piloto.

**7. ¿Por qué visión clásica y no aprendizaje profundo?**
Porque no hay un conjunto de imágenes reales etiquetadas para entrenar, la técnica clásica es explicable (cada paso se puede mostrar) y es liviana para correr en un servidor gratuito (ADR-003). Su límite: en imágenes muy densas, con partículas muy pequeñas o con fondo texturizado se degrada; por eso el usuario ajusta polaridad, umbral y tamaño mínimo, y puede ver el paso a paso.

**8. ¿Cómo se calcula el tamaño en nanómetros?**
Diámetro equivalente en píxeles × escala (nm por píxel). La escala sale de la barra de escala de la imagen: valor de la barra en nm dividido por su largo en píxeles. Sin escala el resultado queda en píxeles.

**9. ¿Cómo separan las partículas que están pegadas?**
Con la transformada de distancia (el centro de cada partícula es un pico) y *watershed* sobre esos picos, con un parámetro de sensibilidad que el usuario puede cambiar. Las partículas que salen de un aglomerado quedan marcadas.

**10. ¿Qué es un «lote» y qué es un «análisis»?**
Un lote es el conjunto de imágenes que sube un grupo de una vez; un análisis es el resultado de **una** imagen dentro del lote.

**11. ¿Se guarda información personal?**
No de personas: los datos se asocian a un código anónimo de grupo («Grupo 1»). Se guardan las imágenes que el grupo sube (en grises y recortadas), por eso hay un aviso de tratamiento de datos (Ley 1581 de 2012) y cada grupo puede borrar sus lotes.

**12. ¿Quién ve mis datos?**
Cada grupo solo ve y borra sus lotes. El administrador ve todo. La API (con clave) ve todo.

**13. ¿Qué pasa si dos grupos suben a la vez?**
SQLite permite una escritura a la vez; la segunda espera hasta 30 segundos. Cada lote se guarda en una transacción, así que no quedan datos a medias. Para decenas de usuarios simultáneos habría que cambiar de motor; para el piloto es suficiente.

**14. ¿Cómo se prueba el sistema?**
65 pruebas automáticas (en Python 3.12 y 3.13) que cubren el procesamiento, la base, la API, el control de acceso, el respaldo y el panel (con `streamlit.testing`), más una prueba manual de extremo a extremo en un navegador. Hay un flujo de integración continua definido en GitHub Actions, pero **todavía no se ha ejecutado**.

**15. ¿Qué ahorro de tiempo logra BioScan?**
Todavía no hay una cifra del piloto: el indicador se calcula con los cronómetros que registren los grupos (manual vs. con BioScan) y mientras no haya datos dice «SIN DATOS». Cualquier número que aparezca en un prototipo o ejemplo es ilustrativo, no un resultado.

**16. ¿La interfaz es la misma del prototipo de Figma?**
Sigue su estética (barra lateral azul marino, tarjetas, etiquetas de estado, acceso en dos paneles) pero **todas las cifras y tablas salen de datos reales**, no de los ejemplos del diseño. Lo que depende del modelo de negocio (disposición a pagar, costos, ingresos) no está en la plataforma: pertenece a los anexos 8 y 9.

**17. ¿Quién es el dueño del software / tiene licencia?**
No está definido: no se agregó licencia y la titularidad con la universidad no está confirmada ([08](08_gestion_del_proyecto.md) §10). Es mejor decirlo que inventarlo.

---

## 10. Lo que NO debes afirmar (para no quedar expuesto)

- ✗ «BioScan tiene 99,7 % de recall.» → Es solo en 6 imágenes **sintéticas**; no es un resultado del piloto.
- ✗ «El sistema reduce el tiempo en X %.» → Sin cronómetros reales no hay cifra.
- ✗ «Los datos están seguros para siempre.» → En Streamlit Cloud gratuito el disco es efímero; depende del respaldo manual.
- ✗ «La API está en producción.» → Solo se ejecuta en local; en la nube solo está el panel.
- ✗ «Usa inteligencia artificial / deep learning.» → Usa visión por computador clásica.
- ✗ «Cada usuario tiene su cuenta.» → El acceso es por código de **grupo**.
- ✗ «Ya corre en integración continua / en Docker.» → Están definidos, pero **no** se han ejecutado ni construido en el entorno de desarrollo.
- ✗ «Está en nivel TRL 4 certificado.» → Es la lectura del autor, no una certificación.

Y lo que **sí** puedes afirmar con firmeza: el sistema funciona de extremo a extremo (subir → procesar → guardar → validar → exportar → indicadores), tiene 65 pruebas automáticas, separa los datos por grupo, no inventa cifras (muestra SIN DATOS) y su documentación de ingeniería está completa (ERS, arquitectura, API, pruebas, manual, despliegue, seguridad, gestión y ADR).

---

## 11. Glosario rápido

| Término | Significado |
|---|---|
| **SEM / TEM** | Microscopía electrónica de barrido / de transmisión: las imágenes de entrada |
| **nm/px** | Cuántos nanómetros mide un píxel de la imagen (la escala) |
| **Otsu** | Método automático para elegir el umbral entre fondo y partícula |
| **CLAHE** | Mejora de contraste por zonas |
| **Watershed** | Técnica que «inunda» desde los picos para separar objetos pegados |
| **D10 / D50 / D90** | Diámetros por debajo de los cuales está el 10 %, 50 % y 90 % de las partículas |
| **VP / FP / FN** | Verdaderos positivos / falsos positivos / falsos negativos al comparar con la referencia manual |
| **API REST** | Interfaz para que programas usen el sistema por HTTP |
| **FastAPI / Streamlit** | Las librerías de Python con las que se hicieron la API y el panel |
| **SQLite** | Base de datos en un solo archivo |
| **Clave foránea** | Columna que apunta a la fila de otra tabla (`lote_id` apunta a `lotes.id`) |
| **Transacción** | Grupo de escrituras que se guardan todas o ninguna |
| **Efímero** | Que se puede perder al reiniciar (el disco de Streamlit Cloud gratuito) |
| **ADR** | Registro de una decisión de arquitectura y sus alternativas |
| **PMV** | Producto mínimo viable |
