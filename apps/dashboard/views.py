"""Vistas del dashboard. Los datos numéricos se obtienen vía API (fetch + Chart.js)."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404
from django.views.generic import TemplateView

from apps.cargas.models import CargaArchivo
from apps.carreras.models import Carrera
from apps.core.models import PeriodoAcademico
from apps.core.permisos import filtrar_por_carrera
from apps.cursos.models import Curso
from apps.docentes.models import Docente
from apps.estudiantes.models import Estudiante
from apps.indicadores.models import NivelAgregacion, ValorIndicador
from apps.indicadores.servicios import ultima_fecha_corte, valores_institucionales


class BaseDashboardView(LoginRequiredMixin, TemplateView):
    """Comparte filtros globales y catálogos para los selectores."""

    titulo = "Dashboard"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        usuario = self.request.user
        contexto["titulo"] = self.titulo
        periodo_vigente = PeriodoAcademico.vigente()
        filtro_periodo = self.request.GET.get("periodo") or (
            str(periodo_vigente.id) if periodo_vigente else ""
        )
        contexto["filtro_periodo"] = filtro_periodo
        contexto["fecha_corte"] = (self.request.GET.get("fecha_corte")
                                   or ultima_fecha_corte(periodo=filtro_periodo or None))
        fechas = ValorIndicador.objects.all()
        if filtro_periodo:
            fechas = fechas.filter(periodo_id=filtro_periodo)
        contexto["fechas_disponibles"] = (fechas.values_list("fecha_corte", flat=True)
                                          .distinct().order_by("-fecha_corte")[:24])
        contexto["carreras"] = filtrar_por_carrera(
            Carrera.objects.filter(activo=True), usuario, "id"
        ).order_by("nombre")
        contexto["periodos"] = PeriodoAcademico.objects.all()
        contexto["filtro_carrera"] = self.request.GET.get("carrera", "")
        contexto["filtro_curso"] = self.request.GET.get("curso", "")
        return contexto


class DashboardPrincipalView(BaseDashboardView):
    template_name = "dashboard/principal.html"
    titulo = "Dashboard ejecutivo · Dimensión 1: Docencia e interacción"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["ultima_carga"] = (CargaArchivo.objects.filter(vigente=True)
                                    .select_related("tipo_carga").order_by("-creado_en").first())
        contexto["cargas_recientes"] = (CargaArchivo.objects.select_related("tipo_carga")
                                        .order_by("-creado_en")[:5])
        return contexto


class DashboardCarreraView(BaseDashboardView):
    template_name = "dashboard/carrera.html"
    titulo = "Dashboard por carrera"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        carreras_visibles = contexto["carreras"]
        seleccionada = self.request.GET.get("carrera") or (
            carreras_visibles.first().id if carreras_visibles.exists() else None
        )
        contexto["carrera_seleccionada"] = seleccionada
        if seleccionada:
            contexto["carrera"] = get_object_or_404(Carrera, pk=seleccionada)
            contexto["cursos"] = Curso.objects.filter(carrera_id=seleccionada).order_by("materia")
            contexto["valores"] = valores_institucionales(
                fecha_corte=contexto["fecha_corte"], periodo=contexto["filtro_periodo"],
                carrera=seleccionada
            )
        return contexto


class DashboardCursoView(BaseDashboardView):
    template_name = "dashboard/curso.html"
    titulo = "Dashboard por curso"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        cursos = filtrar_por_carrera(Curso.objects.select_related("carrera"), self.request.user)
        if contexto["filtro_carrera"]:
            cursos = cursos.filter(carrera_id=contexto["filtro_carrera"])
        contexto["cursos"] = cursos.order_by("materia")
        seleccionado = self.request.GET.get("curso")
        if seleccionado:
            contexto["curso"] = get_object_or_404(Curso, pk=seleccionado)
            contexto["valores"] = valores_institucionales(
                fecha_corte=contexto["fecha_corte"], periodo=contexto["filtro_periodo"],
                curso=seleccionado
            )
            actividades = (contexto["curso"].registros_retroalimentacion
                          .filter(carga__vigente=True)
                          .select_related("actividad", "docente"))
            if contexto["filtro_periodo"]:
                actividades = actividades.filter(carga__periodo_id=contexto["filtro_periodo"])
            contexto["actividades"] = actividades.order_by("actividad__nombre")
        return contexto


class DashboardDocenteView(BaseDashboardView):
    template_name = "dashboard/docente.html"
    titulo = "Dashboard por docente"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        usuario = self.request.user
        docentes = Docente.objects.all()
        permitidas = usuario.carreras_permitidas_ids()
        if permitidas is not None:
            docentes = docentes.filter(
                asignaciones__curso__carrera_id__in=permitidas or [0]).distinct()
        contexto["docentes"] = docentes.order_by("apellidos")
        seleccionado = self.request.GET.get("docente") or (
            usuario.docente_vinculado_id if usuario.es_docente else None
        )
        if seleccionado:
            contexto["docente"] = get_object_or_404(Docente, pk=seleccionado)
            contexto["docente_seleccionado"] = int(seleccionado)
            contexto["valores"] = valores_institucionales(
                fecha_corte=contexto["fecha_corte"], periodo=contexto["filtro_periodo"],
                docente=seleccionado
            )
            detalle = (contexto["docente"].registros_retroalimentacion
                      .filter(carga__vigente=True)
                      .select_related("curso", "actividad"))
            if contexto["filtro_periodo"]:
                detalle = detalle.filter(carga__periodo_id=contexto["filtro_periodo"])
            contexto["detalle"] = detalle.order_by("curso__materia", "actividad__nombre")
        return contexto


class DashboardEstudianteView(BaseDashboardView):
    template_name = "dashboard/estudiante.html"
    titulo = "Seguimiento de estudiantes"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        estudiantes = Estudiante.objects.all()
        permitidas = self.request.user.carreras_permitidas_ids()
        if permitidas is not None:
            estudiantes = estudiantes.filter(
                matriculas__curso__carrera_id__in=permitidas or [0]).distinct()
        seleccionado = self.request.GET.get("estudiante")
        if seleccionado:
            estudiante = get_object_or_404(Estudiante, pk=seleccionado)
            contexto["estudiante"] = estudiante
            inactividad = (estudiante.registros_inactividad
                          .filter(carga__vigente=True)
                          .select_related("curso", "curso__carrera"))
            if contexto["filtro_periodo"]:
                inactividad = inactividad.filter(carga__periodo_id=contexto["filtro_periodo"])
            contexto["inactividad"] = inactividad.order_by("-dias_sin_conexion")
        contexto["total_estudiantes"] = estudiantes.count()
        return contexto


class DashboardRiesgoView(BaseDashboardView):
    """Priorización por días sin conexión al EVA; `ambito` = estudiantes | docentes."""

    template_name = "dashboard/riesgo.html"
    ambito = "estudiantes"

    def get_context_data(self, **kwargs):
        from apps.indicadores.riesgo import AMBITOS

        persona = AMBITOS[self.ambito]
        self.titulo = f"{persona['titulo']} · inactividad en el EVA"
        contexto = super().get_context_data(**kwargs)
        contexto["ambito"] = self.ambito
        contexto["persona"] = persona
        return contexto


class DashboardUsoPlataformaView(BaseDashboardView):
    template_name = "dashboard/uso_plataforma.html"
    titulo = "Uso de la plataforma"
