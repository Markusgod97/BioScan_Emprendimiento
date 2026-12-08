# 01 · Especificación de requisitos de software (ERS)

Producto: **BioScan v1.2.0** · Formato inspirado en ISO/IEC/IEEE 29148 · Estado: vigente para el PMV

## 1. Introducción

### 1.1 Propósito
Definir qué debe hacer BioScan, bajo qué restricciones y cómo se verificará cada requisito. Sirve de
contrato entre el autor, la tutoría académica y los usuarios del piloto.

### 1.2 Alcance
BioScan es una plataforma web que **automatiza la caracterización de nanopartículas en imágenes SEM/TEM**:
detecta y cuenta las partículas, mide su tamaño y forma, separa aglomerados, permite **validar** el
resultado contra una referencia manual, **exporta** los datos y guarda un historial. Además registra los
datos del piloto (cronómetros y validaciones) y calcula los indicadores del PMV.

**Dentro del alcance del PMV** (Anexo 6): API REST con pipeline OpenCV (preprocesamiento, segmentación,
watershed y medición), calibración de escala, dashboard con resultados, vista paso a paso, exportación,
historial en base de datos y módulo de validación de métricas.

**Fuera del alcance (por ahora):** modelo tipo SAM o aprendizaje profundo, asistente en español,
corrección asistida (humano en el bucle), carpeta vigilada, repositorio abierto, extensión a otros dominios
(p. ej. espectroscopía) y cobro por créditos. La plataforma **no** maneja información comercial: la
disposición a pagar, los costos y los ingresos pertenecen al modelo de negocio (Anexos 8 y 9).

### 1.3 Definiciones

| Término | Significado |
|---|---|
| SEM / TEM | Microscopía electrónica de barrido / de transmisión |
| Lote | Conjunto de imágenes analizadas juntas con la misma configuración |
| Aglomerado | Grupo de partículas unidas que el pipeline separa con *watershed* |
| Diámetro equivalente | Diámetro del círculo con la misma área que la partícula |
| D10 / D50 / D90 | Percentiles 10, 50 y 90 de la distribución de diámetros |
| Circularidad | 4π·área / perímetro² (1 = círculo perfecto) |
| Relación de aspecto | Eje mayor / eje menor de la elipse equivalente |
| VP / FP / FN | Verdaderos positivos / falsos positivos / falsos negativos frente a la referencia manual |
| PMV | Producto mínimo viable (el piloto) |
| Grupo piloto | Equipo de usuarios identificado con un código anónimo («Grupo 1», «Grupo 2»…) |
| SIN DATOS | Estado de un indicador al que le faltan datos reales; el sistema no estima ni rellena |

### 1.4 Referencias
Anexos 4 (problema), 5 (usuario y mercado), 6 (solución y alcance), 7 (prototipo y validación), 8 y 9
(negocio y finanzas); Ley 1581 de 2012 (protección de datos personales, Colombia).

## 2. Descripción general

### 2.1 Usuarios

| Actor | Descripción | Acceso |
|---|---|---|
| **Usuario piloto** | Investigador/a o estudiante que caracteriza nanopartículas y hoy cuenta a mano | Código de grupo; ve solo sus lotes |
| **Administrador** | Autor del proyecto; opera el piloto y recoge los indicadores | Código de administrador; ve todo, respalda y restaura |
| **Integrador** | Quien consume la API desde otro programa o script | Clave de API (cabecera `X-API-Key`) |

### 2.2 Entorno de operación
Navegador web moderno (cliente) → servidor Python 3.12 o 3.13 con Streamlit (panel), FastAPI (API) y
SQLite (datos). Se despliega en Streamlit Community Cloud o en cualquier host que ejecute contenedores
(Docker). Ver [06](06_despliegue_y_operacion.md).

### 2.3 Restricciones
1. **Método clásico** (umbral + *watershed*), sin aprendizaje automático: se degrada con imágenes densas,
   de bajo contraste o con fondo texturizado.
