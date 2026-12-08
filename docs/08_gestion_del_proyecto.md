# 08 · Gestión del proyecto

Producto: **BioScan v1.2.0** · Contexto: práctica profesional (modalidad Emprendimiento), Corporación Universitaria Iberoamericana.

> Este documento describe **cómo se gestionó y se mantiene** el proyecto. Donde no hay un dato registrado (fechas de
> hitos anteriores, horas de esfuerzo, resultados del piloto) se dice así; **no se rellenó con estimaciones**.

## 1. Roles

| Rol | Persona | Responsabilidad |
|---|---|---|
| Autor y desarrollador (único) | Marcos Jesús López Jaimes | Requisitos, diseño, código, pruebas, documentación, despliegue y operación del piloto |
| Tutor/a académico/a | _completar_ | Revisa los entregables de cada corte y da retroalimentación |
| Usuarios del piloto | Grupos anónimos («Grupo 1», «Grupo 2»…) | Usan la plataforma, registran tiempos y comparan con su método manual |

Consecuencia de ser un equipo de una persona: el *factor camión* es 1. Esta documentación, las pruebas automáticas y las ADR existen, en parte, para reducir ese riesgo (R-08).

## 2. Ciclo de vida y forma de trabajo

**Enfoque:** iterativo e incremental, con una entrega por **corte académico** y retroalimentación de la tutoría entre cortes. Cada iteración recorre el mismo ciclo corto:

```mermaid
flowchart LR
    A[Necesidad / retroalimentación] --> B[Requisito<br/>RF · RNF · CU]
    B --> C[Diseño<br/>y decisión ADR]
    C --> D[Código<br/>+ pruebas]
    D --> E{¿65 pruebas OK<br/>en 3.12 y 3.13?}
    E -- no --> D
    E -- sí --> F[Documentar y<br/>versionar]
    F --> G[Entrega del corte<br/>y revisión de la tutoría]
    G --> A
```

**Prácticas aplicadas:**

| Práctica | Cómo se aplica |
|---|---|
| Pruebas automáticas | 65 pruebas (`unittest`), incluidas las del panel con `streamlit.testing`; se ejecutan antes de entregar ([04](04_plan_de_pruebas.md)) |
| Integración continua | Flujo de GitHub Actions (`.github/workflows/ci.yml`) en Python 3.12 y 3.13; **definido, aún no ejecutado** porque el repositorio no se ha subido desde este entorno |
| Documentación como código | Markdown en `docs/`, versionado junto al código; los diagramas están en Mermaid y Graphviz |
| Decisiones registradas | Una ADR por decisión relevante ([adr/](adr/)) |
| Versionado semántico | `MAYOR.MENOR.PARCHE` en `bioscan/__init__.py`; historial en [CHANGELOG](../CHANGELOG.md) |
| Dependencias reproducibles | Rangos en `requirements.txt` y versiones exactas en `requirements.lock.txt` |
| Datos de piloto honestos | Un indicador sin datos reales muestra «SIN DATOS»; no se estima ([ADR-006](adr/ADR-006-indicadores-solo-con-datos-reales.md)) |

## 3. Alcance y entregables

### 3.1 Estructura de entregables (EDT)

```
BioScan
├── Producto de software
│   ├── Pipeline de visión (OpenCV) ......... bioscan/pipeline.py
│   ├── Servicio de aplicación y datos ...... bioscan/service.py, db.py, metrics.py, indicadores.py
│   ├── API REST (FastAPI) .................. bioscan/api.py
│   ├── Panel web (Streamlit) ............... app.py
│   ├── Acceso por roles .................... bioscan/acceso.py
│   └── Herramientas (datos sintéticos, referencia manual, rendimiento, Word) ... tools/
├── Calidad
│   ├── Pruebas automáticas ................. tests/ (65)
│   └── Integración continua ................ .github/workflows/ci.yml
├── Despliegue
│   ├── Streamlit Community Cloud ........... requirements.txt, .streamlit/
│   └── Docker / Compose .................... Dockerfile, docker-compose.yml
├── Documentación de ingeniería ............. docs/ (este conjunto)
└── Entregables académicos .................. Anexos 4–9, informe del corte 2, pitch (fuera del repositorio)
```

### 3.2 Dentro y fuera del alcance
Ver [01 · ERS §1.2](01_ERS_requisitos.md). En resumen: el PMV cubre carga de lotes, conteo y medición con separación de aglomerados, calibración de escala, validación contra referencia manual, exportación, historial, acceso por grupo, respaldo e indicadores del piloto. **Quedan fuera** el aprendizaje profundo (tipo SAM), el asistente en español, la corrección asistida, la carpeta vigilada, el repositorio abierto, otros dominios y el cobro por créditos.

## 4. Hitos

