"""
pipeline.py — visión por computador de BioScan (OpenCV + scikit-image).

Entrada: una imagen SEM/TEM (BGR o escala de grises) y, opcionalmente, la escala en nm/px.
Salida: un `Resultado` con el conteo, las mediciones por partícula, las estadísticas del lote
y las imágenes intermedias de cada etapa (para mostrar el «paso a paso»).

Etapas:
    1. Imagen original en grises (con recorte opcional de la banda inferior del microscopio).
    2. Preprocesamiento: suavizado gaussiano, resta de fondo (iluminación irregular) y CLAHE.
    3. Segmentación: umbral de Otsu o adaptativo, morfología y relleno de huecos.
    4. Transformada de distancia (útil para separar partículas unidas).
    5. Separación de aglomerados: h-máximas + watershed, medición con regionprops.

Es un método clásico (sin aprendizaje automático): funciona bien con partículas aisladas o con
poco solapamiento y buen contraste. En imágenes densas o con fondo texturizado se degrada, y eso
debe reportarse con medidas reales (ver README, «Limitaciones conocidas»).
"""
from __future__ import annotations

import math
import time
import warnings
from dataclasses import asdict, dataclass, field

import cv2
import numpy as np
from scipy import ndimage as ndi
from skimage import measure, morphology, segmentation

# Aviso interno e inofensivo de scikit-image con NumPy 2.5 (h_maxima); no afecta al resultado.
warnings.filterwarnings("ignore", message="Setting the shape on a NumPy array", category=DeprecationWarning)

PASOS = ("1_original", "2_preprocesada", "3_binaria", "4_distancia", "5_segmentacion")

# Si la segmentación cubre más de esta fracción de la imagen, casi seguro la polaridad o el
# umbral no son los adecuados: se avisa en vez de contar una «partícula gigante».
FRACCION_MAX_PRIMER_PLANO = 0.90
# Separación mínima entre primer plano y fondo, en desviaciones estándar de la imagen:
# por debajo de BLOQUEO no hay estructura distinguible del ruido; por debajo de AVISO el
# resultado debe revisarse a ojo.
SEPARACION_BLOQUEO = 0.4
SEPARACION_AVISO = 0.8
# Desviación estándar mínima (en niveles de gris) para considerar que hay estructura en la imagen.
STD_MIN = 2.0


@dataclass
class Parametros:
    """Configuración de lote (lo que el usuario puede ajustar en el dashboard)."""

    particulas_claras: bool = True          # True: claras sobre fondo oscuro
    metodo_umbral: str = "otsu"             # "otsu" | "adaptativo"
    separar_aglomerados: bool = True
    sensibilidad_separacion: float = 2.0    # h de las h-máximas en px: menor = separa más
    area_min_px: int = 30
    recorte_inferior_px: int = 0            # banda de información del microscopio
    excluir_bordes: bool = False
    sigma: float = 1.5                      # suavizado gaussiano previo
    sigma_fondo: float = 40.0               # escala del fondo que se resta

    def validar(self) -> "Parametros":
        if self.metodo_umbral not in ("otsu", "adaptativo"):
            raise ValueError("metodo_umbral debe ser 'otsu' o 'adaptativo'")
        if self.sensibilidad_separacion <= 0:
            raise ValueError("sensibilidad_separacion debe ser mayor que cero")
        if self.area_min_px < 1:
            raise ValueError("area_min_px debe ser al menos 1")
        if self.recorte_inferior_px < 0:
            raise ValueError("recorte_inferior_px no puede ser negativo")
        return self

    def a_dict(self) -> dict:
        return asdict(self)


@dataclass
class Resultado:
    n_particulas: int
    n_aglomerados: int
    unidad: str                              # "nm" si hay escala, si no "px"
    nm_por_px: float | None
    particulas: list[dict]                   # una fila por partícula
    estadisticas: dict
    etiquetas: np.ndarray                    # mapa de etiquetas (0 = fondo) en coordenadas de la imagen analizada
    pasos: dict[str, np.ndarray] = field(default_factory=dict)
    advertencias: list[str] = field(default_factory=list)
    tiempo_s: float = 0.0


