"""
Pruebas de la versión desplegada: acceso por código, respaldo y restauración, límites de tamaño,
clave de API y comportamiento del dashboard (sin navegador, con streamlit.testing).

Ejecutar:   python -m unittest discover -s tests -t . -v
"""
from __future__ import annotations

import io
import os
import sqlite3
import sys
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

warnings.filterwarnings("ignore", category=DeprecationWarning)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bioscan import __version__, acceso, db, service  # noqa: E402
from bioscan.pipeline import Parametros  # noqa: E402
from tests.test_bioscan import BaseTemporal, _png  # noqa: E402
from tools.make_synthetic import generar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent


class TestAcceso(unittest.TestCase):
    def test_sin_configuracion_el_modo_es_abierto(self):
        cfg = acceso.cargar_config(None, {})
        self.assertTrue(cfg.abierto)
        self.assertEqual(acceso.autenticar(cfg, "").rol, acceso.ROL_ABIERTO)
        self.assertTrue(acceso.autenticar(cfg, None).ve_todo)

    def test_configuracion_desde_secretos(self):
        secretos = {"acceso": {"admin": "admin-muy-largo-1", "grupos": {"Grupo 1": "codigo-grupo-uno", "Grupo 2": "codigo-grupo-dos"}}}
        cfg = acceso.cargar_config(secretos, {})
        self.assertFalse(cfg.abierto)
        self.assertEqual(acceso.autenticar(cfg, "admin-muy-largo-1"), acceso.Sesion(acceso.ROL_ADMIN))
        s = acceso.autenticar(cfg, "  codigo-grupo-dos ")           # los espacios sobrantes no cuentan
        self.assertEqual((s.rol, s.grupo), (acceso.ROL_GRUPO, "Grupo 2"))
        self.assertIsNone(acceso.autenticar(cfg, "otro-codigo"))
        self.assertIsNone(acceso.autenticar(cfg, ""))
        self.assertIsNone(acceso.autenticar(cfg, None))

    def test_configuracion_desde_variables_de_entorno(self):
        env = {"BIOSCAN_CODIGO_ADMIN": "admin-entorno-1", "BIOSCAN_CODIGOS_GRUPOS": "Grupo 1=aaaaaaaaaa1; Grupo 2 = bbbbbbbbbb2 ;mal formado"}
        cfg = acceso.cargar_config(None, env)
        self.assertEqual(cfg.admin, "admin-entorno-1")
        self.assertEqual(dict(cfg.grupos), {"Grupo 1": "aaaaaaaaaa1", "Grupo 2": "bbbbbbbbbb2"})

    def test_los_secretos_tienen_prioridad_sobre_el_entorno(self):
        cfg = acceso.cargar_config({"acceso": {"admin": "desde-secretos-1"}}, {"BIOSCAN_CODIGO_ADMIN": "desde-entorno-1"})
        self.assertEqual(cfg.admin, "desde-secretos-1")

    def test_permisos_por_rol(self):
        grupo, admin, abierto = acceso.Sesion(acceso.ROL_GRUPO, "Grupo 1"), acceso.Sesion(acceso.ROL_ADMIN), acceso.Sesion(acceso.ROL_ABIERTO)
        self.assertTrue(grupo.puede_ver_grupo("Grupo 1"))
        self.assertFalse(grupo.puede_ver_grupo("Grupo 2"))
        self.assertTrue(admin.puede_ver_grupo("Grupo 2") and abierto.puede_ver_grupo("Grupo 2"))
        self.assertTrue(admin.es_admin and not grupo.es_admin and not abierto.es_admin)

    def test_advertencias_de_configuracion(self):
        flojo = acceso.Config(admin="corto", grupos={"Grupo 1": "repetido-largo-1", "Grupo 2": "repetido-largo-1"})
        av = " ".join(flojo.advertencias())
        self.assertIn("menos de", av)
        self.assertIn("repetidos", av)
        sano = acceso.Config(admin="administrador-1", grupos={"Grupo 1": "codigo-grupo-uno"})
        self.assertEqual(sano.advertencias(), [])


    def test_codigos_de_plantilla_se_detectan(self):
        self.assertTrue(acceso.Config(admin="CAMBIAR-codigo-del-administrador").usa_codigos_de_plantilla())
        self.assertTrue(acceso.Config(admin="administrador-1", grupos={"Grupo 1": "cambiar-codigo-del-grupo-1"}).usa_codigos_de_plantilla())
        self.assertFalse(acceso.Config(admin="administrador-1", grupos={"Grupo 1": "codigo-grupo-uno"}).usa_codigos_de_plantilla())
        self.assertIn("plantilla", " ".join(acceso.Config(admin="CAMBIAR-codigo-del-administrador").advertencias()))


