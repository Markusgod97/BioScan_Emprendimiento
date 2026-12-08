# 05 · Manual de usuario

**BioScan** cuenta y mide nanopartículas en tus imágenes SEM/TEM, te deja comprobar el resultado contra tu propio conteo manual
y exporta los datos. Este manual cubre el panel web. Las capturas son del sitio funcionando con **imágenes sintéticas de prueba**;
los nombres de lote, los cronómetros y las cifras que se ven en ellas son **valores de prueba**, no resultados del piloto.

> **Antes de empezar.** BioScan es un método clásico de visión por computador: funciona muy bien con partículas nítidas y
> separadas, y se degrada con imágenes muy densas, de bajo contraste o con fondo texturizado. **Revisa siempre el resultado a
> ojo** (pestaña «Paso a paso») y valídalo contra tu conteo manual antes de usar los números en un informe.

## 1. Ingresar

1. Abre el enlace del sitio que te entregó el equipo del piloto.
2. Escribe el **código de acceso de tu grupo** (por ejemplo, el de «Grupo 1») y pulsa **Entrar**.

![Pantalla de acceso](capturas/08_acceso.png)

- Con tu código solo ves **los lotes de tu grupo**. Nadie de otro grupo ve los tuyos.
- Si el código es incorrecto verás «Código no válido» y tendrás que esperar unos segundos antes de reintentar.
- Para terminar, pulsa **Salir** en la barra lateral (recomendado en equipos compartidos).
- Si el sitio dice «Modo abierto» en la barra lateral, no hay códigos configurados y todos los lotes son visibles: **no subas datos reales**.

### Panel general (página de inicio)

Al entrar se abre el **Panel general**, un resumen de lo que hay registrado. Todas las cifras salen de la base de datos; nada es un ejemplo.

![Panel general](capturas/14_panel_general.png)

- **Lotes, Imágenes analizadas y Partículas medidas:** conteos de tu grupo (el administrador ve todos los grupos).
- **Tiempo ahorrado:** suma de (tiempo manual − tiempo con BioScan) de los lotes que tienen **los dos** cronómetros. Si ninguno los tiene dice **SIN DATOS**; el sistema no lo estima.
- **Lotes recientes:** los últimos cinco, con su estado de validación (*Sin validar*, *Validación parcial* o *Validado*).
- **Procesar un lote:** lleva a la página de carga. El menú de la izquierda sirve para moverte entre páginas.

Mientras no haya lotes, el panel lo dice y muestra ceros:

![Panel general sin datos](capturas/15_panel_general_sin_datos.png)

## 2. Procesar un lote (R1 · Cargar lote)

En **Procesar lote**:

![Procesar lote](capturas/09_grupo_procesar_lote.png)

1. **Nombre del lote:** el que quieras (p. ej. «Sílice 12 nov»). El grupo ya viene fijado con tu código.
2. **Imágenes del lote:** arrastra tus imágenes (PNG, JPG o TIFF). Máximo **20 por lote** y **60 MB** por imagen.
   ¿Solo quieres probar? Marca *«No tengo imágenes a la mano: usar 3 imágenes de ejemplo»*.
3. **Escala:** de ella dependen los tamaños en nanómetros. Elige una opción:
   - *Conozco los nm por píxel*: escribe el valor.
   - *Calibrar con la barra de escala*: mide la barra en la imagen (largo en píxeles) y escribe su valor en nm.
   - *Sin calibrar*: los resultados salen en píxeles.
4. **Configuración de lote:**

   | Opción | Cuándo cambiarla |
   |---|---|
   | Partículas claras / oscuras | Si las partículas son más oscuras que el fondo (típico en TEM), elige *Oscuras sobre fondo claro* |
   | Método de umbral | *Adaptativo* si la iluminación es irregular |
   | Separación de aglomerados | *Alta* separa más partículas unidas (riesgo de partir una en dos); *Baja*, menos |
   | Tamaño mínimo (px²) | Sube el valor si cuenta puntos de ruido; bájalo si pierde partículas pequeñas |
   | Recortar barra inferior (px) | Quita la banda de información del microscopio para que no se analice |
   | Excluir partículas que tocan el borde | Útil para estadísticas de tamaño sin partículas cortadas |

5. **Tiempo del análisis manual (opcional):** si mediste con cronómetro cuánto tardas en caracterizar este mismo lote a mano, anótalo (en minutos).
6. Pulsa **Analizar lote**. Verás el avance imagen por imagen. Si alguna imagen no se puede leer, se omite y se te avisa; el resto se guarda.

## 3. Leer el resultado (R2 · Contar y medir)

Al terminar se abre el lote (también desde **Historial**):

![Resultado del lote](capturas/10_grupo_historial_lote.png)

- **Tarjetas del lote:** imágenes, partículas totales, tiempo de procesamiento y tiempo manual.
- **Cola de procesamiento:** una fila por imagen con el número de partículas, el tiempo y si ya se validó contra la referencia manual.
- **Tarjetas de la imagen elegida:** partículas detectadas, aglomerados separados, diámetro medio y mediana (en nm o px) y tiempo.
- **Pestañas:**
  - **Resultado:** vista comparativa (imagen original a la izquierda, segmentación a la derecha), histograma de diámetros y las estadísticas D10/D50/D90, circularidad y relación de aspecto.
  - **Paso a paso:** las cinco etapas del análisis (original → preprocesada → umbral → distancia → segmentación). Úsala para decidir si confías en el conteo.
  - **Mediciones:** una fila por partícula (posición, área, diámetro, circularidad, relación de aspecto) y su **clasificación**: *Aislada*, *Separada de aglomerado* o *Toca el borde*.
  - **Validación:** compara contra tu conteo manual.
  - **Exportar y cronómetro:** descargas y tiempos.
