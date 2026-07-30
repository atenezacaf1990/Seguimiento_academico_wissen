"""Pruebas de utilidades de normalización."""
from django.test import TestCase

from apps.core.utils import (codigo_desde_nombre, dividir_nombre_curso,
                             extraer_codigo_corchetes, parsear_entero, parsear_fecha)


class UtilidadesTest(TestCase):
    def test_extraer_codigo_corchetes(self):
        nombre, codigo = extraer_codigo_corchetes("TECNOLOGIA SUPERIOR EN ADMINISTRACION [21]")
        self.assertEqual(nombre, "TECNOLOGIA SUPERIOR EN ADMINISTRACION")
        self.assertEqual(codigo, "21")

    def test_codigo_distingue_carreras_con_mismo_corchete(self):
        """El corchete del EVA es el período: no debe colapsar carreras distintas."""
        uno = codigo_desde_nombre("TECNOLOGIA SUPERIOR EN ADMINISTRACION")
        dos = codigo_desde_nombre("TECNOLOGIA SUPERIOR EN ADMINISTRACION - DUAL")
        tres = codigo_desde_nombre("TECNOLOGIA SUPERIOR EN ADMINISTRACION DEPORTIVA")
        self.assertEqual(len({uno, dos, tres}), 3)

    def test_dividir_nombre_curso(self):
        partes = dividir_nombre_curso(
            "MARKETING - [MT-DUAL-AM-ADM-5020-1659] - [1659] - 2DO NIVEL - MATUTINA PESENCIAL"
        )
        self.assertEqual(partes["materia"], "MARKETING")
        self.assertEqual(partes["codigo"], "MT-DUAL-AM-ADM-5020-1659")
        self.assertEqual(partes["id_moodle"], "1659")
        self.assertEqual(partes["nivel"], "2DO NIVEL")
        self.assertEqual(partes["jornada"], "MATUTINA PESENCIAL")

    def test_parsear_entero_con_texto(self):
        self.assertEqual(parsear_entero("34 días"), 34)
        self.assertEqual(parsear_entero(""), 0)

    def test_parsear_fecha_formato_eva(self):
        fecha = parsear_fecha("25/06/2026 06:40")
        self.assertIsNotNone(fecha)
        self.assertEqual((fecha.day, fecha.month, fecha.year), (25, 6, 2026))
        self.assertIsNone(parsear_fecha(""))
