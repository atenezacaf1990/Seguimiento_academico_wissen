from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views.generic import DetailView, ListView, View

from apps.authentication.mixins import PuedeCargarDatosMixin
from apps.indicadores.models import Dimension, EjecucionCalculo, Indicador
from apps.indicadores.servicios import recalcular_indicadores, serie_historica


class IndicadorListView(LoginRequiredMixin, ListView):
    model = Indicador
    template_name = "indicadores/lista.html"
    context_object_name = "indicadores"

    def get_queryset(self):
        return (super().get_queryset()
                .select_related("atributo__dimension", "fuente")
                .order_by("codigo"))

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["dimensiones"] = Dimension.objects.prefetch_related("atributos__indicadores")
        contexto["ejecuciones"] = EjecucionCalculo.objects.all()[:5]
        return contexto


class IndicadorDetailView(LoginRequiredMixin, DetailView):
    model = Indicador
    slug_field = "slug"
    slug_url_kwarg = "slug"
    template_name = "indicadores/detalle.html"
    context_object_name = "indicador"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["serie"] = serie_historica(self.object.slug)
        contexto["valores"] = (self.object.valores
                               .select_related("carrera", "curso", "docente")
                               .order_by("-fecha_corte")[:200])
        return contexto


class RecalcularView(PuedeCargarDatosMixin, View):
    def post(self, request):
        ejecucion = recalcular_indicadores(usuario=request.user)
        messages.success(
            request,
            f"Recálculo {ejecucion.estado}: {ejecucion.indicadores_procesados} indicadores, "
            f"{ejecucion.valores_generados} valores en {ejecucion.duracion_segundos}s.",
        )
        return redirect("indicadores:lista")
