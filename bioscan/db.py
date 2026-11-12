"""
db.py — esquema y conexión de SQLite.

Todo lo que el piloto registra (lotes, análisis, partículas, validaciones, cronómetros y
disposición a pagar) vive en un solo archivo, `data/bioscan.db`, y de ahí salen los indicadores
del PMV. Se puede cambiar con la variable de entorno BIOSCAN_DB.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def ruta_db_por_defecto() -> Path:
    return Path(os.environ.get("BIOSCAN_DB", RAIZ / "data" / "bioscan.db"))


def ruta_resultados() -> Path:
    return Path(os.environ.get("BIOSCAN_RESULTADOS", RAIZ / "data" / "resultados"))


ESQUEMA = """
CREATE TABLE IF NOT EXISTS lotes (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    grupo                     TEXT    NOT NULL,
    nombre                    TEXT    NOT NULL,
    creado                    TEXT    NOT NULL,
    nm_por_px                 REAL,
    n_imagenes                INTEGER NOT NULL,
    tiempo_proceso_s          REAL    NOT NULL,   -- medido automáticamente (solo el cómputo)
    tiempo_manual_s           REAL,               -- cronómetro del análisis manual del mismo lote
    tiempo_bioscan_usuario_s  REAL,               -- cronómetro del flujo completo con BioScan
    parametros_json           TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS analisis (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    lote_id                 INTEGER NOT NULL REFERENCES lotes(id) ON DELETE CASCADE,
    archivo                 TEXT    NOT NULL,
    unidad                  TEXT    NOT NULL,
    n_particulas            INTEGER NOT NULL,
    n_aglomerados           INTEGER NOT NULL,
    diametro_medio          REAL,
    diametro_mediano        REAL,
    d10                     REAL,
    d50                     REAL,
    d90                     REAL,
    circularidad_media      REAL,
    relacion_aspecto_media  REAL,
    tiempo_proceso_s        REAL    NOT NULL,
    advertencias            TEXT,
    vp                      INTEGER,
    fp                      INTEGER,
    fn                      INTEGER,
    exactitud               REAL,
    precision_              REAL,
    recall                  REAL,
    validado_en             TEXT
);

CREATE TABLE IF NOT EXISTS particulas (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    analisis_id      INTEGER NOT NULL REFERENCES analisis(id) ON DELETE CASCADE,
    etiqueta         INTEGER NOT NULL,
    x                REAL,
    y                REAL,
    area_px          INTEGER,
    diametro_px      REAL,
    diametro_nm      REAL,
    circularidad     REAL,
    relacion_aspecto REAL,
    de_aglomerado    INTEGER,
    toca_borde       INTEGER
);

CREATE TABLE IF NOT EXISTS wtp (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    grupo             TEXT NOT NULL,
    monto_cop_anual   REAL NOT NULL,
    nota              TEXT,
    creado            TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_analisis_lote ON analisis(lote_id);
CREATE INDEX IF NOT EXISTS ix_particulas_analisis ON particulas(analisis_id);
"""


def conectar(ruta: str | Path | None = None) -> sqlite3.Connection:
    ruta = Path(ruta) if ruta else ruta_db_por_defecto()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(ruta))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA)
    return con
