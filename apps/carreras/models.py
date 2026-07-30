"""Catálogo académico: carreras y niveles."""
from django.db import models

from apps.core.models import ModeloAuditable


class Carrera(ModeloAuditable):
    class Modalidad(models.TextChoices):
        PRESENCIAL = "PRESENCIAL", "Presencial"
        DUAL = "DUAL", "Dual"
        HIBRIDA = "HIBRIDA", "Híbrida"
        VIRTUAL = "VIRTUAL", "En línea"
        NO_DEFINIDA = "ND", "No definida"

    codigo = models.CharField(max_length=80, unique=True,
                              help_text="Código estable derivado del nombre (o código SGA)")
    nombre = models.CharField(max_length=200)
    nombre_origen = models.CharField(
        max_length=250, blank=True, help_text="Texto tal como llega desde el EVA"
    )
    modalidad = models.CharField(max_length=15, choices=Modalidad.choices,
                                 default=Modalidad.NO_DEFINIDA)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Carrera"
        verbose_name_plural = "Carreras"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Nivel(ModeloAuditable):
    carrera = models.ForeignKey(Carrera, on_delete=models.CASCADE, related_name="niveles")
    nombre = models.CharField(max_length=120)
    codigo_origen = models.CharField(max_length=60, blank=True)
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "Nivel"
        verbose_name_plural = "Niveles"
        ordering = ["carrera__nombre", "orden", "nombre"]
        constraints = [
            models.UniqueConstraint(fields=["carrera", "nombre"], name="uq_nivel_carrera_nombre")
        ]

    def __str__(self):
        return f"{self.carrera.codigo} · {self.nombre}"
