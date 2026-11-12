"""
make_synthetic.py — imágenes sintéticas tipo SEM con referencia exacta.

Sirven SOLO para probar que el software funciona (pruebas automáticas y demostraciones).
No son resultados de validación: la validación del piloto se hace con imágenes reales.

Genera partículas claras casi esféricas sobre fondo oscuro con iluminación irregular, ruido,
algo de solapamiento y una barra de información inferior de 60 px con barra de escala.

Uso:
    python tools/make_synthetic.py --salida data/sinteticas --n 6
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2
import numpy as np

ALTO_BARRA = 60


def generar(semilla: int, ancho: int = 1024, alto: int = 768, n_particulas: int = 70,
            barra_px: int = 120, barra_nm: int = 500):
    """Devuelve (imagen_bgr, mascara, puntos, nm_por_px).

    mascara: etiquetas de la verdad terreno (0 = fondo); puntos: arreglo (n,2) con los centros.
    """
    rng = np.random.default_rng(semilla)
    h_util = alto - ALTO_BARRA
    gris = np.zeros((h_util, ancho), np.float32)
    mascara = np.zeros((h_util, ancho), np.int32)
    puntos = []

    # fondo con gradiente suave + textura leve
    yy, xx = np.mgrid[0:h_util, 0:ancho]
    fondo = 30 + 25 * (xx / ancho) + 15 * np.sin(yy / 90.0)
    fondo += cv2.GaussianBlur(rng.normal(0, 6, (h_util, ancho)).astype(np.float32), (0, 0), 6)

    intentos, colocadas = 0, 0
    while colocadas < n_particulas and intentos < n_particulas * 40:
        intentos += 1
        r = float(rng.uniform(9, 22))
        cx = float(rng.uniform(r + 4, ancho - r - 4))
        cy = float(rng.uniform(r + 4, h_util - r - 4))
        # permitir un poco de contacto, evitar fusiones totales
        if any(np.hypot(cx - px, cy - py) < (r + pr) * 0.82 for px, py, pr in [(p[0], p[1], p[2]) for p in puntos]):
            continue
        colocadas += 1
        puntos.append((cx, cy, r))
        d2 = (xx - cx) ** 2 + (yy - cy) ** 2
        disco = d2 <= r * r
        brillo = float(rng.uniform(150, 220))
        sombreado = 1.0 - 0.35 * (d2 / (r * r))
        gris = np.where(disco, np.maximum(gris, brillo * sombreado), gris)
        mascara[disco & (mascara == 0)] = colocadas

    util = np.where(gris > 0, gris, fondo) + rng.normal(0, 4, gris.shape)
    util = cv2.GaussianBlur(util.astype(np.float32), (0, 0), 0.9)
    util = np.clip(util, 0, 255).astype(np.uint8)

    img = np.zeros((alto, ancho), np.uint8)
    img[:h_util] = util
    img[h_util:] = 15
    # barra de escala en la banda inferior
    x0, y0 = 40, h_util + 30
    cv2.line(img, (x0, y0), (x0 + barra_px, y0), 255, 3)
    cv2.putText(img, f"{barra_nm} nm", (x0 + barra_px + 15, y0 + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 255, 1, cv2.LINE_AA)
    cv2.putText(img, "SINTETICA - solo pruebas", (ancho - 280, y0 + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, 180, 1, cv2.LINE_AA)

    mascara_full = np.zeros((alto, ancho), np.int32)
    mascara_full[:h_util] = mascara
    centros = np.array([(p[0], p[1]) for p in puntos], float)
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), mascara_full, centros, barra_nm / barra_px


def main() -> None:
    ap = argparse.ArgumentParser(description="Genera imágenes sintéticas con referencia exacta")
    ap.add_argument("--salida", default="data/sinteticas")
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--semilla", type=int, default=1)
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    for i in range(a.n):
        img, masc, pts, nm = generar(a.semilla + i, n_particulas=45 + 8 * i)
        base = out / f"sintetica_{i + 1:02d}"
        cv2.imwrite(str(base) + ".png", img)
        cv2.imwrite(str(base) + "_mascara.png", (masc > 0).astype(np.uint8) * 255)
        with open(str(base) + "_referencia.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["x", "y"])
            w.writerows([(round(x, 1), round(y, 1)) for x, y in pts])
    print(f"{a.n} imágenes sintéticas en {out} (escala: {nm:.4f} nm/px)")


if __name__ == "__main__":
    main()
