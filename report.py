"""
report.py
---------
Imprime la tabla de indicadores del PMV (Anexo 7, sección 4.4) calculada SOLO con lo
registrado en SQLite. Los indicadores sin datos aparecen como «SIN DATOS»; nunca se estiman.

Uso:
    python report.py                 # tabla en Markdown (copiar al Anexo 7)
    python report.py --json          # mismo contenido en JSON
    python report.py --db ruta.db    # otra base de datos
"""
from __future__ import annotations

import argparse
import json

from bioscan import indicadores


def main() -> None:
    ap = argparse.ArgumentParser(description="Indicadores del PMV de BioScan desde SQLite")
    ap.add_argument("--db", default=None, help="ruta de la base SQLite (por defecto data/bioscan.db)")
    ap.add_argument("--json", action="store_true", help="salida en JSON")
    a = ap.parse_args()
    ind = indicadores.calcular(a.db)
    if a.json:
        print(json.dumps(ind, ensure_ascii=False, indent=2, default=str))
    else:
        print(f"Lotes: {ind['n_lotes']} · Imágenes analizadas: {ind['n_analisis']} · Grupos: {ind['n_grupos']}\n")
        print(indicadores.a_markdown(ind))


if __name__ == "__main__":
    main()
