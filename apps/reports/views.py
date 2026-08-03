"""Exportación de reportes: Excel (xlsxwriter vía pandas) y PDF (reportlab)."""
from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.views.generic import TemplateView, View

from apps.core.permisos import filtrar_valores
from apps.indicadores.models import NivelAgregacion, ValorIndicador
from apps.indicadores.servicios import ultima_fecha_corte

ENCABEZADOS = ["Código", "Indicador", "Nivel", "Entidad", "Valor", "Meta", "Estado",
               "Numerador", "Denominador", "Fecha corte"]


def _filas(request):
    fecha_corte = request.GET.get("fecha_corte") or ultima_fecha_corte()
    consulta = (ValorIndicador.objects
                .filter(fecha_corte=fecha_corte)
                .select_related("indicador", "carrera", "curso", "docente", "estudiante")
                .order_by("indicador__codigo", "nivel_agregacion"))
    if request.GET.get("nivel"):
        consulta = consulta.filter(nivel_agregacion=request.GET["nivel"])
    if request.GET.get("carrera"):
        consulta = consulta.filter(carrera_id=request.GET["carrera"])
    consulta = filtrar_valores(consulta, request.user)
    etiquetas = {"exito": "Cumple", "advertencia": "En riesgo", "peligro": "Crítico",
                 "neutro": "Sin meta"}
    filas = []
    for valor in consulta[:20000]:
        entidad = (valor.estudiante or valor.docente or valor.curso or valor.carrera
                   or "Institución")
        filas.append([
            valor.indicador.codigo, valor.indicador.nombre, valor.get_nivel_agregacion_display(),
            str(entidad), float(valor.valor) if valor.valor is not None else None,
            float(valor.meta_referencia) if valor.meta_referencia is not None else None,
            etiquetas.get(valor.semaforo, ""),
            float(valor.numerador) if valor.numerador is not None else None,
            float(valor.denominador) if valor.denominador is not None else None,
            valor.fecha_corte.strftime("%d/%m/%Y"),
        ])
    return fecha_corte, filas


class ReportesIndexView(LoginRequiredMixin, TemplateView):
    template_name = "reports/index.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["fecha_corte"] = ultima_fecha_corte()
        contexto["niveles"] = NivelAgregacion.choices
        return contexto


class ExportarExcelView(LoginRequiredMixin, View):
    def get(self, request):
        import pandas as pd
        from io import BytesIO

        fecha_corte, filas = _filas(request)
        marco = pd.DataFrame(filas, columns=ENCABEZADOS)
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine="xlsxwriter") as escritor:
            marco.to_excel(escritor, index=False, sheet_name="Indicadores")
            hoja = escritor.sheets["Indicadores"]
            hoja.freeze_panes(1, 0)
            for indice, columna in enumerate(ENCABEZADOS):
                ancho = max(12, min(45, int(marco[columna].astype(str).str.len().max() or 12) + 2))
                hoja.set_column(indice, indice, ancho)
        respuesta = HttpResponse(
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        nombre = f"indicadores_wissen_{fecha_corte or date.today()}.xlsx"
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta


class ExportarPDFView(LoginRequiredMixin, View):
    def get(self, request):
        from io import BytesIO

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import landscape, A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

        fecha_corte, filas = _filas(request)
        buffer = BytesIO()
        documento = SimpleDocTemplate(buffer, pagesize=landscape(A4),
                                      leftMargin=1 * cm, rightMargin=1 * cm,
                                      topMargin=1.2 * cm, bottomMargin=1 * cm)
        estilos = getSampleStyleSheet()
        elementos = [
            Paragraph("Instituto Superior Tecnológico Tecniempresarial WISSEN",
                      estilos["Title"]),
            Paragraph(f"Reporte de indicadores · Corte {fecha_corte}", estilos["Heading2"]),
            Spacer(1, 0.4 * cm),
        ]
        datos = [ENCABEZADOS[:7]] + [[("" if c is None else c) for c in fila[:7]]
                                     for fila in filas[:400]]
        tabla = Table(datos, repeatRows=1)
        tabla.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101010")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CFCBC7")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F3F2")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        elementos.append(tabla)
        if len(filas) > 400:
            elementos.append(Paragraph(
                f"Se muestran 400 de {len(filas)} registros. Use la exportación a Excel "
                "para el detalle completo.", estilos["Italic"]))
        documento.build(elementos)
        respuesta = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        nombre = f"indicadores_wissen_{fecha_corte or date.today()}.pdf"
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta
