"""Modelo del Balanced Scorecard: dimensiones, atributos, indicadores y valores.

Diseño clave: los VALORES de los indicadores se almacenan de forma genérica
(`ValorIndicador`) con un nivel de agregación y dimensiones opcionales. Añadir un
indicador nuevo = crear un registro `Indicador` + registrar su función de cálculo.
No se modifica el esquema ni el resto del sistema.
"""
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import Fuente, ModeloAuditable, PeriodoAcademico


class Dimension(models.Model):
    numero = models.PositiveSmallIntegerField(unique=True)
    nombre = models.CharField(max_length=120)
    descripcion = models.TextField(blank=True)
    icono = models.CharField(max_length=60, default="bi-speedometer2")
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Dimensión"
        verbose_name_plural = "Dimensiones"
        ordering = ["numero"]

    def __str__(self):
        return f"{self.numero}. {self.nombre}"


class Atributo(models.Model):
    dimension = models.ForeignKey(Dimension, on_delete=models.CASCADE, related_name="atributos")
    codigo = models.CharField(max_length=10, unique=True, help_text="Ej. 1.4")
    nombre = models.CharField(max_length=180)
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "Atributo"
        verbose_name_plural = "Atributos"
        ordering = ["codigo"]

    def __str__(self):
        return f"{self.codigo} {self.nombre}"


class Indicador(models.Model):
    """Definición (metadato) de un indicador del BSC."""

    class Unidad(models.TextChoices):
        PORCENTAJE = "PORCENTAJE", "Porcentaje (%)"
        PROMEDIO = "PROMEDIO", "Promedio"
        CONTEO = "CONTEO", "Conteo"
        DIAS = "DIAS", "Días"
        ESCALA = "ESCALA", "Escala 1-5"

    class Periodicidad(models.TextChoices):
        DIARIO = "DIARIO", "Diario"
        SEMANAL = "SEMANAL", "Semanal"
        PARCIAL = "PARCIAL", "Cada parcial"
        SEMESTRAL = "SEMESTRAL", "Semestral"
        EVENTUAL = "EVENTUAL", "Eventual"

    class Sentido(models.TextChoices):
        MAYOR_MEJOR = "MAYOR", "Mayor es mejor"
        MENOR_MEJOR = "MENOR", "Menor es mejor"

    atributo = models.ForeignKey(Atributo, on_delete=models.CASCADE, related_name="indicadores")
    codigo = models.CharField(max_length=20, unique=True, help_text="Ej. 1.4.1")
    slug = models.SlugField(max_length=80, unique=True,
                            help_text="Clave técnica usada por la API y el motor de cálculo")
    nombre = models.CharField(max_length=200)
    metrica = models.CharField(max_length=250, blank=True)
    formula = models.TextField(blank=True, help_text="Fórmula documentada del BSC")
    unidad = models.CharField(max_length=12, choices=Unidad.choices, default=Unidad.PORCENTAJE)
    periodicidad = models.CharField(max_length=12, choices=Periodicidad.choices,
                                    default=Periodicidad.PARCIAL)
    sentido = models.CharField(max_length=6, choices=Sentido.choices, default=Sentido.MAYOR_MEJOR)
    fuente = models.ForeignKey(Fuente, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="indicadores")
    linea_base = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    meta = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    umbral_alerta = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Por debajo (o encima, si menor es mejor) se marca en rojo",
    )
    estrategia = models.TextField(blank=True)
    estrategia_complementaria = models.TextField(blank=True)
    calculable = models.BooleanField(
        default=False, help_text="Existe función de cálculo registrada y datos disponibles",
    )
    visible_dashboard = models.BooleanField(default=True)
    orden = models.PositiveSmallIntegerField(default=0)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Indicador"
        verbose_name_plural = "Indicadores"
        ordering = ["codigo"]

    def __str__(self):
        return f"{self.codigo} {self.nombre}"

    @property
    def dimension(self):
        return self.atributo.dimension

    def evaluar_semaforo(self, valor):
        """Devuelve 'exito' | 'advertencia' | 'peligro' | 'neutro'."""
        if valor is None:
            return "neutro"
        valor = float(valor)
        meta = float(self.meta) if self.meta is not None else None
        alerta = float(self.umbral_alerta) if self.umbral_alerta is not None else None
        if meta is None:
            return "neutro"
        if self.sentido == self.Sentido.MAYOR_MEJOR:
            if valor >= meta:
                return "exito"
            if alerta is not None and valor < alerta:
                return "peligro"
            return "advertencia"
        if valor <= meta:
            return "exito"
        if alerta is not None and valor > alerta:
            return "peligro"
        return "advertencia"