def calibrar_escala(barra_px: float, barra_nm: float) -> float:
    """nm por píxel a partir de una barra de escala medida en la imagen."""
    if barra_px is None or barra_nm is None or barra_px <= 0 or barra_nm <= 0:
        raise ValueError("Para calibrar, el largo de la barra (px) y su valor (nm) deben ser mayores que cero.")
    return float(barra_nm) / float(barra_px)


# ----------------------------------------------------------------------------
# etapas
# ----------------------------------------------------------------------------
def _a_grises(img: np.ndarray) -> np.ndarray:
    if img is None or img.size == 0:
        raise ValueError("La imagen está vacía o no se pudo leer.")
    if img.ndim == 3:
        if img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
        else:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if img.dtype != np.uint8:
        img = cv2.normalize(img.astype(np.float32), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    return img


def _preprocesar(gris: np.ndarray, p: Parametros) -> np.ndarray:
    """Suavizado + resta de fondo + CLAHE. Devuelve uint8 con las partículas SIEMPRE claras."""
    base = gris if p.particulas_claras else (255 - gris)
    suave = cv2.GaussianBlur(base, (0, 0), p.sigma)
    fondo = cv2.GaussianBlur(suave.astype(np.float32), (0, 0), p.sigma_fondo)
    corr = suave.astype(np.float32) - fondo
    corr = cv2.normalize(corr, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(corr)


def _umbralizar(pre: np.ndarray, p: Parametros) -> np.ndarray:
    if p.metodo_umbral == "otsu":
        _, binaria = cv2.threshold(pre, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        bloque = max(31, (min(pre.shape) // 8) | 1)
        binaria = cv2.adaptiveThreshold(pre, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, bloque, -5)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    binaria = cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kernel)
    binaria = cv2.morphologyEx(binaria, cv2.MORPH_CLOSE, kernel)
    binaria = ndi.binary_fill_holes(binaria > 0)
    binaria = morphology.remove_small_objects(binaria, max_size=max(p.area_min_px - 1, 1))
    return (binaria.astype(np.uint8)) * 255


def _separar(binaria: np.ndarray, p: Parametros) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Devuelve (distancia, etiquetas_watershed, componentes_conexos)."""
    mascara = binaria > 0
    componentes = measure.label(mascara, connectivity=2)
    dist = cv2.distanceTransform(binaria, cv2.DIST_L2, 5)
    if not p.separar_aglomerados or componentes.max() == 0:
        return dist, componentes, componentes
    suave = cv2.GaussianBlur(dist, (0, 0), 1.0)
    marcadores = morphology.h_maxima(suave, p.sensibilidad_separacion)
    marcadores = measure.label(marcadores & mascara, connectivity=2)
    if marcadores.max() == 0:
        return dist, componentes, componentes
    etiquetas = segmentation.watershed(-suave, marcadores, mask=mascara)
    # componentes sin marcador (muy raro) conservan su etiqueta propia
    huerfanos = mascara & (etiquetas == 0)
    if huerfanos.any():
        extra = measure.label(huerfanos, connectivity=2)
        etiquetas = np.where(extra > 0, extra + etiquetas.max(), etiquetas)
    return dist, etiquetas, componentes


def _a_bgr(gris: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(gris, cv2.COLOR_GRAY2BGR)


def _superposicion(gris: np.ndarray, etiquetas: np.ndarray, de_aglomerado: set[int]) -> np.ndarray:
    """Contornos verdes (aisladas) y naranja (separadas de un aglomerado) sobre la imagen."""
    out = _a_bgr(gris)
    alto, ancho = etiquetas.shape
    # Se trabaja sobre el recuadro de cada partícula (no sobre la imagen completa): el costo
    # crece con el área de las partículas y no con partículas × píxeles de la imagen.
    for e, caja in enumerate(ndi.find_objects(etiquetas), start=1):
        if caja is None:
            continue
        y0, y1 = max(caja[0].start - 1, 0), min(caja[0].stop + 1, alto)
        x0, x1 = max(caja[1].start - 1, 0), min(caja[1].stop + 1, ancho)
        m = (etiquetas[y0:y1, x0:x1] == e).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE, offset=(x0, y0))
        color = (0, 140, 255) if e in de_aglomerado else (60, 200, 60)
        cv2.drawContours(out, cs, -1, color, 1)
    return out


def _estadisticas(df_diam: np.ndarray, circ: np.ndarray, aspecto: np.ndarray) -> dict:
    if len(df_diam) == 0:
        return dict(diametro_medio=None, diametro_mediano=None, d10=None, d50=None, d90=None,
                    circularidad_media=None, relacion_aspecto_media=None)
    r = lambda v: round(float(v), 2)
    return dict(
        diametro_medio=r(np.mean(df_diam)),
        diametro_mediano=r(np.median(df_diam)),
        d10=r(np.percentile(df_diam, 10)),
        d50=r(np.percentile(df_diam, 50)),
        d90=r(np.percentile(df_diam, 90)),
        circularidad_media=round(float(np.mean(circ)), 3),
        relacion_aspecto_media=round(float(np.mean(aspecto)), 3),
    )


# ----------------------------------------------------------------------------
# API pública
# ----------------------------------------------------------------------------
def analizar_imagen(imagen_bgr: np.ndarray, nm_por_px: float | None = None,
                    parametros: Parametros | None = None) -> Resultado:
    """Cuenta y mide las partículas de una imagen SEM/TEM."""
    p = (parametros or Parametros()).validar()
    t0 = time.perf_counter()
    gris = _a_grises(imagen_bgr)
    if p.recorte_inferior_px:
        if p.recorte_inferior_px >= gris.shape[0] - 10:
            raise ValueError("El recorte inferior elimina casi toda la imagen.")
        gris = gris[: gris.shape[0] - p.recorte_inferior_px, :]

    unidad = "nm" if nm_por_px else "px"
    pasos = {"1_original": _a_bgr(gris)}
    advertencias: list[str] = []

    def _vacio(motivo: str, pre=None, binaria=None, dist=None) -> Resultado:
        advertencias.append(motivo)
        vacio = np.zeros(gris.shape, np.uint8)
        pasos["2_preprocesada"] = _a_bgr(pre if pre is not None else gris)
        pasos["3_binaria"] = _a_bgr(binaria if binaria is not None else vacio)
        pasos["4_distancia"] = _a_bgr(dist if dist is not None else vacio)
        pasos["5_segmentacion"] = _a_bgr(gris)
        return Resultado(0, 0, unidad, nm_por_px, [], _estadisticas(np.array([]), np.array([]), np.array([])),
                         np.zeros(gris.shape, np.int32), pasos, advertencias, time.perf_counter() - t0)

    # Imagen sin estructura (uniforme): no hay nada que segmentar.
    if float(gris.std()) < STD_MIN:
        return _vacio("La imagen es casi uniforme: no se encontró estructura que segmentar.")

    pre = _preprocesar(gris, p)
    binaria = _umbralizar(pre, p)
    fraccion = float((binaria > 0).mean())
    if fraccion == 0.0:
        return _vacio("La segmentación no encontró regiones de interés. Revise la polaridad o el tamaño mínimo.", pre, binaria)
    if fraccion > FRACCION_MAX_PRIMER_PLANO:
        return _vacio("La segmentación cubre casi toda la imagen: revise la polaridad (claras/oscuras) y el método de umbral.", pre, binaria)

    fg = binaria > 0
    suave = cv2.GaussianBlur(gris, (0, 0), p.sigma).astype(np.float32)
    separacion = abs(float(suave[fg].mean() - suave[~fg].mean())) / max(float(gris.std()), 1e-6)
    if separacion < SEPARACION_BLOQUEO:
        return _vacio("No se distingue estructura del ruido (contraste muy bajo entre partículas y fondo).", pre, binaria)
    if separacion < SEPARACION_AVISO:
        advertencias.append("Contraste bajo entre partículas y fondo: revise a ojo la segmentación antes de usar el resultado.")

    dist, etiquetas, componentes = _separar(binaria, p)
    dist_vis = cv2.normalize(dist, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    dist_vis = cv2.applyColorMap(dist_vis, cv2.COLORMAP_VIRIDIS)

    props = measure.regionprops(etiquetas)
    alto, ancho = gris.shape
    de_aglomerado: set[int] = set()
    # un componente conexo con ≥2 partículas = aglomerado separado
    conteo_por_comp: dict[int, list[int]] = {}
    for rp in props:
        if rp.area < p.area_min_px:
            continue
        y0, x0 = map(int, rp.coords[0])
        conteo_por_comp.setdefault(int(componentes[y0, x0]), []).append(int(rp.label))
    aglomerados = {c: ls for c, ls in conteo_por_comp.items() if len(ls) >= 2}
    for ls in aglomerados.values():
        de_aglomerado.update(ls)

    filas: list[dict] = []
    for rp in props:
        if rp.area < p.area_min_px:
            continue
        minr, minc, maxr, maxc = rp.bbox
        toca_borde = minr == 0 or minc == 0 or maxr == alto or maxc == ancho
        if p.excluir_bordes and toca_borde:
            continue
        per = rp.perimeter if rp.perimeter > 0 else 1.0
        circ = min(1.0, 4.0 * math.pi * rp.area / (per * per))
        mayor, menor = rp.axis_major_length, rp.axis_minor_length
        aspecto = (mayor / menor) if menor > 0 else 1.0
        d_px = float(rp.equivalent_diameter_area)
        cy, cx = rp.centroid
        fila = dict(
            etiqueta=int(rp.label), x=round(float(cx), 1), y=round(float(cy), 1),
            area_px=int(rp.area), diametro_px=round(d_px, 2),
            diametro_nm=round(d_px * nm_por_px, 2) if nm_por_px else None,
            circularidad=round(circ, 3), relacion_aspecto=round(float(aspecto), 3),
            de_aglomerado=int(rp.label) in de_aglomerado, toca_borde=bool(toca_borde),
        )
        filas.append(fila)

    # Mapa con solo las partículas conservadas, en una pasada por la imagen (tabla de consulta)
    # en lugar de una comparación de imagen completa por cada partícula.
    tabla = np.zeros(int(etiquetas.max()) + 1, dtype=etiquetas.dtype)
    conservadas_ids = np.array([f["etiqueta"] for f in filas], dtype=np.int64)
    tabla[conservadas_ids] = conservadas_ids
    conservadas = tabla[etiquetas]

    col ="diametro_nm" if nm_por_px else "diametro_px"
    est = _estadisticas(
        np.array([f[col] for f in filas], float),
        np.array([f["circularidad"] for f in filas], float),
        np.array([f["relacion_aspecto"] for f in filas], float),
    )
    conservadas_set = set(conservadas_ids.tolist())
    n_aglo = sum(1 for ls in aglomerados.values() if conservadas_set.intersection(ls))

    pasos["2_preprocesada"] = _a_bgr(pre)
    pasos["3_binaria"] = _a_bgr(binaria)
    pasos["4_distancia"] = dist_vis
    pasos["5_segmentacion"] = _superposicion(gris, conservadas, de_aglomerado)
    if not filas:
        advertencias.append("No se detectó ninguna partícula con el tamaño mínimo indicado.")
    return Resultado(len(filas), n_aglo, unidad, nm_por_px, filas, est, conservadas.astype(np.int32),
                     pasos, advertencias, time.perf_counter() - t0)
