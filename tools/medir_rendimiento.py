"""medir_rendimiento.py — mide tiempo de análisis y espacio en disco por imagen en el equipo donde se ejecuta.

Sirve para sustentar las cifras de costos de infraestructura del modelo de negocio (Anexo 8):
tiempo de CPU por imagen, tiempo de un lote de 10 imágenes y megabytes de disco por imagen procesada.
Usa imágenes sintéticas: cuando existan imágenes reales del piloto, pásalas con --carpeta.

Uso (desde la carpeta del proyecto):
    python tools/medir_rendimiento.py
    python tools/medir_rendimiento.py --carpeta data/mis_imagenes --repeticiones 5
"""
from __future__ import annotations

import argparse
import os
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tools"))

TAMANOS = [(1024, 768), (2048, 1536)]


def _tam_carpeta(ruta: Path) -> int:
    return sum(f.stat().st_size for f in ruta.rglob("*") if f.is_file())


def _imagenes(carpeta: str | None) -> list[tuple[str, np.ndarray]]:
    if carpeta:
        out = []
        for f in sorted(Path(carpeta).iterdir()):
            if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
                img = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
                if img is not None:
                    out.append((f"{f.name} ({img.shape[1]}×{img.shape[0]})", img))
        if not out:
            sys.exit("No se encontraron imágenes en la carpeta indicada.")
        return out
    from make_synthetic import generar
    return [(f"sintética {w}×{h}", generar(7, ancho=w, alto=h, n_particulas=70)[0])
            for w, h in TAMANOS]


def main() -> None:
    ap = argparse.ArgumentParser(description="Mide tiempo y disco por imagen")
    ap.add_argument("--carpeta", help="carpeta con imágenes reales (por defecto, sintéticas)")
    ap.add_argument("--repeticiones", type=int, default=5)
    a = ap.parse_args()

    from bioscan import service
    from bioscan.pipeline import analizar_imagen

    print(f"Equipo: {platform.processor() or platform.machine()} · {os.cpu_count()} CPU · Python {platform.python_version()}")
    imagenes = _imagenes(a.carpeta)

    print("\n1) Tiempo del análisis (solo el pipeline, sin guardar):")
    for nombre, img in imagenes:
        analizar_imagen(img)                      # calentamiento
        tiempos, conteos = [], set()
        for _ in range(a.repeticiones):
            t0 = time.perf_counter()
            r = analizar_imagen(img)
            tiempos.append(time.perf_counter() - t0)
            conteos.add(r.n_particulas)
        det = "sí" if len(conteos) == 1 else "NO"
        print(f"   {nombre}: mediana {statistics.median(tiempos):.2f} s (mín {min(tiempos):.2f}, máx {max(tiempos):.2f}) · "
              f"{r.n_particulas} partículas · mismo resultado en las {a.repeticiones} repeticiones: {det}")

    print("\n2) Lote de 10 imágenes guardado en SQLite y disco:")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["BIOSCAN_DB"] = str(Path(tmp) / "bioscan.db")
        os.environ["BIOSCAN_RESULTADOS"] = str(Path(tmp) / "resultados")
        nombre, img = imagenes[0]
        ok, buf = cv2.imencode(".png", img)
        archivos = [(f"img_{i}.png", buf.tobytes()) for i in range(10)]
        t0 = time.perf_counter()
        service.analizar_lote("medicion", "lote de 10", archivos)
        dt = time.perf_counter() - t0
        total = _tam_carpeta(Path(tmp))
        print(f"   {nombre} × 10: {dt:.2f} s en total ({dt / 10:.2f} s por imagen)")
        print(f"   Disco: {total / 1e6:.1f} MB en total = {total / 10 / 1e6:.2f} MB por imagen procesada")
        mb = total / 10 / 1e6
        print(f"   Proyección: 1.000 imágenes ≈ {mb * 1000 / 1000:.2f} GB; con disco a USD 0,25/GB-mes ≈ USD {mb * 1000 / 1000 * 0.25:.2f} al mes")

    print("\nAnota estos valores en el Anexo 8 (secciones B.2 y E.1) con la fecha y el equipo de la medición.")


if __name__ == "__main__":
    main()