2. Desarrollo individual en 12 semanas: se prioriza el flujo completo y el módulo de validación.
3. **Datos del piloto anonimizados** (Ley 1581 de 2012): no se registran nombres de personas.
4. Almacenamiento SQLite (un solo escritor): adecuado para el piloto, no para alta concurrencia.
5. En Streamlit Community Cloud no se debe asumir que el disco persiste: requiere el respaldo manual (RF-23).

### 2.4 Supuestos y dependencias
- La escala (nm/px) la conoce el usuario o se calibra con la barra de escala de la imagen; de ella dependen todos los diámetros en nm.
- Las imágenes llegan en PNG, JPG o TIFF; las muestras reales del laboratorio están **por obtener** durante el piloto.

## 3. Requisitos funcionales

Los requisitos de usuario **R1–R4** provienen del pitch y del Anexo 6; cada uno se descompone en requisitos funcionales (RF).
**Prioridad:** M = imprescindible para el PMV, D = deseable.

### R1 · Cargar un lote

| ID | Requisito | Prio. |
|---|---|:-:|
| RF-01 | El sistema debe permitir subir varias imágenes PNG, JPG o TIFF en un mismo lote, con nombre de lote y grupo piloto | M |
| RF-02 | El sistema debe permitir definir la escala de tres formas: nm/px conocido, calibración con la barra de escala (largo en px y valor en nm) o «sin calibrar» (resultados en píxeles) | M |
| RF-03 | El sistema debe permitir configurar el lote: polaridad (partículas claras u oscuras), método de umbral (Otsu o adaptativo), sensibilidad de separación (baja/media/alta), tamaño mínimo (px²), recorte de la banda inferior del microscopio y exclusión de partículas que tocan el borde | M |
| RF-04 | El sistema debe ofrecer imágenes de ejemplo (sintéticas) para probar el flujo sin imágenes propias | D |
| RF-05 | El sistema debe rechazar con un mensaje claro las entradas inválidas (sin imágenes, demasiadas, demasiado grandes, ilegibles) sin detener el resto del lote | M |

### R2 · Contar y medir

| ID | Requisito | Prio. |
|---|---|:-:|
| RF-06 | El sistema debe contar las partículas de cada imagen | M |
| RF-07 | El sistema debe medir por partícula: posición (x, y), área, diámetro equivalente (px y nm si hay escala), circularidad, relación de aspecto, si proviene de un aglomerado y si toca el borde | M |
| RF-08 | El sistema debe calcular por imagen: media y mediana del diámetro, D10/D50/D90, circularidad media y relación de aspecto media | M |
| RF-09 | El sistema debe separar partículas unidas (aglomerados) y reportar cuántos aglomerados separó | M |
| RF-10 | El sistema debe mostrar el **paso a paso** del análisis: original, preprocesada, binaria, mapa de distancia y segmentación final | M |
| RF-11 | El sistema debe avisar —en vez de inventar resultados— cuando la imagen no tiene estructura, la polaridad parece incorrecta o la segmentación cubre casi toda la imagen | M |
| RF-12 | El sistema debe mostrar el histograma de la distribución de diámetros | D |

### R3 · Validar el resultado

| ID | Requisito | Prio. |
|---|---|:-:|
| RF-13 | El sistema debe comparar el análisis con una referencia manual (CSV con columnas `x,y` de los centros) y calcular VP, FP, FN, **exactitud** = VP/(VP+FP+FN), **precisión** = VP/(VP+FP) y **recall** = VP/(VP+FN) | M |
| RF-14 | El proyecto debe incluir una herramienta para marcar a mano los centros de las partículas y generar el CSV de referencia | M |

### R4 · Exportar y comparar

