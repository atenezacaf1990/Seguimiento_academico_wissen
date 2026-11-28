"""Carga el Balanced Scorecard institucional (dimensiones, atributos e indicadores).

Idempotente: puede ejecutarse en cada despliegue. Lee `data/muestras/BSC_Wissen.csv`
para las dimensiones/atributos y define los indicadores operativos de la Fase 1.
"""
import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.cargas.models import TipoCarga
from apps.core.models import Fuente, ParametroSistema, PeriodoAcademico
from apps.indicadores.models import Atributo, Dimension, Indicador

FUENTES = [
    ("EVA", "Entorno Virtual de Aprendizaje (Moodle)", Fuente.Tipo.ARCHIVO),
    ("SGA", "Sistema de Gestión Académica", Fuente.Tipo.API),
    ("TEAMS", "Microsoft Teams", Fuente.Tipo.API),
    ("ENCUESTA", "Encuestas de satisfacción", Fuente.Tipo.ENCUESTA),
]

ICONOS_DIMENSION = {
    1: "bi-people", 2: "bi-hdd-network", 3: "bi-diagram-3", 4: "bi-clipboard-data",
}

# codigo, atributo, slug, nombre, unidad, meta, alerta, sentido, fuente, calculable, metrica
INDICADORES = [
    ("1.1.1", "1.1", "asistencia-docente-sesiones", "Porcentaje de asistencia docente",
     "PORCENTAJE", 95, 85, "MAYOR", "TEAMS", False,
     "N° sesiones con check-in del docente / N° sesiones programadas × 100"),
    ("1.1.2", "1.1", "porcentaje-docentes-conectados",
     "Docentes con actividad reciente en el EVA", "PORCENTAJE", 95, 85, "MAYOR", "EVA", False,
     "(Docentes de la nómina − sin conexión > umbral) / nómina × 100 · requiere nómina SGA"),
    ("1.1.3", "1.1", "docentes-inactivos", "Docentes sin conexión (> umbral de días)",
     "CONTEO", 0, 10, "MENOR", "EVA", True,
     "N° de docentes cuyo último acceso al aula supera el umbral de días"),
    ("1.2.1", "1.2", "asistencia-estudiantes-sesiones", "Porcentaje de asistencia estudiantil",
     "PORCENTAJE", 80, 65, "MAYOR", "TEAMS", False,
     "N° estudiantes conectados ≥70% del tiempo / N° matriculados × 100"),
    ("1.2.2", "1.2", "porcentaje-estudiantes-conectados",
     "Estudiantes con actividad reciente en el EVA", "PORCENTAJE", 80, 65, "MAYOR", "EVA", False,
     "(Matriculados − sin conexión > umbral) / matriculados × 100 · requiere matrícula SGA"),
    ("1.2.3", "1.2", "estudiantes-inactivos", "Estudiantes sin conexión (> umbral de días)",
     "CONTEO", 0, 50, "MENOR", "EVA", True,
     "N° de estudiantes cuyo último acceso al aula supera el umbral de días"),
    ("1.2.4", "1.2", "riesgo-academico", "Estudiantes en riesgo académico",
     "CONTEO", 0, 50, "MENOR", "EVA", True,
     "N° de estudiantes con inactividad crítica (≥ 2 × umbral de días)"),
    ("1.3.1", "1.3", "claridad-contenidos", "Claridad de los contenidos publicados",
     "ESCALA", 4.2, 3.5, "MAYOR", "ENCUESTA", False,
     "Promedio Likert 1–5 de la pregunta de claridad en la encuesta de satisfacción"),
    ("1.4.1", "1.4", "retroalimentacion-tareas", "Tareas calificadas con retroalimentación",
     "PORCENTAJE", 90, 70, "MAYOR", "EVA", True,
     "N° tareas calificadas con comentario / N° tareas calificadas × 100"),
    ("1.4.2", "1.4", "tareas-calificadas", "Entregas calificadas por el docente",
     "PORCENTAJE", 95, 80, "MAYOR", "EVA", True,
     "N° entregas calificadas / N° entregas recibidas × 100"),
    ("1.4.3", "1.4", "actividades-pendientes-calificar", "Actividades pendientes de calificar",
     "CONTEO", 0, 100, "MENOR", "EVA", True,
     "N° de actividades con entregas sin calificar"),
    ("1.5.1", "1.5", "actividades-con-entregas", "Actividades con entregas de estudiantes",
     "PORCENTAJE", 85, 70, "MAYOR", "EVA", True,
     "N° actividades con al menos una entrega / N° actividades publicadas × 100"),
    ("1.6.1", "1.6", "participacion-colaborativa", "Participación en actividades colaborativas",
     "PORCENTAJE", 75, 60, "MAYOR", "EVA", False,
     "N° estudiantes que participan en foros/wikis/grupales / matriculados × 100"),
    ("1.7.1", "1.7", "actividades-autonomas", "Actividades autónomas completadas",
     "PORCENTAJE", 80, 65, "MAYOR", "EVA", False,
     "N° actividades autónomas completadas / N° asignadas × 100"),
    ("1.8.1", "1.8", "promedio-calificaciones", "Promedio de calificaciones registradas",
     "PROMEDIO", None, None, "MAYOR", "EVA", True,
     "Promedio de notas del EVA · sin normalizar: el reporte no envía la nota máxima"),
    ("1.8.2", "1.8", "rubrica-competencias", "Rúbrica de competencias transversales",
     "ESCALA", 4, 3.2, "MAYOR", "ENCUESTA", False,
     "Promedio de rúbrica (docente + autoevaluación del estudiante)"),
]