class TestServicioDespliegue(BaseTemporal):
    def _lote(self, grupo="Grupo 1", nombre="Lote A"):
        img, _, _, nm = generar(11)
        return service.analizar_lote(grupo, nombre, [("s.png", _png(img))], nm, Parametros(recorte_inferior_px=60))

    def test_listar_lotes_por_grupo(self):
        self._lote("Grupo 1", "A")
        self._lote("Grupo 2", "B")
        self.assertEqual(len(service.listar_lotes()), 2)
        self.assertEqual([l["nombre"] for l in service.listar_lotes(grupo="Grupo 2")], ["B"])
        self.assertEqual(service.listar_lotes(grupo="Grupo 9"), [])

    def test_imagen_demasiado_grande_se_rechaza(self):
        img, _, _, _ = generar(12)
        with mock.patch.object(service, "MAX_MEGAPIXELES", 0.01):
            with self.assertRaisesRegex(ValueError, "megapíxeles"):
                service.analizar_lote("Grupo 1", "grande", [("g.png", _png(img))])
        self.assertEqual(service.listar_lotes(), [])        # no se guardó nada

    def test_exportaciones_neutralizan_formulas(self):
        """Un nombre de lote/grupo/archivo que empieza por «=» no debe ejecutarse como fórmula en Excel."""
        import openpyxl
        img, _, _, nm = generar(13)
        r = service.analizar_lote("=GRUPO()", "=HYPERLINK(\"http://x\")", [("@archivo.png", _png(img))], nm,
                                  Parametros(recorte_inferior_px=60))
        lid = r["lote_id"]
        filas = service.exportar_csv(lid).decode("utf-8-sig").splitlines()
        self.assertTrue(filas[1].startswith("'=GRUPO()"), filas[1][:40])
        self.assertIn("'@archivo.png", filas[1])
        wb = openpyxl.load_workbook(io.BytesIO(service.exportar_excel(lid)))
        for hoja in wb.worksheets:
            for fila in hoja.iter_rows():
                for celda in fila:
                    self.assertNotEqual(celda.data_type, "f", f"{hoja.title}!{celda.coordinate} es una fórmula")
        self.assertEqual(wb["Lote"]["B3"].value, "'=HYPERLINK(\"http://x\")")     # Nombre
        self.assertEqual(wb["Lote"]["B4"].value, "'=GRUPO()")                       # Grupo

    def test_los_numeros_negativos_no_se_alteran_al_exportar(self):
        import pandas as pd
        df = pd.DataFrame({"texto": ["ok", "-x", "+1"], "num": [-1.5, 2.0, -3.0]})
        limpio = service._sin_formulas(df)
        self.assertEqual(list(limpio["texto"]), ["ok", "'-x", "'+1"])
        self.assertEqual(list(limpio["num"]), [-1.5, 2.0, -3.0])

    def test_imagenes_de_ejemplo_son_validas(self):
        ejemplo = service.imagenes_ejemplo()
        self.assertEqual(len(ejemplo), 3)
        for nombre, contenido in ejemplo:
            self.assertRegex(nombre, r"^sintetica_\d+\.png$")          # sin máscaras ni referencias
            self.assertIsNotNone(cv2.imdecode(np.frombuffer(contenido, np.uint8), cv2.IMREAD_UNCHANGED))

    def test_uso_de_almacenamiento(self):
        self.assertEqual(service.uso_almacenamiento()["n_lotes"], 0)
        self._lote()
        u = service.uso_almacenamiento()
        self.assertEqual((u["n_lotes"], u["n_analisis"]), (1, 1))
        self.assertGreater(u["db_bytes"], 0)
        self.assertGreater(u["resultados_bytes"], 0)


