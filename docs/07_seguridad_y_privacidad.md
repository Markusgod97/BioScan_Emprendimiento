# 07 · Seguridad y privacidad

Producto: **BioScan v1.2.0** · Alcance: panel (Streamlit), API (FastAPI), base SQLite y archivos de resultado.

> **Postura.** BioScan está pensado para un **piloto académico con pocos grupos** y datos **anonimizados**. Los controles de abajo
> son proporcionales a ese uso. No es un sistema con autenticación por persona ni se ha sometido a una auditoría de seguridad
> externa. Las limitaciones se declaran en el §6.

## 1. Activos y datos tratados

| Activo | Contenido | Sensibilidad |
|---|---|---|
| Imágenes SEM/TEM subidas | Se analizan en memoria y **no se conserva el archivo subido**, pero sí una copia en escala de grises (recortada) como primer paso del análisis, más las imágenes de procesamiento y las etiquetas | Media: pueden ser material de investigación no publicado |
| Resultados | Mediciones por partícula, resúmenes, imágenes de resultado, métricas de validación | Media |
| Metadatos del piloto | Código/nombre de grupo («Grupo 1»), nombre del lote, nombre del archivo, fechas, cronómetros | Baja, **siempre que no incluyan nombres de personas** |
| Códigos de acceso | Códigos de grupo y de administrador, clave de la API | Alta (son los secretos del sistema) |
| Respaldo (.zip) | Toda la base y las imágenes de resultado | Igual que el conjunto de lo anterior: tratarlo como confidencial |

**No se recogen** nombres, correos, documentos de identidad ni datos de contacto. Los participantes se identifican solo por un código de grupo.

## 2. Modelo de amenazas (resumen)

