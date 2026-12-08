"""
app.py — Dashboard web de BioScan (Streamlit)

Ejecutar:   streamlit run app.py

Pantallas:
    0. Panel general        resumen de lo registrado (lotes, imágenes, partículas, tiempo ahorrado)
    1. Procesar lote        carga de imágenes, configuración de lote y resultados
    2. Historial            lotes anteriores (SQLite)
    3. Indicadores piloto   tiempo, métricas, uso y retención            (modo abierto y administrador)
    4. Administración       respaldo, restauración y uso de disco        (solo administrador)

Acceso: sin códigos configurados la app queda en modo abierto (demostración); con códigos cada
grupo ve solo sus lotes y el administrador ve todo (ver bioscan/acceso.py y docs/06).
"""
from __future__ import annotations

import os
import time
from datetime import datetime
from html import escape

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from bioscan import __version__, acceso, indicadores, service, ui
from bioscan.pipeline import Parametros, calibrar_escala

st.set_page_config(page_title="BioScan", page_icon="🔬", layout="wide")

st.markdown(ui.css(), unsafe_allow_html=True)

SENSIBILIDAD = {"Baja (separa menos)": 3.0, "Media": 2.0, "Alta (separa más)": 1.0}
PASOS = [
    ("1_original", "1 · Imagen original (grises)"),
    ("2_preprocesada", "2 · Preprocesada (iluminación + contraste)"),
    ("3_binaria", "3 · Segmentación (umbral)"),
    ("4_distancia", "4 · Mapa de distancia"),
    ("5_segmentacion", "5 · Partículas detectadas"),
]
# Límites para que un servidor pequeño (plan gratuito) no se quede sin memoria.
MAX_IMAGENES_WEB = int(os.environ.get("BIOSCAN_MAX_IMAGENES", "20"))
MAX_MB_IMAGEN = 60
RETARDO_FALLO_S = float(os.environ.get("BIOSCAN_RETARDO_FALLO_S", "1"))   # espera tras cada código incorrecto
AVISO_DATOS = ("Tratamiento de datos: los resultados quedan asociados a un código de grupo anónimo. No subas información "
               "personal ni imágenes sin autorización de quien las produjo; puedes eliminar tus lotes cuando quieras.")


# ----------------------------------------------------------------------------
# acceso
# ----------------------------------------------------------------------------
def _config_acceso() -> acceso.Config:
    try:
        secretos = {k: v for k, v in st.secrets.items()}
    except Exception:  # noqa: BLE001  (no hay archivo de secretos: se usan las variables de entorno)
        secretos = None
    return acceso.cargar_config(secretos)


def _requerir_sesion() -> acceso.Sesion:
    cfg = _config_acceso()
    if cfg.abierto:
        return acceso.Sesion(acceso.ROL_ABIERTO)
    if cfg.usa_codigos_de_plantilla():            # falla cerrado: un código público no protege nada
        st.title("🔬 BioScan")
        st.error("Configuración de acceso incompleta: algún código sigue siendo el de la plantilla (empieza por «CAMBIAR»). "
                 "El administrador debe definir códigos propios en Secrets o en las variables de entorno y reiniciar la app.")
        st.stop()
    sesion = st.session_state.get("sesion")
    if sesion is not None:
        return sesion

    izq, der = st.columns([1.15, 1], gap="large")
    izq.markdown(ui.panel_acceso_izquierdo(), unsafe_allow_html=True)
    with der:
        st.markdown("<div class='bs-login-der'><h3>Bienvenido a BioScan</h3>"
                    "<div class='bs-sub'>Ingresa el código de acceso que te entregó el equipo del piloto.</div></div>",
                    unsafe_allow_html=True)
        st.caption(AVISO_DATOS)
        with st.form("acceso"):
            codigo = st.text_input("Código de acceso", type="password")
            entrar = st.form_submit_button("Entrar", type="primary")
        if entrar:
            encontrada = acceso.autenticar(cfg, codigo)
            if encontrada is not None:
                st.session_state["sesion"] = encontrada
                st.session_state["fallos"] = 0
                st.rerun()
            fallos = st.session_state.get("fallos", 0) + 1
            st.session_state["fallos"] = fallos
            time.sleep(min(fallos * RETARDO_FALLO_S, 5.0))   # frena los intentos repetidos
            st.error("Código no válido.")
    st.stop()


