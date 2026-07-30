from django.contrib import admin

from apps.docentes.models import AsignacionDocente, Docente


@admin.register(Docente)
class DocenteAdmin(admin.ModelAdmin):
    list_display = ("apellidos", "nombres", "email", "activo")
    search_fields = ("apellidos", "nombres", "email")
    list_filter = ("activo",)


@admin.register(AsignacionDocente)
class AsignacionDocenteAdmin(admin.ModelAdmin):
    list_display = ("docente", "curso", "periodo", "principal")
    list_filter = ("periodo", "curso__carrera")
    search_fields = ("docente__apellidos", "curso__materia")
