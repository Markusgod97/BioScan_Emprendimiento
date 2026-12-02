# ADR-001 · Monolito modular: panel y API comparten una capa de servicio

Estado: Aceptada · Registrada: 2026-11-30

## Contexto
BioScan necesita una interfaz para personas (cargar lotes, ver resultados) y una interfaz para programas (integración). El autor es una sola persona, con un plazo corto y sin presupuesto de infraestructura.

## Decisión
Un solo código base en Python con módulos separados por responsabilidad:
`pipeline` (visión) → `service` (casos de uso y datos) → `api` (FastAPI) y `app` (Streamlit). El panel y la API **no** se llaman entre sí: ambos usan `bioscan/service.py` y la misma base SQLite.

## Alternativas consideradas
| Alternativa | Por qué no |
|---|---|
| Microservicios (API separada del panel por red) | Más piezas que desplegar y operar para un equipo de una persona; sin beneficio a esta escala |
| Solo Streamlit, sin API | Perdería la integración por HTTP prevista en el alcance (R4) |
| API + aplicación de una sola página (React/Vue) | Duplica el esfuerzo de interfaz; Streamlit entrega el panel con mucho menos código |

## Consecuencias
- (+) Una sola unidad de despliegue; una sola batería de pruebas; la lógica no se duplica.
- (+) El panel se despliega solo en Streamlit Community Cloud, que no ejecuta la API (ADR-004).
- (−) Escalar el panel y la API de forma independiente exigiría separarlos (el diseño por capas lo permite).
- (−) El análisis corre dentro de la petición: un lote grande bloquea la sesión (deuda técnica, [08](../08_gestion_del_proyecto.md) §9).

## Cuándo revisarla
Si hay varios usuarios simultáneos con lotes grandes: separar el cómputo en una cola de trabajos.
