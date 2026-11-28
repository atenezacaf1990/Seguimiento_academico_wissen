"""Modelos transversales: auditoría, fuentes de datos y períodos académicos."""
from django.conf import settings
from django.db import models


class ModeloAuditable(models.Model):
    """Base abstracta con trazabilidad. Todo dato relevante hereda de aquí."""

    creado_en = models.DateTimeField(auto_now_add=True, verbose_name="Creado en")
    actualizado_en = models.DateTimeField(auto_now=True, verbose_name="Actualizado en")
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_creados",
        verbose_name="Creado por",
    )

    class Meta:
        abstract = True


class Fuente(models.Model):
    """Sistema origen del dato. Permite convivir cargas manuales y APIs futuras."""

    class Tipo(models.TextChoices):
        ARCHIVO = "ARCHIVO", "Carga manual de archivo"
        API = "API", "Integración vía API"
        ENCUESTA = "ENCUESTA", "Encuesta / formulario"
        MANUAL = "MANUAL", "Registro manual"

    codigo = models.CharField(max_length=20, unique=True)  # EVA, SGA, TEAMS
    nombre = models.CharField(max_length=120)
    tipo = models.CharField(max_length=15, choices=Tipo.choices, default=Tipo.ARCHIVO)
    descripcion = models.TextField(blank=True)
    url_base = models.URLField(blank=True, help_text="Endpoint base para integración futura")
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Fuente de datos"
        verbose_name_plural = "Fuentes de datos"
        ordering = ["codigo"]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


class PeriodoAcademico(models.Model):
    codigo = models.CharField(max_length=30, unique=True)
    nombre = models.CharField(max_length=120)
    fecha_inicio = models.DateField(null=True, blank=True)
    fecha_fin = models.DateField(null=True, blank=True)
    activo = models.BooleanField(default=False, help_text="Período vigente para el dashboard")

    class Meta:
        verbose_name = "Período académico"
        verbose_name_plural = "Períodos académicos"
        ordering = ["-codigo"]

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.activo:
            PeriodoAcademico.objects.exclude(pk=self.pk).update(activo=False)

    @classmethod
    def vigente(cls):
        return cls.objects.filter(activo=True).first() or cls.objects.first()


class ParametroSistema(models.Model):
    """Configuración editable sin desplegar código (umbrales, SLA, etc.)."""

    clave = models.CharField(max_length=60, unique=True)
    valor = models.CharField(max_length=255)
    descripcion = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Parámetro del sistema"
        verbose_name_plural = "Parámetros del sistema"
        ordering = ["clave"]

    def __str__(self):
        return f"{self.clave} = {self.valor}"

    @classmethod
    def obtener(cls, clave, defecto=None, cast=str):
        registro = cls.objects.filter(clave=clave).first()
        if not registro:
            return defecto
        try:
            return cast(registro.valor)
        except (TypeError, ValueError):
            return defecto
