"""Procesadores de carga: transforman filas crudas en catálogos + staging.

Para incorporar un reporte nuevo basta declarar una subclase con
`@registrar_procesador("clave")` y crear el `TipoCarga` correspondiente.
"""
from apps.carreras.models import Carrera, Nivel
from apps.core.utils import (codigo_desde_nombre, dividir_nombre_curso,
                             extraer_codigo_corchetes, normalizar_texto, parsear_decimal,
                             parsear_entero, parsear_fecha, slugificar)
from apps.cursos.models import Actividad, Curso
from apps.docentes.models import AsignacionDocente, Docente
from apps.estudiantes.models import Estudiante, Matricula

PROCESADORES = {}


def registrar_procesador(clave):
    def decorador(cls):
        cls.clave = clave
        PROCESADORES[clave] = cls
        return cls
    return decorador


def obtener_procesador(clave):
    if clave not in PROCESADORES:
        raise KeyError(f"Procesador '{clave}' no registrado. Disponibles: {sorted(PROCESADORES)}")
    return PROCESADORES[clave]


class ProcesadorBase:
    """Contrato: `procesar_fila` crea/actualiza registros y devuelve el objeto creado."""

    clave = "base"
    modelo_destino = None
    columnas_requeridas = ()

    def __init__(self, carga):
        self.carga = carga
        self.periodo = carga.periodo
        self.cache = {}

    # --- Helpers de catálogo (idempotentes) ---
    def obtener_carrera(self, texto):
        """El corchete del EVA contiene el período, no la carrera: el código se
        deriva del nombre para no colapsar carreras distintas."""
        nombre, _periodo = extraer_codigo_corchetes(texto)
        if not nombre:
            nombre = "SIN CARRERA"
        codigo = codigo_desde_nombre(nombre) or "ND"
        clave = f"carrera:{codigo}"
        if clave in self.cache:
            return self.cache[clave]
        modalidad = Carrera.Modalidad.NO_DEFINIDA
        for opcion in Carrera.Modalidad:
            if opcion.value != "ND" and opcion.value in nombre.upper():
                modalidad = opcion
                break
        carrera, _ = Carrera.objects.update_or_create(
            codigo=codigo,
            defaults={"nombre": nombre, "nombre_origen": normalizar_texto(texto),
                      "modalidad": modalidad, "creado_por": self.carga.creado_por},
        )
        self.cache[clave] = carrera
        return carrera

    def obtener_nivel(self, carrera, texto):
        nombre, codigo = extraer_codigo_corchetes(texto)
        if not nombre:
            return None
        clave = f"nivel:{carrera.id}:{nombre}"
        if clave in self.cache:
            return self.cache[clave]
        orden = parsear_entero(nombre, 0)
        nivel, _ = Nivel.objects.get_or_create(
            carrera=carrera, nombre=nombre,
            defaults={"codigo_origen": codigo, "orden": orden,
                      "creado_por": self.carga.creado_por},
        )
        self.cache[clave] = nivel
        return nivel

    def obtener_curso(self, carrera, nivel, materia, shortname=None):
        partes = dividir_nombre_curso(shortname) if shortname else {}
        materia = normalizar_texto(materia) or partes.get("materia") or "SIN MATERIA"
        codigo = partes.get("codigo") or f"{carrera.codigo}-{slugificar(materia)}"
        if nivel and not shortname:
            codigo = f"{codigo}-{nivel.orden or slugificar(nivel.nombre)}"
        clave = f"curso:{codigo}"
        if clave in self.cache:
            return self.cache[clave]
        jornada = Curso.Jornada.NO_DEFINIDA
        texto_jornada = partes.get("jornada", "").upper()
        for opcion in Curso.Jornada:
            if opcion.value != "ND" and opcion.value in texto_jornada:
                jornada = opcion
                break
        curso, _ = Curso.objects.update_or_create(
            codigo=codigo[:80],
            defaults={
                "nombre": normalizar_texto(shortname) or materia,
                "materia": materia, "carrera": carrera, "nivel": nivel,
                "periodo": self.periodo, "jornada": jornada,
                "id_moodle": partes.get("id_moodle", ""),
                "creado_por": self.carga.creado_por,
            },
        )
        self.cache[clave] = curso
        return curso

    def obtener_curso_por_reporte(self, id_externo, shortname, fullname):
        """Vincula con el curso ya existente por su código de shortname (el `course` de
        Moodle no se guarda en el catálogo, así que no sirve como clave de búsqueda);
        si aún no existe ningún curso con ese código, crea uno mínimo sin carrera asignada
        en vez de sobrescribir el que ya trajeron los otros reportes."""
        partes = dividir_nombre_curso(shortname) if shortname else {}
        codigo = (partes.get("codigo") or slugificar(fullname or shortname or ""))[:80]
        clave = f"curso-reporte:{codigo or id_externo}"
        if clave in self.cache:
            return self.cache[clave]
        curso = Curso.objects.filter(codigo=codigo).first() if codigo else None
        if curso is None:
            carrera = self.obtener_carrera("SIN CARRERA")
            nivel = (self.obtener_nivel(carrera, partes.get("nivel"))
                    if partes.get("nivel") else None)
            curso = self.obtener_curso(carrera, nivel, fullname or shortname, shortname)
        self.cache[clave] = curso
        return curso

    def obtener_docente(self, fila, campo_nombre="firstname", campo_apellido="lastname"):
        email = normalizar_texto(fila.get("email")).lower()
        if not email:
            raise ValueError("El registro no tiene correo de docente.")
        clave = f"docente:{email}"
        if clave in self.cache:
            return self.cache[clave]
        docente, _ = Docente.objects.update_or_create(
            email=email,
            defaults={"nombres": normalizar_texto(fila.get(campo_nombre)),
                      "apellidos": normalizar_texto(fila.get(campo_apellido)),
                      "creado_por": self.carga.creado_por},
        )
        self.cache[clave] = docente
        return docente

    def obtener_estudiante(self, fila):
        email = normalizar_texto(fila.get("email")).lower()
        if not email:
            raise ValueError("El registro no tiene correo de estudiante.")
        clave = f"estudiante:{email}"
        if clave in self.cache:
            return self.cache[clave]
        estudiante, _ = Estudiante.objects.update_or_create(
            email=email,
            defaults={"nombres": normalizar_texto(fila.get("firstname")),
                      "apellidos": normalizar_texto(fila.get("lastname")),
                      "creado_por": self.carga.creado_por},
        )
        self.cache[clave] = estudiante
        return estudiante

    def procesar_fila(self, fila, numero):  # pragma: no cover - contrato
        raise NotImplementedError


