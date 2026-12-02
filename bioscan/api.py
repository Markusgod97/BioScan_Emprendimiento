"""
api.py — API REST de BioScan (FastAPI).

Ejecutar:   uvicorn bioscan.api:app --reload --port 8000     (documentación en /docs)

Es una capa delgada sobre `service.py`: valida la entrada, llama al servicio y traduce los
errores a códigos HTTP (400 entrada inválida, 404 no existe).
"""
from __future__ import annotations

import hmac
import os

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Security, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from . import __version__, indicadores, service
from .acceso import PREFIJO_PLANTILLA
from .pipeline import PASOS, Parametros, calibrar_escala

MAX_ARCHIVOS = 100
MAX_BYTES_ARCHIVO = 60 * 1024 * 1024

RUTAS_ABIERTAS = {"/health"}
_cabecera_clave = APIKeyHeader(name="X-API-Key", auto_error=False)


def exigir_clave(request: Request, clave: str | None = Security(_cabecera_clave)):
    """Si BIOSCAN_API_KEY está definida, todas las rutas (menos /health) piden la cabecera X-API-Key."""
    esperada = os.environ.get("BIOSCAN_API_KEY", "").strip()
    if not esperada or request.url.path in RUTAS_ABIERTAS:
        return
    if esperada.upper().startswith(PREFIJO_PLANTILLA):       # falla cerrado: la clave de la plantilla es pública
        raise HTTPException(503, "La clave de la API es la de la plantilla (empieza por «CAMBIAR»): "
                                 "el administrador debe definir una propia en BIOSCAN_API_KEY.")
    if not clave or not hmac.compare_digest(clave.encode("utf-8"), esperada.encode("utf-8")):
        raise HTTPException(401, "Falta la clave de API o no es válida (cabecera X-API-Key).",
                            headers={"WWW-Authenticate": "ApiKey"})


app = FastAPI(title="BioScan API", version=__version__, dependencies=[Depends(exigir_clave)],
              description="Conteo y medición automática de nanopartículas en imágenes SEM/TEM.")


def _falla(e: Exception):
    if isinstance(e, service.NoEncontrado):
        raise HTTPException(404, str(e))
    if isinstance(e, ValueError):
        raise HTTPException(400, str(e))
    raise e


def _a_bool(valor: str | None, campo: str) -> bool | None:
    """None = no enviado (se usa el valor por defecto de Parametros)."""
    if valor is None or valor == "":
        return None
    v = valor.strip().lower()
    if v in ("true", "1", "on", "si", "sí", "yes"):
        return True
    if v in ("false", "0", "off", "no"):
        return False
    raise ValueError(f"«{campo}» debe ser true o false.")


class Tiempos(BaseModel):
    manual_s: float | None = Field(None, gt=0, description="Cronómetro del análisis manual del lote (s)")
    bioscan_usuario_s: float | None = Field(None, gt=0, description="Cronómetro del flujo completo con BioScan (s)")


@app.get("/health")
def health():
    return {"estado": "ok", "servicio": "BioScan", "version": __version__}


@app.post("/lotes", status_code=201)
async def crear_lote(
    grupo: str = Form(...),
    nombre: str = Form(...),
    archivos: list[UploadFile] = File(...),
    nm_por_px: float | None = Form(None),
    barra_px: float | None = Form(None, description="Largo de la barra de escala en píxeles"),
    barra_nm: float | None = Form(None, description="Valor de la barra de escala en nm"),
    # Los booleanos llegan como texto: con multipart, FastAPI convierte un `bool` ausente en False
    # (aunque el valor por defecto sea None), lo que invertiría la polaridad sin aviso.
    particulas_claras: str | None = Form(None),
    metodo_umbral: str | None = Form(None),
    separar_aglomerados: str | None = Form(None),
    sensibilidad_separacion: float | None = Form(None),
    area_min_px: int | None = Form(None),
    recorte_inferior_px: int | None = Form(None),
    excluir_bordes: str | None = Form(None),
    tiempo_manual_s: float | None = Form(None),
):
    if len(archivos) > MAX_ARCHIVOS:
        raise HTTPException(400, f"Máximo {MAX_ARCHIVOS} imágenes por lote.")
    try:
        escala = nm_por_px
        if escala is None and barra_px and barra_nm:
            escala = calibrar_escala(barra_px, barra_nm)
        datos = []
        for f in archivos:
            contenido = await f.read()
            if len(contenido) > MAX_BYTES_ARCHIVO:
                raise ValueError(f"{f.filename}: supera {MAX_BYTES_ARCHIVO // (1024 * 1024)} MB.")
            datos.append((f.filename or "imagen", contenido))
        enviados = dict(particulas_claras=_a_bool(particulas_claras, "particulas_claras"), metodo_umbral=metodo_umbral,
                        separar_aglomerados=_a_bool(separar_aglomerados, "separar_aglomerados"),
                        sensibilidad_separacion=sensibilidad_separacion, area_min_px=area_min_px,
                        recorte_inferior_px=recorte_inferior_px,
                        excluir_bordes=_a_bool(excluir_bordes, "excluir_bordes"))
        p = Parametros(**{k: v for k, v in enviados.items() if v is not None})
        return service.analizar_lote(grupo, nombre, datos, escala, p, tiempo_manual_s)
    except Exception as e:  # noqa: BLE001
        _falla(e)