| ID | Requisito | Prio. |
|---|---|:-:|
| RF-15 | El sistema debe exportar un lote en CSV, Excel (.xlsx) y PDF | M |
| RF-16 | El sistema debe conservar un historial de lotes y permitir volver a abrirlos | M |
| RF-17 | El sistema debe registrar el tiempo de procesamiento automático y permitir registrar el cronómetro del análisis **manual** y del flujo completo **con BioScan** | M |
| RF-18 | El sistema debe calcular los **indicadores del PMV** exclusivamente a partir de los datos guardados: tiempo por lote, exactitud/precisión/recall, frecuencia de uso y retención (ventana de 30 días); si falta información debe mostrar **SIN DATOS** | M |

### Despliegue, acceso y operación (versiones 1.1 y 1.2)

| ID | Requisito | Prio. |
|---|---|:-:|
| RF-19 | El panel debe exigir un **código de acceso** con tres roles: abierto (si no hay códigos configurados), grupo y administrador | M |
| RF-20 | Un usuario de grupo debe ver y operar **solo los lotes de su grupo**, sin acceso a Indicadores ni Administración | M |
| RF-21 | El sistema debe permitir **eliminar un lote** con todas sus mediciones e imágenes (derecho de supresión) | M |
| RF-22 | El sistema debe limitar el tamaño de las entradas: máximo de imágenes por lote en el panel (20 por defecto), 60 MB por imagen y 50 megapíxeles | M |
| RF-23 | El administrador debe poder **descargar un respaldo** (.zip) de toda la información y **restaurarlo**, validando el contenido antes de reemplazar nada | M |
| RF-24 | El sistema debe exponer una **API REST** con las mismas capacidades que el panel (lotes, análisis, validación, tiempos, exportación e indicadores) | M |
| RF-25 | La API debe poder protegerse con una clave (`X-API-Key`), dejando `/health` abierto para la monitorización | M |
| RF-26 | El panel debe abrir en un **Panel general** con lotes, imágenes analizadas, partículas medidas y tiempo ahorrado, calculados solo con datos guardados (un grupo ve lo suyo; el administrador, todo); el tiempo ahorrado debe decir **SIN DATOS** si ningún lote tiene los dos cronómetros | D |

## 4. Requisitos no funcionales

| ID | Categoría | Requisito | Verificación |
|---|---|---|---|
| RNF-01 | Rendimiento | Una imagen de 1024×768 se procesa en ≈0,4–0,6 s y una de 2048×1536 en ≈2–3 s (en el equipo de desarrollo). Caso límite: 2048×1536 con fondo texturizado ≈4,5 s | `tools/medir_rendimiento.py` |
| RNF-02 | Fiabilidad | Una imagen ilegible no detiene el lote; si todas fallan, no se guarda nada | Pruebas automáticas |
| RNF-03 | Integridad | Mismas entradas y parámetros → mismo resultado (el pipeline es determinista); las operaciones sobre la base usan claves foráneas y borrado en cascada | Pruebas automáticas |
| RNF-04 | Honestidad de datos | Ningún indicador se estima: sin datos reales muestra «SIN DATOS» | Pruebas e inspección |
| RNF-05 | Usabilidad | Flujo único de procesamiento (Anexo 6). La prueba de usabilidad con las tareas T1 (subir lote y ver el estado), T2 (leer conteo, aglomerados y confiabilidad) y T3 (exportar y reabrir un proyecto) está definida en el Anexo 7; **sus resultados se reportan allí** | Anexo 7 |
| RNF-06 | Portabilidad | Python 3.12 y 3.13; Windows, Linux y macOS; contenedor Docker | CI (matriz 3.12/3.13) |
| RNF-07 | Seguridad | Acceso por código con comparación en tiempo constante, retardo ante fallos, aislamiento por grupo, validación de respaldos contra *zip-slip*, API protegible con clave | Pruebas; ver [07](07_seguridad_y_privacidad.md) |
| RNF-08 | Privacidad | Solo códigos anónimos de grupo; sin datos personales (Ley 1581 de 2012) | Revisión de diseño |
| RNF-09 | Mantenibilidad | Capa de servicio única compartida por panel y API; pruebas automáticas; versión semántica | `tests/`, `CHANGELOG.md` |
| RNF-10 | Disponibilidad | Mejor esfuerzo. En Streamlit Community Cloud la app entra en reposo tras 12 h sin visitas y se despierta con un clic; se acepta para el piloto | [06](06_despliegue_y_operacion.md) |
| RNF-11 | Capacidad | Piloto de pocos grupos con lotes de hasta 20 imágenes; SQLite con un solo escritor | [02](02_arquitectura_y_diseno.md) §7 |
| RNF-12 | Observabilidad | `/health` (API) y `/_stcore/health` (panel) para sondeos; registros de la plataforma | [06](06_despliegue_y_operacion.md) |

