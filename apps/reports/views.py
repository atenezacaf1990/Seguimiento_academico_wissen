"""Exportación de reportes: Excel (xlsxwriter vía pandas) y PDF (reportlab)."""
from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, HttpResponse
from django.views.generic import TemplateView, View

from apps.core.permisos import filtrar_valores
from apps.indicadores.models import NivelAgregacion, ValorIndicador
from apps.indicadores.servicios import ultima_fecha_corte

ENCABEZADOS = ["Código", "Indicador", "Nivel", "Entidad", "Valor", "Meta", "Estado",
               "Numerador", "Denominador", "Fecha corte"]


def _filas(request):
    periodo_id = request.GET.get("periodo")
    fecha_corte = request.GET.get("fecha_corte") or ultima_fecha_corte(periodo=periodo_id)
    consulta = (ValorIndicador.objects
                .filter(fecha_corte=fecha_corte)
                .select_related("indicador", "carrera", "curso", "docente", "estudiante")
                .order_by("indicador__codigo", "nivel_agregacion"))
    if periodo_id:
        consulta = consulta.filter(periodo_id=periodo_id)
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


class ExportarRiesgoExcelView(LoginRequiredMixin, View):
    """Estudiantes o docentes priorizados por inactividad en el EVA (respeta los filtros)."""

    COLORES = {"CRITICO": "#F8D7D7", "ALTO": "#FCE3D2", "MODERADO": "#FFF4CC"}

    ARCHIVOS = {"estudiantes": "riesgo_desercion", "docentes": "docentes_sin_conexion"}

    def get(self, request, ambito="estudiantes"):
        from io import BytesIO

        import xlsxwriter
        from django.conf import settings
        from django.utils import timezone

        from apps.carreras.models import Carrera
        from apps.core.models import PeriodoAcademico
        from apps.indicadores import riesgo

        if ambito not in riesgo.AMBITOS:
            raise Http404
        persona = riesgo.AMBITOS[ambito]
        fecha_corte, umbral, filas = riesgo.desde_request(request, ambito)
        periodo = (PeriodoAcademico.objects.filter(pk=request.GET.get("periodo")).first()
                   if request.GET.get("periodo") else PeriodoAcademico.vigente())
        carrera = (Carrera.objects.filter(pk=request.GET["carrera"]).first()
                   if request.GET.get("carrera") else None)
        nivel = riesgo.NIVELES.get(request.GET.get("nivel"), {}).get("etiqueta")
        incluidas = riesgo.carreras_incluidas_desde_request(request)
        texto_incluidas = ("Todas" if incluidas is None else
                           ", ".join(Carrera.objects.filter(pk__in=incluidas)
                                     .order_by("nombre").values_list("nombre", flat=True))
                           or "Ninguna")

        buffer = BytesIO()
        libro = xlsxwriter.Workbook(buffer, {"in_memory": True})
        titulo = libro.add_format({"bold": True, "font_size": 14})
        etiqueta = libro.add_format({"bold": True, "font_color": "#6E6A67"})
        cabecera = libro.add_format({"bold": True, "bg_color": "#1F1D1C", "font_color": "#FFFFFF",
                                     "border": 1, "text_wrap": True, "valign": "vcenter"})
        por_nivel = {clave: libro.add_format({"bg_color": color, "border": 1, "valign": "top",
                                              "text_wrap": True})
                     for clave, color in self.COLORES.items()}
        por_nivel_negrita = {clave: libro.add_format({"bg_color": color, "border": 1,
                                                      "bold": True, "valign": "top"})
                             for clave, color in self.COLORES.items()}

        def encabezado(hoja, subtitulo):
            hoja.write(0, 0, settings.INSTITUCION.get("nombre", "WISSEN"), titulo)
            hoja.write(1, 0, subtitulo, titulo)
            meta = [
                ("Período", str(periodo) if periodo else "—"),
                ("Fecha de corte", fecha_corte.strftime("%d/%m/%Y") if fecha_corte else "—"),
                ("Carrera", carrera.nombre if carrera else "Todas"),
                ("Carreras incluidas", texto_incluidas),
                ("Nivel de riesgo", nivel or "Todos"),
                ("Criterio", f"Moderado ≥ {umbral} días · Alto ≥ {umbral * 2} días · "
                             f"Crítico ≥ {umbral * 3} días sin ingresar al EVA"),
                ("Generado", timezone.localtime().strftime("%d/%m/%Y %H:%M")),
            ]
            for indice, (clave, valor) in enumerate(meta, start=3):
                hoja.write(indice, 0, clave, etiqueta)
                hoja.write(indice, 1, valor)
            return 3 + len(meta) + 1

        hoja = libro.add_worksheet(persona["titulo"])
        fila_inicio = encabezado(hoja, persona["subtitulo"])
        columnas = [("Nivel de riesgo", 14), (persona["singular"], 34), ("Correo", 34),
                    ("Celular", 15), ("Carrera(s)", 40), ("Nivel(es)", 18), ("Días máx. sin ingresar", 12),
                    ("Promedio de días", 11), ("Cursos sin ingresar", 11),
                    ("Último acceso", 17), ("Cursos (días)", 60)]
        for indice, (nombre, ancho) in enumerate(columnas):
            hoja.write(fila_inicio, indice, nombre, cabecera)
            hoja.set_column(indice, indice, ancho)
        for desplazamiento, fila in enumerate(filas, start=1):
            formato = por_nivel[fila["nivel"]]
            numero = fila_inicio + desplazamiento
            hoja.write(numero, 0, fila["nivel_texto"], por_nivel_negrita[fila["nivel"]])
            hoja.write(numero, 1, fila["nombre"], formato)
            hoja.write(numero, 2, fila["email"], formato)
            if fila["telefono"]:
                hoja.write_url(numero, 3, f"https://wa.me/{fila['telefono']}", formato,
                               string=f"+{fila['telefono']}")
            else:
                hoja.write(numero, 3, "", formato)
            hoja.write(numero, 4, fila["carreras"], formato)
            hoja.write(numero, 5, fila["niveles"], formato)
            hoja.write_number(numero, 6, fila["dias_max"], formato)
            hoja.write_number(numero, 7, fila["dias_promedio"], formato)
            hoja.write_number(numero, 8, fila["cursos_inactivos"], formato)
            acceso = fila["ultimo_acceso"]
            hoja.write(numero, 9, (timezone.localtime(acceso).strftime("%d/%m/%Y %H:%M")
                                   if acceso else "Sin registro"), formato)
            cursos = "; ".join(f"{c['curso']} ({c['dias']})" for c in fila["cursos"])
            hoja.write(numero, 10, cursos, formato)
        hoja.freeze_panes(fila_inicio + 1, 2)
        if filas:
            hoja.autofilter(fila_inicio, 0, fila_inicio + len(filas), len(columnas) - 1)
        else:
            hoja.write(fila_inicio + 1, 0, f"No hay {persona['plural'].lower()} sin conexión "
                                           "con los filtros elegidos.")

        detalle = libro.add_worksheet("Detalle por curso")
        fila_inicio = encabezado(detalle, "Detalle de inactividad por curso")
        columnas = [("Nivel de riesgo", 14), (persona["singular"], 34), ("Correo", 34),
                    ("Carrera(s)", 40), ("Curso", 45), ("Días sin ingresar al curso", 14)]
        for indice, (nombre, ancho) in enumerate(columnas):
            detalle.write(fila_inicio, indice, nombre, cabecera)
            detalle.set_column(indice, indice, ancho)
        numero = fila_inicio
        for fila in filas:
            formato = por_nivel[fila["nivel"]]
            for curso in fila["cursos"]:
                numero += 1
                detalle.write(numero, 0, fila["nivel_texto"], por_nivel_negrita[fila["nivel"]])
                detalle.write(numero, 1, fila["nombre"], formato)
                detalle.write(numero, 2, fila["email"], formato)
                detalle.write(numero, 3, fila["carreras"], formato)
                detalle.write(numero, 4, curso["curso"], formato)
                detalle.write_number(numero, 5, curso["dias"], formato)
        detalle.freeze_panes(fila_inicio + 1, 2)
        if numero > fila_inicio:
            detalle.autofilter(fila_inicio, 0, numero, len(columnas) - 1)

        libro.close()
        respuesta = HttpResponse(
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        nombre = f"{self.ARCHIVOS[ambito]}_{fecha_corte or date.today()}.xlsx"
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta
