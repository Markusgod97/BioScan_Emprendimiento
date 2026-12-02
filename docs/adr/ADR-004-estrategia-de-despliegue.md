# ADR-004 · Streamlit Community Cloud como destino principal y Docker como alternativa persistente

Estado: Aceptada · Registrada: 2026-11-30

## Contexto
El sitio debe estar **publicado** y accesible para los usuarios del piloto, sin presupuesto de infraestructura y con el mínimo de mantenimiento. Los datos del piloto no deben perderse sin aviso.

## Decisión
1. **Destino principal:** Streamlit Community Cloud (gratuito), desplegando `app.py` directamente desde GitHub, con códigos de acceso en *Secrets*. Sirve por HTTPS y reinstala con cada cambio en la rama.
2. **Alternativa con persistencia:** imagen Docker (`python:3.12-slim`, usuario sin privilegios, volumen `/data`, comprobación de salud) y `docker-compose.yml` con el panel y, opcionalmente, la API. Sirve para cualquier proveedor que ejecute contenedores con un volumen.
3. **Compensación de la persistencia:** la página Administración permite descargar y restaurar un respaldo completo.

## Alternativas consideradas
| Alternativa | Por qué no es la principal |
|---|---|
| Servidor virtual propio | Costo y mantenimiento (actualizaciones, TLS, copias) desproporcionados para el piloto |
| Otras plataformas de contenedores con nivel gratuito | Válidas (es la opción B); los límites y precios cambian y exigen cuenta de pago o tarjeta en varios casos |
| Solo ejecución local | No cumple el objetivo: el sitio debe estar desplegado |

## Consecuencias
- (+) Publicación en minutos con una cuenta de GitHub y una de Streamlit.
- (+) La imagen Docker deja una salida si se necesita persistencia o la API.
- (−) **Disco efímero** en la nube de Streamlit (ver ADR-002) y recursos compartidos.
- (−) La API no se despliega en Streamlit Community Cloud.
- (−) La imagen Docker **no se construyó** en el entorno de desarrollo (sin demonio Docker); solo se validó la sintaxis de `docker-compose.yml`. Debe construirse una vez al desplegar.

## Cuándo revisarla
Si el piloto necesita datos persistentes sin intervención manual o la API en producción: pasar a Docker con volumen o a un servicio gestionado.
