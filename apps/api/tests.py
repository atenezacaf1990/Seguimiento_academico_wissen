"""Pruebas de la API de dashboards."""
import json
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.authentication.models import Rol, Usuario
from apps.cargas.models import CargaArchivo, TipoCarga
from apps.cargas.servicios import procesar_carga

FILAS = [{
    "firstname": "LUIS", "lastname": "TORRES", "email": "luis.torres@wissen.edu.ec",
    "carrera": "TECNOLOGIA SUPERIOR EN MARKETING [21]", "nivel": "2DO NIVEL [21-2]",
    "curso": "MARKETING", "ultima_fecha_ingreso_curso": "25/06/2026 06:40",
    "dias_sin_conectarse": "34 días",
}]


class ApiTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_bsc", verbosity=0)
        cls.usuario = Usuario.objects.create_user("api", password="x", rol=Rol.ADMINISTRADOR)
        tipo = TipoCarga.objects.get(codigo="inactividad-estudiantes")
        carga = CargaArchivo.objects.create(
            tipo_carga=tipo,
            archivo=SimpleUploadedFile("i.json", json.dumps(FILAS).encode(), "application/json"),
            formato=CargaArchivo.Formato.JSON, fecha_corte=date(2026, 7, 29),
        )
        procesar_carga(carga)

    def setUp(self):
        self.client.force_login(self.usuario)

    def test_kpis_devuelve_tarjetas(self):
        respuesta = self.client.get(reverse("api:kpis"))
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        slugs = [k["slug"] for k in datos["kpis"]]
        self.assertIn("estudiantes-inactivos", slugs)
        for tarjeta in datos["kpis"]:
            self.assertIn(tarjeta["semaforo"], {"exito", "advertencia", "peligro", "neutro"})

    def test_resumen_general(self):
        datos = self.client.get(reverse("api:resumen")).json()
        self.assertEqual(datos["estudiantes"], 1)
        self.assertEqual(datos["carreras"], 1)

    def test_tabla_inactividad(self):
        datos = self.client.get(
            reverse("api:tabla_inactividad", args=["estudiantes"])).json()
        self.assertEqual(len(datos["data"]), 1)
        self.assertEqual(datos["data"][0]["dias"], 34)

    def test_api_exige_autenticacion(self):
        self.client.logout()
        self.assertIn(self.client.get(reverse("api:kpis")).status_code, (401, 403))