TIPOS_CARGA = [
    {
        "codigo": "retroalimentacion-tareas",
        "nombre": "EVA · Tareas calificadas con retroalimentación",
        "descripcion": "Reporte de tareas por curso con entregas, calificadas y comentarios.",
        "procesador": "retroalimentacion_tareas",
        "modelo_destino": "cargas.RegistroRetroalimentacion",
        "columnas": ["email", "carrera", "shortname_curso", "materia", "tarea",
                     "total_entregas", "total_calificadas", "total_con_retroalimentacion"],
        "opcionales": ["nombre", "apellido", "promedio_calificacion"],
        "indicadores": ["retroalimentacion-tareas", "tareas-calificadas",
                        "actividades-pendientes-calificar", "actividades-con-entregas",
                        "promedio-calificaciones"],
    },
    {
        "codigo": "inactividad-docentes",
        "nombre": "EVA · Docentes sin conexión más de 15 días",
        "descripcion": "Listado de docentes con último acceso al aula superior al umbral.",
        "procesador": "inactividad_docentes",
        "modelo_destino": "cargas.RegistroInactividadDocente",
        "columnas": ["email", "carrera", "curso", "dias_sin_conectarse"],
        "opcionales": ["firstname", "lastname", "nivel", "ultima_fecha_ingreso_curso"],
        "indicadores": ["docentes-inactivos", "porcentaje-docentes-conectados"],
    },
    {
        "codigo": "inactividad-estudiantes",
        "nombre": "EVA · Estudiantes sin conexión más de 15 días",
        "descripcion": "Listado de estudiantes con último acceso al aula superior al umbral.",
        "procesador": "inactividad_estudiantes",
        "modelo_destino": "cargas.RegistroInactividadEstudiante",
        "columnas": ["email", "carrera", "curso", "dias_sin_conectarse"],
        "opcionales": ["firstname", "lastname", "nivel", "ultima_fecha_ingreso_curso"],
        "indicadores": ["estudiantes-inactivos", "porcentaje-estudiantes-conectados",
                        "riesgo-academico"],
    },
    {
        "codigo": "uso-plataforma",
        "nombre": "EVA · Reporte de uso de la plataforma",
        "descripcion": "Recursos y actividades (tareas, foros, H5P, etc.) configurados por curso.",
        "procesador": "uso_plataforma",
        "modelo_destino": "cargas.RegistroUsoPlataforma",
        "columnas": ["course", "shortname", "fullname", "translated_name", "module_count"],
        "opcionales": ["teachernames"],
        "indicadores": [],
    },
]

PARAMETROS = [
    ("DIAS_SIN_CONEXION", "15", "Días sin acceso al EVA para considerar inactividad"),
    ("SLA_RETROALIMENTACION_DIAS", "5", "Días hábiles máximos para retroalimentar una tarea"),
    ("RIESGO_PROMEDIO_MINIMO", "7.0", "Promedio mínimo aceptable antes de alertar"),
]