| Hito | Producto | Estado |
|---|---|---|
| Anexos 4–6 | Problema, usuario/mercado, solución y alcance del MVP | Entregados |
| Anexo 7 (v2) | Prototipo y plan de validación con usuarios (T1–T3) | Entregado; **los resultados de T1–T3 están por registrar** |
| Anexos 8 y 9 | Modelo de negocio y modelo financiero | Entregados |
| MVP v1.0.0 | Pipeline, API, panel, SQLite, validación, exportación, indicadores (23 pruebas) | Entregado (fecha de la versión no registrada) |
| Informe del corte 2 | Informe C2 | Entregado |
| Pitch | Presentación sobre la plantilla institucional | Entregado |
| **v1.1.0 — listo para despliegue** | Acceso por roles, respaldo, límites, Docker, CI, 50 pruebas y esta documentación | **Entregado el 30-nov-2026** |
| **v1.2.0 — interfaz del prototipo y guía de sustentación** | Panel general, acceso en dos paneles, cola de lote y visor comparativo, histograma corregido, 65 pruebas y [guía de sustentación](09_guia_de_sustentacion.md) | **Entregado el 6-dic-2026** |
| Publicación del sitio | URL pública de la app | **Pendiente: la hace el autor** con la guía [06](06_despliegue_y_operacion.md) |
| Piloto con usuarios reales | Datos en «Indicadores del piloto» | **Pendiente** (corte 3) |
| Validación con imágenes reales | VP/FP/FN con referencia manual ([04](04_plan_de_pruebas.md) §5.3) | **Pendiente** |

## 5. Registro de riesgos

Valoración propuesta por el autor (probabilidad/impacto: A alta, M media, B baja); conviene revisarla con la tutoría.

| ID | Riesgo | P | I | Respuesta | Estado |
|---|---|:-:|:-:|---|---|
| R-01 | El pipeline clásico rinde peor con imágenes **reales** densas, ruidosas o con textura que con las sintéticas | A | A | Parámetros ajustables por lote; módulo de validación con referencia manual; polaridad y sensibilidad configurables; el resultado sintético no se presenta como desempeño real; si no alcanza, evaluar ADR-003 (modelo de aprendizaje) como siguiente versión | **Abierto** (principal riesgo técnico) |
| R-02 | Tiempo limitado del programa (≈ 12 semanas) para una sola persona | M | A | Alcance acotado al PMV; fuera de alcance explícito; priorización por requisito R1–R4 | Controlado |
| R-03 | Curva de aprendizaje de visión por computador | M | M | Pipeline clásico, bien documentado y con vista paso a paso; ADR-003 | Controlado |
| R-04 | No conseguir imágenes reales ni permiso para usarlas | M | A | Pedir autorización escrita; usar imágenes públicas o de la universidad; mantener las sintéticas solo para pruebas | **Abierto** |
| R-05 | Poca participación de usuarios en el piloto | M | A | Ruta corta de uso (3 pasos), imágenes de ejemplo, manual de usuario, sin registro de cuentas | **Abierto** |
| R-06 | Pérdida de datos por el disco efímero de Streamlit Community Cloud | A | M | Respaldo y restauración desde Administración; opción Docker con volumen; hábito de descargar el respaldo al final de cada sesión | Mitigado (el respaldo es manual) |
| R-07 | Propiedad intelectual del software sin definir con la universidad | M | M | No se eligió licencia; se pide confirmar la titularidad antes de publicar el repositorio como abierto | **Abierto** (decisión externa) |
| R-08 | Dependencia de una sola persona (factor camión = 1) | M | M | Pruebas, documentación, ADR y entorno reproducible | Mitigado |
| R-09 | Recursos limitados del plan gratuito (CPU/memoria compartidas) con imágenes muy grandes | M | M | Límites de 20 imágenes, 60 MB y 50 megapíxeles por imagen; optimización del pipeline (15,6 s → 4,5 s en el caso límite); documentar tiempos mayores en la nube | Mitigado |
| R-10 | Tratar datos personales sin cumplir la Ley 1581 de 2012 | B | A | Diseño sin datos personales; aviso en pantalla; supresión de lotes; decisiones pendientes en [07](07_seguridad_y_privacidad.md) §4 | Controlado |
| R-11 | Fuga de códigos de acceso | B | M | Secretos fuera del repositorio; rotación; guía de incidentes ([07](07_seguridad_y_privacidad.md) §7) | Controlado |
| R-12 | Una actualización de dependencias rompe la app | M | M | `requirements.lock.txt`; CI en 3.12 y 3.13; probar antes de desplegar | Mitigado |

## 6. Gestión de la configuración

