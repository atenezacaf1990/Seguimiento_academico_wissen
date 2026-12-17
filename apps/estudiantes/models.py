"""Catálogo de estudiantes y matrículas."""
from django.db import models

from apps.core.models import ModeloAuditable, PeriodoAcademico


class Estudiante(ModeloAuditable):
    email = models.EmailField(unique=True)
    nombres = models.CharField(max_length=150)
    apellidos = models.CharField(max_length=150)
    cedula = models.CharField(max_length=20, blank=True)
    telefono_movil = models.CharField(
        max_length=20, blank=True,
        help_text="Celular del SGA en formato internacional (ej. 593991234567)")
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Estudiante"
        verbose_name_plural = "Estudiantes"
        ordering = ["apellidos", "nombres"]

    def __str__(self):
        return f"{self.apellidos} {self.nombres}".strip()

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}".strip()

    @property
    def whatsapp_url(self):
        return f"https://wa.me/{self.telefono_movil}" if self.telefono_movil else ""


class Matricula(ModeloAuditable):
    class Estado(models.TextChoices):
        ACTIVA = "ACTIVA", "Activa"
        RETIRADA = "RETIRADA", "Retirada"
        FINALIZADA = "FINALIZADA", "Finalizada"

    estudiante = models.ForeignKey(Estudiante, on_delete=models.CASCADE,
                                   related_name="matriculas")
    curso = models.ForeignKey("cursos.Curso", on_delete=models.CASCADE,
                              related_name="matriculas")
    periodo = models.ForeignKey(PeriodoAcademico, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="matriculas")
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.ACTIVA)

    class Meta:
        verbose_name = "Matrícula"
        verbose_name_plural = "Matrículas"
        constraints = [
            models.UniqueConstraint(fields=["estudiante", "curso", "periodo"],
                                    name="uq_matricula_estudiante_curso_periodo")
        ]

    def __str__(self):
        return f"{self.estudiante} · {self.curso}"
