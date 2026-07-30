"""Usuario institucional y control de acceso por rol."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class Rol(models.TextChoices):
    ADMINISTRADOR = "ADMINISTRADOR", "Administrador"
    COORDINADOR = "COORDINADOR", "Coordinador académico"
    DOCENTE = "DOCENTE", "Docente"
    CONSULTA = "CONSULTA", "Consulta"


class Usuario(AbstractUser):
    """Usuario del sistema. El rol define el alcance de datos visibles."""

    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.CONSULTA)
    cargo = models.CharField(max_length=120, blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    tema_oscuro = models.BooleanField(default=False)
    # Alcance de visibilidad: vacío = institucional
    carreras = models.ManyToManyField(
        "carreras.Carrera", blank=True, related_name="usuarios",
        help_text="Carreras que puede consultar. Vacío = todas.",
    )
    docente_vinculado = models.ForeignKey(
        "docentes.Docente", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="usuarios", help_text="Solo para el rol Docente.",
    )

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return self.get_full_name() or self.username

    # --- Reglas de autorización ---
    @property
    def es_administrador(self):
        return self.rol == Rol.ADMINISTRADOR or self.is_superuser

    @property
    def es_coordinador(self):
        return self.rol == Rol.COORDINADOR

    @property
    def es_docente(self):
        return self.rol == Rol.DOCENTE

    @property
    def puede_cargar_datos(self):
        return self.es_administrador or self.es_coordinador

    @property
    def puede_administrar_usuarios(self):
        return self.es_administrador

    @property
    def alcance_institucional(self):
        return self.es_administrador or (self.es_coordinador and not self.carreras.exists())

    def carreras_permitidas_ids(self):
        """IDs de carrera visibles; None significa 'todas'."""
        if self.alcance_institucional:
            return None
        if self.es_docente and self.docente_vinculado_id:
            from apps.cursos.models import Curso
            return list(
                Curso.objects.filter(asignaciones__docente_id=self.docente_vinculado_id)
                .values_list("carrera_id", flat=True)
                .distinct()
            )
        return list(self.carreras.values_list("id", flat=True))