class NivelAgregacion(models.TextChoices):
    INSTITUCION = "INSTITUCION", "Institución"
    CARRERA = "CARRERA", "Carrera"
    NIVEL = "NIVEL", "Nivel"
    CURSO = "CURSO", "Curso"
    DOCENTE = "DOCENTE", "Docente"
    ESTUDIANTE = "ESTUDIANTE", "Estudiante"


class ValorIndicador(ModeloAuditable):
    """Valor calculado de un indicador para un corte y un nivel de agregación.

    Funciona además como HISTÓRICO: cada `fecha_corte` conserva su fotografía.
    """

    indicador = models.ForeignKey(Indicador, on_delete=models.CASCADE, related_name="valores")
    periodo = models.ForeignKey(PeriodoAcademico, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="valores")
    fecha_corte = models.DateField(db_index=True)
    nivel_agregacion = models.CharField(max_length=12, choices=NivelAgregacion.choices,
                                        default=NivelAgregacion.INSTITUCION, db_index=True)
    carrera = models.ForeignKey("carreras.Carrera", null=True, blank=True,
                                on_delete=models.CASCADE, related_name="valores_indicador")
    nivel = models.ForeignKey("carreras.Nivel", null=True, blank=True,
                              on_delete=models.CASCADE, related_name="valores_indicador")
    curso = models.ForeignKey("cursos.Curso", null=True, blank=True,
                              on_delete=models.CASCADE, related_name="valores_indicador")
    docente = models.ForeignKey("docentes.Docente", null=True, blank=True,
                                on_delete=models.CASCADE, related_name="valores_indicador")
    estudiante = models.ForeignKey("estudiantes.Estudiante", null=True, blank=True,
                                   on_delete=models.CASCADE, related_name="valores_indicador")
    valor = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    numerador = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    denominador = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    meta_referencia = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    detalle = models.JSONField(default=dict, blank=True,
                               help_text="Desagregados auxiliares del cálculo")
    carga = models.ForeignKey("cargas.CargaArchivo", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="valores_generados")

    class Meta:
        verbose_name = "Valor de indicador"
        verbose_name_plural = "Valores de indicadores"
        ordering = ["-fecha_corte", "indicador__codigo"]
        indexes = [
            models.Index(fields=["indicador", "fecha_corte", "nivel_agregacion"]),
            models.Index(fields=["nivel_agregacion", "carrera"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["indicador", "fecha_corte", "nivel_agregacion", "carrera", "nivel",
                        "curso", "docente", "estudiante"],
                name="uq_valor_indicador_corte",
            )
        ]

    def __str__(self):
        return f"{self.indicador.codigo} [{self.nivel_agregacion}] = {self.valor}"

    @property
    def semaforo(self):
        return self.indicador.evaluar_semaforo(self.valor)


class EjecucionCalculo(ModeloAuditable):
    """Bitácora de recálculos: quién, cuándo, qué indicadores y con qué resultado."""

    class Estado(models.TextChoices):
        EJECUTANDO = "EJECUTANDO", "En ejecución"
        OK = "OK", "Completado"
        ERROR = "ERROR", "Con errores"

    fecha_corte = models.DateField()
    periodo = models.ForeignKey(PeriodoAcademico, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="ejecuciones")
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.EJECUTANDO)
    indicadores_procesados = models.PositiveIntegerField(default=0,
                                                         validators=[MinValueValidator(0)])
    valores_generados = models.PositiveIntegerField(default=0)
    duracion_segundos = models.FloatField(default=0)
    mensaje = models.TextField(blank=True)

    class Meta:
        verbose_name = "Ejecución de cálculo"
        verbose_name_plural = "Ejecuciones de cálculo"
        ordering = ["-creado_en"]

    def __str__(self):
        return f"Cálculo {self.fecha_corte} ({self.estado})"
