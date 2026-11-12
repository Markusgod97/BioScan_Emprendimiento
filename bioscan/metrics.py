"""
metrics.py — exactitud, precisión y recall a nivel de partícula.

La referencia es una lista de centros (x, y) marcados a mano (herramienta_ground_truth.py).
Se compara con el mapa de etiquetas que produce el pipeline:

    VP  = detecciones que contienen al menos un centro de referencia
    FP  = detecciones que no contienen ningún centro de referencia
    FN  = centros de referencia sin detección propia
          (incluye los centros extra dentro de una detección fusionada)

    Precisión = VP / (VP + FP)
    Recall    = VP / (VP + FN)
    Exactitud = VP / (VP + FP + FN)
"""
from __future__ import annotations

import csv
import io

import numpy as np


def leer_referencia_csv(contenido: bytes | str) -> np.ndarray:
    """Lee un CSV con columnas x,y (con o sin encabezado). Devuelve un arreglo (n, 2)."""
    if isinstance(contenido, bytes):
        contenido = contenido.decode("utf-8-sig")
    filas = list(csv.reader(io.StringIO(contenido)))
    puntos = []
    for fila in filas:
        if len(fila) < 2:
            continue
        try:
            puntos.append((float(fila[0]), float(fila[1])))
        except ValueError:
            continue  # encabezado u otra fila no numérica
    if not puntos:
        raise ValueError("El CSV de referencia no tiene puntos numéricos (se esperan columnas x,y).")
    return np.array(puntos, dtype=float)


def _dividir(a: float, b: float) -> float:
    return float(a) / float(b) if b else 0.0


def comparar(etiquetas: np.ndarray, referencia_xy: np.ndarray) -> dict:
    """Calcula VP, FP, FN y las tres métricas. Los centros fuera del área analizada se ignoran."""
    alto, ancho = etiquetas.shape
    ref = np.asarray(referencia_xy, float).reshape(-1, 2)
    dentro = (ref[:, 0] >= 0) & (ref[:, 0] < ancho) & (ref[:, 1] >= 0) & (ref[:, 1] < alto)
    ref = ref[dentro]
    n_ref = len(ref)
    if n_ref == 0:
        raise ValueError("Ningún punto de referencia cae dentro del área analizada (revise el recorte inferior).")

    ids_ref = etiquetas[ref[:, 1].astype(int), ref[:, 0].astype(int)]
    ids_detectados = np.unique(etiquetas[etiquetas > 0])
    con_centro = np.unique(ids_ref[ids_ref > 0])
    vp = int(len(con_centro))
    fp = int(len(ids_detectados) - vp)
    fn = int(n_ref - vp)
    return dict(
        vp=vp, fp=fp, fn=fn, n_referencia=int(n_ref), n_detectadas=int(len(ids_detectados)),
        precision=round(_dividir(vp, vp + fp), 4),
        recall=round(_dividir(vp, vp + fn), 4),
        exactitud=round(_dividir(vp, vp + fp + fn), 4),
    )


def agregar(filas: list[dict]) -> dict | None:
    """Métricas globales (micro-promedio) sumando VP, FP y FN de varias imágenes."""
    if not filas:
        return None
    vp = sum(f["vp"] for f in filas)
    fp = sum(f["fp"] for f in filas)
    fn = sum(f["fn"] for f in filas)
    return dict(
        vp=vp, fp=fp, fn=fn,
        precision=round(_dividir(vp, vp + fp), 4),
        recall=round(_dividir(vp, vp + fn), 4),
        exactitud=round(_dividir(vp, vp + fp + fn), 4),
    )
