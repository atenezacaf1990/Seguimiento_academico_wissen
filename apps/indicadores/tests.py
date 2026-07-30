"""Pruebas del catálogo BSC y de la evaluación de semáforos."""
from django.core.management import call_command
from django.test import TestCase

from apps.indicadores.calculos import CALCULOS
from apps.indicadores.models import Dimension, Indicador


class SeedBscTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_bsc", verbosity=0)

    def test_estructura_creada(self):
        self.assertTrue(Dimension.objects.filter(numero=1).exists())
        self.assertGreaterEqual(Indicador.objects.count(), 16)

    def test_seed_es_idempotente(self):
        total = Indicador.objects.count()
        call_command("seed_bsc", verbosity=0)
        self.assertEqual(Indicador.objects.count(), total)

    def test_indicadores_calculables_tienen_funcion_registrada(self):
        for indicador in Indicador.objects.filter(calculable=True):
            self.assertIn(indicador.slug, CALCULOS,
                          f"El indicador {indicador.codigo} no tiene función de cálculo")

    def test_semaforo_mayor_es_mejor(self):
        indicador = Indicador.objects.get(slug="retroalimentacion-tareas")
        self.assertEqual(indicador.evaluar_semaforo(95), "exito")
        self.assertEqual(indicador.evaluar_semaforo(80), "advertencia")
        self.assertEqual(indicador.evaluar_semaforo(40), "peligro")
        self.assertEqual(indicador.evaluar_semaforo(None), "neutro")

    def test_semaforo_menor_es_mejor(self):
        indicador = Indicador.objects.get(slug="estudiantes-inactivos")
        self.assertEqual(indicador.evaluar_semaforo(0), "exito")
        self.assertEqual(indicador.evaluar_semaforo(30), "advertencia")
        self.assertEqual(indicador.evaluar_semaforo(200), "peligro")