@app.get("/lotes")
def listar_lotes():
    return service.listar_lotes()


@app.get("/lotes/{lote_id}")
def obtener_lote(lote_id: int):
    try:
        return service.obtener_lote(lote_id)
    except Exception as e:  # noqa: BLE001
        _falla(e)


@app.put("/lotes/{lote_id}/tiempos")
def fijar_tiempos(lote_id: int, t: Tiempos):
    try:
        return service.fijar_tiempos(lote_id, t.manual_s, t.bioscan_usuario_s)
    except Exception as e:  # noqa: BLE001
        _falla(e)


@app.delete("/lotes/{lote_id}", status_code=204)
def borrar_lote(lote_id: int):
    try:
        service.borrar_lote(lote_id)
    except Exception as e:  # noqa: BLE001
        _falla(e)
    return Response(status_code=204)


@app.get("/lotes/{lote_id}/exportar/{formato}")
def exportar(lote_id: int, formato: str):
    try:
        if formato == "csv":
            return Response(service.exportar_csv(lote_id), media_type="text/csv",
                            headers={"Content-Disposition": f"attachment; filename=bioscan_lote_{lote_id}.csv"})
        if formato == "xlsx":
            return Response(service.exportar_excel(lote_id),
                            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            headers={"Content-Disposition": f"attachment; filename=bioscan_lote_{lote_id}.xlsx"})
        if formato == "pdf":
            return Response(service.exportar_pdf(lote_id), media_type="application/pdf",
                            headers={"Content-Disposition": f"attachment; filename=bioscan_lote_{lote_id}.pdf"})
    except Exception as e:  # noqa: BLE001
        _falla(e)
    raise HTTPException(400, "Formato no válido: use csv, xlsx o pdf.")


@app.get("/analisis/{analisis_id}")
def obtener_analisis(analisis_id: int):
    try:
        return service.obtener_analisis(analisis_id)
    except Exception as e:  # noqa: BLE001
        _falla(e)


@app.get("/analisis/{analisis_id}/particulas")
def particulas(analisis_id: int):
    try:
        service.obtener_analisis(analisis_id)
        return service.particulas_df(analisis_id).to_dict(orient="records")
    except Exception as e:  # noqa: BLE001
        _falla(e)


@app.get("/analisis/{analisis_id}/imagen/{paso}")
def imagen(analisis_id: int, paso: str):
    if paso not in PASOS:
        raise HTTPException(400, f"Paso no válido. Opciones: {', '.join(PASOS)}")
    try:
        return FileResponse(service.ruta_imagen(analisis_id, paso), media_type="image/png")
    except Exception as e:  # noqa: BLE001
        _falla(e)


@app.post("/analisis/{analisis_id}/validar")
async def validar(analisis_id: int, referencia: UploadFile = File(..., description="CSV con columnas x,y")):
    try:
        return service.validar_analisis(analisis_id, await referencia.read())
    except Exception as e:  # noqa: BLE001
        _falla(e)


@app.get("/indicadores")
def get_indicadores():
    ind = indicadores.calcular()
    ind["tabla"] = indicadores.a_filas(ind)
    return ind
