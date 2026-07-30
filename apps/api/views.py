"""API REST: catálogos, indicadores y endpoints agregados para los dashboards."""
from datetime import datetime

from django.db.models import Avg, Count, Sum
from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.api.serializers import (CargaArchivoSerializer, CarreraSerializer, CursoSerializer,
                                  DimensionSerializer, DocenteSerializer, EstudianteSerializer,
                                  IndicadorSerializer, ValorIndicadorSerializer)
from apps.cargas.models import (CargaArchivo, RegistroInactividadDocente,
                                RegistroInactividadEstudiante, RegistroRetroalimentacion)
from apps.carreras.models import Carrera
from apps.core.permisos import filtrar_por_carrera, filtrar_valores
from apps.cursos.models import Curso
from apps.docentes.models import Docente
from apps.estudiantes.models import Estudiante
from apps.indicadores.models import Dimension, Indicador, NivelAgregacion, ValorIndicador
from apps.indicadores.servicios import ranking, serie_historica, ultima_fecha_corte

# Orden de aparición de las tarjetas KPI del dashboard ejecutivo.
KPIS_DASHBOARD = [
    "retroalimentacion-tareas", "tareas-calificadas", "actividades-con-entregas",
    "actividades-pendientes-calificar", "estudiantes-inactivos", "riesgo-academico",
    "docentes-inactivos",
]


def _fecha(request):
    valor = request.GET.get("fecha_corte")
    if valor:
        try:
            return datetime.strptime(valor, "%Y-%m-%d").date()
        except ValueError:
            pass
    return ultima_fecha_corte()


# --- Catálogos -------------------------------------------------------------
class CarreraViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CarreraSerializer
    filterset_fields = ["modalidad", "activo"]
    search_fields = ["nombre", "codigo"]

    def get_queryset(self):
        return filtrar_por_carrera(Carrera.objects.all(), self.request.user, "id")


class CursoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CursoSerializer
    filterset_fields = ["carrera", "nivel", "jornada", "activo"]
    search_fields = ["materia", "codigo", "nombre"]

    def get_queryset(self):
        return filtrar_por_carrera(
            Curso.objects.select_related("carrera", "nivel"), self.request.user
        )


class DocenteViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DocenteSerializer
    search_fields = ["nombres", "apellidos", "email"]

    def get_queryset(self):
        consulta = Docente.objects.all()
        permitidas = self.request.user.carreras_permitidas_ids()
        if permitidas is not None:
            consulta = consulta.filter(asignaciones__curso__carrera_id__in=permitidas).distinct()
        return consulta


class EstudianteViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EstudianteSerializer
    search_fields = ["nombres", "apellidos", "email"]

    def get_queryset(self):
        consulta = Estudiante.objects.all()
        permitidas = self.request.user.carreras_permitidas_ids()
        if permitidas is not None:
            consulta = consulta.filter(matriculas__curso__carrera_id__in=permitidas).distinct()
        return consulta


class DimensionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DimensionSerializer
    queryset = Dimension.objects.prefetch_related("atributos__indicadores")


class IndicadorViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = IndicadorSerializer
    queryset = Indicador.objects.select_related("atributo__dimension", "fuente")
    filterset_fields = ["atributo", "atributo__dimension", "unidad", "calculable", "activo"]
    search_fields = ["codigo", "nombre", "slug"]


class ValorIndicadorViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ValorIndicadorSerializer
    filterset_fields = ["indicador", "indicador__slug", "nivel_agregacion", "fecha_corte",
                        "carrera", "curso", "docente"]

    def get_queryset(self):
        consulta = (ValorIndicador.objects
                    .select_related("indicador", "carrera", "curso", "docente", "estudiante"))
        return filtrar_valores(consulta, self.request.user)


class CargaArchivoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CargaArchivoSerializer
    queryset = CargaArchivo.objects.select_related("tipo_carga", "creado_por")
    filterset_fields = ["tipo_carga", "estado", "fecha_corte", "vigente"]


