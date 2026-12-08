# Documentación de BioScan

**BioScan** es una plataforma web con visión por computador que cuenta y mide nanopartículas en
imágenes SEM/TEM. Este directorio contiene la documentación de ingeniería de software del proyecto
(versión del producto **1.2.0**, documentos revisados el 6 de diciembre de 2026).

| Proyecto | Detalle |
|---|---|
| Autor | Marcos Jesús López Jaimes — Ingeniería de Software |
| Institución | Corporación Universitaria Iberoamericana (Bogotá) |
| Contexto | Práctica profesional, modalidad Emprendimiento |
| Tutor/a académico/a | _completar_ |
| Estado | PMV (producto mínimo viable) desplegable; **piloto con usuarios reales pendiente** |

## Mapa de documentos

| # | Documento | Para qué sirve | Lo lee principalmente |
|---|---|---|---|
| 01 | [Especificación de requisitos (ERS)](01_ERS_requisitos.md) | Qué debe hacer el sistema: requisitos, casos de uso, trazabilidad | Tutor/a, evaluadores, equipo |
| 02 | [Arquitectura y diseño](02_arquitectura_y_diseno.md) | Cómo está construido: componentes, pipeline, datos, despliegue | Desarrolladores |
| 03 | [Referencia de la API REST](03_referencia_api.md) | Cómo integrarse por HTTP (`openapi.json` incluido) | Integradores |
| 04 | [Plan de pruebas y resultados](04_plan_de_pruebas.md) | Qué se prueba, cómo, con qué resultado y qué **no** está validado | Tutor/a, QA |
| 05 | [Manual de usuario](05_manual_de_usuario.md) | Cómo usar la plataforma paso a paso | Usuarios del piloto |
| 06 | [Guía de despliegue y operación](06_despliegue_y_operacion.md) | Publicar el sitio, configurar accesos, respaldos, solución de problemas | Quien administra |
| 07 | [Seguridad y privacidad](07_seguridad_y_privacidad.md) | Amenazas, controles, tratamiento de datos (Ley 1581 de 2012) | Tutor/a, administración |
| 08 | [Gestión del proyecto](08_gestion_del_proyecto.md) | Ciclo de vida, alcance, riesgos, configuración, definición de terminado | Tutor/a, equipo |
| 09 | [Guía de sustentación](09_guia_de_sustentacion.md) | Cómo explicar el sitio, la API, la base de datos y el almacenamiento; guion y preguntas probables | Autor (sustentación final) |
| — | [Decisiones de arquitectura (ADR)](adr/) | Por qué se eligió cada tecnología o enfoque | Desarrolladores |
| — | [CHANGELOG](../CHANGELOG.md) | Historial de versiones | Todos |

## Trazabilidad con los entregables de la práctica

| Entregable | Relación con esta documentación |
|---|---|
| Anexo 6 (solución funcional y alcance del MVP) | Fuente del alcance: ERS §2 y §7; gestión §2 |
| Anexo 7 (prototipo y validación con usuarios; tareas T1–T3) | Usabilidad: ERS RNF-05; pruebas §6. Los **resultados** de T1–T3 se reportan en el Anexo 7, no aquí |
| Anexos 8 y 9 (modelo de negocio y financiero) | Fuera de la plataforma: la disposición a pagar, los costos y los ingresos **no** se gestionan en el software |
| Pitch | Requisitos R1–R4 → flujo → PMV: matriz de trazabilidad en ERS §6 |
| Informe final | Cifras del piloto: se toman únicamente de la página «Indicadores del piloto» (indica «SIN DATOS» si falta información) |

## Convenciones

- **Idioma:** español. Los identificadores del código también están en español (`analizar_lote`, `particulas_df`…).
- **Identificadores de requisitos:** `R1–R4` (requisitos de usuario, del pitch), `RF-nn` (funcionales), `RNF-nn` (no funcionales), `CU-nn` (casos de uso), `ADR-nnn` (decisiones).
- **Diagramas:** los de Mermaid se visualizan directamente en GitHub; los de Graphviz están en `docs/diagramas/` (`.dot`, `.png`, `.svg`).
- **Honestidad de los datos:** toda cifra de desempeño indica con qué datos se obtuvo. Las cifras de exactitud actuales provienen de **imágenes sintéticas** y solo demuestran que el software funciona, no que funcione con muestras reales.

## Cómo regenerar la versión en Word

Los documentos están escritos como Markdown (documentación como código). Para entregarlos como un único `.docx`:

```bash
# requiere pandoc y @mermaid-js/mermaid-cli (mmdc)
python tools/generar_documentacion_docx.py
```

Genera `docs/BioScan_Documentacion_v1.2.0.docx` con los diagramas Mermaid convertidos a imagen.