@registrar_procesador("retroalimentacion_tareas")
class ProcesadorRetroalimentacion(ProcesadorBase):
    """Reporte de tareas calificadas con retroalimentación general (EVA)."""

    columnas_requeridas = ("email", "carrera", "shortname_curso", "materia", "tarea",
                           "total_entregas", "total_calificadas", "total_con_retroalimentacion")

    def procesar_fila(self, fila, numero):
        from apps.cargas.models import RegistroRetroalimentacion

        carrera = self.obtener_carrera(fila.get("carrera"))
        partes = dividir_nombre_curso(fila.get("shortname_curso"))
        nivel = self.obtener_nivel(carrera, partes.get("nivel")) if partes.get("nivel") else None
        curso = self.obtener_curso(carrera, nivel, fila.get("materia"),
                                   fila.get("shortname_curso"))
        docente = self.obtener_docente(fila, "nombre", "apellido")
        AsignacionDocente.objects.get_or_create(
            docente=docente, curso=curso, periodo=self.periodo,
            defaults={"creado_por": self.carga.creado_por},
        )
        nombre_tarea = normalizar_texto(fila.get("tarea")) or "Sin nombre"
        actividad, _ = Actividad.objects.get_or_create(
            curso=curso, nombre=nombre_tarea[:250],
            defaults={"tipo": Actividad.Tipo.TAREA, "creado_por": self.carga.creado_por},
        )
        return RegistroRetroalimentacion.objects.create(
            carga=self.carga, fecha_corte=self.carga.fecha_corte, datos_origen=fila,
            docente=docente, curso=curso, actividad=actividad,
            total_entregas=parsear_entero(fila.get("total_entregas")),
            total_calificadas=parsear_entero(fila.get("total_calificadas")),
            total_con_retroalimentacion=parsear_entero(fila.get("total_con_retroalimentacion")),
            promedio_calificacion=parsear_decimal(fila.get("promedio_calificacion")),
        )


