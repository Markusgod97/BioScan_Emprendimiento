# ADR-002 · SQLite como almacenamiento

Estado: Aceptada (a revisar si el piloto crece) · Registrada: 2026-11-30

## Contexto
Hay que guardar lotes, análisis, partículas, cronómetros y métricas de validación para el historial y los indicadores. El volumen esperado del piloto es pequeño (pocos grupos y lotes). Se busca cero administración.

## Decisión
SQLite en un solo archivo (`BIOSCAN_DB`, por defecto `data/bioscan.db`) con `timeout=30` s, claves foráneas y borrado en cascada. Las imágenes de resultado se guardan en disco (`BIOSCAN_RESULTADOS`), no en la base.

## Alternativas consideradas
| Alternativa | Por qué no (por ahora) |
|---|---|
| PostgreSQL gestionado | Más robusto y con escrituras concurrentes, pero exige un servicio externo, credenciales y, posiblemente, costo |
| Archivos CSV/JSON | Sin consultas ni integridad; los indicadores serían frágiles |
| Almacenamiento de objetos para las imágenes | Excesivo para el volumen del piloto |

## Consecuencias
- (+) No hay servidor de base de datos que instalar; el respaldo es copiar un archivo (más las imágenes).
- (+) Pruebas rápidas con bases temporales.
- (−) **Un solo escritor a la vez**; sin pruebas de carga.
- (−) En Streamlit Community Cloud el disco es **efímero**: los datos se pierden al reiniciar o redesplegar. Se compensa con el respaldo y la restauración de la página Administración y con la opción Docker con volumen (ADR-004).

## Cuándo revisarla
Si el piloto tiene escrituras concurrentes frecuentes, o si se necesita persistencia sin intervención manual: migrar a PostgreSQL.
