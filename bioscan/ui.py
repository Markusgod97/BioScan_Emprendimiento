"""
ui.py — estilo visual de BioScan y pequeños componentes HTML.

El diseño sigue el prototipo de Figma del proyecto: barra lateral azul marino, tarjetas blancas con borde fino,
etiquetas de estado (chips), tablas limpias y un acceso en dos paneles. Solo se toma el *aspecto* del prototipo:
las cifras que se muestran en la app salen siempre de los datos reales (nunca de los ejemplos del diseño).

Este módulo no importa Streamlit: devuelve cadenas HTML que `app.py` pinta con `st.markdown(..., unsafe_allow_html=True)`.
Todo texto que escribe el usuario (grupo, nombre de lote, nombre de archivo) pasa por `escape`; el HTML «de confianza»
se marca con la clase `Html`.
"""
from __future__ import annotations

from html import escape

AZUL = "#2563EB"
MARINO = "#0B1B3A"

TONOS = {"ok", "info", "aviso", "error", "neutro"}


class Html(str):
    """Texto que ya es HTML seguro (lo generó este módulo); `celda` no lo vuelve a escapar."""


def _t(valor) -> str:
    """Texto -> HTML seguro. Los `Html` pasan tal cual; todo lo demás se escapa."""
    return str(valor) if isinstance(valor, Html) else escape("" if valor is None else str(valor))