## 5. Casos de uso

```mermaid
flowchart LR
    subgraph Actores
      U([Usuario piloto])
      A([Administrador])
      I([Integrador])
    end
    subgraph BioScan
      CU1[CU-01 Procesar lote]
      CU2[CU-02 Revisar paso a paso]
      CU3[CU-03 Validar con referencia]
      CU4[CU-04 Exportar resultados]
      CU5[CU-05 Consultar historial]
      CU6[CU-06 Registrar cronómetros]
      CU7[CU-07 Ver indicadores]
      CU8[CU-08 Respaldar y restaurar]
      CU9[CU-09 Eliminar lote]
      CU10[CU-10 Integrar por API]
    end
    U --> CU1 & CU2 & CU3 & CU4 & CU5 & CU6 & CU9
    A --> CU1 & CU7 & CU8 & CU9 & CU5
    I --> CU10
```

| CU | Nombre | Actor | Flujo principal | Alternativas / excepciones |
|---|---|---|---|---|
| CU-01 | Procesar lote | Usuario, Admin | 1) Entra con su código. 2) En «Procesar lote» sube imágenes (o marca el ejemplo). 3) Define escala y configuración. 4) Pulsa «Analizar lote». 5) El sistema procesa, guarda y muestra el lote | Sin imágenes → aviso. Imagen ilegible → se omite y se informa. Todas fallan → no se guarda. Demasiadas o muy grandes → error claro |
| CU-02 | Revisar paso a paso | Usuario | Abre una imagen del lote y recorre las cinco etapas del pipeline y la superposición final | Si hay advertencias de calidad, se muestran junto al resultado |
| CU-03 | Validar con referencia | Usuario | Genera el CSV con la herramienta de *ground truth*, lo sube en la pestaña «Validación» y lee VP/FP/FN, exactitud, precisión y recall | CSV inválido → error; las métricas quedan guardadas por análisis |
| CU-04 | Exportar resultados | Usuario | En «Exportar y cronómetro» descarga CSV, Excel o PDF del lote | — |
| CU-05 | Consultar historial | Usuario, Admin | Abre un lote anterior desde «Historial» | Un grupo solo ve sus lotes; el administrador ve todos |
| CU-06 | Registrar cronómetros | Usuario | Anota el tiempo del análisis manual y del flujo con BioScan y los guarda | Valores no numéricos o negativos → rechazo |
| CU-07 | Ver indicadores | Admin | Abre «Indicadores del piloto» y descarga la tabla en CSV | Falta de datos → «SIN DATOS» con el motivo |
| CU-08 | Respaldar y restaurar | Admin | «Preparar respaldo» → descarga el .zip. Para restaurar: sube el .zip, confirma y restaura | .zip inválido o malicioso → se rechaza sin tocar los datos actuales |
| CU-09 | Eliminar lote | Usuario, Admin | En el lote, abre «Eliminar este lote», confirma y elimina | Sin confirmar, el botón queda deshabilitado |
| CU-10 | Integrar por API | Integrador | `POST /lotes` con imágenes → lee `/lotes/{id}`, `/analisis/{id}/particulas`, exporta | Sin clave válida → 401; ver [03](03_referencia_api.md) |

