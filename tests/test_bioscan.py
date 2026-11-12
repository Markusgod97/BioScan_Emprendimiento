"""
Pruebas automáticas de BioScan.

Ejecutar:   python -m unittest discover -s tests -v

IMPORTANTE: usan imágenes SINTÉTICAS (tools/make_synthetic.py). Comprueban que el software
funciona y que no se rompe con entradas malas; NO son una validación con muestras reales.
"""
from __future__ import annotations

import io
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import warnings
import cv2
import numpy as np

warnings.filterwarnings("ignore", category=DeprecationWarning)  # aviso interno de scikit-image con NumPy 2.5
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bioscan import db, indicadores, metrics, service  # noqa: E402
from bioscan.pipeline import Parametros, analizar_imagen, calibrar_escala  # noqa: E402
from tools.make_synthetic import generar  # noqa: E402


def _png(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _csv(puntos: np.ndarray) -> bytes:
    return ("x,y\n" + "\n".join(f"{x:.1f},{y:.1f}" for x, y in puntos)).encode()


class BaseTemporal(unittest.TestCase):
    """Cada prueba trabaja con una base de datos y una carpeta de resultados desechables."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ruta_db = str(Path(self._tmp.name) / "t.db")
        self._env = {k: os.environ.get(k) for k in ("BIOSCAN_DB", "BIOSCAN_RESULTADOS")}
        os.environ["BIOSCAN_DB"] = self.ruta_db
        os.environ["BIOSCAN_RESULTADOS"] = str(Path(self._tmp.name) / "res")

    def tearDown(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()


class TestMetricas(unittest.TestCase):
    def test_deteccion_perfecta(self):
        et = np.zeros((100, 100), np.int32)
        et[10:20, 10:20] = 1
        et[60:70, 60:70] = 2
        m = metrics.comparar(et, np.array([[15, 15], [65, 65]], float))
        self.assertEqual((m["vp"], m["fp"], m["fn"]), (2, 0, 0))
        self.assertEqual((m["exactitud"], m["precision"], m["recall"]), (1.0, 1.0, 1.0))

    def test_falso_positivo_falso_negativo_y_fusion(self):
        et = np.zeros((100, 100), np.int32)
        et[10:30, 10:50] = 1      # una detección que cubre DOS centros (fusión) -> 1 VP + 1 FN
        et[70:80, 70:80] = 2      # detección sin centro -> FP
        ref = np.array([[15, 20], [45, 20], [90, 5]], float)  # el tercero no tiene detección -> FN
        m = metrics.comparar(et, ref)
        self.assertEqual((m["vp"], m["fp"], m["fn"]), (1, 1, 2))
        self.assertAlmostEqual(m["precision"], 0.5)
        self.assertAlmostEqual(m["recall"], 1 / 3, places=3)
        self.assertAlmostEqual(m["exactitud"], 0.25)

    def test_referencia_invalida(self):
        with self.assertRaises(ValueError):
            metrics.leer_referencia_csv(b"a,b\nhola,mundo\n")
        with self.assertRaises(ValueError):
            metrics.comparar(np.zeros((10, 10), np.int32), np.array([[500.0, 500.0]]))

    def test_lectura_csv_con_y_sin_encabezado(self):
        self.assertEqual(len(metrics.leer_referencia_csv(b"x,y\n1,2\n3,4\n")), 2)
        self.assertEqual(len(metrics.leer_referencia_csv(b"1,2\n3,4\n5,6\n")), 3)


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img, cls.masc, cls.pts, cls.nm = generar(7)

    def test_detecta_la_mayoria_de_particulas(self):
        r = analizar_imagen(self.img, self.nm, Parametros(recorte_inferior_px=60))
        m = metrics.comparar(r.etiquetas, self.pts)
        self.assertGreaterEqual(m["recall"], 0.90)
        self.assertGreaterEqual(m["precision"], 0.95)
        self.assertEqual(set(r.pasos), {"1_original", "2_preprocesada", "3_binaria", "4_distancia", "5_segmentacion"})

    def test_la_escala_convierte_a_nanometros(self):
        r = analizar_imagen(self.img, self.nm, Parametros(recorte_inferior_px=60))
        sin = analizar_imagen(self.img, None, Parametros(recorte_inferior_px=60))
        self.assertEqual(r.unidad, "nm")
        self.assertEqual(sin.unidad, "px")
        d_nm, d_px = r.particulas[0]["diametro_nm"], r.particulas[0]["diametro_px"]
        self.assertAlmostEqual(d_nm, d_px * self.nm, places=1)
        self.assertIsNone(sin.particulas[0]["diametro_nm"])

    def test_imagen_sin_particulas(self):
        uniforme = np.full((200, 300), 40, np.uint8)
        r = analizar_imagen(uniforme)
        self.assertEqual(r.n_particulas, 0)
        self.assertTrue(r.advertencias)

    def test_ruido_no_se_cuenta_como_particulas(self):
        ruido = np.random.default_rng(0).normal(40, 8, (300, 400)).clip(0, 255).astype(np.uint8)
        r = analizar_imagen(ruido)
        self.assertEqual(r.n_particulas, 0)
        self.assertTrue(r.advertencias)

    def test_polaridad_incorrecta_avisa_o_no_inventa(self):
        r = analizar_imagen(self.img, self.nm, Parametros(particulas_claras=False, recorte_inferior_px=60))
        # con la polaridad equivocada no puede detectar casi nada bueno: o avisa o cuenta muy poco
        self.assertTrue(r.advertencias or r.n_particulas < 20)

    def test_parametros_invalidos(self):
        with self.assertRaises(ValueError):
            analizar_imagen(self.img, None, Parametros(metodo_umbral="otro"))
        with self.assertRaises(ValueError):
            analizar_imagen(self.img, None, Parametros(recorte_inferior_px=10_000))
        with self.assertRaises(ValueError):
            calibrar_escala(0, 500)

    def test_imagen_en_grises_y_color_dan_lo_mismo(self):
        gris = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY)
        a = analizar_imagen(self.img, self.nm, Parametros(recorte_inferior_px=60)).n_particulas
        b = analizar_imagen(gris, self.nm, Parametros(recorte_inferior_px=60)).n_particulas
        self.assertEqual(a, b)


class TestServicioYDb(BaseTemporal):
    def _lote(self, semillas=(11,), nombre="Lote A", grupo="Grupo 1"):
        archivos, pts = [], []
        for s in semillas:
            img, _, p, nm = generar(s)
            archivos.append((f"s{s}.png", _png(img)))
            pts.append(p)
        r = service.analizar_lote(grupo, nombre, archivos, nm, Parametros(recorte_inferior_px=60))
        return r, pts

    def test_lote_se_guarda_y_se_consulta(self):
        r, _ = self._lote((11, 12))
        self.assertEqual(r["n_imagenes"], 2)
        lote = service.obtener_lote(r["lote_id"])
        self.assertEqual(len(lote["analisis"]), 2)
        a = service.obtener_analisis(r["analisis_ids"][0])
        df = service.particulas_df(a["id"])
        self.assertEqual(len(df), a["n_particulas"])
        self.assertTrue(service.ruta_imagen(a["id"], "5_segmentacion").exists())
        self.assertEqual(len(service.listar_lotes()), 1)

    def test_imagen_ilegible_no_detiene_el_lote_y_si_todas_fallan_no_se_guarda(self):
        img, _, _, nm = generar(3)
        r = service.analizar_lote("Grupo 1", "mixto", [("bien.png", _png(img)), ("mal.png", b"no soy una imagen")], nm)
        self.assertEqual(r["n_imagenes"], 1)
        self.assertEqual(r["errores"][0]["archivo"], "mal.png")
        with self.assertRaises(ValueError):
            service.analizar_lote("Grupo 1", "todo malo", [("mal.png", b"xxxx")], None)
        self.assertEqual(len(service.listar_lotes()), 1)  # el lote fallido no quedó vacío en el historial

    def test_entradas_invalidas(self):
        with self.assertRaises(ValueError):
            service.analizar_lote("", "x", [("a.png", b"1")])
        with self.assertRaises(ValueError):
            service.analizar_lote("G", "x", [])
        with self.assertRaises(ValueError):
            service.analizar_lote("G", "x", [("a.png", b"1")], nm_por_px=-1)

    def test_validacion_guarda_metricas(self):
        r, pts = self._lote((21,))
        aid = r["analisis_ids"][0]
        m = service.validar_analisis(aid, _csv(pts[0]))
        a = service.obtener_analisis(aid)
        self.assertEqual(a["vp"], m["vp"])
        self.assertAlmostEqual(a["recall"], m["recall"])
        self.assertGreater(a["exactitud"], 0.85)
        with self.assertRaises(service.NoEncontrado):
            service.validar_analisis(9999, _csv(pts[0]))

    def test_cronometros_y_wtp(self):
        r, _ = self._lote()
        service.fijar_tiempos(r["lote_id"], manual_s=3600)
        service.fijar_tiempos(r["lote_id"], bioscan_usuario_s=600)
        l = service.obtener_lote(r["lote_id"])
        self.assertEqual((l["tiempo_manual_s"], l["tiempo_bioscan_usuario_s"]), (3600, 600))
        with self.assertRaises(ValueError):
            service.fijar_tiempos(r["lote_id"], manual_s=-5)
        with self.assertRaises(service.NoEncontrado):
            service.fijar_tiempos(999, manual_s=10)
        service.registrar_wtp("Grupo 1", 1_000_000)
        service.registrar_wtp("Grupo 1", 1_200_000)  # reemplaza
        self.assertEqual(len(service.listar_wtp()), 1)
        with self.assertRaises(ValueError):
            service.registrar_wtp("Grupo 1", 0)

    def test_exportaciones_son_archivos_validos(self):
        r, _ = self._lote((31, 32))
        lid = r["lote_id"]
        csv_ = service.exportar_csv(lid).decode("utf-8-sig")
        self.assertIn("diametro_nm", csv_.splitlines()[0])
        self.assertTrue(service.exportar_pdf(lid).startswith(b"%PDF"))
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(service.exportar_excel(lid)))
        self.assertEqual(wb.sheetnames, ["Lote", "Imagenes", "Particulas"])

    def test_borrar_lote(self):
        r, _ = self._lote()
        service.borrar_lote(r["lote_id"])
        self.assertEqual(service.listar_lotes(), [])
        with self.assertRaises(service.NoEncontrado):
            service.obtener_lote(r["lote_id"])

    def test_indicadores_sin_datos_no_estiman_nada(self):
        ind = indicadores.calcular()
        self.assertEqual((ind["n_lotes"], ind["n_grupos"]), (0, 0))
        filas = {f["Indicador"]: f for f in indicadores.a_filas(ind)}
        for nombre in ("Tiempo por lote", "Exactitud, precisión y recall", "Frecuencia de uso", "Retención", "Disposición a pagar (COP por año)"):
            self.assertEqual(filas[nombre]["Estado"], "SIN DATOS", nombre)
        self.assertEqual(filas["Costos frente a ingresos"]["Estado"], "PENDIENTE")

    def test_indicadores_con_datos(self):
        r1, pts = self._lote((41,), "L1", "Grupo 1")
        r2, _ = self._lote((42,), "L2", "Grupo 1")
        self._lote((43,), "L3", "Grupo 2")
        service.validar_analisis(r1["analisis_ids"][0], _csv(pts[0]))
        service.fijar_tiempos(r1["lote_id"], 7200, 900)
        service.registrar_wtp("Grupo 1", 1_000_000)
        service.registrar_wtp("Grupo 2", 1_000_000)
        ind = indicadores.calcular()
        self.assertEqual((ind["n_grupos"], ind["n_lotes"], ind["n_analisis"]), (2, 3, 3))
        self.assertEqual(ind["tiempo_por_lote"]["reduccion_pct"], 87.5)
        self.assertEqual(ind["metricas"]["n_imagenes_validadas"], 1)
        self.assertEqual(ind["wtp"]["media"], 1_000_000)
        self.assertEqual(ind["wtp"]["brecha_pct"], -58.3)
        # Grupo 1 tiene 2 lotes en el mismo instante; Grupo 2 solo uno: retención 1 de 1 evaluable (Grupo 2 aún en ventana)
        self.assertEqual(ind["retencion"]["retenidos"], 1)
        self.assertEqual(ind["retencion"]["ventana_abierta"], 1)
        self.assertIn("Estado", indicadores.a_markdown(ind))

    def test_retencion_y_frecuencia_con_fechas_controladas(self):
        r1, _ = self._lote((51,), "L1", "G1")
        r2, _ = self._lote((52,), "L2", "G1")
        r3, _ = self._lote((53,), "L3", "G2")
        base = datetime(2026, 9, 1, 10, 0, 0)
        con = sqlite3.connect(self.ruta_db)
        with con:
            con.execute("UPDATE lotes SET creado=? WHERE id=?", (base.isoformat(sep=" "), r1["lote_id"]))
            con.execute("UPDATE lotes SET creado=? WHERE id=?", ((base + timedelta(days=14)).isoformat(sep=" "), r2["lote_id"]))
            con.execute("UPDATE lotes SET creado=? WHERE id=?", (base.isoformat(sep=" "), r3["lote_id"]))
        con.close()
        ind = indicadores.calcular(ahora=datetime(2026, 10, 23))
        # G1: 2 lotes en 14 días (2 semanas) -> 1 lote/semana; retenido. G2: 1 lote hace >30 días -> evaluable y NO retenido.
        self.assertEqual(ind["frecuencia_uso"]["lotes_por_semana"], 1.0)
        self.assertEqual((ind["retencion"]["retenidos"], ind["retencion"]["evaluables"]), (1, 2))
        self.assertEqual(ind["retencion"]["pct"], 50.0)


class TestApi(BaseTemporal):
    def test_flujo_completo_por_http(self):
        from fastapi.testclient import TestClient
        from bioscan.api import app

        c = TestClient(app)
        self.assertEqual(c.get("/health").json()["estado"], "ok")
        img, _, pts, nm = generar(61)
        r = c.post("/lotes", data={"grupo": "Grupo 1", "nombre": "api", "barra_px": 120, "barra_nm": 500, "recorte_inferior_px": 60},
                   files=[("archivos", ("a.png", _png(img), "image/png"))])
        self.assertEqual(r.status_code, 201, r.text)
        lid, aid = r.json()["lote_id"], r.json()["analisis_ids"][0]
        self.assertEqual(c.get(f"/lotes/{lid}").json()["nm_por_px"], nm)
        # los parámetros no enviados deben quedar en sus valores por defecto (regresión: bool ausente = False)
        par = c.get(f"/lotes/{lid}").json()["parametros"]
        self.assertTrue(par["particulas_claras"])
        self.assertTrue(par["separar_aglomerados"])
        # y los que sí se envían se respetan
        r2 = c.post("/lotes", data={"grupo": "Grupo 1", "nombre": "api2", "nm_por_px": 4.0, "particulas_claras": "false",
                                    "recorte_inferior_px": 60}, files=[("archivos", ("a.png", _png(img), "image/png"))])
        self.assertFalse(c.get(f"/lotes/{r2.json()['lote_id']}").json()["parametros"]["particulas_claras"])
        self.assertEqual(c.post("/lotes", data={"grupo": "G", "nombre": "x", "excluir_bordes": "quizás"},
                                files=[("archivos", ("a.png", _png(img), "image/png"))]).status_code, 400)
        self.assertEqual(c.get(f"/analisis/{aid}/imagen/5_segmentacion").headers["content-type"], "image/png")
        v = c.post(f"/analisis/{aid}/validar", files={"referencia": ("r.csv", _csv(pts), "text/csv")})
        self.assertEqual(v.status_code, 200, v.text)
        self.assertGreater(v.json()["recall"], 0.85)
        self.assertEqual(c.put(f"/lotes/{lid}/tiempos", json={"manual_s": 3000, "bioscan_usuario_s": 500}).status_code, 200)
        self.assertEqual(c.post("/wtp", json={"grupo": "Grupo 1", "monto_cop_anual": 1_000_000}).status_code, 201)
        ind = c.get("/indicadores").json()
        self.assertEqual(ind["tiempo_por_lote"]["reduccion_pct"], 83.3)
        for fmt in ("csv", "xlsx", "pdf"):
            self.assertEqual(c.get(f"/lotes/{lid}/exportar/{fmt}").status_code, 200, fmt)

    def test_errores_http(self):
        from fastapi.testclient import TestClient
        from bioscan.api import app

        c = TestClient(app)
        self.assertEqual(c.get("/lotes/999").status_code, 404)
        self.assertEqual(c.get("/analisis/999/imagen/5_segmentacion").status_code, 404)
        self.assertIn(c.get("/analisis/1/imagen/../../etc").status_code, (400, 404, 422))
        self.assertEqual(c.post("/wtp", json={"grupo": "G", "monto_cop_anual": -1}).status_code, 422)
        r = c.post("/lotes", data={"grupo": "G", "nombre": "x"}, files=[("archivos", ("m.png", b"no es imagen", "image/png"))])
        self.assertEqual(r.status_code, 400)
        self.assertEqual(c.get("/lotes").json(), [])


if __name__ == "__main__":
    unittest.main()
