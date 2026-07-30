"""Pruebas de autenticación y de alcance de datos por rol."""
from django.test import TestCase
from django.urls import reverse

from apps.authentication.models import Rol, Usuario
from apps.carreras.models import Carrera


class AccesoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.carrera_a = Carrera.objects.create(codigo="A", nombre="Carrera A")
        cls.carrera_b = Carrera.objects.create(codigo="B", nombre="Carrera B")
        cls.admin = Usuario.objects.create_user("admin1", password="x", rol=Rol.ADMINISTRADOR)
        cls.coordinador = Usuario.objects.create_user("coord1", password="x",
                                                      rol=Rol.COORDINADOR)
        cls.coordinador.carreras.add(cls.carrera_a)
        cls.consulta = Usuario.objects.create_user("cons1", password="x", rol=Rol.CONSULTA)

    def test_dashboard_exige_autenticacion(self):
        respuesta = self.client.get(reverse("dashboard:principal"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("authentication:login"), respuesta.url)

    def test_alcance_institucional_del_administrador(self):
        self.assertIsNone(self.admin.carreras_permitidas_ids())

    def test_alcance_restringido_del_coordinador_con_carreras(self):
        self.assertEqual(self.coordinador.carreras_permitidas_ids(), [self.carrera_a.id])

    def test_consulta_no_puede_cargar_datos(self):
        self.assertFalse(self.consulta.puede_cargar_datos)
        self.client.force_login(self.consulta)
        respuesta = self.client.get(reverse("cargas:nueva"))
        self.assertEqual(respuesta.status_code, 403)

    def test_solo_administrador_gestiona_usuarios(self):
        self.client.force_login(self.coordinador)
        self.assertEqual(self.client.get(reverse("authentication:usuarios")).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("authentication:usuarios")).status_code, 200)