class TestRespaldo(BaseTemporal):
    def _lote(self, nombre="Lote A"):
        img, _, _, nm = generar(11)
        return service.analizar_lote("Grupo 1", nombre, [("s.png", _png(img))], nm, Parametros(recorte_inferior_px=60))

    def test_respaldo_y_restauracion_recuperan_los_datos(self):
        r = self._lote()
        aid = r["analisis_ids"][0]
        zip_bytes = service.crear_respaldo()
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
            nombres = z.namelist()
        self.assertIn("bioscan.db", nombres)
        self.assertIn(f"resultados/lote_{r['lote_id']}/analisis_{aid}/5_segmentacion.png", nombres)

        service.borrar_lote(r["lote_id"])
        self.assertEqual(service.listar_lotes(), [])
        res = service.restaurar_respaldo(zip_bytes)
        self.assertEqual((res["lotes"], res["analisis"]), (1, 1))
        self.assertEqual(service.listar_lotes()[0]["nombre"], "Lote A")
        self.assertTrue(service.ruta_imagen(aid, "5_segmentacion").exists())
        self.assertEqual(len(service.particulas_df(aid)), service.obtener_analisis(aid)["n_particulas"])

    def test_restaurar_reemplaza_lo_que_habia(self):
        self._lote("Original")
        copia = service.crear_respaldo()
        self._lote("Posterior")
        self.assertEqual(len(service.listar_lotes()), 2)
        service.restaurar_respaldo(copia)
        self.assertEqual([l["nombre"] for l in service.listar_lotes()], ["Original"])

    def _zip(self, archivos: dict[str, bytes]) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for n, c in archivos.items():
                z.writestr(n, c)
        return buf.getvalue()

    def test_respaldos_invalidos_se_rechazan_sin_tocar_los_datos(self):
        self._lote()
        base_valida = service.crear_respaldo()
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE otra (x)")
        vacia = Path(self._tmp.name) / "otra.db"
        sqlite3.connect(str(vacia)).execute("CREATE TABLE otra (x)").connection.close()
        db_otra = vacia.read_bytes()
        db_bueno = zipfile.ZipFile(io.BytesIO(base_valida)).read("bioscan.db")

        casos = {
            "no es zip": b"esto no es un zip",
            "sin base": self._zip({"resultados/lote_1/analisis_1/1_original.png": b"x"}),
            "ruta fuera de la carpeta": self._zip({"bioscan.db": db_bueno, "../evil.txt": b"x"}),
            "ruta con ..": self._zip({"bioscan.db": db_bueno, "resultados/../../evil.png": b"x"}),
            "archivo ajeno": self._zip({"bioscan.db": db_bueno, "resultados/lote_1/analisis_1/script.py": b"x"}),
            "base corrupta": self._zip({"bioscan.db": b"basura que no es sqlite" * 50}),
            "esquema ajeno": self._zip({"bioscan.db": db_otra}),
        }
        for nombre, contenido in casos.items():
            with self.subTest(nombre):
                with self.assertRaises(ValueError):
                    service.restaurar_respaldo(contenido)
                self.assertEqual(len(service.listar_lotes()), 1)      # los datos siguen intactos
        self.assertFalse((Path(self._tmp.name) / "evil.txt").exists())


class TestApiClave(BaseTemporal):
    def _cliente(self):
        from fastapi.testclient import TestClient
        from bioscan.api import app
        return TestClient(app)

    def test_sin_clave_configurada_la_api_queda_abierta(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BIOSCAN_API_KEY", None)
            c = self._cliente()
            self.assertEqual(c.get("/lotes").status_code, 200)

    def test_con_clave_configurada_se_exige_la_cabecera(self):
        with mock.patch.dict(os.environ, {"BIOSCAN_API_KEY": "clave-de-prueba-123"}):
            c = self._cliente()
            self.assertEqual(c.get("/health").status_code, 200)               # /health siempre abierto
            self.assertEqual(c.get("/lotes").status_code, 401)
            self.assertEqual(c.get("/lotes", headers={"X-API-Key": "incorrecta"}).status_code, 401)
            self.assertEqual(c.get("/lotes", headers={"X-API-Key": "clave-de-prueba-123"}).status_code, 200)
            self.assertEqual(c.get("/indicadores").status_code, 401)
            self.assertEqual(c.delete("/lotes/1").status_code, 401)

    def test_clave_de_plantilla_deja_la_api_cerrada(self):
        with mock.patch.dict(os.environ, {"BIOSCAN_API_KEY": "CAMBIAR-clave-de-la-api"}):
            c = self._cliente()
            self.assertEqual(c.get("/health").status_code, 200)
            self.assertEqual(c.get("/lotes").status_code, 503)
            # ni siquiera enviando la clave de la plantilla se puede entrar
            self.assertEqual(c.get("/lotes", headers={"X-API-Key": "CAMBIAR-clave-de-la-api"}).status_code, 503)

    def test_health_informa_la_version(self):
        self.assertEqual(self._cliente().get("/health").json()["version"], __version__)


class TestDashboard(BaseTemporal):
    """Ejecuta app.py sin navegador (streamlit.testing)."""

    def _app(self):
        from streamlit.testing.v1 import AppTest
        return AppTest.from_file(str(RAIZ / "app.py"), default_timeout=90)

    def _sin_acceso_configurado(self):
        return mock.patch.dict(os.environ, {"BIOSCAN_CODIGO_ADMIN": "", "BIOSCAN_CODIGOS_GRUPOS": ""})

    def test_modo_abierto_procesa_las_imagenes_de_ejemplo(self):
        with self._sin_acceso_configurado():
            at = self._app().run()
            self.assertFalse(at.exception, at.exception)
            self.assertEqual(at.title[0].value, "Panel general")                # la app abre en el resumen
            self.assertEqual(list(at.sidebar.radio[0].options),
                             ["Panel general", "Procesar lote", "Historial", "Indicadores del piloto"])
            at.sidebar.radio[0].set_value("Procesar lote").run()
            self.assertEqual(at.title[0].value, "Procesar lote")
            at.checkbox[0].check()
            at.button[0].click().run()
            self.assertFalse(at.exception, at.exception)
            self.assertIn("lote_activo", at.session_state)
            lotes = service.listar_lotes()
            self.assertEqual((len(lotes), lotes[0]["n_imagenes"]), (1, 3))

    def test_sin_imagenes_avisa_y_no_guarda(self):
        with self._sin_acceso_configurado():
            at = self._app().run()
            at.sidebar.radio[0].set_value("Procesar lote").run()
            at.button[0].click().run()
            self.assertTrue(any("al menos una imagen" in w.value for w in at.warning))
            self.assertEqual(service.listar_lotes(), [])

    def test_con_codigos_pide_acceso_y_rechaza_uno_incorrecto(self):
        env = {"BIOSCAN_CODIGO_ADMIN": "administrador-1", "BIOSCAN_CODIGOS_GRUPOS": "Grupo A=codigo-grupo-a1"}
        env["BIOSCAN_RETARDO_FALLO_S"] = "0"
        with mock.patch.dict(os.environ, env):
            at = self._app().run()
            self.assertFalse(at.exception, at.exception)
            self.assertEqual(len(at.sidebar.radio), 0)                        # no se ve el menú sin entrar
            at.text_input[0].set_value("incorrecto")
            at.button[0].click().run()
            self.assertTrue(any("no válido" in e.value for e in at.error))
            self.assertNotIn("sesion", at.session_state)

    def test_con_codigos_de_plantilla_el_acceso_queda_bloqueado(self):
        env = {"BIOSCAN_CODIGO_ADMIN": "CAMBIAR-codigo-del-administrador", "BIOSCAN_CODIGOS_GRUPOS": "Grupo A=codigo-grupo-a1"}
        with mock.patch.dict(os.environ, env):
            at = self._app().run()
            self.assertFalse(at.exception, at.exception)
            self.assertTrue(any("plantilla" in e.value for e in at.error))
            self.assertEqual(len(at.text_input), 0)                           # no hay formulario: nadie puede entrar
            self.assertEqual(len(at.sidebar.radio), 0)

    def test_el_administrador_ve_las_advertencias_de_configuracion(self):
        env = {"BIOSCAN_CODIGO_ADMIN": "codigo-repetido-1", "BIOSCAN_CODIGOS_GRUPOS": "Grupo A=codigo-repetido-1"}
        with mock.patch.dict(os.environ, env):
            at = self._app().run()
            at.text_input[0].set_value("codigo-repetido-1")
            at.button[0].click().run()
            self.assertFalse(at.exception, at.exception)
            self.assertTrue(any("repetidos" in w.value for w in at.sidebar.warning))

    def test_un_grupo_solo_ve_lo_suyo_y_no_ve_indicadores_ni_administracion(self):
        img, _, _, nm = generar(13)
        service.analizar_lote("Grupo B", "ajeno", [("x.png", _png(img))], nm, Parametros(recorte_inferior_px=60))
        env = {"BIOSCAN_CODIGO_ADMIN": "administrador-1", "BIOSCAN_CODIGOS_GRUPOS": "Grupo A=codigo-grupo-a1;Grupo B=codigo-grupo-b1"}
        with mock.patch.dict(os.environ, env):
            at = self._app().run()
            at.text_input[0].set_value("codigo-grupo-a1")
            at.button[0].click().run()
            self.assertFalse(at.exception, at.exception)
            self.assertEqual(at.session_state["sesion"].grupo, "Grupo A")
            self.assertEqual(list(at.sidebar.radio[0].options), ["Panel general", "Procesar lote", "Historial"])

            at.sidebar.radio[0].set_value("Procesar lote").run()
            at.checkbox[0].check()
            at.button[0].click().run()                                         # procesa las imágenes de ejemplo
            self.assertEqual({l["grupo"] for l in service.listar_lotes(grupo="Grupo A")}, {"Grupo A"})
            self.assertEqual(len(service.listar_lotes()), 2)

            at.sidebar.radio[0].set_value("Historial").run()
            tabla = at.dataframe[0].value
            self.assertEqual(set(tabla["Grupo"]), {"Grupo A"})                  # el lote del Grupo B no aparece

    def test_el_administrador_ve_todo_y_la_pagina_de_administracion(self):
        img, _, _, nm = generar(14)
        service.analizar_lote("Grupo B", "ajeno", [("x.png", _png(img))], nm, Parametros(recorte_inferior_px=60))
        env = {"BIOSCAN_CODIGO_ADMIN": "administrador-1", "BIOSCAN_CODIGOS_GRUPOS": "Grupo A=codigo-grupo-a1"}
        with mock.patch.dict(os.environ, env):
            at = self._app().run()
            at.text_input[0].set_value("administrador-1")
            at.button[0].click().run()
            self.assertEqual(list(at.sidebar.radio[0].options),
                             ["Panel general", "Procesar lote", "Historial", "Indicadores del piloto", "Administración"])
            at.sidebar.radio[0].set_value("Historial").run()
            self.assertEqual(set(at.dataframe[0].value["Grupo"]), {"Grupo B"})
            at.sidebar.radio[0].set_value("Administración").run()
            self.assertFalse(at.exception, at.exception)
            self.assertEqual(at.title[0].value, "Administración")

    # ---- Panel general (resumen con datos reales) ----
    def test_panel_general_vacio_no_inventa_cifras(self):
        with self._sin_acceso_configurado():
            at = self._app().run()
            self.assertFalse(at.exception, at.exception)
            valores = {m.label: m.value for m in at.metric}
            self.assertEqual(valores["Lotes"], "0")
            self.assertEqual(valores["Imágenes analizadas"], "0")
            self.assertEqual(valores["Tiempo ahorrado"], "SIN DATOS")

    def test_panel_general_muestra_solo_los_datos_del_grupo(self):
        img, _, _, nm = generar(15)
        service.analizar_lote("Grupo B", "ajeno", [("x.png", _png(img))], nm, Parametros(recorte_inferior_px=60))
        env = {"BIOSCAN_CODIGO_ADMIN": "administrador-1", "BIOSCAN_CODIGOS_GRUPOS": "Grupo A=codigo-grupo-a1;Grupo B=codigo-grupo-b1"}
        with mock.patch.dict(os.environ, env):
            at = self._app().run()
            at.text_input[0].set_value("codigo-grupo-a1")
            at.button[0].click().run()
            self.assertFalse(at.exception, at.exception)
            self.assertEqual({m.label: m.value for m in at.metric}["Lotes"], "0")       # el lote del Grupo B no cuenta
            self.assertNotIn("ajeno", " ".join(m.value for m in at.markdown))

    def test_el_boton_del_panel_lleva_a_procesar_lote(self):
        with self._sin_acceso_configurado():
            at = self._app().run()
            at.button[0].click().run()
            self.assertEqual(at.session_state["pagina"], "Procesar lote")
            self.assertEqual(at.title[0].value, "Procesar lote")

    def test_el_histograma_conserva_el_orden_de_los_intervalos(self):
        import json
        img, _, _, nm = generar(16)
        service.analizar_lote("Grupo A", "h", [("x.png", _png(img))], nm, Parametros(recorte_inferior_px=60))
        with self._sin_acceso_configurado():
            at = self._app().run()
            at.sidebar.radio[0].set_value("Historial").run()
            self.assertFalse(at.exception, at.exception)
            graficos = at.get("vega_lite_chart")
            self.assertEqual(len(graficos), 1)
            spec = json.loads(graficos[0].proto.spec)
            self.assertIsNone(spec["encoding"]["x"]["sort"])          # sin esto Vega ordena "107.6" antes que "67.3"

    def test_salir_limpia_la_sesion_y_vuelve_al_acceso(self):
        env = {"BIOSCAN_CODIGO_ADMIN": "administrador-1", "BIOSCAN_CODIGOS_GRUPOS": "Grupo A=codigo-grupo-a1"}
        with mock.patch.dict(os.environ, env):
            at = self._app().run()
            at.text_input[0].set_value("codigo-grupo-a1")
            at.button[0].click().run()
            at.sidebar.radio[0].set_value("Historial").run()
            salir = [b for b in at.sidebar.button if b.label == "Salir"][0]
            salir.click().run()
            self.assertNotIn("sesion", at.session_state)
            self.assertNotIn("pagina", at.session_state)
            self.assertEqual(len(at.sidebar.radio), 0)


class TestResumenPanel(BaseTemporal):
    def _lote(self, grupo, semilla):
        img, _, _, nm = generar(semilla)
        return service.analizar_lote(grupo, f"lote {semilla}", [("a.png", _png(img))], nm, Parametros(recorte_inferior_px=60))

    def test_sin_datos(self):
        r = service.resumen_panel()
        self.assertEqual((r["n_lotes"], r["n_imagenes"], r["n_particulas"], r["recientes"]), (0, 0, 0, []))
        self.assertIsNone(r["ahorro_s"])

    def test_totales_y_filtro_por_grupo(self):
        a = self._lote("Grupo A", 31)
        self._lote("Grupo B", 32)
        todo = service.resumen_panel()
        solo_a = service.resumen_panel(grupo="Grupo A")
        self.assertEqual((todo["n_lotes"], todo["n_imagenes"]), (2, 2))
        self.assertEqual((solo_a["n_lotes"], solo_a["n_imagenes"]), (1, 1))
        self.assertEqual(solo_a["recientes"][0]["id"], a["lote_id"])
        self.assertEqual(todo["n_particulas"], sum(l["n_particulas"] for l in todo["recientes"]))
        self.assertGreater(todo["n_particulas"], solo_a["n_particulas"])
        self.assertEqual(todo["recientes"][0]["grupo"], "Grupo B")             # el más nuevo primero

    def test_ahorro_solo_con_los_dos_cronometros(self):
        a = self._lote("Grupo A", 33)
        b = self._lote("Grupo A", 34)
        service.fijar_tiempos(a["lote_id"], manual_s=3600)                      # solo uno de los dos
        self.assertIsNone(service.resumen_panel()["ahorro_s"])
        service.fijar_tiempos(a["lote_id"], bioscan_usuario_s=600)
        self.assertEqual(service.resumen_panel()["ahorro_s"], 3000)
        service.fijar_tiempos(b["lote_id"], manual_s=1200, bioscan_usuario_s=1500)  # puede ser negativo: no se maquilla
        r = service.resumen_panel()
        self.assertEqual((r["ahorro_s"], r["lotes_con_tiempos"]), (2700, 2))

    def test_validacion_se_cuenta_por_analisis(self):
        from tests.test_bioscan import _csv
        img, _, pts, nm = generar(35)
        r = service.analizar_lote("Grupo A", "v", [("a.png", _png(img))], nm, Parametros(recorte_inferior_px=60))
        self.assertEqual(service.resumen_panel()["recientes"][0]["n_validadas"], 0)
        service.validar_analisis(r["analisis_ids"][0], _csv(pts))
        self.assertEqual(service.resumen_panel()["recientes"][0]["n_validadas"], 1)


class TestUi(unittest.TestCase):
    def test_el_texto_del_usuario_se_escapa(self):
        from bioscan import ui
        malo = "<img src=x onerror=alert(1)>"
        self.assertNotIn("<img", ui.chip(malo))
        self.assertNotIn("<img", ui.tabla([malo], [[malo, 1]]))
        self.assertIn("&lt;img", ui.tabla(["c"], [[malo]]))
        self.assertNotIn("<img", ui.datos([(malo, malo)]))

    def test_el_html_de_confianza_no_se_escapa_dos_veces(self):
        from bioscan import ui
        t = ui.tabla(["Estado"], [[ui.chip("Completado", "ok")]])
        self.assertIn("<span class='bs-chip ok'>Completado</span>", t)
        self.assertNotIn("&lt;span", t)

    def test_tono_desconocido_cae_en_neutro(self):
        from bioscan import ui
        self.assertIn("neutro", ui.chip("x", "inventado"))

    def test_estado_de_validacion(self):
        from bioscan import ui
        self.assertIn("Sin validar", ui.estado_validacion(3, 0))
        self.assertIn("Validación parcial", ui.estado_validacion(3, 1))
        self.assertIn("Validado", ui.estado_validacion(3, 3))
        self.assertIn("Sin validar", ui.estado_validacion(0, 0))

    def test_barra_se_mantiene_entre_0_y_100(self):
        from bioscan import ui
        self.assertIn("width:100%", ui.barra(250))
        self.assertIn("width:0%", ui.barra(-5))

    def test_iniciales(self):
        from bioscan import ui
        self.assertEqual(ui.iniciales("Grupo 1"), "G1")


if __name__ == "__main__":
    unittest.main()
