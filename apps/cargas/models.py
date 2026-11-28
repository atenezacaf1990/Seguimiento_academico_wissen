"""Ingesta de datos: definición de esquemas, bitácora de cargas y datos crudos.

Los modelos `Registro*` guardan el dato tal como llegó (staging), separado de los
catálogos y de los valores calculados. Cuando existan APIs, el mismo staging se
alimentará desde un cliente HTTP sin tocar los cálculos ni el dashboard.
"""
from django.db import models

from apps.core.models import Fuente, ModeloAuditable, PeriodoAcademico


class TipoCarga(models.Model):
    """Esquema esperado de un archivo. Añadir un reporte nuevo = añadir un TipoCarga."""

    codigo = models.SlugField(max_length=60, unique=True)
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    fuente = models.ForeignKey(Fuente, on_delete=models.PROTECT, related_name="tipos_carga")
    columnas_requeridas = models.JSONField(
        default=list, help_text="Lista de claves obligatorias en el archivo",
    )
    columnas_opcionales = models.JSONField(default=list, blank=True)
    modelo_destino = models.CharField(
        max_length=120, help_text="app_label.Modelo donde se guardan los registros",
    )
    procesador = models.CharField(
        max_length=80, help_text="Clave del procesador registrado en cargas.procesadores",
    )
    indicadores = models.ManyToManyField(
        "indicadores.Indicador", blank=True, related_name="tipos_carga",
        help_text="Indicadores que se recalculan tras esta carga",
    )
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Tipo de carga"
        verbose_name_plural = "Tipos de carga"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class CargaArchivo(ModeloAuditable):
    class Formato(models.TextChoices):
        JSON = "JSON", "JSON"
        CSV = "CSV", "CSV"
        EXCEL = "EXCEL", "Excel (xlsx)"

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        VALIDANDO = "VALIDANDO", "Validando"
        PROCESADO = "PROCESADO", "Procesado"
        PROCESADO_PARCIAL = "PARCIAL", "Procesado con advertencias"
        ERROR = "ERROR", "Con errores"
        ANULADO = "ANULADO", "Anulado"

    tipo_carga = models.ForeignKey(TipoCarga, on_delete=models.PROTECT, related_name="cargas")
    archivo = models.FileField(upload_to="cargas/%Y/%m/")
    nombre_original = models.CharField(max_length=255, blank=True)
    formato = models.CharField(max_length=8, choices=Formato.choices)
    hash_archivo = models.CharField(max_length=64, blank=True, db_index=True)
    periodo = models.ForeignKey(PeriodoAcademico, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="cargas")
    fecha_corte = models.DateField(help_text="Fecha a la que corresponde la información")
    reemplazar_datos = models.BooleanField(
        default=True, help_text="Anula los registros previos del mismo tipo y fecha de corte",
    )
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    total_registros = models.PositiveIntegerField(default=0)
    registros_ok = models.PositiveIntegerField(default=0)
    registros_error = models.PositiveIntegerField(default=0)
    mensaje = models.TextField(blank=True)
    procesado_en = models.DateTimeField(null=True, blank=True)
    vigente = models.BooleanField(default=True, db_index=True,
                                  help_text="Falso cuando otra carga la reemplazó")

    class Meta:
        verbose_name = "Carga de archivo"
        verbose_name_plural = "Cargas de archivos"
        ordering = ["-creado_en"]
        indexes = [models.Index(fields=["tipo_carga", "fecha_corte", "vigente"])]

    def __str__(self):
        return f"{self.tipo_carga.codigo} · {self.fecha_corte} · {self.estado}"

    @property
    def porcentaje_exito(self):
        if not self.total_registros:
            return 0
        return round(self.registros_ok * 100 / self.total_registros, 2)


class ErrorCarga(models.Model):
    class Severidad(models.TextChoices):
        ERROR = "ERROR", "Error"
        ADVERTENCIA = "ADVERTENCIA", "Advertencia"

    carga = models.ForeignKey(CargaArchivo, on_delete=models.CASCADE, related_name="errores")
    fila = models.PositiveIntegerField(null=True, blank=True)
    columna = models.CharField(max_length=80, blank=True)
    valor = models.CharField(max_length=255, blank=True)
    mensaje = models.CharField(max_length=300)
    severidad = models.CharField(max_length=12, choices=Severidad.choices,
                                 default=Severidad.ERROR)

    class Meta:
        verbose_name = "Error de carga"
        verbose_name_plural = "Errores de carga"
        ordering = ["fila"]

    def __str__(self):
        return f"Fila {self.fila}: {self.mensaje}"


