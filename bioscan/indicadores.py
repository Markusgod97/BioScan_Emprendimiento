"""
indicadores.py — tabla de indicadores del PMV (Anexo 7, sección 4.4), calculada SOLO con SQLite.

Regla de integridad: si no hay datos, el indicador dice «SIN DATOS». Nada se estima ni se rellena.
"""
from __future__ import annotations

import statistics
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from . import db, metrics

SUPUESTO_WTP_COP = 2_400_000      # ARPU supuesto en el modelo de negocio (COP por año)
VENTANA_RETENCION_DIAS = 30


def _fecha(s: str) -> datetime:
    return datetime.fromisoformat(s)


def _redondear(v, n=2):
    return None if v is None else round(float(v), n)


def calcular(ruta_db: str | Path | None = None, ahora: datetime | None = None) -> dict:
    ahora = ahora or datetime.now()
    con = db.conectar(ruta_db)
    try:
        lotes = [dict(f) for f in con.execute("SELECT * FROM lotes ORDER BY creado, id")]
        analisis = [dict(f) for f in con.execute("SELECT * FROM analisis")]
        wtp = [dict(f) for f in con.execute("SELECT * FROM wtp ORDER BY id")]
    finally:
        con.close()

    grupos = sorted({l["grupo"] for l in lotes})
    ind: dict = {"n_grupos": len(grupos), "n_lotes": len(lotes), "n_analisis": len(analisis), "generado": ahora.isoformat(timespec="seconds")}

    # --- tiempo por lote -----------------------------------------------------------------------
    ambos = [l for l in lotes if l["tiempo_manual_s"] and l["tiempo_bioscan_usuario_s"]]
    proc = [a["tiempo_proceso_s"] for a in analisis]
    t = {"n_lotes_con_cronometros": len(ambos), "manual_medio_min": None, "bioscan_medio_min": None,
         "reduccion_pct": None, "proceso_automatico_medio_s": _redondear(statistics.mean(proc), 2) if proc else None}
    if ambos:
        man = statistics.mean(l["tiempo_manual_s"] for l in ambos)
        bio = statistics.mean(l["tiempo_bioscan_usuario_s"] for l in ambos)
        t.update(manual_medio_min=_redondear(man / 60, 1), bioscan_medio_min=_redondear(bio / 60, 1),
                 reduccion_pct=_redondear((man - bio) / man * 100, 1))
    ind["tiempo_por_lote"] = t

    # --- exactitud, precisión y recall -------------------------------------------------------
    val = [a for a in analisis if a["exactitud"] is not None]
    m = {"n_imagenes_validadas": len(val), "exactitud": None, "precision": None, "recall": None, "vp": None, "fp": None, "fn": None}
    if val:
        g = metrics.agregar(val)
        m.update(exactitud=g["exactitud"], precision=g["precision"], recall=g["recall"], vp=g["vp"], fp=g["fp"], fn=g["fn"])
    ind["metricas"] = m

    # --- frecuencia de uso (solo grupos con ≥2 lotes: con uno solo no hay frecuencia) -----------
    por_grupo: dict[str, list[datetime]] = {}
    for l in lotes:
        por_grupo.setdefault(l["grupo"], []).append(_fecha(l["creado"]))
    frec = []
    for g, fechas in por_grupo.items():
        if len(fechas) >= 2:
            semanas = max((max(fechas) - min(fechas)).total_seconds() / 604800, 1.0)
            frec.append(len(fechas) / semanas)
    ind["frecuencia_uso"] = {"grupos_con_2_o_mas_lotes": len(frec),
                             "lotes_por_semana": _redondear(statistics.mean(frec), 2) if frec else None}

    # --- retención: segundo lote dentro de 30 días del primero ------------------------------
    retenidos = evaluables = abiertos = 0
    for g, fechas in por_grupo.items():
        fechas = sorted(fechas)
        limite = fechas[0] + timedelta(days=VENTANA_RETENCION_DIAS)
        if any(f <= limite for f in fechas[1:]):
            retenidos += 1
            evaluables += 1
        elif ahora >= limite:
            evaluables += 1
        else:
            abiertos += 1
    ind["retencion"] = {"retenidos": retenidos, "evaluables": evaluables, "ventana_abierta": abiertos,
                        "pct": _redondear(retenidos / evaluables * 100, 1) if evaluables else None}

    # --- disposición a pagar ---------------------------------------------------------------
    montos = [w["monto_cop_anual"] for w in wtp]
    w = {"n": len(montos), "media": None, "mediana": None, "minimo": None, "maximo": None,
         "supuesto": SUPUESTO_WTP_COP, "brecha_pct": None}
    if montos:
        media = statistics.mean(montos)
        w.update(media=_redondear(media, 0), mediana=_redondear(statistics.median(montos), 0),
                 minimo=min(montos), maximo=max(montos),
                 brecha_pct=_redondear((media - SUPUESTO_WTP_COP) / SUPUESTO_WTP_COP * 100, 1))
    ind["wtp"] = w
    return ind