# --- Endpoints agregados para dashboards -----------------------------------
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def kpis(request):
    """Tarjetas KPI del dashboard, respetando el alcance del rol y los filtros."""
    fecha_corte = _fecha(request)
    if fecha_corte is None:
        return Response({"fecha_corte": None, "kpis": []})

    carrera_id = request.GET.get("carrera")
    curso_id = request.GET.get("curso")
    docente_id = request.GET.get("docente")

    consulta = ValorIndicador.objects.filter(
        fecha_corte=fecha_corte, indicador__slug__in=KPIS_DASHBOARD,
        indicador__visible_dashboard=True,
    ).select_related("indicador")
    if docente_id:
        consulta = consulta.filter(nivel_agregacion=NivelAgregacion.DOCENTE, docente_id=docente_id)
    elif curso_id:
        consulta = consulta.filter(nivel_agregacion=NivelAgregacion.CURSO, curso_id=curso_id)
    elif carrera_id:
        consulta = consulta.filter(nivel_agregacion=NivelAgregacion.CARRERA,
                                   carrera_id=carrera_id)
    else:
        permitidas = request.user.carreras_permitidas_ids()
        if permitidas is None:
            consulta = consulta.filter(nivel_agregacion=NivelAgregacion.INSTITUCION)
        else:
            consulta = consulta.filter(nivel_agregacion=NivelAgregacion.CARRERA,
                                       carrera_id__in=permitidas or [0])

    agrupados = {}
    for valor in consulta:
        agrupados.setdefault(valor.indicador.slug, []).append(valor)

    tarjetas = []
    for slug in KPIS_DASHBOARD:
        valores = agrupados.get(slug, [])
        if not valores:
            continue
        indicador = valores[0].indicador
        numeros = [float(v.valor) for v in valores if v.valor is not None]
        if not numeros:
            continue
        if indicador.unidad == Indicador.Unidad.CONTEO:
            consolidado = sum(numeros)
        elif len(numeros) == 1:
            consolidado = numeros[0]
        else:
            numerador = sum(float(v.numerador or 0) for v in valores)
            denominador = sum(float(v.denominador or 0) for v in valores)
            consolidado = (round(numerador * 100 / denominador, 2) if denominador
                           else round(sum(numeros) / len(numeros), 2))
        tarjetas.append({
            "slug": slug, "codigo": indicador.codigo, "nombre": indicador.nombre,
            "unidad": indicador.unidad, "valor": round(consolidado, 2),
            "meta": float(indicador.meta) if indicador.meta is not None else None,
            "sentido": indicador.sentido,
            "semaforo": indicador.evaluar_semaforo(consolidado),
            "numerador": sum(float(v.numerador or 0) for v in valores) or None,
            "denominador": sum(float(v.denominador or 0) for v in valores) or None,
        })
    return Response({"fecha_corte": fecha_corte, "kpis": tarjetas})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def resumen_general(request):
    """Totales de catálogo para las tarjetas de contexto."""
    permitidas = request.user.carreras_permitidas_ids()
    cursos = filtrar_por_carrera(Curso.objects.all(), request.user)
    estudiantes = Estudiante.objects.all()
    docentes = Docente.objects.all()
    if permitidas is not None:
        estudiantes = estudiantes.filter(
            matriculas__curso__carrera_id__in=permitidas or [0]).distinct()
        docentes = docentes.filter(
            asignaciones__curso__carrera_id__in=permitidas or [0]).distinct()
    return Response({
        "carreras": filtrar_por_carrera(Carrera.objects.all(), request.user, "id").count(),
        "cursos": cursos.count(),
        "docentes": docentes.count(),
        "estudiantes": estudiantes.count(),
        "actividades": RegistroRetroalimentacion.objects.filter(carga__vigente=True).count(),
        "ultima_carga": (CargaArchivo.objects.filter(vigente=True)
                         .order_by("-creado_en").values("fecha_corte", "creado_en").first()),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def serie(request, slug):
    nivel = request.GET.get("nivel", NivelAgregacion.INSTITUCION)
    carrera_id = request.GET.get("carrera")
    return Response(serie_historica(slug, nivel=nivel, carrera=carrera_id))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def ranking_indicador(request, slug):
    nivel = request.GET.get("nivel", NivelAgregacion.CARRERA)
    limite = int(request.GET.get("limite", 10))
    ascendente = request.GET.get("orden", "desc") == "asc"
    return Response(ranking(slug, nivel=nivel, fecha_corte=_fecha(request), limite=limite,
                            ascendente=ascendente,
                            carreras_ids=request.user.carreras_permitidas_ids()))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def distribucion_inactividad(request):
    """Histograma de días sin conexión (para el gráfico de barras / heatmap)."""
    fecha_corte = _fecha(request)
    rangos = [(15, 21, "15-21 días"), (22, 30, "22-30 días"), (31, 60, "31-60 días"),
              (61, 90, "61-90 días"), (91, 9999, "> 90 días")]
    salida = {"etiquetas": [], "estudiantes": [], "docentes": []}
    base_est = RegistroInactividadEstudiante.objects.filter(fecha_corte=fecha_corte,
                                                            carga__vigente=True)
    base_doc = RegistroInactividadDocente.objects.filter(fecha_corte=fecha_corte,
                                                         carga__vigente=True)
    permitidas = request.user.carreras_permitidas_ids()
    if permitidas is not None:
        base_est = base_est.filter(curso__carrera_id__in=permitidas or [0])
        base_doc = base_doc.filter(curso__carrera_id__in=permitidas or [0])
    for minimo, maximo, etiqueta in rangos:
        salida["etiquetas"].append(etiqueta)
        salida["estudiantes"].append(
            base_est.filter(dias_sin_conexion__gte=minimo, dias_sin_conexion__lte=maximo)
            .values("estudiante").distinct().count())
        salida["docentes"].append(
            base_doc.filter(dias_sin_conexion__gte=minimo, dias_sin_conexion__lte=maximo)
            .values("docente").distinct().count())
    return Response(salida)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tabla_retroalimentacion(request):
    """Detalle por curso para DataTables (búsqueda, orden y exportación en cliente)."""
    fecha_corte = _fecha(request)
    consulta = (RegistroRetroalimentacion.objects
                .filter(fecha_corte=fecha_corte, carga__vigente=True)
                .values("curso__id", "curso__materia", "curso__carrera__nombre",
                        "curso__nivel__nombre", "docente__nombres", "docente__apellidos")
                .annotate(actividades=Count("id"), entregas=Sum("total_entregas"),
                          calificadas=Sum("total_calificadas"),
                          con_retro=Sum("total_con_retroalimentacion"),
                          promedio=Avg("promedio_calificacion"))
                .order_by("curso__carrera__nombre", "curso__materia"))
    permitidas = request.user.carreras_permitidas_ids()
    if permitidas is not None:
        consulta = consulta.filter(curso__carrera_id__in=permitidas or [0])
    datos = []
    for fila in consulta:
        calificadas = fila["calificadas"] or 0
        entregas = fila["entregas"] or 0
        datos.append({
            "curso_id": fila["curso__id"],
            "carrera": fila["curso__carrera__nombre"],
            "nivel": fila["curso__nivel__nombre"] or "",
            "curso": fila["curso__materia"],
            "docente": f"{fila['docente__nombres']} {fila['docente__apellidos']}".strip(),
            "actividades": fila["actividades"],
            "entregas": entregas,
            "calificadas": calificadas,
            "con_retroalimentacion": fila["con_retro"] or 0,
            "porcentaje_retroalimentacion": round((fila["con_retro"] or 0) * 100 / calificadas, 2)
            if calificadas else None,
            "porcentaje_calificadas": round(calificadas * 100 / entregas, 2) if entregas else None,
            "promedio": round(float(fila["promedio"]), 2) if fila["promedio"] else None,
        })
    return Response({"fecha_corte": fecha_corte, "data": datos})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tabla_inactividad(request, ambito):
    """ambito = 'estudiantes' | 'docentes'."""
    fecha_corte = _fecha(request)
    if ambito == "docentes":
        consulta = (RegistroInactividadDocente.objects
                    .filter(fecha_corte=fecha_corte, carga__vigente=True)
                    .select_related("docente", "curso", "curso__carrera", "curso__nivel"))
    else:
        consulta = (RegistroInactividadEstudiante.objects
                    .filter(fecha_corte=fecha_corte, carga__vigente=True)
                    .select_related("estudiante", "curso", "curso__carrera", "curso__nivel"))
    permitidas = request.user.carreras_permitidas_ids()
    if permitidas is not None:
        consulta = consulta.filter(curso__carrera_id__in=permitidas or [0])
    if request.GET.get("carrera"):
        consulta = consulta.filter(curso__carrera_id=request.GET["carrera"])
    datos = []
    for registro in consulta.order_by("-dias_sin_conexion")[:5000]:
        persona = getattr(registro, "docente", None) or registro.estudiante
        datos.append({
            "id": persona.pk,
            "nombre": persona.nombre_completo,
            "email": persona.email,
            "carrera": registro.curso.carrera.nombre,
            "nivel": registro.curso.nivel.nombre if registro.curso.nivel else "",
            "curso": registro.curso.materia,
            "ultimo_acceso": (registro.ultimo_acceso.strftime("%d/%m/%Y %H:%M")
                              if registro.ultimo_acceso else ""),
            "dias": registro.dias_sin_conexion,
        })
    return Response({"fecha_corte": fecha_corte, "data": datos})