@registrar_procesador("inactividad_docentes")
class ProcesadorInactividadDocentes(ProcesadorBase):
    """Docentes sin conexión por más de N días (EVA)."""

    columnas_requeridas = ("email", "carrera", "curso", "dias_sin_conectarse")

    def procesar_fila(self, fila, numero):
        from apps.cargas.models import RegistroInactividadDocente

        carrera = self.obtener_carrera(fila.get("carrera"))
        nivel = self.obtener_nivel(carrera, fila.get("nivel"))
        curso = self.obtener_curso(carrera, nivel, fila.get("curso"))
        docente = self.obtener_docente(fila)
        AsignacionDocente.objects.get_or_create(
            docente=docente, curso=curso, periodo=self.periodo,
            defaults={"creado_por": self.carga.creado_por},
        )
        return RegistroInactividadDocente.objects.create(
            carga=self.carga, fecha_corte=self.carga.fecha_corte, datos_origen=fila,
            docente=docente, curso=curso,
            ultimo_acceso=parsear_fecha(fila.get("ultima_fecha_ingreso_curso")),
            dias_sin_conexion=parsear_entero(fila.get("dias_sin_conectarse")),
        )


@registrar_procesador("uso_plataforma")
class ProcesadorUsoPlataforma(ProcesadorBase):
    """Reporte de uso de la plataforma: recursos/actividades configurados por curso (EVA)."""

    columnas_requeridas = ("course", "shortname", "fullname", "translated_name",
                           "module_count")

    def procesar_fila(self, fila, numero):
        from apps.cargas.models import RegistroUsoPlataforma

        curso = self.obtener_curso_por_reporte(fila.get("course"), fila.get("shortname"),
                                               fila.get("fullname"))
        return RegistroUsoPlataforma.objects.create(
            carga=self.carga, fecha_corte=self.carga.fecha_corte, datos_origen=fila,
            curso=curso,
            tipo_recurso=normalizar_texto(fila.get("translated_name")) or "Otro",
            cantidad=parsear_entero(fila.get("module_count")),
            docentes=normalizar_texto(fila.get("teachernames"))[:255],
        )


@registrar_procesador("inactividad_estudiantes")
class ProcesadorInactividadEstudiantes(ProcesadorBase):
    """Estudiantes sin conexión por más de N días (EVA)."""

    columnas_requeridas = ("email", "carrera", "curso", "dias_sin_conectarse")

    def procesar_fila(self, fila, numero):
        from apps.cargas.models import RegistroInactividadEstudiante

        carrera = self.obtener_carrera(fila.get("carrera"))
        nivel = self.obtener_nivel(carrera, fila.get("nivel"))
        curso = self.obtener_curso(carrera, nivel, fila.get("curso"))
        estudiante = self.obtener_estudiante(fila)
        Matricula.objects.get_or_create(
            estudiante=estudiante, curso=curso, periodo=self.periodo,
            defaults={"creado_por": self.carga.creado_por},
        )
        return RegistroInactividadEstudiante.objects.create(
            carga=self.carga, fecha_corte=self.carga.fecha_corte, datos_origen=fila,
            estudiante=estudiante, curso=curso,
            ultimo_acceso=parsear_fecha(fila.get("ultima_fecha_ingreso_curso")),
            dias_sin_conexion=parsear_entero(fila.get("dias_sin_conectarse")),
        )
