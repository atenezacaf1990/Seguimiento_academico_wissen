from django.contrib import admin

from apps.cargas.models import (CargaArchivo, ErrorCarga, RegistroInactividadDocente,
                                RegistroInactividadEstudiante, RegistroRetroalimentacion,
                                RegistroUsoPlataforma, TipoCarga)


@admin.register(TipoCarga)
class TipoCargaAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "fuente", "procesador", "activo")
    list_filter = ("fuente", "activo")
    filter_horizontal = ("indicadores",)


class ErrorCargaInline(admin.TabularInline):
    model = ErrorCarga
    extra = 0
    max_num = 50


@admin.register(CargaArchivo)
class CargaArchivoAdmin(admin.ModelAdmin):
    list_display = ("id", "tipo_carga", "fecha_corte", "estado", "total_registros",
                    "registros_ok", "registros_error", "vigente", "creado_por", "creado_en")
    list_filter = ("estado", "tipo_carga", "vigente", "fecha_corte")
    readonly_fields = ("hash_archivo", "procesado_en", "total_registros", "registros_ok",
                       "registros_error")
    inlines = [ErrorCargaInline]


@admin.register(RegistroRetroalimentacion)
class RegistroRetroalimentacionAdmin(admin.ModelAdmin):
    list_display = ("actividad", "curso", "docente", "total_entregas", "total_calificadas",
                    "total_con_retroalimentacion", "fecha_corte")
    list_filter = ("fecha_corte", "curso__carrera")
    search_fields = ("curso__materia", "docente__apellidos")


@admin.register(RegistroInactividadDocente)
class RegistroInactividadDocenteAdmin(admin.ModelAdmin):
    list_display = ("docente", "curso", "dias_sin_conexion", "ultimo_acceso", "fecha_corte")
    list_filter = ("fecha_corte", "curso__carrera")


@admin.register(RegistroInactividadEstudiante)
class RegistroInactividadEstudianteAdmin(admin.ModelAdmin):
    list_display = ("estudiante", "curso", "dias_sin_conexion", "ultimo_acceso", "fecha_corte")
    list_filter = ("fecha_corte", "curso__carrera")


@admin.register(RegistroUsoPlataforma)
class RegistroUsoPlataformaAdmin(admin.ModelAdmin):
    list_display = ("curso", "tipo_recurso", "cantidad", "docentes", "fecha_corte")
    list_filter = ("fecha_corte", "tipo_recurso", "curso__carrera")
    search_fields = ("curso__materia", "docentes")