| # | Amenaza | Quién | Control | Riesgo residual |
|---|---|---|---|---|
| T-01 | Acceso no autorizado al panel con el enlace público | Cualquiera con el enlace | Código de acceso por rol; sin código válido no se muestra ninguna página; la navegación depende del rol | Si no se configuran códigos, el panel queda **abierto** (se avisa en la barra lateral y en el §2.3 de la guía de despliegue, que pide comprobarlo) |
| T-02 | Adivinar códigos por fuerza bruta | Atacante remoto | Largo mínimo de 10 caracteres; comparación en tiempo constante (`hmac.compare_digest`); espera creciente tras cada fallo (hasta 5 s) | La espera es **por sesión**: no hay bloqueo global por IP. Con códigos generados al azar (≥ 12 caracteres) el riesgo es bajo |
| T-03 | Un grupo ve o borra lotes de otro grupo | Usuario legítimo | El grupo se fija por el código (no se elige); el listado filtra por grupo; la vista de lote verifica el permiso; verificado con prueba automática y en navegador | La **API** no distingue grupos (ver §6) |
| T-04 | Restaurar un respaldo malicioso (*zip-slip*, archivos ajenos, base manipulada) | Administrador engañado | Solo se aceptan nombres con el patrón esperado (`bioscan.db` y `resultados/lote_N/analisis_N/…png/npz`); se rechazan rutas absolutas o con `..`; `PRAGMA integrity_check`; verificación del esquema; tope de 2 GB expandidos; no se toca lo actual si algo falla | El administrador debe restaurar solo respaldos que descargó del propio sistema |
| T-05 | Inyección SQL | Usuario | Todas las consultas usan parámetros (`?`); no se concatenan valores en el SQL | — |
| T-06 | Inyección de HTML/JavaScript en el panel | Usuario con nombre de grupo o lote manipulado | Streamlit escapa el texto por defecto; el HTML dinámico (cabecera del lote y los componentes de `bioscan/ui.py`: tablas, chips y tarjetas) escapa todo texto de usuario con `html.escape`; solo el HTML que genera el propio módulo se marca como de confianza. Cubierto por `TestUi` | — |
| T-07 | **Inyección de fórmulas** en CSV/Excel («CSV injection»): un nombre de lote, grupo o archivo que empieza por `=`, `+`, `-` o `@` se ejecutaría al abrir la exportación | Usuario | Las celdas de texto que empiezan por esos caracteres se exportan con apóstrofo inicial; los números no cambian. Cubierto por 2 pruebas | — |
| T-08 | Agotamiento de recursos subiendo archivos enormes o muchas imágenes | Usuario o atacante autenticado | Límites: 20 imágenes por lote en el panel (100 en la API), 60 MB por imagen, 50 megapíxeles, `maxUploadSize` = 200 MB | Sin límite de lotes por día; sin pruebas de carga |
| T-09 | Imágenes que explotan el decodificador | Atacante autenticado | OpenCV decodifica en memoria; se rechazan imágenes ilegibles y se comprueban las dimensiones **antes** de procesar | Dependencia de terceros: mantener las bibliotecas actualizadas (§5) |
| T-10 | Uso de la API sin permiso | Cualquiera que alcance la API | Clave `X-API-Key` (comparación en tiempo constante); `/health` queda abierto | Una sola clave compartida, sin roles |
| T-11 | Falsificación de petición (CSRF) | Sitio externo | `enableXsrfProtection = true` en la configuración de Streamlit | — |
| T-12 | Escalada dentro del contenedor | Atacante con ejecución de código | La imagen corre con un usuario sin privilegios (`uid 1000`) | No se construyó la imagen en el entorno de desarrollo (ver [04](04_plan_de_pruebas.md) §7) |
| T-13 | Fuga de secretos al repositorio | Autor por descuido | `.gitignore` excluye `.env`, `.streamlit/secrets.toml`, la base y los resultados; el repositorio solo trae plantillas (`*.example`) | Revisar `git status` antes del primer *commit* |
| T-14 | Pérdida de datos | Reposo o redespliegue en Streamlit Cloud | Respaldo y restauración desde Administración; volumen persistente en Docker | El respaldo es **manual** |
| T-15 | Tráfico interceptado | Red | Streamlit Community Cloud sirve por HTTPS; en Docker debe ponerse un proxy con TLS | En Docker, sin proxy el tráfico va sin cifrar |
| T-16 | Publicar con los **códigos de ejemplo de la plantilla** (`CAMBIAR-…`), que son públicos | Autor por descuido | El panel **falla cerrado**: si algún código empieza por `CAMBIAR`, no muestra el formulario de entrada y explica qué corregir; el administrador ve además las advertencias (código corto o repetido) en la barra lateral. Lo mismo ocurre con la clave de la API: con la clave de la plantilla responde 503. Cubierto por 4 pruebas | Una plantilla modificada solo en parte (p. ej. un código corto pero propio) sigue aceptándose con advertencia |

## 3. Controles implementados, con su verificación

| Control | Dónde | Verificación |
|---|---|---|
| Autenticación por código y roles | `bioscan/acceso.py`, `app.py` | `TestAcceso` (7) y `TestDashboard` (7); navegador: comprobaciones 1–5, 8, 9 |
| Aislamiento por grupo | `service.listar_lotes(grupo=…)`, `app.vista_lote` | `test_listar_lotes_por_grupo`, `test_un_grupo_solo_ve_lo_suyo…`; navegador: comprobación 9 |
| Clave de API | `bioscan/api.py` (`exigir_clave`) | `TestApiClave` (4) |
| Validación de respaldos | `service.restaurar_respaldo` | `TestRespaldo` (3, con 7 casos maliciosos) |
| Límites de tamaño | `service._decodificar`, `app.py` | `test_imagen_demasiado_grande_se_rechaza` |
| Neutralización de fórmulas | `service._sin_formulas` | `test_exportaciones_neutralizan_formulas`, `test_los_numeros_negativos_no_se_alteran…` |
| Derecho de supresión | `service.borrar_lote` + botón «Eliminar este lote» | `test_borrar_lote` |
| Secretos fuera del código | `.gitignore`, `.env.example`, `secrets.toml.example` | Revisión de `git status` |

## 4. Privacidad y protección de datos (Ley 1581 de 2012)

BioScan se diseñó para **no tratar datos personales**. Si el piloto llegara a recoger alguno, la Ley 1581 de 2012 (Colombia) exige, entre otras cosas, autorización informada, finalidad clara y mecanismos de consulta y supresión.

