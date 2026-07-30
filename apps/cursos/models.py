"""Catálogo de cursos (asignaturas dictadas) y sus actividades."""
from django.db import models

from apps.core.models import ModeloAuditable, PeriodoAcademico


class Curso(ModeloAuditable):
    class Jornada(models.TextChoices):
        MATUTINA = "MATUTINA", "Matutina"
        VESPERTINA = "VESPERTINA", "Vespertina"
        NOCTURNA = "NOCTURNA", "Nocturna"
        NO_DEFINIDA = "ND", "No definida"

    codigo = models.CharField(max_length=80, unique=True, help_text="shortname del EVA")
    id_moodle = models.CharField(max_length=30, blank=True, db_index=True)
    nombre = models.CharField(max_length=250)
    materia = models.CharField(max_length=200, db_index=True)
    carrera = models.ForeignKey("carreras.Carrera", on_delete=models.PROTECT,
                                related_name="cursos")
    nivel = models.ForeignKey("carreras.Nivel", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="cursos")
    periodo = models.ForeignKey(PeriodoAcademico, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="cursos")
    jornada = models.CharField(max_length=15, choices=Jornada.choices,
                               default=Jornada.NO_DEFINIDA)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Curso"
        verbose_name_plural = "Cursos"
        ordering = ["materia"]
        indexes = [models.Index(fields=["carrera", "materia"])]

    def __str__(self):
        return self.materia


class Actividad(ModeloAuditable):
    """Tarea o actividad evaluable dentro de un curso (fuente: EVA)."""

    class Tipo(models.TextChoices):
        TAREA = "TAREA", "Tarea"
        FORO = "FORO", "Foro"
        CUESTIONARIO = "CUESTIONARIO", "Cuestionario"
        H5P = "H5P", "Actividad autónoma (H5P)"
        OTRO = "OTRO", "Otro"

    curso = models.ForeignKey(Curso, on_delete=models.CASCADE, related_name="actividades")
    nombre = models.CharField(max_length=250)
    tipo = models.CharField(max_length=15, choices=Tipo.choices, default=Tipo.TAREA)
    fecha_limite = models.DateTimeField(null=True, blank=True)
    autonoma = models.BooleanField(default=False)
    colaborativa = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Actividad"
        verbose_name_plural = "Actividades"
        ordering = ["curso__materia", "nombre"]
        constraints = [
            models.UniqueConstraint(fields=["curso", "nombre"], name="uq_actividad_curso_nombre")
        ]

    def __str__(self):
        return f"{self.curso.materia} · {self.nombre}"