class Command(BaseCommand):
    help = "Crea/actualiza dimensiones, atributos, indicadores, fuentes y tipos de carga."

    @transaction.atomic
    def handle(self, *args, **opciones):
        fuentes = {}
        for codigo, nombre, tipo in FUENTES:
            fuentes[codigo], _ = Fuente.objects.update_or_create(
                codigo=codigo, defaults={"nombre": nombre, "tipo": tipo},
            )

        periodo, _ = PeriodoAcademico.objects.get_or_create(
            codigo="2026-1", defaults={"nombre": "Período académico 2026 - 1", "activo": True},
        )
        if not PeriodoAcademico.objects.filter(activo=True).exists():
            periodo.activo = True
            periodo.save()

        for clave, valor, descripcion in PARAMETROS:
            ParametroSistema.objects.get_or_create(
                clave=clave, defaults={"valor": valor, "descripcion": descripcion},
            )

        dimensiones, atributos = self._cargar_estructura_bsc()

        for (codigo, cod_atributo, slug, nombre, unidad, meta, alerta, sentido, fuente,
             calculable, metrica) in INDICADORES:
            atributo = atributos.get(cod_atributo)
            if atributo is None:
                self.stderr.write(f"Atributo {cod_atributo} inexistente, se omite {codigo}")
                continue
            Indicador.objects.update_or_create(
                codigo=codigo,
                defaults={
                    "atributo": atributo, "slug": slug, "nombre": nombre, "unidad": unidad,
                    "meta": meta, "umbral_alerta": alerta, "sentido": sentido,
                    "fuente": fuentes.get(fuente), "calculable": calculable, "metrica": metrica,
                    "orden": int(codigo.replace(".", "")),
                },
            )

        for definicion in TIPOS_CARGA:
            tipo, _ = TipoCarga.objects.update_or_create(
                codigo=definicion["codigo"],
                defaults={
                    "nombre": definicion["nombre"],
                    "descripcion": definicion["descripcion"],
                    "fuente": fuentes["EVA"],
                    "columnas_requeridas": definicion["columnas"],
                    "columnas_opcionales": definicion["opcionales"],
                    "modelo_destino": definicion["modelo_destino"],
                    "procesador": definicion["procesador"],
                },
            )
            tipo.indicadores.set(Indicador.objects.filter(slug__in=definicion["indicadores"]))

        # El promedio aún convive con escalas /10, /20 y /100: se excluye de los KPI.
        Indicador.objects.filter(slug="promedio-calificaciones").update(visible_dashboard=False)

        self.stdout.write(self.style.SUCCESS(
            f"BSC listo: {len(dimensiones)} dimensiones, {len(atributos)} atributos, "
            f"{Indicador.objects.count()} indicadores, {TipoCarga.objects.count()} tipos de carga."
        ))

    def _cargar_estructura_bsc(self):
        """Lee el CSV del BSC; si no existe, crea al menos la Dimensión 1."""
        ruta = Path(settings.BASE_DIR) / "data" / "muestras" / "BSC_Wissen.csv"
        dimensiones, atributos = {}, {}
        filas = []
        if ruta.exists():
            for codificacion in ("utf-8-sig", "latin-1"):
                try:
                    with open(ruta, encoding=codificacion, newline="") as archivo:
                        filas = list(csv.DictReader(archivo, delimiter=";"))
                    break
                except (UnicodeDecodeError, csv.Error):
                    continue

        dimension_actual = None
        for fila in filas:
            texto_dimension = (fila.get("Dimensión") or fila.get("Dimensi�n") or "").strip()
            texto_atributo = (fila.get("Atributo") or "").strip()
            if texto_dimension and texto_dimension[0].isdigit():
                numero = int(texto_dimension.split(".")[0])
                nombre = texto_dimension.split(".", 1)[1].strip()
                dimension_actual, _ = Dimension.objects.update_or_create(
                    numero=numero,
                    defaults={"nombre": nombre,
                              "icono": ICONOS_DIMENSION.get(numero, "bi-speedometer2")},
                )
                dimensiones[numero] = dimension_actual
            if texto_atributo and dimension_actual and texto_atributo[0].isdigit():
                partes = texto_atributo.split(" ", 1)
                codigo = partes[0].strip()
                nombre = partes[1].strip() if len(partes) > 1 else codigo
                atributo, _ = Atributo.objects.update_or_create(
                    codigo=codigo,
                    defaults={"dimension": dimension_actual, "nombre": nombre,
                              "orden": int(codigo.split(".")[-1] or 0)},
                )
                atributos[codigo] = atributo

        if 1 not in dimensiones:
            dimension_actual, _ = Dimension.objects.update_or_create(
                numero=1, defaults={"nombre": "Docencia e interacción", "icono": "bi-people"},
            )
            dimensiones[1] = dimension_actual
            respaldo = {"1.1": "Asistencia profesores", "1.2": "Asistencia alumnos",
                        "1.3": "Claridad de los contenidos", "1.4": "Retroalimentación oportuna",
                        "1.5": "Fomento del aprendizaje", "1.6": "Colaboración",
                        "1.7": "Autonomía", "1.8": "Desarrollo de habilidades"}
            for codigo, nombre in respaldo.items():
                atributos[codigo], _ = Atributo.objects.update_or_create(
                    codigo=codigo,
                    defaults={"dimension": dimension_actual, "nombre": nombre,
                              "orden": int(codigo.split(".")[-1])},
                )
        return dimensiones, atributos
