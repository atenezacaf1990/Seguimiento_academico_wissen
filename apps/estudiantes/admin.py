from django.contrib import admin

from apps.estudiantes.models import Estudiante, Matricula


@admin.register(Estudiante)
class EstudianteAdmin(admin.ModelAdmin):
    list_display = ("apellidos", "nombres", "email", "telefono_movil", "activo")
    search_fields = ("apellidos", "nombres", "email", "cedula", "telefono_movil")
    list_filter = ("activo",)


@admin.register(Matricula)
class MatriculaAdmin(admin.ModelAdmin):
    list_display = ("estudiante", "curso", "periodo", "estado")
    list_filter = ("estado", "curso__carrera")
    search_fields = ("estudiante__apellidos", "curso__materia")