class RegistroBase(models.Model):
    """Staging genérico: siempre asociado a su carga y fecha de corte."""

    carga = models.ForeignKey(CargaArchivo, on_delete=models.CASCADE,
                              related_name="%(class)s_registros")
    fecha_corte = models.DateField(db_index=True)
    datos_origen = models.JSONField(default=dict, blank=True)

    class Meta:
        abstract = True


class RegistroRetroalimentacion(RegistroBase):
    """Fuente: 'Reporte de Tareas calificadas con retroalimentación' (EVA)."""

    docente = models.ForeignKey("docentes.Docente", on_delete=models.CASCADE,
                                related_name="registros_retroalimentacion")
    curso = models.ForeignKey("cursos.Curso", on_delete=models.CASCADE,
                              related_name="registros_retroalimentacion")
    actividad = models.ForeignKey("cursos.Actividad", on_delete=models.CASCADE,
                                  related_name="registros_retroalimentacion")
    total_entregas = models.PositiveIntegerField(default=0)
    total_calificadas = models.PositiveIntegerField(default=0)
    total_con_retroalimentacion = models.PositiveIntegerField(default=0)
    promedio_calificacion = models.DecimalField(max_digits=6, decimal_places=2,
                                                null=True, blank=True)

    class Meta:
        verbose_name = "Registro de retroalimentación"
        verbose_name_plural = "Registros de retroalimentación"
        indexes = [models.Index(fields=["fecha_corte", "curso"]),
                   models.Index(fields=["fecha_corte", "docente"])]


class RegistroInactividadDocente(RegistroBase):
    """Fuente: 'Docentes sin conexión más de 15 días' (EVA)."""

    docente = models.ForeignKey("docentes.Docente", on_delete=models.CASCADE,
                                related_name="registros_inactividad")
    curso = models.ForeignKey("cursos.Curso", on_delete=models.CASCADE,
                              related_name="registros_inactividad_docente")
    ultimo_acceso = models.DateTimeField(null=True, blank=True)
    dias_sin_conexion = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Registro de inactividad docente"
        verbose_name_plural = "Registros de inactividad docente"
        indexes = [models.Index(fields=["fecha_corte", "dias_sin_conexion"])]


class RegistroUsoPlataforma(RegistroBase):
    """Fuente: 'Reporte de uso de la plataforma' (EVA).

    Cuenta, por curso y tipo de recurso/actividad (tarea, foro, h5p, etc.), cuántos
    elementos de ese tipo configuró el docente. No identifica al docente por correo
    (el reporte solo trae el nombre), por lo que `docentes` queda como texto libre.
    """

    curso = models.ForeignKey("cursos.Curso", on_delete=models.CASCADE,
                              related_name="registros_uso_plataforma")
    tipo_recurso = models.CharField(max_length=80)
    cantidad = models.PositiveIntegerField(default=0)
    docentes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Registro de uso de la plataforma"
        verbose_name_plural = "Registros de uso de la plataforma"
        indexes = [models.Index(fields=["fecha_corte", "curso"]),
                   models.Index(fields=["fecha_corte", "tipo_recurso"])]


class RegistroInactividadEstudiante(RegistroBase):
    """Fuente: 'Estudiantes sin conexión más de 15 días' (EVA)."""

    estudiante = models.ForeignKey("estudiantes.Estudiante", on_delete=models.CASCADE,
                                   related_name="registros_inactividad")
    curso = models.ForeignKey("cursos.Curso", on_delete=models.CASCADE,
                              related_name="registros_inactividad_estudiante")
    ultimo_acceso = models.DateTimeField(null=True, blank=True)
    dias_sin_conexion = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Registro de inactividad estudiante"
        verbose_name_plural = "Registros de inactividad estudiantes"
        indexes = [models.Index(fields=["fecha_corte", "dias_sin_conexion"])]
