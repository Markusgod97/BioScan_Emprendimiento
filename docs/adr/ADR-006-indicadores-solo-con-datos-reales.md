# ADR-006 · Los indicadores del piloto solo se calculan con datos reales («SIN DATOS»)

Estado: Aceptada · Registrada: 2026-11-30

## Contexto
El piloto debe medir cuatro indicadores: tiempo por lote (manual frente a BioScan), exactitud/precisión/recall, frecuencia de uso y retención. Esas cifras terminan en el informe final y en la evaluación del proyecto. El único resultado de exactitud disponible hoy (recall 0,997) proviene de **seis imágenes sintéticas fáciles**, no de usuarios ni de muestras reales.

## Decisión
La página «Indicadores del piloto» calcula cada indicador **únicamente** a partir de lo que está en la base (lotes, cronómetros, validaciones). Si falta información, el indicador muestra **«SIN DATOS»** y el motivo; el sistema no estima, no interpola y no rellena. Las cifras del informe se toman solo de esa página.

## Alternativas consideradas
| Alternativa | Por qué no |
|---|---|
| Mostrar valores de referencia o «esperados» mientras no haya datos | Podrían copiarse al informe como si fueran resultados |
| Precargar los resultados de la validación sintética como métricas del piloto | Presentaría un resultado de laboratorio como desempeño real |

## Consecuencias
- (+) La integridad de los resultados del piloto depende del diseño, no de la disciplina de quien redacta.
- (+) Se detecta pronto qué datos faltan (p. ej. cronómetros del método manual).
- (−) Con el piloto sin iniciar, la página aparece casi vacía (es lo correcto; ver captura `07_indicadores_sin_datos.png`).
- Regla asociada: la disposición a pagar, los costos y los ingresos **no** se gestionan en el software; son parte del modelo de negocio (Anexos 8 y 9).

## Cuándo revisarla
No se prevé; es una regla de integridad. Solo cambiaría si el procedimiento de medición del piloto se redefine con la tutoría.