## 6. Matriz de trazabilidad

| Req. de usuario | Requisitos funcionales | Implementación | Verificación (pruebas en `tests/`) | Evidencia visible |
|---|---|---|---|---|
| **R1** Cargar lote | RF-01…05, RF-22 | `app.py` (`pagina_procesar`), `service.analizar_lote`, `pipeline.calibrar_escala` | `test_lote_se_guarda_y_se_consulta`, `test_entradas_invalidas`, `test_imagen_ilegible_no_detiene_el_lote…`, `test_imagen_demasiado_grande_se_rechaza`, `test_modo_abierto_procesa_las_imagenes_de_ejemplo`, `test_sin_imagenes_avisa_y_no_guarda` | Captura 01 |
| **R2** Contar y medir | RF-06…12 | `bioscan/pipeline.py`, vista «Resultado/Paso a paso» | `test_detecta_la_mayoria_de_particulas`, `test_la_escala_convierte_a_nanometros`, `test_imagen_sin_particulas`, `test_ruido_no_se_cuenta_como_particulas`, `test_polaridad_incorrecta_avisa_o_no_inventa`, `test_parametros_invalidos`, `test_imagen_en_grises_y_color_dan_lo_mismo` | Capturas 01, 02 |
| **R3** Validar | RF-13, RF-14 | `bioscan/metrics.py`, `service.validar_analisis`, `tools/herramienta_ground_truth.py` | `test_deteccion_perfecta`, `test_falso_positivo_falso_negativo_y_fusion`, `test_referencia_invalida`, `test_lectura_csv_con_y_sin_encabezado`, `test_validacion_guarda_metricas` | Captura 03 |
| **R4** Exportar y comparar | RF-15…18 | `service.exportar_*`, `service.fijar_tiempos`, `bioscan/indicadores.py`, `report.py` | `test_exportaciones_son_archivos_validos`, `test_cronometros`, `test_indicadores_sin_datos_no_estiman_nada`, `test_indicadores_con_datos`, `test_retencion_y_frecuencia_con_fechas_controladas` | Capturas 04–07, 12 |
| (Despliegue) | RF-19…21, RF-23 | `bioscan/acceso.py`, `app.py`, `service.crear_respaldo/restaurar_respaldo/borrar_lote` | `TestAcceso` (7), `TestRespaldo` (3), `test_borrar_lote`, `test_con_codigos_pide_acceso…`, `test_un_grupo_solo_ve_lo_suyo…`, `test_el_administrador_ve_todo…` | Capturas 08–13 |
| (API) | RF-24, RF-25 | `bioscan/api.py` | `test_flujo_completo_por_http`, `test_errores_http`, `TestApiClave` (4) | `/docs` |
| (Panel general) | RF-26 | `app.py` (`pagina_panel`), `service.resumen_panel`, `bioscan/ui.py` | `TestResumenPanel` (4), `TestUi` (6), `test_panel_general_vacio_no_inventa_cifras`, `test_panel_general_muestra_solo_los_datos_del_grupo`, `test_el_boton_del_panel_lleva_a_procesar_lote` | Capturas 14, 15 |

## 7. Criterios de aceptación del PMV

1. Las 65 pruebas automáticas pasan en Python 3.12 y 3.13.
2. Un usuario puede completar R1 → R4 en el panel desplegado, con su código de grupo.
3. Un grupo **no** puede ver los lotes de otro (verificado en navegador y por prueba automática).
4. El respaldo se descarga y se puede restaurar.
5. Los indicadores muestran «SIN DATOS» cuando no hay información real.
6. La documentación declara qué está validado (software con datos sintéticos) y qué no (desempeño con muestras reales).