SESION = _requerir_sesion()


# ----------------------------------------------------------------------------
# vistas
# ----------------------------------------------------------------------------
def tarjetas_resumen(a: dict):
    c = st.columns(5)
    c[0].metric("Partículas detectadas", a["n_particulas"])
    c[1].metric("Aglomerados separados", a["n_aglomerados"], help="Grupos de partículas unidas que se separaron con watershed.")
    u = a["unidad"]
    c[2].metric(f"Diámetro medio ({u})", a["diametro_medio"] if a["diametro_medio"] is not None else "—")
    c[3].metric(f"Mediana ({u})", a["diametro_mediano"] if a["diametro_mediano"] is not None else "—")
    c[4].metric("Tiempo de procesamiento", f"{a['tiempo_proceso_s']:.2f} s")


def histograma(df: pd.DataFrame, unidad: str):
    col = "diametro_nm" if unidad == "nm" else "diametro_px"
    d = df[col].dropna().to_numpy()
    if len(d) == 0:
        st.info("No hay partículas para graficar.")
        return
    cuentas, bordes = np.histogram(d, bins=min(20, max(5, len(d) // 4)))
    etiquetas = [f"{(bordes[i] + bordes[i + 1]) / 2:.1f}" for i in range(len(cuentas))]
    # `sort=None` conserva el orden de los intervalos (de menor a mayor); sin él Vega ordena las etiquetas como texto
    # ("107.6" antes que "67.3") y el histograma sale desordenado.
    datos = pd.DataFrame({"Diámetro": etiquetas, "Partículas": cuentas})
    graf = (alt.Chart(datos).mark_bar(color=ui.AZUL)
            .encode(x=alt.X("Diámetro:N", sort=None, title=f"Diámetro equivalente ({unidad})"),
                    y=alt.Y("Partículas:Q", title="Partículas"), tooltip=["Diámetro", "Partículas"])
            .properties(height=260))
    st.altair_chart(graf)


def tarjetas_validacion(m):
    c = st.columns(4)
    c[0].metric("Exactitud", f"{m['exactitud']:.3f}")
    c[1].metric("Precisión", f"{m['precision']:.3f}")
    c[2].metric("Recall", f"{m['recall']:.3f}")
    c[3].metric("VP / FP / FN", f"{m['vp']} / {m['fp']} / {m['fn']}")


def vista_lote(lote_id: int, clave: str):
    lote = service.obtener_lote(lote_id)
    if not SESION.puede_ver_grupo(lote["grupo"]):
        st.error("No tienes acceso a este lote.")
        return
    analisis = lote["analisis"]
    st.subheader(f"Lote {lote['id']} · {lote['nombre']}")
    st.markdown(
        f"<div class='bs-sub'>{escape(str(lote['grupo']))} · {escape(str(lote['creado']))} · {lote['n_imagenes']} imagen(es) · "
        f"escala: {format(lote['nm_por_px'], '.4f') + ' nm/px' if lote['nm_por_px'] else 'sin calibrar (píxeles)'}</div>",
        unsafe_allow_html=True,
    )
    c = st.columns(4)
    c[0].metric("Imágenes", lote["n_imagenes"])
    c[1].metric("Partículas (total)", sum(a["n_particulas"] or 0 for a in analisis))
    c[2].metric("Tiempo de procesamiento del lote", f"{lote['tiempo_proceso_s']:.2f} s")
    c[3].metric("Tiempo manual (línea base)", f"{lote['tiempo_manual_s'] / 60:.1f} min" if lote["tiempo_manual_s"] else "—")

    filas = [[x["archivo"], ui.barra(100), x["n_particulas"], f"{x['tiempo_proceso_s']:.2f} s", ui.chip("Completado", "ok"),
              ui.chip("Validada", "ok") if x["exactitud"] is not None else ui.chip("Sin validar", "neutro")] for x in analisis]
    st.markdown(ui.tarjeta("Cola de procesamiento", ui.tabla(["Archivo", "Progreso", "Partículas", "Tiempo", "Estado", "Validación"], filas)),
                unsafe_allow_html=True)

    opciones = {f"{a['archivo']}": a["id"] for a in analisis}
    elegida = st.selectbox("Imagen", list(opciones), key=f"{clave}_img")
    aid = opciones[elegida]
    a = service.obtener_analisis(aid)
    df = service.particulas_df(aid)
    tarjetas_resumen(a)

    t_res, t_pasos, t_med, t_val, t_exp = st.tabs(["Resultado", "Paso a paso", "Mediciones", "Validación", "Exportar y cronómetro"])
    with t_res:
        st.markdown("<div class='bs-visor'><span>VISTA COMPARATIVA</span><span>imagen original · segmentación</span></div>", unsafe_allow_html=True)
        v1, v2 = st.columns(2)
        v1.image(str(service.ruta_imagen(aid, "1_original")), caption="Imagen original (grises)", width="stretch")
        v2.image(str(service.ruta_imagen(aid, "5_segmentacion")), caption="Superposición de segmentación · verde: aislada · naranja: separada de un aglomerado", width="stretch")
        izq, der = st.columns([3, 2])
        with izq:
            histograma(df, a["unidad"])
        with der:
            st.markdown(ui.tarjeta(f"Distribución del tamaño ({a['unidad']})", ui.datos([
                ("D10", a["d10"]), ("D50", a["d50"]), ("D90", a["d90"]),
                ("Circularidad media", a["circularidad_media"]), ("Relación de aspecto", a["relacion_aspecto_media"]),
                ("Aglomerados separados", a["n_aglomerados"])])), unsafe_allow_html=True)
    with t_pasos:
        st.caption("Cómo llegó BioScan al resultado: cada etapa del pipeline, para que el análisis no sea una caja negra.")
        cols = st.columns(3)
        for i, (paso, titulo) in enumerate(PASOS):
            cols[i % 3].image(str(service.ruta_imagen(aid, paso)), caption=titulo, width="stretch")
    with t_med:
        vista = df.copy()
        if {"toca_borde", "de_aglomerado"} <= set(vista.columns):
            vista["clasificación"] = np.where(vista["toca_borde"] == 1, "Toca el borde",
                                              np.where(vista["de_aglomerado"] == 1, "Separada de aglomerado", "Aislada"))
        st.dataframe(vista, width="stretch", height=380)
    with t_val:
        st.write(
            "Compara la detección con una referencia marcada a mano (CSV con columnas `x` e `y`, "
            "generado con `herramienta_ground_truth.py`)."
        )
        if a["exactitud"] is not None:
            tarjetas_validacion({"exactitud": a["exactitud"], "precision": a["precision_"], "recall": a["recall"], "vp": a["vp"], "fp": a["fp"], "fn": a["fn"]})
        ref = st.file_uploader("CSV de referencia", type=["csv"], key=f"{clave}_ref_{aid}")
        if ref is not None and st.button("Calcular exactitud, precisión y recall", key=f"{clave}_calc_{aid}"):
            try:
                m = service.validar_analisis(aid, ref.getvalue())
                st.success("Validación guardada en el historial.")
                tarjetas_validacion(m)
            except Exception as e:
                st.error(f"No se pudo validar: {e}")
    with t_exp:
        d1, d2, d3 = st.columns(3)
        d1.download_button("⬇ CSV", service.exportar_csv(lote_id), file_name=f"bioscan_lote_{lote_id}.csv", mime="text/csv", key=f"{clave}_csv")
        d2.download_button("⬇ Excel", service.exportar_excel(lote_id), file_name=f"bioscan_lote_{lote_id}.xlsx", key=f"{clave}_xls")
        d3.download_button("⬇ PDF", service.exportar_pdf(lote_id), file_name=f"bioscan_lote_{lote_id}.pdf", mime="application/pdf", key=f"{clave}_pdf")
        st.divider()
        st.write("**Cronómetros del lote** (alimentan el indicador «Tiempo por lote»)")
        c1, c2 = st.columns(2)
        manual = c1.number_input("Tiempo del análisis manual de este lote (min)", min_value=0.0, value=float(lote["tiempo_manual_s"] / 60) if lote["tiempo_manual_s"] else 0.0, step=5.0, key=f"{clave}_man")
        bio = c2.number_input("Tiempo del flujo completo con BioScan (min)", min_value=0.0, value=float(lote["tiempo_bioscan_usuario_s"] / 60) if lote["tiempo_bioscan_usuario_s"] else 0.0, step=1.0, key=f"{clave}_bio", help="Desde subir las imágenes hasta exportar los resultados.")
        if st.button("Guardar cronómetros", key=f"{clave}_crono"):
            service.fijar_tiempos(lote_id, manual * 60 if manual > 0 else None, bio * 60 if bio > 0 else None)
            st.success("Cronómetros guardados.")
            st.rerun()
        st.divider()
        with st.expander("Eliminar este lote"):
            st.caption("Borra el lote, sus mediciones y las imágenes de resultado del servidor. No se puede deshacer.")
            seguro = st.checkbox("Sí, quiero eliminarlo", key=f"{clave}_seguro")
            if st.button("Eliminar lote", key=f"{clave}_borrar", disabled=not seguro):
                service.borrar_lote(lote_id)
                if st.session_state.get("lote_activo") == lote_id:
                    st.session_state.pop("lote_activo", None)
                st.rerun()


# ----------------------------------------------------------------------------
# páginas
# ----------------------------------------------------------------------------
def _ir_a(pagina: str):
    st.session_state["pagina"] = pagina


def _duracion(segundos):
    if segundos is None:
        return "SIN DATOS"
    signo = "−" if segundos < 0 else ""
    s = abs(segundos)
    return f"{signo}{s / 3600:.1f} h" if s >= 3600 else f"{signo}{s / 60:.0f} min"


def pagina_panel():
    """Resumen de lo registrado (solo datos reales). Un grupo ve lo suyo; el administrador, todo."""
    ambito = "todos los grupos" if SESION.ve_todo else SESION.grupo
    st.markdown(ui.eyebrow(f"Espacio de trabajo · {ambito}"), unsafe_allow_html=True)
    st.title("Panel general")
    st.markdown(ui.subtitulo("Tus lotes, imágenes y análisis en un solo lugar. Todas las cifras salen de lo registrado."), unsafe_allow_html=True)
    r = service.resumen_panel(grupo=None if SESION.ve_todo else SESION.grupo)
    c = st.columns(4)
    c[0].metric("Lotes", r["n_lotes"])
    c[1].metric("Imágenes analizadas", r["n_imagenes"])
    c[2].metric("Partículas medidas", f"{r['n_particulas']:,}".replace(",", "."))
    c[3].metric("Tiempo ahorrado", _duracion(r["ahorro_s"]),
                help="Suma de (tiempo manual − tiempo con BioScan) de los lotes que tienen los dos cronómetros. "
                     "Sin cronómetros no se calcula.")
    izq, der = st.columns([3, 2])
    with izq:
        if r["recientes"]:
            cols = ["Lote", "Grupo", "Fecha", "Imágenes", "Partículas", "Validación"] if SESION.ve_todo else \
                   ["Lote", "Fecha", "Imágenes", "Partículas", "Validación"]
            filas = []
            for l in r["recientes"]:
                fila = [f"Lote {l['id']} · {l['nombre']}", l["grupo"], str(l["creado"])[:16].replace("-", "\u2011").replace(" ", "\u00a0"), l["n_analisis"], l["n_particulas"],
                        ui.estado_validacion(l["n_analisis"], l["n_validadas"])]
                if not SESION.ve_todo:
                    fila.pop(1)
                filas.append(fila)
            st.markdown(ui.tarjeta("Lotes recientes", ui.tabla(cols, filas)), unsafe_allow_html=True)
        else:
            st.markdown(ui.tarjeta("Lotes recientes", "<p>Aún no hay lotes. Procesa el primero para ver aquí sus resultados.</p>"),
                        unsafe_allow_html=True)
    with der:
        if r["recientes"]:
            u = r["recientes"][0]
            st.markdown(ui.tarjeta("Último lote", ui.datos([
                ("Lote", f"N.º {u['id']}"), ("Imágenes", u["n_analisis"]), ("Procesamiento", f"{u['tiempo_proceso_s']:.1f} s"),
                ("Nombre", u["nombre"])])),
                unsafe_allow_html=True)
        st.markdown(ui.tarjeta("Empieza con una imagen", "<p>Carga una muestra (o las imágenes de ejemplo), elige la escala y obtén el "
                               "conteo y el tamaño de las partículas.</p>"), unsafe_allow_html=True)
        st.button("Procesar un lote", type="primary", on_click=_ir_a, args=("Procesar lote",))


def pagina_procesar():
    st.markdown(ui.eyebrow("Espacio de trabajo · Procesamiento de lotes"), unsafe_allow_html=True)
    st.title("Procesar lote")
    st.markdown("<div class='bs-sub'>Sube imágenes SEM/TEM y obtén conteo, tamaño y forma de las partículas, con vista paso a paso.</div>", unsafe_allow_html=True)
    st.caption(AVISO_DATOS)

    with st.form("form_lote"):
        c1, c2 = st.columns(2)
        if SESION.rol == acceso.ROL_GRUPO:
            c1.text_input("Grupo piloto", value=SESION.grupo, disabled=True)
            grupo = SESION.grupo
        else:
            grupo = c1.text_input("Grupo piloto (código anónimo)", value="Grupo 1")
        nombre = c2.text_input("Nombre del lote", value="Lote 1")
        archivos = st.file_uploader("Imágenes del lote", type=["png", "jpg", "jpeg", "tif", "tiff"], accept_multiple_files=True,
                                    help=f"Hasta {MAX_IMAGENES_WEB} imágenes por lote y {MAX_MB_IMAGEN} MB por imagen.")
        usar_ejemplo = st.checkbox("No tengo imágenes a la mano: usar 3 imágenes de ejemplo (sintéticas)")

        st.markdown("**Escala**")
        modo_escala = st.radio("¿Cómo se define la escala?", ["Conozco los nm por píxel", "Calibrar con la barra de escala", "Sin calibrar (resultados en píxeles)"], horizontal=True)
        e1, e2, e3 = st.columns(3)
        nm_directo = e1.number_input("nm por píxel", min_value=0.0, value=0.0, step=0.1, format="%.4f")
        barra_px = e2.number_input("Largo de la barra (px)", min_value=0.0, value=0.0, step=1.0)
        barra_nm = e3.number_input("Valor de la barra (nm)", min_value=0.0, value=0.0, step=10.0)

        st.markdown("**Configuración de lote**")
        p1, p2, p3 = st.columns(3)
        polaridad = p1.selectbox("Partículas", ["Claras sobre fondo oscuro", "Oscuras sobre fondo claro"])
        umbral = p2.selectbox("Método de umbral", ["Otsu (automático)", "Adaptativo (iluminación irregular)"])
        sens = p3.select_slider("Separación de aglomerados", options=list(SENSIBILIDAD), value="Media")
        q1, q2, q3 = st.columns(3)
        area_min = q1.number_input("Tamaño mínimo (px²)", min_value=1, value=30, step=5)
        recorte = q2.number_input("Recortar barra inferior (px)", min_value=0, value=0, step=10, help="Quita la banda de información del microscopio antes de analizar.")
        bordes = q3.checkbox("Excluir partículas que tocan el borde", value=False)
        manual_min = st.number_input("Tiempo del análisis manual de este lote (min, opcional)", min_value=0.0, value=0.0, step=5.0, help="Cronómetro de la línea base manual del mismo lote.")
        enviar = st.form_submit_button("Analizar lote", type="primary")

    if enviar:
        datos: list[tuple[str, bytes]] = []
        if archivos:
            datos = [(f.name, f.getvalue()) for f in archivos]
        elif usar_ejemplo:
            datos = service.imagenes_ejemplo()

        if not datos:
            st.warning("Sube al menos una imagen o marca la casilla de imágenes de ejemplo.")
        elif len(datos) > MAX_IMAGENES_WEB:
            st.error(f"Máximo {MAX_IMAGENES_WEB} imágenes por lote en esta instalación. Divide el lote en partes.")
        elif any(len(c) > MAX_MB_IMAGEN * 1024 * 1024 for _, c in datos):
            st.error(f"Hay imágenes de más de {MAX_MB_IMAGEN} MB. Reduce su tamaño o recórtalas.")
        else:
            nm = None
            try:
                if modo_escala.startswith("Conozco") and nm_directo > 0:
                    nm = float(nm_directo)
                elif modo_escala.startswith("Calibrar"):
                    nm = calibrar_escala(barra_px, barra_nm)
            except ValueError as e:
                st.error(str(e))
                st.stop()
            p = Parametros(
                particulas_claras=polaridad.startswith("Claras"),
                metodo_umbral="otsu" if umbral.startswith("Otsu") else "adaptativo",
                separar_aglomerados=True,
                sensibilidad_separacion=SENSIBILIDAD[sens],
                area_min_px=int(area_min),
                recorte_inferior_px=int(recorte),
                excluir_bordes=bordes,
            )
            barra = st.progress(0.0, text="Preparando…")

            def avance(i, n, archivo):
                barra.progress(i / n, text=f"Analizando imagen {i + 1} de {n}: {archivo}")

            with st.spinner(f"Analizando {len(datos)} imagen(es)…"):
                try:
                    r = service.analizar_lote(grupo, nombre, datos, nm, p, manual_min * 60 if manual_min > 0 else None, progreso=avance)
                    barra.empty()
                    st.session_state["lote_activo"] = r["lote_id"]
                    if r["errores"]:
                        st.warning("Algunas imágenes no se pudieron leer: " + "; ".join(e["archivo"] for e in r["errores"]))
                except ValueError as e:
                    barra.empty()
                    st.error(str(e))

    if "lote_activo" in st.session_state:
        st.divider()
        try:
            vista_lote(st.session_state["lote_activo"], "proc")
        except service.NoEncontrado:
            st.session_state.pop("lote_activo", None)


def pagina_historial():
    st.markdown(ui.eyebrow("Espacio de trabajo · Historial"), unsafe_allow_html=True)
    st.title("Historial")
    lotes = service.listar_lotes(grupo=None if SESION.ve_todo else SESION.grupo)
    if not lotes:
        st.info("Aún no hay lotes. Procesa el primero en «Procesar lote».")
        return
    df = pd.DataFrame(lotes)[["id", "grupo", "nombre", "creado", "n_imagenes", "tiempo_proceso_s", "tiempo_manual_s"]]
    df.columns = ["Lote", "Grupo", "Nombre", "Fecha", "Imágenes", "Procesamiento (s)", "Manual (s)"]
    st.dataframe(df, hide_index=True, width="stretch")
    elegido = st.selectbox("Abrir lote", [l["id"] for l in lotes], format_func=lambda i: f"Lote {i} · " + next(l["nombre"] for l in lotes if l["id"] == i))
    st.divider()
    vista_lote(elegido, "hist")


def pagina_indicadores():
    st.markdown(ui.eyebrow("Piloto · Indicadores del PMV"), unsafe_allow_html=True)
    st.title("Indicadores del piloto")
    st.markdown("<div class='bs-sub'>Se calculan solo con lo registrado en SQLite. Donde no hay datos dice «SIN DATOS»: nada se estima.</div>", unsafe_allow_html=True)
    ind = indicadores.calcular()
    c = st.columns(4)
    c[0].metric("Grupos piloto", ind["n_grupos"])
    c[1].metric("Lotes", ind["n_lotes"])
    c[2].metric("Imágenes analizadas", ind["n_analisis"])
    r = ind["tiempo_por_lote"]["reduccion_pct"]
    c[3].metric("Reducción de tiempo", f"{r} %" if r is not None else "SIN DATOS")
    tabla = indicadores.a_tabla(ind)
    st.table(tabla.set_index("Indicador"))
    st.download_button("⬇ Descargar tabla (CSV)", tabla.to_csv(index=False).encode("utf-8-sig"), file_name="indicadores_pmv.csv", mime="text/csv")


def _mb(n: int) -> str:
    return f"{n / (1024 * 1024):.1f} MB"


def pagina_admin():
    st.markdown(ui.eyebrow("Administración · Datos del piloto"), unsafe_allow_html=True)
    st.title("Administración")
    st.markdown("<div class='bs-sub'>Respaldo y restauración de los datos del piloto.</div>", unsafe_allow_html=True)
    uso = service.uso_almacenamiento()
    c = st.columns(4)
    c[0].metric("Lotes", uso["n_lotes"])
    c[1].metric("Imágenes analizadas", uso["n_analisis"])
    c[2].metric("Base de datos", _mb(uso["db_bytes"]))
    c[3].metric("Resultados en disco", _mb(uso["resultados_bytes"]))

    st.subheader("Respaldo")
    st.info("En Streamlit Community Cloud el disco se borra cuando la app se reinicia o se vuelve a desplegar. "
            "Descarga un respaldo al terminar cada sesión del piloto; si hace falta, lo restauras abajo.")
    if st.button("Preparar respaldo (.zip)"):
        st.session_state["respaldo"] = service.crear_respaldo()
    if "respaldo" in st.session_state:
        st.download_button("⬇ Descargar respaldo", st.session_state["respaldo"],
                           file_name=f"bioscan_respaldo_{datetime.now():%Y%m%d_%H%M}.zip", mime="application/zip")

    st.subheader("Restaurar")
    st.warning("Restaurar reemplaza TODOS los datos actuales (lotes, mediciones e imágenes de resultado) por los del respaldo.")
    zip_subido = st.file_uploader("Respaldo de BioScan (.zip)", type=["zip"], key="restaurar")
    confirmar = st.checkbox("Entiendo que se reemplazan los datos actuales")
    if st.button("Restaurar respaldo", type="primary", disabled=not (zip_subido and confirmar)):
        try:
            r = service.restaurar_respaldo(zip_subido.getvalue())
            st.session_state.pop("lote_activo", None)
            st.session_state.pop("respaldo", None)
            st.success(f"Respaldo restaurado: {r['lotes']} lote(s) y {r['analisis']} imagen(es) analizadas.")
        except ValueError as e:
            st.error(f"No se pudo restaurar: {e}")


# ----------------------------------------------------------------------------
# navegación
# ----------------------------------------------------------------------------
PAGINAS = {"Panel general": pagina_panel, "Procesar lote": pagina_procesar, "Historial": pagina_historial}
if SESION.rol in (acceso.ROL_ABIERTO, acceso.ROL_ADMIN):
    PAGINAS["Indicadores del piloto"] = pagina_indicadores
if SESION.es_admin:
    PAGINAS["Administración"] = pagina_admin

with st.sidebar:
    st.markdown(ui.marca_lateral(), unsafe_allow_html=True)
    pagina = st.radio("Navegación", list(PAGINAS), key="pagina", label_visibility="collapsed")
    st.divider()
    if SESION.rol == acceso.ROL_ABIERTO:
        st.caption("Modo abierto: no hay códigos de acceso configurados y todos los lotes son visibles. "
                   "No subas datos reales de investigación en una instalación pública.")
    else:
        st.markdown(ui.usuario_lateral("Administrador" if SESION.es_admin else SESION.grupo,
                                       "Ve todos los grupos" if SESION.es_admin else "Sesión de grupo"), unsafe_allow_html=True)
        if SESION.es_admin:
            for aviso in _config_acceso().advertencias():
                st.warning(aviso)
        if st.button("Salir"):
            for k in ("sesion", "lote_activo", "respaldo", "pagina"):
                st.session_state.pop(k, None)
            st.rerun()
    st.caption("Los datos de este panel salen del historial SQLite y de las imágenes que subes.")
    st.caption(f"Versión {__version__}")

PAGINAS[pagina]()
