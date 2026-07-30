"""Motor de cálculo de indicadores.

Cada indicador se implementa como una función registrada con
`@registrar_calculo("slug")`. La función recibe un `ContextoCalculo` y devuelve una
lista de `Resultado` (uno por nivel de agregación y entidad). El resto del sistema
—API, dashboards, exportaciones— consume `ValorIndicador` sin conocer los cálculos.

Agregar un indicador nuevo:
    1. Crear el registro `Indicador` (admin o fixture) con su slug.
    2. Escribir aquí la función con el mismo slug y `calculable=True`.
"""
from dataclasses import dataclass, field
from typing import Optional

from django.db.models import Avg, Count, F, Q, Sum

from apps.cargas.models import (RegistroInactividadDocente, RegistroInactividadEstudiante,
                                RegistroRetroalimentacion)
from apps.docentes.models import Docente
from apps.estudiantes.models import Estudiante
from apps.indicadores.models import NivelAgregacion

CALCULOS = {}


def registrar_calculo(slug):
    def decorador(funcion):
        CALCULOS[slug] = funcion
        return funcion
    return decorador


@dataclass
class ContextoCalculo:
    fecha_corte: object
    periodo: object = None
    umbral_dias: int = 15


@dataclass
class Resultado:
    nivel_agregacion: str
    valor: Optional[float] = None
    numerador: Optional[float] = None
    denominador: Optional[float] = None
    carrera_id: Optional[int] = None
    nivel_id: Optional[int] = None
    curso_id: Optional[int] = None
    docente_id: Optional[int] = None
    estudiante_id: Optional[int] = None
    detalle: dict = field(default_factory=dict)


def _porcentaje(numerador, denominador):
    if not denominador:
        return None
    return round(float(numerador or 0) * 100 / float(denominador), 2)


def _base_retro(contexto):
    return RegistroRetroalimentacion.objects.filter(
        fecha_corte=contexto.fecha_corte, carga__vigente=True,
    )


def _agrupar_ratio(consulta, campo_grupo, nivel, expr_num, expr_den, clave_id):
    """Agrupa por una FK y devuelve resultados porcentuales."""
    resultados = []
    filas = (consulta.values(campo_grupo)
             .annotate(num=Sum(expr_num), den=Sum(expr_den))
             .order_by())
    for fila in filas:
        resultados.append(Resultado(
            nivel_agregacion=nivel,
            valor=_porcentaje(fila["num"], fila["den"]),
            numerador=fila["num"], denominador=fila["den"],
            **{clave_id: fila[campo_grupo]},
        ))
    return resultados


def _ratio_multinivel(consulta, expr_num, expr_den):
    """Calcula el mismo ratio en institución, carrera, curso y docente."""
    totales = consulta.aggregate(num=Sum(expr_num), den=Sum(expr_den))
    resultados = [Resultado(
        nivel_agregacion=NivelAgregacion.INSTITUCION,
        valor=_porcentaje(totales["num"], totales["den"]),
        numerador=totales["num"], denominador=totales["den"],
    )]
    resultados += _agrupar_ratio(consulta, "curso__carrera", NivelAgregacion.CARRERA,
                                 expr_num, expr_den, "carrera_id")
    resultados += _agrupar_ratio(consulta, "curso", NivelAgregacion.CURSO,
                                 expr_num, expr_den, "curso_id")
    resultados += _agrupar_ratio(consulta, "docente", NivelAgregacion.DOCENTE,
                                 expr_num, expr_den, "docente_id")
    return resultados


# ---------------------------------------------------------------------------
# Atributo 1.1 · Asistencia / presencia docente (proxy EVA: conexión al aula)
# ---------------------------------------------------------------------------
@registrar_calculo("docentes-inactivos")
def calcular_docentes_inactivos(contexto):
    """Conteo de docentes sin conexión al EVA por más del umbral de días."""
    consulta = RegistroInactividadDocente.objects.filter(
        fecha_corte=contexto.fecha_corte, carga__vigente=True,
        dias_sin_conexion__gte=contexto.umbral_dias,
    )
    total = consulta.values("docente").distinct().count()
    resultados = [Resultado(
        nivel_agregacion=NivelAgregacion.INSTITUCION, valor=total, numerador=total,
        detalle={"umbral_dias": contexto.umbral_dias,
                 "docentes_registrados": Docente.objects.count()},
    )]
    for fila in (consulta.values("curso__carrera")
                 .annotate(n=Count("docente", distinct=True)).order_by()):
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CARRERA,
                                    valor=fila["n"], numerador=fila["n"],
                                    carrera_id=fila["curso__carrera"]))
    for fila in consulta.values("curso").annotate(n=Count("docente", distinct=True)).order_by():
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CURSO, valor=fila["n"],
                                    numerador=fila["n"], curso_id=fila["curso"]))
    return resultados