| Principio | Cómo se atiende |
|---|---|
| **Minimización** | Solo se guarda un código de grupo, el nombre del lote y del archivo, fechas y cronómetros. No hay cuentas de persona, correos ni nombres |
| **Finalidad** | Los datos se usan únicamente para calcular los indicadores del PMV y para que cada grupo consulte sus resultados |
| **Anonimización** | Los participantes son «Grupo 1», «Grupo 2»… La asignación entre persona y grupo, si existe, **no** se almacena en el sistema |
| **Supresión** | Cada usuario puede eliminar sus lotes; el administrador puede eliminar cualquiera. El borrado es en cascada (filas e imágenes) |
| **Acceso** | Cada grupo ve solo lo suyo; el administrador ve todo |
| **Conservación** | Mientras dure el piloto. Al terminar, el administrador descarga el respaldo para archivo y borra los lotes (o la app) |
| **Seguridad** | Controles del §3 |
| **Aviso al usuario** | La pantalla de acceso y la página «Procesar lote» muestran un aviso de tratamiento de datos: código anónimo, no subir información personal ni imágenes sin autorización, y posibilidad de eliminar los lotes |

**Pendiente de decisión de la persona responsable (no lo resuelve el software):**
1. Si el piloto incluirá **imágenes de terceros** (p. ej. de un laboratorio): obtener autorización escrita de uso.
2. Si se registrará **cualquier dato personal** (aunque sea un correo para contactar): se requiere el aviso de privacidad y la autorización previa.
3. Quién actúa como **responsable del tratamiento** (el autor o la universidad).

## 5. Mantenimiento de la seguridad

| Tarea | Frecuencia |
|---|---|
| Rotar códigos de acceso y la clave de la API | Al terminar el piloto y cuando se sospeche una fuga |
| Revisar dependencias con vulnerabilidades conocidas (`pip install pip-audit && pip-audit -r requirements.lock.txt`) | Antes de cada despliegue |
| Actualizar `requirements.lock.txt` tras actualizar bibliotecas y repetir las pruebas | Con cada cambio de dependencias |
| Revisar los registros de la plataforma por intentos de acceso anómalos | Durante las sesiones del piloto |
| Descargar y guardar el respaldo | Al final de cada sesión |

## 6. Limitaciones conocidas (a propósito, para el alcance del piloto)

1. **Sin bloqueo global de intentos.** La espera ante fallos se aplica por sesión del navegador; no hay límite por dirección IP ni alerta.
2. **Códigos compartidos por grupo.** No se sabe *qué persona* del grupo hizo qué; no hay registro de auditoría de accesos.
3. **API sin aislamiento por grupo.** Quien tenga la clave de la API ve y opera todos los lotes. Por eso la API no se publica en Streamlit Community Cloud y, en Docker, debe protegerse con clave y no exponerse sin necesidad.
4. **Modo abierto por omisión.** Sin configuración no se pide código. Es útil para pruebas locales; en un despliegue público es un error de configuración (la guía [06](06_despliegue_y_operacion.md) lo comprueba en §2.3).
5. **Respaldo en claro.** El .zip no está cifrado; guardarlo en un lugar con acceso restringido.
6. **Sin auditoría de seguridad externa ni pruebas de penetración.**
7. **Streamlit Community Cloud:** las apps son accesibles por enlace y su disco es efímero; el control de acceso es el de este documento, no el de la plataforma.

## 7. Respuesta ante incidentes (guía breve)

| Situación | Acción inmediata | Después |
|---|---|---|
| Se filtró un código de grupo | Cambiar ese código en *Secrets* o `.env` y reiniciar | Informar al grupo; revisar sus lotes |
| Se filtró el código de administrador o la clave de la API | Cambiarlo ya; considerar pausar la app | Descargar el respaldo, revisar los lotes y rotar todos los códigos |
| Se subieron datos que no debían estar | El grupo (o el administrador) elimina el lote | Registrar el hecho; evaluar si aplica aviso a la persona afectada |
| El panel quedó en modo abierto en público | Configurar los códigos y reiniciar | Revisar lotes creados mientras estuvo abierto y eliminar los que no correspondan |
