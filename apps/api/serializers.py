from rest_framework import serializers

from apps.cargas.models import CargaArchivo, ErrorCarga
from apps.carreras.models import Carrera, Nivel
from apps.cursos.models import Curso
from apps.docentes.models import Docente
from apps.estudiantes.models import Estudiante
from apps.indicadores.models import Atributo, Dimension, Indicador, ValorIndicador


class CarreraSerializer(serializers.ModelSerializer):
    total_cursos = serializers.IntegerField(source="cursos.count", read_only=True)

    class Meta:
        model = Carrera
        fields = ("id", "codigo", "nombre", "modalidad", "activo", "total_cursos")


class NivelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Nivel
        fields = ("id", "carrera", "nombre", "orden")


class CursoSerializer(serializers.ModelSerializer):
    carrera_nombre = serializers.CharField(source="carrera.nombre", read_only=True)
    nivel_nombre = serializers.CharField(source="nivel.nombre", default="", read_only=True)

    class Meta:
        model = Curso
        fields = ("id", "codigo", "materia", "nombre", "carrera", "carrera_nombre",
                  "nivel", "nivel_nombre", "jornada", "activo")


class DocenteSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(read_only=True)

    class Meta:
        model = Docente
        fields = ("id", "nombres", "apellidos", "nombre_completo", "email", "activo")


class EstudianteSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(read_only=True)

    class Meta:
        model = Estudiante
        fields = ("id", "nombres", "apellidos", "nombre_completo", "email", "activo")


class IndicadorSerializer(serializers.ModelSerializer):
    dimension = serializers.SerializerMethodField()
    atributo_nombre = serializers.CharField(source="atributo.nombre", read_only=True)
    fuente_codigo = serializers.CharField(source="fuente.codigo", default="", read_only=True)

    class Meta:
        model = Indicador
        fields = ("id", "codigo", "slug", "nombre", "metrica", "unidad", "periodicidad",
                  "sentido", "meta", "umbral_alerta", "linea_base", "calculable", "activo",
                  "atributo", "atributo_nombre", "dimension", "fuente_codigo")

    def get_dimension(self, objeto):
        return str(objeto.atributo.dimension)


class AtributoSerializer(serializers.ModelSerializer):
    indicadores = IndicadorSerializer(many=True, read_only=True)

    class Meta:
        model = Atributo
        fields = ("id", "codigo", "nombre", "indicadores")


class DimensionSerializer(serializers.ModelSerializer):
    atributos = AtributoSerializer(many=True, read_only=True)

    class Meta:
        model = Dimension
        fields = ("id", "numero", "nombre", "icono", "activo", "atributos")


class ValorIndicadorSerializer(serializers.ModelSerializer):
    indicador_codigo = serializers.CharField(source="indicador.codigo", read_only=True)
    indicador_nombre = serializers.CharField(source="indicador.nombre", read_only=True)
    unidad = serializers.CharField(source="indicador.unidad", read_only=True)
    semaforo = serializers.CharField(read_only=True)
    entidad = serializers.SerializerMethodField()

    class Meta:
        model = ValorIndicador
        fields = ("id", "indicador", "indicador_codigo", "indicador_nombre", "unidad",
                  "fecha_corte", "nivel_agregacion", "entidad", "valor", "numerador",
                  "denominador", "meta_referencia", "semaforo", "detalle")

    def get_entidad(self, objeto):
        for atributo in ("estudiante", "docente", "curso", "nivel", "carrera"):
            entidad = getattr(objeto, atributo, None)
            if entidad:
                return {"tipo": atributo, "id": entidad.pk, "nombre": str(entidad)}
        return {"tipo": "institucion", "id": None, "nombre": "Institución"}


class ErrorCargaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ErrorCarga
        fields = ("fila", "columna", "valor", "mensaje", "severidad")


class CargaArchivoSerializer(serializers.ModelSerializer):
    tipo_nombre = serializers.CharField(source="tipo_carga.nombre", read_only=True)
    usuario = serializers.CharField(source="creado_por.username", default="", read_only=True)
    errores = ErrorCargaSerializer(many=True, read_only=True)

    class Meta:
        model = CargaArchivo
        fields = ("id", "tipo_carga", "tipo_nombre", "nombre_original", "formato", "fecha_corte",
                  "estado", "total_registros", "registros_ok", "registros_error", "vigente",
                  "usuario", "creado_en", "procesado_en", "mensaje", "errores")
