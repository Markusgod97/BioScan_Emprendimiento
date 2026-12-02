# Registro de decisiones de arquitectura (ADR)

Cada ADR explica **una decisión**: el contexto, lo que se decidió, las alternativas descartadas y las consecuencias.
Una ADR no se borra: si la decisión cambia, se escribe otra que la **reemplaza** y la anterior pasa a «Reemplazada».

| ADR | Decisión | Estado |
|---|---|---|
| [001](ADR-001-monolito-modular.md) | Monolito modular: panel y API comparten una capa de servicio | Aceptada |
| [002](ADR-002-sqlite-como-almacenamiento.md) | SQLite como almacenamiento | Aceptada (a revisar si el piloto crece) |
| [003](ADR-003-pipeline-clasico-sin-aprendizaje.md) | Pipeline clásico (OpenCV, watershed) sin aprendizaje automático | Aceptada (a revisar con imágenes reales) |
| [004](ADR-004-estrategia-de-despliegue.md) | Streamlit Community Cloud como destino principal y Docker como alternativa persistente | Aceptada |
| [005](ADR-005-acceso-por-codigo-de-grupo.md) | Acceso por código de grupo, sin cuentas de persona | Aceptada (a revisar si hay datos personales) |
| [006](ADR-006-indicadores-solo-con-datos-reales.md) | Los indicadores del piloto solo se calculan con datos reales («SIN DATOS») | Aceptada |

## Plantilla

```markdown
# ADR-nnn · Título corto
Estado: Propuesta | Aceptada | Reemplazada por ADR-nnn · Registrada: AAAA-MM-DD
## Contexto
## Decisión
## Alternativas consideradas
## Consecuencias
## Cuándo revisarla
```
