from django.contrib import admin

from apps.core.models import Fuente, ParametroSistema, PeriodoAcademico


@admin.register(Fuente)
class FuenteAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "tipo", "activo")
    list_filter = ("tipo", "activo")
    search_fields = ("codigo", "nombre")


@admin.register(PeriodoAcademico)
class PeriodoAcademicoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "fecha_inicio", "fecha_fin", "activo")
    list_filter = ("activo",)


@admin.register(ParametroSistema)
class ParametroSistemaAdmin(admin.ModelAdmin):
    list_display = ("clave", "valor", "descripcion")
    search_fields = ("clave",)