# ----------------------------------------------------------------------------
# presentación
# ----------------------------------------------------------------------------
def _cop(v) -> str:
    return "$" + f"{v:,.0f}".replace(",", ".")


def a_filas(ind: dict) -> list[dict]:
    SIN = "SIN DATOS"
    f = []
    t = ind["tiempo_por_lote"]
    if t["reduccion_pct"] is not None:
        f.append(("Tiempo por lote", f"Manual {t['manual_medio_min']} min → BioScan {t['bioscan_medio_min']} min ({t['reduccion_pct']} % menos)",
                  f"Cronómetros de {t['n_lotes_con_cronometros']} lote(s) con ambos tiempos. Procesamiento automático medio: {t['proceso_automatico_medio_s']} s por imagen.", "CON DATOS"))
    else:
        f.append(("Tiempo por lote", SIN, "Faltan cronómetros (manual y flujo BioScan) en al menos un lote.", SIN))
    m = ind["metricas"]
    if m["exactitud"] is not None:
        f.append(("Exactitud, precisión y recall",
                  f"Exactitud {m['exactitud']:.3f} · Precisión {m['precision']:.3f} · Recall {m['recall']:.3f}",
                  f"{m['n_imagenes_validadas']} imagen(es) validadas contra referencia manual (VP {m['vp']}, FP {m['fp']}, FN {m['fn']}).", "CON DATOS"))
    else:
        f.append(("Exactitud, precisión y recall", SIN, "Ninguna imagen se ha validado contra una referencia manual.", SIN))
    fu = ind["frecuencia_uso"]
    if fu["lotes_por_semana"] is not None:
        f.append(("Frecuencia de uso", f"{fu['lotes_por_semana']} lotes por semana",
                  f"Promedio de {fu['grupos_con_2_o_mas_lotes']} grupo(s) con 2 o más lotes.", "CON DATOS"))
    else:
        f.append(("Frecuencia de uso", SIN, "Ningún grupo tiene aún 2 lotes: con uno solo no se puede calcular una frecuencia.", SIN))
    r = ind["retencion"]
    if r["pct"] is not None:
        extra = f" {r['ventana_abierta']} grupo(s) aún dentro de los {VENTANA_RETENCION_DIAS} días." if r["ventana_abierta"] else ""
        f.append(("Retención", f"{r['pct']} % ({r['retenidos']} de {r['evaluables']} grupos)",
                  f"Grupos que registran un segundo lote dentro de {VENTANA_RETENCION_DIAS} días del primero.{extra}", "CON DATOS"))
    else:
        f.append(("Retención", SIN, f"Ningún grupo ha cumplido aún la ventana de {VENTANA_RETENCION_DIAS} días ni registra un segundo lote.", SIN))
    w = ind["wtp"]
    if w["n"]:
        signo = "por debajo" if w["brecha_pct"] < 0 else "por encima"
        f.append(("Disposición a pagar (COP por año)", f"Media {_cop(w['media'])} · mediana {_cop(w['mediana'])}",
                  f"{w['n']} grupo(s); rango {_cop(w['minimo'])}–{_cop(w['maximo'])}. {abs(w['brecha_pct'])} % {signo} del supuesto de {_cop(w['supuesto'])}.", "CON DATOS"))
    else:
        f.append(("Disposición a pagar (COP por año)", SIN, f"Aún no se registra ningún monto (supuesto del modelo: {_cop(w['supuesto'])}).", SIN))
    f.append(("Costos frente a ingresos", "PENDIENTE", "Se calcula fuera del sistema con los costos reales de operación y la disposición a pagar registrada.", "PENDIENTE"))
    return [dict(zip(("Indicador", "Valor", "Base de cálculo", "Estado"), x)) for x in f]


def a_tabla(ind: dict) -> pd.DataFrame:
    return pd.DataFrame(a_filas(ind))


def a_markdown(ind: dict) -> str:
    filas = a_filas(ind)
    out = ["| Indicador | Valor | Base de cálculo | Estado |", "|---|---|---|---|"]
    for x in filas:
        out.append(f"| {x['Indicador']} | {x['Valor']} | {x['Base de cálculo']} | {x['Estado']} |")
    return "\n".join(out)
