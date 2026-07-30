"""Catálogo de docentes y su asignación a cursos."""
from django.db import models

from apps.core.models import ModeloAuditable, PeriodoAcademico


class Docente(ModeloAuditable):
    email = models.EmailField(unique=True)
    nombres = models.CharField(max_length=150)
    apellidos = models.CharField(max_length=150)
    cedula = models.CharField(max_length=20, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Docente"
        verbose_name_plural = "Docentes"
        ordering = ["apellidos", "nombres"]

    def __str__(self):
        return f"{self.apellidos} {self.nombres}".strip()

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}".strip()


class AsignacionDocente(ModeloAuditable):
    docente = models.ForeignKey(Docente, on_delete=models.CASCADE, related_name="asignaciones")
    curso = models.ForeignKey("cursos.Curso", on_delete=models.CASCADE,
                              related_name="asignaciones")
    periodo = models.ForeignKey(PeriodoAcademico, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="asignaciones")
    principal = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Asignación docente"
        verbose_name_plural = "Asignaciones docentes"
        constraints = [
            models.UniqueConstraint(fields=["docente", "curso", "periodo"],
                                    name="uq_asignacion_docente_curso_periodo")
        ]

    def __str__(self):
        return f"{self.docente} → {self.curso}"