# ---------------------------------------------------------------------------
# Atributo 1.2 · Permanencia / conexión estudiantil
# ---------------------------------------------------------------------------
@registrar_calculo("estudiantes-inactivos")
def calcular_estudiantes_inactivos(contexto):
    consulta = RegistroInactividadEstudiante.objects.filter(
        fecha_corte=contexto.fecha_corte, carga__vigente=True,
        dias_sin_conexion__gte=contexto.umbral_dias,
    )
    total = consulta.values("estudiante").distinct().count()
    resultados = [Resultado(
        nivel_agregacion=NivelAgregacion.INSTITUCION, valor=total, numerador=total,
        detalle={"umbral_dias": contexto.umbral_dias,
                 "estudiantes_registrados": Estudiante.objects.count()},
    )]
    for fila in (consulta.values("curso__carrera")
                 .annotate(n=Count("estudiante", distinct=True)).order_by()):
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CARRERA, valor=fila["n"],
                                    numerador=fila["n"], carrera_id=fila["curso__carrera"]))
    for fila in (consulta.values("curso")
                 .annotate(n=Count("estudiante", distinct=True)).order_by()):
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CURSO, valor=fila["n"],
                                    numerador=fila["n"], curso_id=fila["curso"]))
    return resultados


@registrar_calculo("riesgo-academico")
def calcular_riesgo_academico(contexto):
    """Estudiantes en riesgo por inactividad crítica en el EVA (conteo).

    Se expresa como conteo porque el porcentaje exige el total de matriculados, dato
    que provendrá del SGA. Al integrarlo se añadirán calificaciones y asistencia al
    criterio sin modificar el consumo del indicador.
    """
    criterio = contexto.umbral_dias * 2
    consulta = RegistroInactividadEstudiante.objects.filter(
        fecha_corte=contexto.fecha_corte, carga__vigente=True,
        dias_sin_conexion__gte=criterio,
    )
    en_riesgo = consulta.values("estudiante").distinct().count()
    resultados = [Resultado(
        nivel_agregacion=NivelAgregacion.INSTITUCION, valor=en_riesgo, numerador=en_riesgo,
        detalle={"criterio": f">= {criterio} días sin conexión",
                 "estudiantes_registrados": Estudiante.objects.count()},
    )]
    for fila in (consulta.values("curso__carrera")
                 .annotate(n=Count("estudiante", distinct=True)).order_by()):
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CARRERA, valor=fila["n"],
                                    numerador=fila["n"], carrera_id=fila["curso__carrera"]))
    for fila in (consulta.values("curso")
                 .annotate(n=Count("estudiante", distinct=True)).order_by()):
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CURSO, valor=fila["n"],
                                    numerador=fila["n"], curso_id=fila["curso"]))
    return resultados


# ---------------------------------------------------------------------------
# Atributo 1.4 · Retroalimentación oportuna
# ---------------------------------------------------------------------------
@registrar_calculo("retroalimentacion-tareas")
def calcular_retroalimentacion(contexto):
    """% de tareas calificadas que incluyen comentario de retroalimentación."""
    consulta = _base_retro(contexto).filter(total_calificadas__gt=0)
    return _ratio_multinivel(consulta, "total_con_retroalimentacion", "total_calificadas")


@registrar_calculo("tareas-calificadas")
def calcular_tareas_calificadas(contexto):
    """% de entregas que ya fueron calificadas por el docente."""
    consulta = _base_retro(contexto).filter(total_entregas__gt=0)
    return _ratio_multinivel(consulta, "total_calificadas", "total_entregas")


