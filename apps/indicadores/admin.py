from django.contrib import admin

from apps.indicadores.models import (Atributo, Dimension, EjecucionCalculo, Indicador,
                                     ValorIndicador)


class AtributoInline(admin.TabularInline):
    model = Atributo
    extra = 0


@admin.register(Dimension)
class DimensionAdmin(admin.ModelAdmin):
    list_display = ("numero", "nombre", "activo")
    inlines = [AtributoInline]


@admin.register(Atributo)
class AtributoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "dimension")
    list_filter = ("dimension",)


@admin.register(Indicador)
class IndicadorAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "atributo", "unidad", "meta", "calculable", "activo")
    list_filter = ("atributo__dimension", "unidad", "calculable", "activo", "fuente")
    search_fields = ("codigo", "nombre", "slug")
    prepopulated_fields = {"slug": ("nombre",)}


@admin.register(ValorIndicador)
class ValorIndicadorAdmin(admin.ModelAdmin):
    list_display = ("indicador", "fecha_corte", "nivel_agregacion", "valor", "numerador",
                    "denominador")
    list_filter = ("fecha_corte", "nivel_agregacion", "indicador")
    search_fields = ("indicador__codigo", "carrera__nombre", "curso__materia")


@admin.register(EjecucionCalculo)
class EjecucionCalculoAdmin(admin.ModelAdmin):
    list_display = ("fecha_corte", "estado", "indicadores_procesados", "valores_generados",
                    "duracion_segundos", "creado_en")
    list_filter = ("estado",)
