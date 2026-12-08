"""Pruebas del dashboard Flask: rutas y lectura del CSV de almacenamiento."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))
import app as dashboard  # noqa: E402

ENCABEZADO = "Fecha,Archivos,BibliotecaGB,DiscoUsadoGB,DiscoLibreGB,Estado\n"


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.cliente = dashboard.app.test_client()
        self.tmp = tempfile.TemporaryDirectory()
        self.csv = Path(self.tmp.name) / "almacenamiento.csv"
        parche = mock.patch.object(dashboard, "RUTA_CSV", self.csv)
        parche.start()
        self.addCleanup(parche.stop)
        self.addCleanup(self.tmp.cleanup)

    def escribir(self, filas, codificacion="utf-8"):
        self.csv.write_text(ENCABEZADO + "".join(filas), encoding=codificacion)

    def test_pagina_principal(self):
        respuesta = self.cliente.get("/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(b"<html", respuesta.data.lower())

    def test_sin_csv_no_hay_datos(self):
        datos = self.cliente.get("/api/almacenamiento").get_json()
        self.assertEqual(datos, {"disponible": False, "historial": []})

    def test_csv_vacio_no_hay_datos(self):
        self.escribir([])
        datos = self.cliente.get("/api/almacenamiento").get_json()
        self.assertFalse(datos["disponible"])

    def test_lee_decimales_con_coma_y_devuelve_la_ultima_medicion(self):
        self.escribir([
            '2026-01-01 08:00,120,"10,5","200,25","731,75",OK\n',
            '2026-01-02 08:00,130,"11,0","201,00","731,00",Advertencia\n',
        ])
        datos = self.cliente.get("/api/almacenamiento").get_json()
        self.assertTrue(datos["disponible"])
        self.assertEqual(len(datos["historial"]), 2)
        self.assertEqual(datos["historial"][0]["biblioteca"], 10.5)
        self.assertEqual(datos["historial"][0]["usado"], 200.25)
        self.assertEqual(datos["actual"]["archivos"], 130)
        self.assertEqual(datos["actual"]["estado"], "Advertencia")

    def test_omite_filas_invalidas(self):
        self.escribir([
            "2026-01-01 08:00,abc,1,2,3,OK\n",
            "2026-01-02 08:00,5,1.5,2,3,OK\n",
            "2026-01-03 08:00,6\n",
        ])
        datos = self.cliente.get("/api/almacenamiento").get_json()
        self.assertEqual(len(datos["historial"]), 1)
        self.assertEqual(datos["actual"]["archivos"], 5)

    def test_acepta_csv_con_bom_de_powershell(self):
        self.escribir(["2026-01-01 08:00,1,1,1,1,OK\n"], codificacion="utf-8-sig")
        datos = self.cliente.get("/api/almacenamiento").get_json()
        self.assertTrue(datos["disponible"])


if __name__ == "__main__":
    unittest.main()
