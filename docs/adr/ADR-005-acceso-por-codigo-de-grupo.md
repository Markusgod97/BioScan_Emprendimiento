# ADR-005 · Acceso por código de grupo, sin cuentas de persona

Estado: Aceptada (a revisar si se llegan a tratar datos personales) · Registrada: 2026-11-30

## Contexto
Una vez publicado, el sitio es accesible por enlace. Hay que impedir el uso por desconocidos y que un grupo vea los lotes de otro, **sin recoger datos personales** (los participantes son anónimos: «Grupo 1», «Grupo 2»…).

## Decisión
Control de acceso por **código** con tres roles: *grupo* (ve y borra solo sus lotes), *administrador* (ve todo, respalda, restaura y consulta los indicadores) y *abierto* (sin códigos configurados: solo para demostración y pruebas). Los códigos viven en los secretos de la plataforma o en variables de entorno; se comparan en tiempo constante, con largo mínimo de 10 caracteres y una espera creciente tras cada fallo. La API usa una clave aparte (`X-API-Key`).

## Alternativas consideradas
| Alternativa | Por qué no (por ahora) |
|---|---|
| Cuentas con correo y contraseña | Recogería datos personales (Ley 1581) y exigiría recuperación de contraseñas y almacenamiento seguro de credenciales |
| Inicio de sesión con proveedor externo (Google, GitHub) | Identifica personas; contradice el diseño anónimo |
| Solo la protección de la plataforma (apps privadas) | Depende de la plataforma y de listas de correos de los participantes |
| Sin control | Inaceptable para un sitio público con datos de investigación |

## Consecuencias
- (+) Simple de operar: se entrega un código a cada grupo; para revocar, se cambia y se reinicia.
- (+) Cumple el anonimato del piloto.
- (−) No se sabe qué persona del grupo hizo qué; no hay registro de auditoría.
- (−) La espera por fallos es por sesión (sin bloqueo global por IP) y la API no distingue grupos ([07](../07_seguridad_y_privacidad.md) §6).
- (−) Si no se configuran códigos, el panel queda abierto: la guía de despliegue lo comprueba en el paso 1 de §2.3.

## Cuándo revisarla
Si el piloto crece, si se recoge cualquier dato personal o si se requiere trazabilidad por persona: cuentas individuales con proveedor de identidad.
