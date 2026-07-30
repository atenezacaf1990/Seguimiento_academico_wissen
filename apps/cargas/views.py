from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView, View

from apps.authentication.mixins import PuedeCargarDatosMixin
from apps.cargas.forms import CargaArchivoForm
from apps.cargas.lectores import detectar_formato
from apps.cargas.models import CargaArchivo
from apps.cargas.servicios import calcular_hash, procesar_carga


class CargaListView(LoginRequiredMixin, ListView):
    model = CargaArchivo
    template_name = "cargas/historico.html"
    context_object_name = "cargas"
    paginate_by = 50

    def get_queryset(self):
        return (super().get_queryset()
                .select_related("tipo_carga", "creado_por", "periodo")
                .order_by("-creado_en"))


class CargaCreateView(PuedeCargarDatosMixin, CreateView):
    model = CargaArchivo
    form_class = CargaArchivoForm
    template_name = "cargas/nueva.html"

    def form_valid(self, form):
        carga = form.save(commit=False)
        carga.creado_por = self.request.user
        carga.nombre_original = form.cleaned_data["archivo"].name
        carga.formato = detectar_formato(carga.nombre_original)
        carga.hash_archivo = calcular_hash(form.cleaned_data["archivo"].file)
        carga.save()
        procesar_carga(carga)
        if carga.estado == CargaArchivo.Estado.ERROR:
            messages.error(self.request, carga.mensaje)
        elif carga.estado == CargaArchivo.Estado.PROCESADO_PARCIAL:
            messages.warning(self.request, carga.mensaje)
        else:
            messages.success(self.request, carga.mensaje)
        return redirect("cargas:detalle", pk=carga.pk)


class CargaDetailView(LoginRequiredMixin, DetailView):
    model = CargaArchivo
    template_name = "cargas/detalle.html"
    context_object_name = "carga"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["errores"] = self.object.errores.all()[:500]
        return contexto


class CargaReprocesarView(PuedeCargarDatosMixin, View):
    def post(self, request, pk):
        carga = get_object_or_404(CargaArchivo, pk=pk)
        procesar_carga(carga)
        messages.info(request, f"Carga reprocesada: {carga.mensaje}")
        return redirect(reverse("cargas:detalle", args=[carga.pk]))
