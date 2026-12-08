# 04 · Plan de pruebas y resultados

Producto: **BioScan v1.2.0** · Última ejecución completa: 6 de diciembre de 2026

> **Lectura honesta de este documento.** Las pruebas actuales demuestran que **el software funciona** (cálculos,
> validaciones, seguridad, flujos). **No** demuestran que el método segmente bien **muestras reales** de laboratorio:
> las imágenes usadas son sintéticas. La validación con imágenes reales y usuarios es parte del piloto (§6) y sus resultados
> todavía no existen.

## 1. Estrategia

| Nivel | Qué verifica | Herramienta | Dónde |
|---|---|---|---|
| Unitario | Métricas, pipeline, acceso, parámetros | `unittest` | `tests/test_bioscan.py`, `tests/test_despliegue.py` |
| Integración | Servicio + SQLite + disco: lote completo, validación, exportaciones, respaldo | `unittest` con base y carpeta temporales | ídem |
| Sistema (API) | Flujo completo por HTTP, errores y clave de API | `fastapi.testclient` (httpx) | ídem |
| Sistema (panel) | Páginas, roles, aislamiento, formularios | `streamlit.testing.v1.AppTest` | `TestDashboard` |
| Extremo a extremo | Servidor real + navegador (login, lote de ejemplo, aislamiento entre grupos, administración, descarga del respaldo) | Playwright (Chromium) | ejecución manual documentada en §4 |
| Entorno limpio | Instalación desde cero con `requirements.lock.txt` en Python 3.12.3 | `venv` nuevo | ejecución manual |
| Integración continua | Todo lo anterior en cada *push* y *pull request* | GitHub Actions (matriz Python 3.12 y 3.13) | `.github/workflows/ci.yml` |

Ejecución local:

```bash
python -m unittest discover -s tests -t . -v      # 65 pruebas
```

## 2. Resultados de la última ejecución

| Entorno | Resultado | Duración |
|---|---|---|
| Python 3.13 (desarrollo) | **65 de 65 OK** | ≈ 69 s |
| Python 3.12.3, entorno limpio con `requirements.lock.txt` | **65 de 65 OK** | ≈ 54 s (ver la nota de verificación del .zip más abajo) |
| GitHub Actions (3.12 y 3.13) | Se ejecuta al subir el repositorio; el flujo está definido pero **aún no se ha corrido en GitHub** | — |

## 3. Catálogo de pruebas automáticas (65)

### 3.1 Métricas de validación (4)
| Prueba | Verifica |
|---|---|
| `test_deteccion_perfecta` | VP = n, FP = FN = 0, métricas = 1 |
| `test_falso_positivo_falso_negativo_y_fusion` | Conteo correcto de FP, FN y de partículas fusionadas |
| `test_referencia_invalida` | Referencia vacía o fuera del área → error claro |
| `test_lectura_csv_con_y_sin_encabezado` | El CSV `x,y` se lee con o sin encabezado |

### 3.2 Pipeline (7)
| Prueba | Verifica |
|---|---|
| `test_detecta_la_mayoria_de_particulas` | Sobre una imagen sintética con referencia exacta |
| `test_la_escala_convierte_a_nanometros` | Diámetros en nm = px × escala |
| `test_imagen_sin_particulas` | Una imagen uniforme da cero partículas y un aviso, sin fallar |
| `test_ruido_no_se_cuenta_como_particulas` | El ruido gaussiano no produce partículas y genera aviso |
| `test_polaridad_incorrecta_avisa_o_no_inventa` | Polaridad invertida: aviso o resultado vacío, nunca un conteo inventado |
| `test_parametros_invalidos` | Rechazo de parámetros fuera de rango |
| `test_imagen_en_grises_y_color_dan_lo_mismo` | Independencia del formato de color |