- **Avisos:** si BioScan detecta que la imagen no tiene estructura, que la polaridad parece incorrecta o que el contraste es muy bajo, lo dice en lugar de inventar un número. Hazles caso.

![Paso a paso](capturas/02_paso_a_paso.png)

## 4. Validar contra tu conteo manual (R3)

La validación responde «¿qué tan bien coincide BioScan con lo que yo marcaría a mano?».

1. Con `tools/herramienta_ground_truth.py` marca a mano el centro de cada partícula de la imagen; la herramienta genera un CSV con columnas `x,y`.
2. En la pestaña **Validación** sube ese CSV y pulsa *Calcular exactitud, precisión y recall*.
3. Lee los resultados:

   | Métrica | Qué significa |
   |---|---|
   | **VP** | Partículas detectadas que contienen un centro de tu referencia |
   | **FP** | Detecciones donde tú no marcaste nada (BioScan inventó o partió una) |
   | **FN** | Centros tuyos que BioScan no detectó (o fusionó con otra) |
   | **Precisión** | VP / (VP + FP): de lo que BioScan detecta, cuánto es correcto |
   | **Recall** | VP / (VP + FN): de lo que tú marcaste, cuánto encontró BioScan |
   | **Exactitud** | VP / (VP + FP + FN): resumen de ambos errores |

![Validación](capturas/03_validacion.png)

## 5. Exportar y registrar tiempos (R4)

En **Exportar y cronómetro** descarga el lote en **CSV**, **Excel** o **PDF**, y registra:
- el **tiempo del análisis manual** de ese lote (tu línea base), y
- el **tiempo del flujo completo con BioScan** (desde que subes las imágenes hasta exportar los resultados). Ambos se escriben en minutos y se guardan con *Guardar cronómetros*.

Esos dos tiempos alimentan el indicador de reducción de tiempo. Si no los registras, el indicador dirá «SIN DATOS».

![Exportar y cronómetro](capturas/04_exportar_cronometro.png)

## 6. Historial

**Historial** lista los lotes de tu grupo (fecha, imágenes, tiempos). Elige uno en *Abrir lote* para volver a verlo.

### Eliminar un lote
Dentro del lote, abre **Eliminar este lote**, marca *«Sí, quiero eliminarlo»* y pulsa **Eliminar lote**. Se borran el lote, sus mediciones y sus imágenes; **no se puede deshacer**.

## 7. Para el administrador

### 7.1 Indicadores del piloto
Solo el administrador ve esta página. Se calculan con lo guardado en la base; donde falta información dice **SIN DATOS** y explica por qué.
Las cifras para el informe final deben salir de aquí.

![Indicadores](capturas/12_admin_indicadores.png)

| Indicador | Qué necesita para calcularse |
|---|---|
| Tiempo por lote (reducción) | Cronómetro manual y cronómetro con BioScan en al menos un lote |
| Exactitud, precisión y recall | Al menos una imagen validada contra referencia manual |
| Frecuencia de uso | Un grupo con al menos 2 lotes |
| Retención | Grupos que hayan hecho un segundo lote dentro de los 30 días siguientes al primero, o cuya ventana de 30 días ya haya vencido |

### 7.2 Administración: respaldo y restauración

![Administración](capturas/13_admin_respaldo.png)

- **Respaldo:** pulsa *Preparar respaldo (.zip)* y luego *Descargar respaldo*. Contiene la base de datos y las imágenes de resultado.
  **En Streamlit Community Cloud el disco se borra al reiniciar o redesplegar la app: descarga un respaldo al terminar cada sesión del piloto.**
- **Restaurar:** sube el .zip, marca *«Entiendo que se reemplazan los datos actuales»* y pulsa *Restaurar respaldo*. Reemplaza **todos** los datos actuales.
  El sistema valida el archivo antes de tocar nada; si no es un respaldo de BioScan lo rechaza.

## 8. Preguntas frecuentes

| Pregunta | Respuesta |
|---|---|
| El conteo es muy bajo o cero | Revisa la polaridad (claras/oscuras) y el tamaño mínimo; mira la pestaña *Paso a paso* |
| Cuenta ruido como partículas | Sube el tamaño mínimo o usa umbral *Adaptativo* |
| Una partícula sale partida en dos | Baja la separación de aglomerados a *Baja* |
| Partículas pegadas salen como una sola | Sube la separación a *Alta* |
| Los tamaños salen en píxeles | No definiste la escala; vuelve a procesar con nm/px o calibra con la barra |
| «La imagen tiene N megapíxeles; el máximo es 50» | Reduce o recorta la imagen |
| «Máximo 20 imágenes por lote» | Divide el lote en partes |
| No encuentro mi lote | Cada grupo solo ve los suyos; confirma que entraste con el código correcto |
| La página tarda en abrir | En Streamlit Community Cloud la app se duerme tras 12 h sin visitas: pulsa «Yes, get this app back up!» y espera |
| Perdí los datos después de un reinicio | El disco de Streamlit Community Cloud no es permanente; pide al administrador que restaure el último respaldo |
