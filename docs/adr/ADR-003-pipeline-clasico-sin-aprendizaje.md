# ADR-003 · Pipeline clásico (OpenCV, watershed) sin aprendizaje automático

Estado: Aceptada (a revisar con imágenes reales) · Registrada: 2026-11-30

## Contexto
Hay que contar y medir nanopartículas en imágenes SEM/TEM, separando las que se tocan. No hay un conjunto de imágenes reales anotadas para entrenar un modelo, y el servidor objetivo es de CPU compartida.

## Decisión
Un pipeline determinista: escala de grises y recorte de la barra de datos → preprocesado (suavizado gaussiano, resta de fondo, CLAHE) → umbral de Otsu o adaptativo con morfología → transformada de distancia → h-máximas y *watershed* → propiedades por región (scikit-image). Los parámetros (polaridad, sensibilidad, tamaño mínimo, recorte) son ajustables por lote y se guardan con el análisis.

## Alternativas consideradas
| Alternativa | Por qué no (por ahora) |
|---|---|
| Modelo de segmentación general (tipo SAM) | Requiere más cómputo y dependencias pesadas; fuera del alcance del PMV (Anexo 6) |
| Entrenar una red (U-Net, Cellpose, YOLO) | No hay datos anotados; el costo de anotación excede el plazo |
| Contar manualmente con ayuda de herramientas | Es justamente el proceso que se busca mejorar |

## Consecuencias
- (+) Resultados **explicables** y reproducibles; cada paso se puede mostrar (vista paso a paso).
- (+) Rápido en CPU: ≈ 0,4–0,6 s por imagen de 1024×768.
- (+) Sin datos de entrenamiento ni pesos que versionar.
- (−) **Se degrada con imágenes densas, ruidosas o con fondo texturizado**; el resultado perfecto sobre imágenes sintéticas (recall 0,997) **no** garantiza lo mismo con muestras reales.
- (−) Exige ajustar parámetros según el tipo de imagen.

## Cuándo revisarla
Cuando la validación con imágenes reales ([04](../04_plan_de_pruebas.md) §5.3) muestre un recall o una precisión insuficientes para el uso previsto: evaluar un modelo de aprendizaje como siguiente versión. El módulo de validación ya produce las métricas que sustentarían esa decisión.