| Elemento | Criterio |
|---|---|
| Repositorio | GitHub (URL por definir por el autor). Rama principal `main`; cambios en ramas cortas y fusión con las pruebas en verde |
| Versiones | Semántico: el **mayor** cambia con rupturas (p. ej. formato de la base), el **menor** con funciones nuevas, el **parche** con correcciones. Cada versión lleva una etiqueta `vX.Y.Z` y una entrada en el CHANGELOG |
| Mensajes de *commit* | Imperativo y breve, en español («Agrega respaldo y restauración») |
| Dependencias | `requirements.txt` (rangos) y `requirements.lock.txt` (exactas, generado con Python 3.12.3); se actualizan juntas |
| Secretos | Nunca en el repositorio: `.streamlit/secrets.toml` y `.env` están en `.gitignore`; se versionan solo los `*.example` |
| Datos | La base y los resultados (`data/bioscan.db`, `data/resultados/`) no se versionan; `data/sinteticas/` sí (3,6 MB, para pruebas) |
| Esquema de la base | Creado por `bioscan/db.py` (`CREATE TABLE IF NOT EXISTS`); un cambio de esquema exige nueva versión y migración |

### Lista de verificación para publicar una versión
1. `python -m unittest discover -s tests -t .` → todas OK (Python 3.12 y 3.13).
2. Actualizar `bioscan/__init__.py`, el CHANGELOG y los números de pruebas citados en la documentación.
3. Si cambió la API: regenerar `docs/openapi.json` ([03](03_referencia_api.md)).
4. Si cambió la interfaz: regenerar las capturas de `docs/capturas/`.
5. `git tag vX.Y.Z` y subir con `git push --tags`.
6. Desplegar y repetir la comprobación de 5 minutos ([06](06_despliegue_y_operacion.md) §2.3).

## 7. Definición de terminado (DoD)

Un cambio está **terminado** cuando:

- [ ] Cumple un requisito del ERS o resuelve un defecto identificado.
- [ ] Tiene pruebas automáticas (o se explica por qué no aplica).
- [ ] Las 65 pruebas (o más) pasan.
- [ ] No añade secretos ni datos personales al repositorio.
- [ ] Si toca seguridad, datos o despliegue: se actualizó [07](07_seguridad_y_privacidad.md) o [06](06_despliegue_y_operacion.md).
- [ ] Si toma una decisión de diseño relevante: hay una ADR.
- [ ] Queda una entrada en el CHANGELOG.

## 8. Tamaño del producto (medido el 6-dic-2026)

Líneas de código sin contar vacías ni comentarios de línea completa.

| Parte | Archivos | Líneas |
|---|:-:|--:|
| Aplicación (panel + paquete `bioscan/` + informe) | 11 | 1 797 |
| Pruebas automáticas | 2 | 666 |
| Herramientas | 4 | 323 |

## 9. Deuda técnica y evolución

| Prioridad | Elemento | Motivo | Referencia |
|:-:|---|---|---|
| 1 | Validar con imágenes reales y ajustar el pipeline | Riesgo R-01 | [04](04_plan_de_pruebas.md) §5.3 |
| 2 | Almacenamiento persistente gestionado (p. ej. PostgreSQL y almacenamiento de objetos) | El disco de Streamlit Cloud es efímero; SQLite admite un solo escritor | [ADR-002](adr/ADR-002-sqlite-como-almacenamiento.md) |
| 3 | Autenticación por persona (cuentas) y registro de auditoría | Hoy el acceso es por código de grupo | [ADR-005](adr/ADR-005-acceso-por-codigo-de-grupo.md) |
| 4 | Aislamiento por grupo en la API y límite global de intentos | Limitaciones 1 y 3 de [07](07_seguridad_y_privacidad.md) §6 | [07](07_seguridad_y_privacidad.md) |
| 5 | Respaldo automático programado | Hoy es manual | [06](06_despliegue_y_operacion.md) §2.4 |
| 6 | Cola de trabajos para lotes grandes | El análisis corre en la petición | [02](02_arquitectura_y_diseno.md) §7 |
| 7 | Modelo de aprendizaje profundo (tipo SAM) y corrección asistida | Fuera del alcance del PMV | [ADR-003](adr/ADR-003-pipeline-clasico-sin-aprendizaje.md) |
| 8 | Pruebas visuales automáticas y de carga | Hoy solo hay capturas y recorrido manual | [04](04_plan_de_pruebas.md) §7 |

## 10. Decisiones pendientes del autor

No las puede resolver el software ni este documento:

1. **Licencia y titularidad** del código (¿propiedad de la universidad, del autor o compartida?).
2. **URL del repositorio** y visibilidad (privado o público).
3. **Nombre de la tutoría** (campo vacío en [docs/README](README.md)).
4. **Imágenes reales:** de dónde salen y con qué autorización.
5. **Responsable del tratamiento de datos** durante el piloto.
