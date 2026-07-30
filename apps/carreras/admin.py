from django.contrib import admin

from apps.carreras.models import Carrera, Nivel


class NivelInline(admin.TabularInline):
    model = Nivel
    extra = 0


@admin.register(Carrera)
class CarreraAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "modalidad", "activo")
    list_filter = ("modalidad", "activo")
    search_fields = ("codigo", "nombre")
    inlines = [NivelInline]


@admin.register(Nivel)
class NivelAdmin(admin.ModelAdmin):
    list_display = ("nombre", "carrera", "orden")
    list_filter = ("carrera",)