### 3.3 Servicio, base de datos y API (12)
| Prueba | Verifica |
|---|---|
| `test_lote_se_guarda_y_se_consulta` | Persistencia y lectura de lote, análisis y partículas |
| `test_imagen_ilegible_no_detiene_el_lote_y_si_todas_fallan_no_se_guarda` | Tolerancia a fallos por imagen (RNF-02) |
| `test_entradas_invalidas` | Grupo vacío, lote sin imágenes y escala ≤ 0 se rechazan |
| `test_validacion_guarda_metricas` | VP/FP/FN, exactitud, precisión y recall quedan en SQLite |
| `test_cronometros` | Registro y lectura de tiempos; rechazo de valores no positivos |
| `test_exportaciones_son_archivos_validos` | CSV, Excel y PDF se generan y se pueden abrir |
| `test_borrar_lote` | Borrado en cascada de filas e imágenes |
| `test_indicadores_sin_datos_no_estiman_nada` | «SIN DATOS» cuando falta información (RNF-04) |
| `test_indicadores_con_datos` | Cálculo de los cuatro indicadores |
| `test_retencion_y_frecuencia_con_fechas_controladas` | Ventana de 30 días con fechas simuladas |
| `test_flujo_completo_por_http` / `test_errores_http` | API: crear, consultar, validar, exportar, borrar; errores 400/404/422 |

### 3.4 Despliegue, seguridad e interfaz (42)
| Clase | Pruebas | Verifica |
|---|:-:|---|
| `TestAcceso` | 7 | Modo abierto sin configuración; lectura desde secretos y desde entorno; prioridad de secretos; permisos por rol; advertencias (código corto o repetido); **detección de los códigos de la plantilla** (`CAMBIAR…`) |
| `TestServicioDespliegue` | 6 | Filtro de lotes por grupo; rechazo de imágenes que superan el límite de megapíxeles (sin guardar nada); imágenes de ejemplo válidas; medición de almacenamiento; **las exportaciones CSV/Excel neutralizan fórmulas** (nombres que empiezan por `=`, `@`…) y no alteran los números negativos |
| `TestRespaldo` | 3 | Respaldo y restauración recuperan los datos; restaurar reemplaza lo anterior; **respaldos inválidos o maliciosos se rechazan sin tocar los datos** (siete casos: no es un .zip, sin base de datos, ruta fuera de la carpeta, ruta con `..`, archivo ajeno como un `.py`, base corrupta y base con esquema ajeno) |
| `TestApiClave` | 4 | API abierta sin clave configurada; 401 sin cabecera o con clave errónea; `/health` abierto e informa la versión; **con la clave de la plantilla la API responde 503** (falla cerrada) |
| `TestDashboard` | 12 | **El panel abre en «Panel general»**; panel vacío sin cifras inventadas («SIN DATOS»); el panel de un grupo no cuenta lotes ajenos; el botón del panel lleva a «Procesar lote»; **el histograma conserva el orden de los intervalos**; «Salir» limpia la sesión; procesa el ejemplo en modo abierto; aviso sin imágenes; login con código incorrecto; **un grupo solo ve lo suyo y no ve Indicadores ni Administración**; el administrador ve todo y la página de administración; **con códigos de plantilla el acceso queda bloqueado** (sin formulario de entrada); el administrador ve las advertencias de configuración |
| `TestResumenPanel` | 4 | `service.resumen_panel`: sin datos; totales y filtro por grupo; el ahorro de tiempo solo con **los dos** cronómetros (puede ser negativo: no se maquilla); validación contada por imagen |
| `TestUi` | 6 | `ui.py`: el texto del usuario se escapa en chips, tablas y datos; el HTML de confianza no se escapa dos veces; tono desconocido → neutro; estados de validación; barra entre 0 y 100; iniciales |

## 4. Prueba extremo a extremo con navegador real (6-dic-2026)

Servidor Streamlit real con códigos de prueba (administrador y dos grupos), recorrido con Chromium:

