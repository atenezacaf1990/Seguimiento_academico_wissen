from django.contrib import admin

from apps.cursos.models import Actividad, Curso


@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = ("materia", "codigo", "carrera", "nivel", "jornada", "activo")
    list_filter = ("carrera", "jornada", "activo")
    search_fields = ("materia", "codigo", "nombre")


@admin.register(Actividad)
class ActividadAdmin(admin.ModelAdmin):
    list_display = ("nombre", "curso", "tipo", "fecha_limite")
    list_filter = ("tipo", "curso__carrera")
    search_fields = ("nombre", "curso__materia")