def css() -> str:
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, .stApp, [data-testid="stSidebar"], button, input, textarea, select {{
  font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
}}
.stApp {{ background: #F6F8FC; color: #0F172A; }}
.block-container {{ padding-top: 4rem; max-width: 1250px; }}
h1 {{ font-weight: 700 !important; letter-spacing: -0.02em; font-size: 1.9rem !important; color: #0F172A; }}
h2, h3 {{ font-weight: 650; letter-spacing: -0.01em; color: #0F172A; }}

/* ---- barra lateral ---- */
[data-testid="stSidebar"] {{ background: {MARINO}; border-right: 0; }}
[data-testid="stSidebar"] * {{ color: #CBD5E1; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,.12); }}
[data-testid="stSidebar"] [role="radiogroup"] {{ gap: 2px; }}
/* El menú es un st.radio: se dibuja como lista de ítems. Hay dos selectores porque Streamlit cambió el HTML del radio
   (versiones antiguas: BaseWeb; recientes: stRadioOption). */
[data-testid="stSidebar"] label[data-baseweb="radio"],
[data-testid="stSidebar"] label[data-testid="stRadioOption"] {{
  padding: 9px 12px; margin: 0; border-radius: 8px; width: 100%; cursor: pointer;
}}
[data-testid="stSidebar"] label[data-baseweb="radio"] > div:first-child,
[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
[data-testid="stSidebar"] label[data-baseweb="radio"]:hover,
[data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover {{ background: rgba(255,255,255,.07); }}
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked),
[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked) {{ background: {AZUL}; }}
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) *,
[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked) * {{ color: #fff; font-weight: 600; }}
[data-testid="stSidebar"] .stButton > button {{
  background: transparent; border: 1px solid rgba(255,255,255,.28); color: #E2E8F0; width: 100%;
}}
[data-testid="stSidebar"] .stButton > button:hover {{ border-color: #fff; color: #fff; }}
[data-testid="stSidebar"] [data-testid="stAlert"] * {{ color: #0F172A !important; }}
.bs-marca {{ display: flex; align-items: center; gap: 10px; padding: 4px 4px 12px; }}
.bs-logo {{ width: 34px; height: 34px; border-radius: 9px; background: {AZUL}; display: flex;
  align-items: center; justify-content: center; font-size: 18px; }}
.bs-marca b {{ color: #fff !important; font-size: 1.1rem; letter-spacing: -0.01em; }}
.bs-marca small {{ display: block; color: #8EA0C4 !important; font-size: .6rem; letter-spacing: .14em; }}
.bs-seccion {{ font-size: .64rem; letter-spacing: .14em; color: #7C8DB0 !important; margin: 12px 4px 6px; }}
.bs-usuario {{ display: flex; gap: 10px; align-items: center; background: rgba(255,255,255,.06);
  border-radius: 10px; padding: 10px 12px; margin-bottom: 8px; }}
.bs-avatar {{ width: 30px; height: 30px; border-radius: 50%; background: {AZUL}; color: #fff !important;
  display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: .78rem; flex: none; }}
.bs-usuario b {{ color: #fff !important; font-size: .85rem; display: block; }}
.bs-usuario small {{ color: #8EA0C4 !important; font-size: .72rem; }}

/* ---- contenido ---- */
.bs-eyebrow {{ font-size: .72rem; letter-spacing: .1em; text-transform: uppercase; color: {AZUL};
  font-weight: 600; margin: 0 0 -.5rem; }}
.bs-sub {{ color: #64748B; margin-top: -.6rem; margin-bottom: 1.1rem; }}
[data-testid="stMetric"] {{ background: #fff; border: 1px solid #E5E9F2; border-radius: 12px;
  padding: 14px 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }}
[data-testid="stMetricLabel"] * {{ color: #64748B; font-size: .8rem; }}
[data-testid="stMetricValue"] {{ font-size: 1.6rem; font-weight: 700; }}
[data-testid="stForm"] {{ background: #fff; border: 1px solid #E5E9F2; border-radius: 12px; padding: 20px; }}
[data-testid="stExpander"] {{ background: #fff; border-radius: 12px; }}
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {{
  border-radius: 8px; font-weight: 600; }}
.stDownloadButton > button {{ background: #fff; border: 1px solid #D5DBE8; }}
[data-testid="stAlert"] {{ border-radius: 10px; }}
[data-testid="stImage"] img {{ border-radius: 10px; }}

.bs-card {{ background: #fff; border: 1px solid #E5E9F2; border-radius: 12px; padding: 16px 18px;
  box-shadow: 0 1px 2px rgba(15,23,42,.04); margin-bottom: 1rem; }}
.bs-card h4 {{ margin: 0 0 .4rem; padding: 0; font-size: .95rem; font-weight: 650; color: #0F172A; }}
.bs-card p {{ margin: .2rem 0; color: #475569; font-size: .88rem; }}
.bs-visor {{ background: {MARINO}; color: #CBD5E1; border-radius: 10px 10px 0 0; padding: 8px 14px;
  font-size: .78rem; letter-spacing: .04em; margin-bottom: .5rem; display: flex; justify-content: space-between; }}
.bs-tabla {{ width: 100%; border-collapse: collapse; font-size: .88rem; }}
.bs-tabla th {{ text-align: left; color: #64748B; font-weight: 500; font-size: .7rem; letter-spacing: .06em;
  text-transform: uppercase; padding: 8px 10px; border-bottom: 1px solid #E5E9F2; }}
.bs-tabla td {{ padding: 9px 10px; line-height: 1.35; border-bottom: 1px solid #F0F3F9; color: #0F172A; vertical-align: middle; }}
.bs-tabla tr:last-child td {{ border-bottom: 0; }}
.bs-chip {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: .74rem; font-weight: 600;
  white-space: nowrap; }}
.bs-chip.ok {{ background: #DCFCE7; color: #166534; }}
.bs-chip.info {{ background: #DBEAFE; color: #1D4ED8; }}
.bs-chip.aviso {{ background: #FEF3C7; color: #92400E; }}
.bs-chip.error {{ background: #FEE2E2; color: #991B1B; }}
.bs-chip.neutro {{ background: #EEF1F6; color: #475569; }}
.bs-barra {{ background: #E5E9F2; border-radius: 999px; height: 6px; width: 100%; min-width: 90px; }}
.bs-barra > span {{ display: block; height: 100%; border-radius: 999px; background: #22C55E; }}
.bs-datos {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px 14px; }}
.bs-datos div small {{ display: block; color: #64748B; font-size: .72rem; }}
.bs-datos div b {{ font-size: 1.02rem; line-height: 1.3; display: block; overflow-wrap: anywhere; }}

/* ---- acceso en dos paneles ---- */
.bs-login-izq {{ background: linear-gradient(160deg, {MARINO} 0%, #14306A 100%); border-radius: 16px;
  padding: 34px 34px 28px; min-height: 470px; }}
.bs-login-izq, .bs-login-izq * {{ color: #fff; }}
.bs-login-izq .bs-marca {{ padding: 0 0 26px; }}
.bs-login-izq small.bs-etiqueta {{ color: #7FA2FF !important; letter-spacing: .14em; font-size: .64rem; }}
.bs-login-izq h2 {{ color: #fff !important; font-size: 2.05rem; line-height: 1.12; margin: .5rem 0 .8rem; font-weight: 700; }}
.bs-login-izq p {{ color: #A9B8D6 !important; font-size: .9rem; max-width: 30ch; }}
.bs-login-der {{ padding: 26px 8px 0 18px; }}
.bs-login-der h3 {{ margin: .2rem 0 .1rem; font-size: 1.45rem; }}
</style>
"""


# ----------------------------------------------------------------------------
# componentes
# ----------------------------------------------------------------------------
def eyebrow(texto: str) -> str:
    return f"<div class='bs-eyebrow'>{_t(texto)}</div>"


def subtitulo(texto: str) -> str:
    return f"<div class='bs-sub'>{_t(texto)}</div>"


def chip(texto: str, tono: str = "neutro") -> Html:
    if tono not in TONOS:
        tono = "neutro"
    return Html(f"<span class='bs-chip {tono}'>{_t(texto)}</span>")


def barra(porcentaje: float) -> Html:
    p = max(0.0, min(100.0, float(porcentaje)))
    return Html(f"<div class='bs-barra'><span style='width:{p:.0f}%'></span></div>")


def tabla(columnas: list[str], filas: list[list]) -> str:
    """Tabla HTML. Las celdas de texto se escapan; las `Html` (chips, barras) se insertan tal cual."""
    cab = "".join(f"<th>{_t(c)}</th>" for c in columnas)
    cuerpo = "".join("<tr>" + "".join(f"<td>{_t(c)}</td>" for c in fila) + "</tr>" for fila in filas)
    return f"<table class='bs-tabla'><thead><tr>{cab}</tr></thead><tbody>{cuerpo}</tbody></table>"


def tarjeta(titulo: str, cuerpo_html: str) -> str:
    """Tarjeta blanca. `cuerpo_html` debe venir ya armado con las funciones de este módulo."""
    return f"<div class='bs-card'><h4>{_t(titulo)}</h4>{cuerpo_html}</div>"


def datos(pares: list[tuple[str, object]]) -> str:
    """Rejilla de pares etiqueta/valor (por ejemplo D10, D50, D90)."""
    return "<div class='bs-datos'>" + "".join(
        f"<div><small>{_t(k)}</small><b>{_t('—' if v is None else v)}</b></div>" for k, v in pares) + "</div>"


def iniciales(texto: str) -> str:
    partes = [p for p in str(texto).replace("-", " ").split() if p]
    if not partes:
        return "?"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return (partes[0][0] + partes[-1][0]).upper()


def marca_lateral() -> str:
    return ("<div class='bs-marca'><div class='bs-logo'>🔬</div>"
            "<div><b>BioScan</b><small>VISIÓN ARTIFICIAL</small></div></div>"
            "<div class='bs-seccion'>ESPACIO DE TRABAJO</div>")


def usuario_lateral(nombre: str, rol: str) -> str:
    return (f"<div class='bs-usuario'><div class='bs-avatar'>{_t(iniciales(nombre))}</div>"
            f"<div><b>{_t(nombre)}</b><small>{_t(rol)}</small></div></div>")


_ILUSTRACION = """
<svg viewBox="0 0 360 190" width="100%" role="img" aria-label="Ilustración de partículas medidas" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <pattern id="g" width="20" height="20" patternUnits="userSpaceOnUse">
      <path d="M20 0H0V20" fill="none" stroke="rgba(120,160,255,.14)" stroke-width="1"/>
    </pattern>
  </defs>
  <rect width="360" height="190" rx="10" fill="rgba(255,255,255,.04)"/>
  <rect width="360" height="190" rx="10" fill="url(#g)"/>
  <g fill="rgba(59,130,246,.32)" stroke="#60A5FA" stroke-width="1.5">
    <circle cx="86" cy="104" r="30"/><circle cx="168" cy="92" r="40"/><circle cx="250" cy="118" r="24"/>
    <circle cx="120" cy="150" r="17"/><circle cx="214" cy="58" r="15"/>
  </g>
  <rect x="124" y="46" width="88" height="92" fill="none" stroke="#93C5FD" stroke-width="1.2" stroke-dasharray="4 3"/>
  <rect x="124" y="30" width="60" height="16" rx="3" fill="#2563EB"/>
  <text x="132" y="42" font-size="9" fill="#fff" font-family="Inter, sans-serif">segmentación</text>
  <text x="14" y="178" font-size="8" fill="#7C8DB0" font-family="Inter, sans-serif">partículas medidas</text>
</svg>
"""


def panel_acceso_izquierdo() -> str:
    return (
        "<div class='bs-login-izq'>"
        "<div class='bs-marca'><div class='bs-logo'>🔬</div><div><b>BioScan</b><small>VISIÓN ARTIFICIAL</small></div></div>"
        "<small class='bs-etiqueta'>EN LA IMAGEN MICROSCÓPICA</small>"
        "<h2>Una nueva visión de lo microscópico.</h2>"
        "<p>Cuenta y mide nanopartículas en imágenes SEM/TEM, con resultados que puedes revisar paso a paso.</p>"
        f"{_ILUSTRACION}"
        "</div>"
    )


def estado_validacion(n_analisis: int, n_validadas: int) -> Html:
    """Etiqueta de validación de un lote contra la referencia manual (según los datos registrados)."""
    if n_analisis and n_validadas >= n_analisis:
        return chip("Validado", "ok")
    if n_validadas:
        return chip("Validación parcial", "info")
    return chip("Sin validar", "neutro")
