"""
service.py — lógica común del dashboard y de la API.

Ni app.py ni api.py tocan SQLite ni OpenCV directamente: pasan por aquí, así los dos canales
(web y REST) se comportan igual y las pruebas cubren un solo camino.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from . import db, metrics
from .pipeline import PASOS, Parametros, analizar_imagen


# Una imagen enorme agota la memoria del servidor: se rechaza antes de analizarla.
MAX_MEGAPIXELES = float(os.environ.get("BIOSCAN_MAX_MEGAPIXELES", "50"))
# Un respaldo no puede descomprimirse a más de esto (protección frente a ZIP maliciosos).
MAX_RESTAURAR_BYTES = 2 * 1024 ** 3
_PATRON_RESULTADO = re.compile(r"^resultados/lote_\d+/analisis_\d+/(?:[1-5]_[a-z]+\.png|etiquetas\.npz)$")


class NoEncontrado(LookupError):
    """El lote o el análisis pedido no existe."""


def _ahora() -> str:
    return datetime.now().isoformat(sep=" ", timespec="seconds")


def _limpiar_texto(valor: str | None, campo: str, maximo: int = 80) -> str:
    v = (valor or "").strip()
    if not v:
        raise ValueError(f"El campo «{campo}» no puede estar vacío.")
    return v[:maximo]


def _decodificar(contenido: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(contenido, np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError("el archivo no es una imagen válida (PNG, JPG o TIFF)")
    megapixeles = img.shape[0] * img.shape[1] / 1e6
    if megapixeles > MAX_MEGAPIXELES:
        raise ValueError(f"la imagen tiene {megapixeles:.0f} megapíxeles; el máximo permitido es {MAX_MEGAPIXELES:.0f}")
    return img


def _dir_analisis(lote_id: int, analisis_id: int) -> Path:
    return db.ruta_resultados() / f"lote_{lote_id}" / f"analisis_{analisis_id}"


# ----------------------------------------------------------------------------
# procesar lotes
# ----------------------------------------------------------------------------
def analizar_lote(grupo: str, nombre_lote: str, archivos: list[tuple[str, bytes]],
                  nm_por_px: float | None = None, parametros: Parametros | None = None,
                  tiempo_manual_s: float | None = None, ruta_db: str | Path | None = None,
                  progreso=None) -> dict:
    """Analiza todas las imágenes de un lote y guarda el resultado en SQLite.

    Las imágenes ilegibles no detienen el lote: se reportan en `errores`. Si ninguna se puede
    analizar no se guarda nada (ValueError). `progreso(i, n, nombre)` es opcional: se llama antes
    de analizar cada imagen (i desde 0) para que el dashboard muestre el avance.
    """
    grupo = _limpiar_texto(grupo, "grupo")
    nombre_lote = _limpiar_texto(nombre_lote, "nombre del lote", 120)
    if not archivos:
        raise ValueError("Sube al menos una imagen.")
    if nm_por_px is not None and nm_por_px <= 0:
        raise ValueError("La escala (nm por píxel) debe ser mayor que cero.")
    if tiempo_manual_s is not None and tiempo_manual_s <= 0:
        tiempo_manual_s = None
    p = (parametros or Parametros()).validar()

    resultados, errores = [], []
    for i, (nombre, contenido) in enumerate(archivos):
        if progreso is not None:
            progreso(i, len(archivos), nombre)
        try:
            resultados.append((nombre, analizar_imagen(_decodificar(contenido), nm_por_px, p)))
        except ValueError as e:
            errores.append({"archivo": nombre, "error": str(e)})
    if not resultados:
        detalle = "; ".join(f"{e['archivo']}: {e['error']}" for e in errores)
        raise ValueError(f"Ninguna imagen se pudo analizar. {detalle}")

    t_total = round(sum(r.tiempo_s for _, r in resultados), 3)
    con = db.conectar(ruta_db)
    try:
        with con:
            cur = con.execute(
                "INSERT INTO lotes (grupo, nombre, creado, nm_por_px, n_imagenes, tiempo_proceso_s, "
                "tiempo_manual_s, parametros_json) VALUES (?,?,?,?,?,?,?,?)",
                (grupo, nombre_lote, _ahora(), nm_por_px, len(resultados), t_total, tiempo_manual_s,
                 json.dumps(p.a_dict())),
            )
            lote_id = cur.lastrowid
            ids = []
            for nombre, r in resultados:
                e = r.estadisticas
                cur = con.execute(
                    "INSERT INTO analisis (lote_id, archivo, unidad, n_particulas, n_aglomerados, diametro_medio, "
                    "diametro_mediano, d10, d50, d90, circularidad_media, relacion_aspecto_media, tiempo_proceso_s, "
                    "advertencias) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (lote_id, Path(nombre).name, r.unidad, r.n_particulas, r.n_aglomerados, e["diametro_medio"],
                     e["diametro_mediano"], e["d10"], e["d50"], e["d90"], e["circularidad_media"],
                     e["relacion_aspecto_media"], round(r.tiempo_s, 3), " | ".join(r.advertencias) or None),
                )
                aid = cur.lastrowid
                ids.append(aid)
                con.executemany(
                    "INSERT INTO particulas (analisis_id, etiqueta, x, y, area_px, diametro_px, diametro_nm, "
                    "circularidad, relacion_aspecto, de_aglomerado, toca_borde) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    [(aid, f["etiqueta"], f["x"], f["y"], f["area_px"], f["diametro_px"], f["diametro_nm"],
                      f["circularidad"], f["relacion_aspecto"], int(f["de_aglomerado"]), int(f["toca_borde"]))
                     for f in r.particulas],
                )
                carpeta = _dir_analisis(lote_id, aid)
                carpeta.mkdir(parents=True, exist_ok=True)
                for paso, imagen in r.pasos.items():
                    cv2.imwrite(str(carpeta / f"{paso}.png"), imagen)
                np.savez_compressed(carpeta / "etiquetas.npz", etiquetas=r.etiquetas)
    finally:
        con.close()
    return {"lote_id": lote_id, "analisis_ids": ids, "n_imagenes": len(resultados),
            "tiempo_proceso_s": t_total, "errores": errores}


# ----------------------------------------------------------------------------
# consultas
# ----------------------------------------------------------------------------
def _fila(con, sql: str, args: tuple, que: str) -> dict:
    f = con.execute(sql, args).fetchone()
    if f is None:
        raise NoEncontrado(f"{que} no existe.")
    return dict(f)


def listar_lotes(ruta_db: str | Path | None = None, grupo: str | None = None) -> list[dict]:
    """Lotes del más reciente al más antiguo; con `grupo` solo los de ese grupo."""
    sql = ("SELECT id, grupo, nombre, creado, n_imagenes, tiempo_proceso_s, tiempo_manual_s, "
           "tiempo_bioscan_usuario_s, nm_por_px FROM lotes")
    args: tuple = ()
    if grupo is not None:
        sql += " WHERE grupo=?"
        args = (grupo,)
    con = db.conectar(ruta_db)
    try:
        return [dict(f) for f in con.execute(sql + " ORDER BY id DESC", args)]
    finally:
        con.close()


def resumen_panel(ruta_db: str | Path | None = None, grupo: str | None = None, recientes: int = 5) -> dict:
    """Datos del «Panel general»: totales y últimos lotes, solo de lo registrado (con `grupo`, solo de ese grupo).

    `ahorro_s` suma (tiempo manual − tiempo con BioScan) de los lotes que tienen AMBOS cronómetros; si ninguno los tiene
    vale None (el panel muestra «SIN DATOS»: nada se estima).
    """
    sql = ("SELECT l.id, l.grupo, l.nombre, l.creado, l.n_imagenes, l.tiempo_proceso_s, l.tiempo_manual_s, "
           "l.tiempo_bioscan_usuario_s, COUNT(a.id) AS n_analisis, COALESCE(SUM(a.n_particulas), 0) AS n_particulas, "
           "COALESCE(SUM(CASE WHEN a.exactitud IS NOT NULL THEN 1 ELSE 0 END), 0) AS n_validadas "
           "FROM lotes l LEFT JOIN analisis a ON a.lote_id = l.id")
    args: tuple = ()
    if grupo is not None:
        sql += " WHERE l.grupo = ?"
        args = (grupo,)
    con = db.conectar(ruta_db)
    try:
        lotes = [dict(f) for f in con.execute(sql + " GROUP BY l.id ORDER BY l.id DESC", args)]
    finally:
        con.close()
    con_tiempos = [l for l in lotes if l["tiempo_manual_s"] and l["tiempo_bioscan_usuario_s"]]
    return {
        "n_lotes": len(lotes),
        "n_imagenes": sum(l["n_analisis"] for l in lotes),
        "n_particulas": sum(l["n_particulas"] for l in lotes),
        "ahorro_s": sum(l["tiempo_manual_s"] - l["tiempo_bioscan_usuario_s"] for l in con_tiempos) if con_tiempos else None,
        "lotes_con_tiempos": len(con_tiempos),
        "recientes": lotes[:recientes],
    }


def obtener_lote(lote_id: int, ruta_db: str | Path | None = None) -> dict:
    con = db.conectar(ruta_db)
    try:
        lote = _fila(con, "SELECT * FROM lotes WHERE id=?", (lote_id,), f"El lote {lote_id}")
        lote["parametros"] = json.loads(lote.pop("parametros_json"))
        lote["analisis"] = [dict(f) for f in con.execute("SELECT * FROM analisis WHERE lote_id=? ORDER BY id", (lote_id,))]
        return lote
    finally:
        con.close()


def obtener_analisis(analisis_id: int, ruta_db: str | Path | None = None) -> dict:
    con = db.conectar(ruta_db)
    try:
        return _fila(con, "SELECT * FROM analisis WHERE id=?", (analisis_id,), f"El análisis {analisis_id}")
    finally:
        con.close()


def particulas_df(analisis_id: int, ruta_db: str | Path | None = None) -> pd.DataFrame:
    con = db.conectar(ruta_db)
    try:
        df = pd.read_sql_query(
            "SELECT etiqueta, x, y, area_px, diametro_px, diametro_nm, circularidad, relacion_aspecto, "
            "de_aglomerado, toca_borde FROM particulas WHERE analisis_id=? ORDER BY etiqueta", con, params=(analisis_id,))
    finally:
        con.close()
    df["de_aglomerado"] = df["de_aglomerado"].astype(bool)
    df["toca_borde"] = df["toca_borde"].astype(bool)
    return df


def ruta_imagen(analisis_id: int, paso: str, ruta_db: str | Path | None = None) -> Path:
    if paso not in PASOS:
        raise ValueError(f"Paso desconocido: {paso}")
    a = obtener_analisis(analisis_id, ruta_db)
    ruta = _dir_analisis(a["lote_id"], analisis_id) / f"{paso}.png"
    if not ruta.exists():
        raise NoEncontrado("La imagen del paso pedido no existe en disco.")
    return ruta


# ----------------------------------------------------------------------------
# validación y cronómetros
# ----------------------------------------------------------------------------
def validar_analisis(analisis_id: int, referencia_csv: bytes | str, ruta_db: str | Path | None = None) -> dict:
    """Compara un análisis con la referencia manual y guarda exactitud, precisión y recall."""
    a = obtener_analisis(analisis_id, ruta_db)
    archivo = _dir_analisis(a["lote_id"], analisis_id) / "etiquetas.npz"
    if not archivo.exists():
        raise NoEncontrado("No se encuentran las etiquetas de este análisis (¿se borró data/resultados?).")
    etiquetas = np.load(archivo)["etiquetas"]
    m = metrics.comparar(etiquetas, metrics.leer_referencia_csv(referencia_csv))
    con = db.conectar(ruta_db)
    try:
        with con:
            con.execute(
                "UPDATE analisis SET vp=?, fp=?, fn=?, exactitud=?, precision_=?, recall=?, validado_en=? WHERE id=?",
                (m["vp"], m["fp"], m["fn"], m["exactitud"], m["precision"], m["recall"], _ahora(), analisis_id))
    finally:
        con.close()
    return m


def fijar_tiempos(lote_id: int, manual_s: float | None = None, bioscan_usuario_s: float | None = None,
                  ruta_db: str | Path | None = None) -> dict:
    """Registra los cronómetros del lote; solo cambia los valores que se indican."""
    for v in (manual_s, bioscan_usuario_s):
        if v is not None and v <= 0:
            raise ValueError("Los tiempos deben ser mayores que cero.")
    obtener_lote(lote_id, ruta_db)
    con = db.conectar(ruta_db)
    try:
        with con:
            if manual_s is not None:
                con.execute("UPDATE lotes SET tiempo_manual_s=? WHERE id=?", (manual_s, lote_id))
            if bioscan_usuario_s is not None:
                con.execute("UPDATE lotes SET tiempo_bioscan_usuario_s=? WHERE id=?", (bioscan_usuario_s, lote_id))
    finally:
        con.close()
    l = obtener_lote(lote_id, ruta_db)
    return {"lote_id": lote_id, "tiempo_manual_s": l["tiempo_manual_s"], "tiempo_bioscan_usuario_s": l["tiempo_bioscan_usuario_s"]}


# ----------------------------------------------------------------------------
# exportación
# ----------------------------------------------------------------------------
def _tablas_lote(lote_id: int, ruta_db=None) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    lote = obtener_lote(lote_id, ruta_db)
    partes = []
    for a in lote["analisis"]:
        df = particulas_df(a["id"], ruta_db)
        df.insert(0, "archivo", a["archivo"])
        partes.append(df)
    particulas = pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()
    resumen = pd.DataFrame(lote["analisis"]).drop(columns=["lote_id"], errors="ignore")
    return lote, resumen, particulas


_INICIOS_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _sin_formulas(df: pd.DataFrame) -> pd.DataFrame:
    """Neutraliza la inyección de fórmulas en CSV/Excel (OWASP «CSV injection»).

    Los nombres de lote, grupo y archivo los escribe el usuario. Si uno empieza por `=`, `+`, `-` o `@`,
    Excel lo interpretaría como fórmula al abrir el archivo exportado; anteponer un apóstrofo lo deja
    como texto. Solo se tocan las celdas de texto: los números (incluidos los negativos) no cambian.
    """
    def limpiar(v):
        return "'" + v if isinstance(v, str) and v.startswith(_INICIOS_DE_FORMULA) else v

    df = df.copy()
    for col in df.columns:
        if not pd.api.types.is_numeric_dtype(df[col]):      # texto (object o str, según la versión de pandas)
            df[col] = df[col].map(limpiar)
    return df


def exportar_csv(lote_id: int, ruta_db=None) -> bytes:
    lote, _, particulas = _tablas_lote(lote_id, ruta_db)
    particulas.insert(0, "lote", lote["nombre"])
    particulas.insert(0, "grupo", lote["grupo"])
    return _sin_formulas(particulas).to_csv(index=False).encode("utf-8-sig")


def exportar_excel(lote_id: int, ruta_db=None) -> bytes:
    lote, resumen, particulas = _tablas_lote(lote_id, ruta_db)
    info = pd.DataFrame([
        ("Lote", lote["id"]), ("Nombre", lote["nombre"]), ("Grupo", lote["grupo"]), ("Fecha", lote["creado"]),
        ("Imágenes", lote["n_imagenes"]), ("Escala (nm/px)", lote["nm_por_px"]),
        ("Tiempo de procesamiento (s)", lote["tiempo_proceso_s"]), ("Tiempo manual (s)", lote["tiempo_manual_s"]),
        ("Tiempo flujo BioScan (s)", lote["tiempo_bioscan_usuario_s"]),
    ], columns=["Campo", "Valor"])
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        _sin_formulas(info).to_excel(w, sheet_name="Lote", index=False)
        _sin_formulas(resumen).to_excel(w, sheet_name="Imagenes", index=False)
        _sin_formulas(particulas).to_excel(w, sheet_name="Particulas", index=False)
    return buf.getvalue()


def exportar_pdf(lote_id: int, ruta_db=None) -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    lote, resumen, _ = _tablas_lote(lote_id, ruta_db)
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.08, 0.94, "BioScan · Reporte de lote", fontsize=18, weight="bold")
        fig.text(0.08, 0.91, f"{lote['nombre']} · {lote['grupo']} · {lote['creado']}", fontsize=10, color="#555")
        escala = f"{lote['nm_por_px']:.4f} nm/px" if lote["nm_por_px"] else "sin calibrar (píxeles)"
        lineas = [f"Imágenes: {lote['n_imagenes']}", f"Escala: {escala}",
                  f"Partículas (total): {int(resumen['n_particulas'].sum())}",
                  f"Tiempo de procesamiento automático: {lote['tiempo_proceso_s']:.2f} s"]
        if lote["tiempo_manual_s"]:
            lineas.append(f"Tiempo manual (línea base): {lote['tiempo_manual_s'] / 60:.1f} min")
        if lote["tiempo_bioscan_usuario_s"]:
            lineas.append(f"Tiempo del flujo completo con BioScan: {lote['tiempo_bioscan_usuario_s'] / 60:.1f} min")
        fig.text(0.08, 0.86, "\n".join(lineas), fontsize=10, va="top", linespacing=1.6)
        u = resumen["unidad"].iloc[0]
        tabla = resumen[["archivo", "n_particulas", "n_aglomerados", "diametro_medio", "d50"]].copy()
        tabla.columns = ["Archivo", "Partículas", "Aglomerados", f"Diám. medio ({u})", f"D50 ({u})"]
        ax = fig.add_axes([0.06, 0.35, 0.88, 0.40]); ax.axis("off")
        t = ax.table(cellText=tabla.fillna("—").astype(str).values, colLabels=list(tabla.columns), loc="upper center")
        t.auto_set_font_size(False); t.set_fontsize(8); t.scale(1, 1.4)
        fig.text(0.08, 0.04, "Generado por BioScan. Los resultados dependen de la calibración de escala y de los parámetros del lote.",
                 fontsize=7, color="#777")
        pdf.savefig(fig); plt.close(fig)

        for a in lote["analisis"]:
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.27, 11.69), gridspec_kw={"height_ratios": [3, 2]})
            img = cv2.imread(str(ruta_imagen(a["id"], "5_segmentacion", ruta_db)))
            ax1.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)); ax1.axis("off")
            ax1.set_title(f"{a['archivo']} · {a['n_particulas']} partículas", fontsize=11)
            d = particulas_df(a["id"], ruta_db)
            col = "diametro_nm" if a["unidad"] == "nm" else "diametro_px"
            vals = d[col].dropna()
            if len(vals):
                ax2.hist(vals, bins=min(20, max(5, len(vals) // 4)), color="#2F5BEA")
            ax2.set_xlabel(f"Diámetro equivalente ({a['unidad']})"); ax2.set_ylabel("Partículas")
            pie = f"D10 {a['d10']} · D50 {a['d50']} · D90 {a['d90']} ({a['unidad']})"
            if a["exactitud"] is not None:
                pie += f"\nExactitud {a['exactitud']:.3f} · Precisión {a['precision_']:.3f} · Recall {a['recall']:.3f} (VP {a['vp']}, FP {a['fp']}, FN {a['fn']})"
            fig.text(0.08, 0.03, pie, fontsize=9)
            pdf.savefig(fig); plt.close(fig)
    return buf.getvalue()


def borrar_lote(lote_id: int, ruta_db=None) -> None:
    """Elimina un lote, sus análisis y sus imágenes en disco."""
    obtener_lote(lote_id, ruta_db)
    con = db.conectar(ruta_db)
    try:
        with con:
            con.execute("DELETE FROM lotes WHERE id=?", (lote_id,))
    finally:
        con.close()
    shutil.rmtree(db.ruta_resultados() / f"lote_{lote_id}", ignore_errors=True)


# ----------------------------------------------------------------------------
# administración: respaldo, restauración, uso de disco, imágenes de ejemplo
# ----------------------------------------------------------------------------
def _tamano_carpeta(ruta: Path) -> int:
    return sum(f.stat().st_size for f in ruta.rglob("*") if f.is_file()) if ruta.exists() else 0


def uso_almacenamiento(ruta_db: str | Path | None = None) -> dict:
    con = db.conectar(ruta_db)
    try:
        n_lotes = con.execute("SELECT COUNT(*) FROM lotes").fetchone()[0]
        n_analisis = con.execute("SELECT COUNT(*) FROM analisis").fetchone()[0]
    finally:
        con.close()
    origen = Path(ruta_db) if ruta_db else db.ruta_db_por_defecto()
    return {"n_lotes": n_lotes, "n_analisis": n_analisis,
            "db_bytes": origen.stat().st_size if origen.exists() else 0,
            "resultados_bytes": _tamano_carpeta(db.ruta_resultados())}


def crear_respaldo(ruta_db: str | Path | None = None) -> bytes:
    """ZIP con una copia consistente de la base (`bioscan.db`) y las imágenes de resultados."""
    origen = Path(ruta_db) if ruta_db else db.ruta_db_por_defecto()
    db.conectar(origen).close()          # garantiza que existe y tiene el esquema
    buf = io.BytesIO()
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "bioscan.db"
        src, dst = sqlite3.connect(str(origen)), sqlite3.connect(str(copia))
        try:
            src.backup(dst)               # copia segura aunque otra sesión esté escribiendo
        finally:
            dst.close()
            src.close()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copia, "bioscan.db")
            raiz = db.ruta_resultados()
            if raiz.exists():
                for f in sorted(raiz.rglob("*")):
                    rel = "resultados/" + f.relative_to(raiz).as_posix()
                    if f.is_file() and _PATRON_RESULTADO.match(rel):
                        z.write(f, rel)
    return buf.getvalue()


def restaurar_respaldo(contenido: bytes, ruta_db: str | Path | None = None) -> dict:
    """Reemplaza la base y los resultados por los de un respaldo. Valida todo antes de tocar nada."""
    try:
        z = zipfile.ZipFile(io.BytesIO(contenido))
    except zipfile.BadZipFile:
        raise ValueError("El archivo no es un respaldo de BioScan (no es un ZIP válido).") from None
    with z, tempfile.TemporaryDirectory() as tmp:
        nombres = [i.filename for i in z.infolist() if not i.filename.endswith("/")]
        if "bioscan.db" not in nombres:
            raise ValueError("El respaldo no contiene bioscan.db.")
        ajenos = [n for n in nombres if n != "bioscan.db" and not _PATRON_RESULTADO.match(n)]
        if ajenos:
            raise ValueError(f"El respaldo contiene archivos no permitidos (p. ej. {ajenos[0]}).")
        if sum(i.file_size for i in z.infolist()) > MAX_RESTAURAR_BYTES:
            raise ValueError("El respaldo descomprimido es demasiado grande.")

        base_nueva = Path(tmp) / "bioscan.db"
        base_nueva.write_bytes(z.read("bioscan.db"))
        try:
            con = sqlite3.connect(str(base_nueva))
            try:
                integra = con.execute("PRAGMA integrity_check").fetchone()[0]
                tablas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            finally:
                con.close()
        except sqlite3.DatabaseError:
            raise ValueError("La base de datos del respaldo no es válida.") from None
        if integra != "ok" or not {"lotes", "analisis", "particulas"} <= tablas:
            raise ValueError("La base de datos del respaldo no tiene el esquema de BioScan.")

        carpeta_nueva = Path(tmp) / "resultados"
        for n in nombres:
            if n != "bioscan.db":
                destino = Path(tmp) / n
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(z.read(n))

        # Todo validado: ahora sí se reemplazan los datos actuales.
        raiz = db.ruta_resultados()
        if raiz.exists():
            shutil.rmtree(raiz)
        if carpeta_nueva.exists():
            shutil.copytree(carpeta_nueva, raiz)
        else:
            raiz.mkdir(parents=True, exist_ok=True)
        destino_db = Path(ruta_db) if ruta_db else db.ruta_db_por_defecto()
        destino_db.parent.mkdir(parents=True, exist_ok=True)
        provisional = destino_db.with_name(destino_db.name + ".nuevo")
        shutil.copyfile(base_nueva, provisional)
        os.replace(provisional, destino_db)
    u = uso_almacenamiento(ruta_db)
    return {"lotes": u["n_lotes"], "analisis": u["n_analisis"]}


def imagenes_ejemplo(maximo: int = 3) -> list[tuple[str, bytes]]:
    """Imágenes sintéticas incluidas en el repositorio, para probar la plataforma sin subir nada."""
    carpeta = db.RAIZ / "data" / "sinteticas"
    archivos = sorted(p for p in carpeta.glob("sintetica_*.png") if re.fullmatch(r"sintetica_\d+\.png", p.name))
    return [(p.name, p.read_bytes()) for p in archivos[:maximo]]