@registrar_calculo("actividades-pendientes-calificar")
def calcular_pendientes_calificar(contexto):
    """Conteo de actividades con entregas sin calificar (bandeja de pendientes)."""
    consulta = _base_retro(contexto).filter(total_entregas__gt=F("total_calificadas"))
    total = consulta.count()
    resultados = [Resultado(nivel_agregacion=NivelAgregacion.INSTITUCION, valor=total,
                            numerador=total, denominador=_base_retro(contexto).count())]
    for fila in consulta.values("curso__carrera").annotate(n=Count("id")).order_by():
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CARRERA, valor=fila["n"],
                                    numerador=fila["n"], carrera_id=fila["curso__carrera"]))
    for fila in consulta.values("docente").annotate(n=Count("id")).order_by():
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.DOCENTE, valor=fila["n"],
                                    numerador=fila["n"], docente_id=fila["docente"]))
    return resultados


# ---------------------------------------------------------------------------
# Atributo 1.5 · Fomento del aprendizaje (cumplimiento de tareas)
# ---------------------------------------------------------------------------
@registrar_calculo("actividades-con-entregas")
def calcular_actividades_con_entregas(contexto):
    """% de actividades publicadas que registran al menos una entrega.

    Aproximación al indicador 1.5 mientras el SGA no provea matriculados por curso.
    """
    consulta = _base_retro(contexto)
    total = consulta.count()
    con_entregas = consulta.filter(total_entregas__gt=0).count()
    resultados = [Resultado(nivel_agregacion=NivelAgregacion.INSTITUCION,
                            valor=_porcentaje(con_entregas, total),
                            numerador=con_entregas, denominador=total)]
    por_carrera = (consulta.values("curso__carrera")
                   .annotate(total=Count("id"),
                             con=Count("id", filter=Q(total_entregas__gt=0)))
                   .order_by())
    for fila in por_carrera:
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CARRERA,
                                    valor=_porcentaje(fila["con"], fila["total"]),
                                    numerador=fila["con"], denominador=fila["total"],
                                    carrera_id=fila["curso__carrera"]))
    por_curso = (consulta.values("curso")
                 .annotate(total=Count("id"), con=Count("id", filter=Q(total_entregas__gt=0)))
                 .order_by())
    for fila in por_curso:
        resultados.append(Resultado(nivel_agregacion=NivelAgregacion.CURSO,
                                    valor=_porcentaje(fila["con"], fila["total"]),
                                    numerador=fila["con"], denominador=fila["total"],
                                    curso_id=fila["curso"]))
    return resultados


# ---------------------------------------------------------------------------
# Atributo 1.8 · Desarrollo de habilidades (rendimiento)
# ---------------------------------------------------------------------------
@registrar_calculo("promedio-calificaciones")
def calcular_promedio_calificaciones(contexto):
    """Promedio de las notas registradas en el EVA.

    Advertencia documentada: el reporte no incluye la nota máxima de cada actividad
    (`grademax`), por lo que conviven escalas /10, /20 y /100. El indicador queda
    fuera de las tarjetas KPI hasta que la fuente entregue la escala y se normalice.
    """
    consulta = _base_retro(contexto).filter(promedio_calificacion__isnull=False,
                                            total_calificadas__gt=0)
    agregado = consulta.aggregate(promedio=Avg("promedio_calificacion"), n=Count("id"))
    resultados = [Resultado(
        nivel_agregacion=NivelAgregacion.INSTITUCION,
        valor=round(float(agregado["promedio"]), 2) if agregado["promedio"] else None,
        denominador=agregado["n"],
    )]
    for campo, nivel, clave in (("curso__carrera", NivelAgregacion.CARRERA, "carrera_id"),
                                ("curso", NivelAgregacion.CURSO, "curso_id"),
                                ("docente", NivelAgregacion.DOCENTE, "docente_id")):
        for fila in (consulta.values(campo)
                     .annotate(promedio=Avg("promedio_calificacion"), n=Count("id")).order_by()):
            resultados.append(Resultado(
                nivel_agregacion=nivel,
                valor=round(float(fila["promedio"]), 2) if fila["promedio"] else None,
                denominador=fila["n"], **{clave: fila[campo]},
            ))
    return resultados
