"""Pruebas del motor de cargas: validación, procesamiento e histórico."""
import json
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase

from apps.cargas.models import CargaArchivo, RegistroRetroalimentacion, TipoCarga
from apps.cargas.servicios import procesar_carga
from apps.carreras.models import Carrera
from apps.cursos.models import Curso
from apps.indicadores.models import Indicador, NivelAgregacion, ValorIndicador

FILAS = [
    {"nombre": "ANA", "apellido": "PEREZ", "email": "ana.perez@wissen.edu.ec",
     "carrera": "TECNOLOGIA SUPERIOR EN MARKETING [21]",
     "shortname_curso": "MARKETING - [MK-1] - [111] - 2DO NIVEL - MATUTINA",
     "materia": "MARKETING", "tarea": "Actividad 1.1", "total_entregas": "10",
     "total_calificadas": "10", "promedio_calificacion": "8.5",
     "total_con_retroalimentacion": "9"},
    {"nombre": "ANA", "apellido": "PEREZ", "email": "ana.perez@wissen.edu.ec",
     "carrera": "TECNOLOGIA SUPERIOR EN MARKETING [21]",
     "shortname_curso": "MARKETING - [MK-1] - [111] - 2DO NIVEL - MATUTINA",
     "materia": "MARKETING", "tarea": "Actividad 1.2", "total_entregas": "10",
     "total_calificadas": "5", "promedio_calificacion": "7",
     "total_con_retroalimentacion": "1"},
]


def archivo_json(filas, nombre="reporte.json"):
    contenido = json.dumps(filas, ensure_ascii=False).encode("utf-8")
    return SimpleUploadedFile(nombre, contenido, content_type="application/json")


class CargaTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_bsc", verbosity=0)

    def _crear_carga(self, filas, codigo="retroalimentacion-tareas", fecha=None):
        tipo = TipoCarga.objects.get(codigo=codigo)
        carga = CargaArchivo.objects.create(
            tipo_carga=tipo, archivo=archivo_json(filas), nombre_original="reporte.json",
            formato=CargaArchivo.Formato.JSON, fecha_corte=fecha or date(2026, 7, 29),
        )
        return procesar_carga(carga)

    def test_carga_valida_crea_catalogos_y_registros(self):
        carga = self._crear_carga(FILAS)
        self.assertEqual(carga.estado, CargaArchivo.Estado.PROCESADO)
        self.assertEqual(carga.registros_ok, 2)
        self.assertEqual(carga.registros_error, 0)
        self.assertEqual(Carrera.objects.count(), 1)
        self.assertEqual(Curso.objects.count(), 1)
        self.assertEqual(RegistroRetroalimentacion.objects.count(), 2)

    def test_columnas_faltantes_generan_error_sin_guardar(self):
        carga = self._crear_carga([{"email": "x@y.ec"}])
        self.assertEqual(carga.estado, CargaArchivo.Estado.ERROR)
        self.assertIn("Faltan columnas obligatorias", carga.mensaje)
        self.assertEqual(RegistroRetroalimentacion.objects.count(), 0)
        self.assertTrue(carga.errores.exists())

    def test_fila_invalida_se_reporta_y_no_detiene_la_carga(self):
        filas = FILAS + [dict(FILAS[0], email="")]
        carga = self._crear_carga(filas)
        self.assertEqual(carga.estado, CargaArchivo.Estado.PROCESADO_PARCIAL)
        self.assertEqual(carga.registros_ok, 2)
        self.assertEqual(carga.registros_error, 1)
        self.assertEqual(carga.errores.count(), 1)

    def test_reemplazo_historiza_la_carga_anterior(self):
        primera = self._crear_carga(FILAS)
        segunda = self._crear_carga(FILAS)
        primera.refresh_from_db()
        self.assertFalse(primera.vigente)
        self.assertTrue(segunda.vigente)

    def test_calculo_de_indicadores_tras_la_carga(self):
        self._crear_carga(FILAS)
        indicador = Indicador.objects.get(slug="retroalimentacion-tareas")
        valor = ValorIndicador.objects.get(indicador=indicador,
                                           nivel_agregacion=NivelAgregacion.INSTITUCION)
        # 9 + 1 comentarios sobre 10 + 5 calificadas = 66.67 %
        self.assertAlmostEqual(float(valor.valor), 66.67, places=2)
        self.assertEqual(valor.semaforo, "peligro")

    def test_indicador_conteo_pendientes(self):
        self._crear_carga(FILAS)
        valor = ValorIndicador.objects.get(indicador__slug="actividades-pendientes-calificar",
                                           nivel_agregacion=NivelAgregacion.INSTITUCION)
        self.assertEqual(float(valor.valor), 1)  # solo la Actividad 1.2 tiene pendientes