| # | Comprobación | Resultado |
|---|---|:-:|
| 1 | Aparece la pantalla de acceso, con el aviso de tratamiento de datos | ✔ |
| 2 | Sin sesión no se muestra la navegación | ✔ |
| 3 | Un código incorrecto se rechaza («Código no válido») | ✔ |
| 4 | Un código de grupo entra y muestra «Sesión de grupo» con su nombre | ✔ |
| 5 | La app abre en «Panel general» | ✔ |
| 6 | El grupo no ve «Indicadores del piloto» ni «Administración» | ✔ |
| 7 | El lote de ejemplo (3 imágenes sintéticas) se procesa y se guarda | ✔ |
| 8 | El historial del grupo muestra su lote | ✔ |
| 9 | «Salir» devuelve a la pantalla de acceso | ✔ |
| 10 | **El Grupo 2 no ve el lote del Grupo 1** | ✔ |
| 11 | El administrador abre Indicadores (todo en «SIN DATOS») | ✔ |
| 12 | «Preparar respaldo» → se descarga un .zip válido con la base y las imágenes | ✔ |

Capturas en `docs/capturas/` (08 a 15). Resultado: **12 de 12 comprobaciones superadas** (la ejecución del guion automático registra 13 verificaciones porque separa el aviso de datos como una comprobación propia). Se ejecutó sobre la v1.2.0, ya con la interfaz rediseñada.

## 5. Validación del pipeline

### 5.1 Con imágenes sintéticas (hecho)
Seis imágenes en `data/sinteticas/` (partículas nítidas sobre fondo oscuro, con referencia exacta generada por `tools/make_synthetic.py`):

| Métrica | Resultado |
|---|---|
| Partículas de referencia | 390 |
| Verdaderos positivos | 389 |
| Precisión | 1,000 |
| Recall | 0,997 |

**Limitación:** son imágenes *fáciles*. Este resultado prueba que el código hace lo que dice; **no** debe presentarse como resultado del piloto ni como desempeño con muestras reales.

### 5.2 Rendimiento (hecho, en el equipo de desarrollo)
| Caso | Tiempo por imagen |
|---|---|
| 1024×768 | ≈ 0,4–0,6 s |
| 2048×1536 | ≈ 2–3 s |
| 2048×1536 con fondo texturizado (caso límite) | ≈ 4,5 s (antes de la optimización: 15,6 s) |

Reproducible con `python tools/medir_rendimiento.py`. En Streamlit Community Cloud los tiempos pueden ser mayores (CPU compartida).

### 5.3 Con imágenes reales (pendiente)
Es el riesgo técnico principal (Anexo 6). Procedimiento previsto para el piloto:

1. Reunir imágenes SEM/TEM reales del laboratorio, con permiso de uso.
2. Marcar a mano los centros con `tools/herramienta_ground_truth.py` (referencia manual).
3. Procesar con BioScan, ajustando polaridad, umbral, sensibilidad y tamaño mínimo; guardar la configuración usada.
4. Subir la referencia en la pestaña «Validación» y registrar VP/FP/FN, exactitud, precisión y recall.
5. Registrar los cronómetros del análisis manual y del flujo BioScan del mismo lote.
6. Leer los resultados **solo** en «Indicadores del piloto».

## 6. Pruebas con usuarios (pendiente de resultados)

Las tareas T1–T3 del Anexo 7 (subir lote y ver el estado; leer conteo, aglomerados y confiabilidad; exportar y reabrir un proyecto)
se aplican con usuarios identificados con códigos anónimos. Los **resultados** (tareas completadas sin ayuda, tiempo por tarea,
usabilidad, recomendación) se registran en el Anexo 7 y no se reproducen aquí hasta que se midan.

## 7. Cobertura y brechas conocidas

| Área | Estado |
|---|---|
| Lógica de negocio (pipeline, métricas, indicadores, servicio) | Cubierta por pruebas automáticas |
| Seguridad de acceso y respaldos | Cubierta por pruebas automáticas y por la prueba en navegador |
| Interfaz gráfica | Cubierta por `AppTest` y el recorrido con navegador; **sin pruebas visuales automáticas** (la apariencia se revisa con las capturas) |
| Imagen Docker | **No se construyó en el entorno de desarrollo** (sin demonio Docker); solo se validó la sintaxis de `docker-compose.yml`. Debe construirse una vez al desplegar con Docker |
| Carga y concurrencia | No se hicieron pruebas de carga; SQLite con un solo escritor ([02](02_arquitectura_y_diseno.md) §7) |
| Desempeño con imágenes reales | Pendiente (§5.3) |
| Ejecución de GitHub Actions | Pendiente de la primera subida al repositorio |
