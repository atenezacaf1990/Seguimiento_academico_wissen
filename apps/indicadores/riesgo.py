"""Priorización de estudiantes y docentes según días sin conexión al EVA.

Niveles relativos al umbral de días sin conexión (parámetro DIAS_SIN_CONEXION):
    MODERADO  ≥ 1 × umbral
    ALTO      ≥ 2 × umbral  (mismo criterio que el indicador 1.2.4 Riesgo académico)
    CRITICO   ≥ 3 × umbral
"""
from django.db.models import Max

from apps.cargas.models import RegistroInactividadDocente, RegistroInactividadEstudiante
from apps.indicadores.servicios import obtener_umbral_dias

NIVELES = {
    "CRITICO": {"etiqueta": "Crítico", "factor": 3, "orden": 0},
    "ALTO": {"etiqueta": "Alto", "factor": 2, "orden": 1},
    "MODERADO": {"etiqueta": "Moderado", "factor": 1, "orden": 2},
}

AMBITOS = {
    "estudiantes": {"modelo": RegistroInactividadEstudiante, "persona": "estudiante",
                    "singular": "Estudiante", "plural": "Estudiantes",
                    "titulo": "Riesgo de deserción",
                    "subtitulo": "Estudiantes en riesgo de deserción"},
    "docentes": {"modelo": RegistroInactividadDocente, "persona": "docente",
                 "singular": "Docente", "plural": "Docentes",
                 "titulo": "Docentes sin conexión",
                 "subtitulo": "Docentes sin conexión al EVA"},
}


def clasificar(dias, umbral):
    for clave in ("CRITICO", "ALTO", "MODERADO"):
        if dias >= umbral * NIVELES[clave]["factor"]:
            return clave
    return None


def personas_en_riesgo(ambito="estudiantes", periodo_id=None, fecha_corte=None,
                       carrera_id=None, carreras_permitidas=None, nivel=None,
                       carreras_incluidas=None):
    """Devuelve (fecha_corte, umbral, filas) con una fila por persona."""
    configuracion = AMBITOS[ambito]
    campo = configuracion["persona"]
    umbral = obtener_umbral_dias()
    base = configuracion["modelo"].objects.filter(carga__vigente=True)
    if periodo_id:
        base = base.filter(carga__periodo_id=periodo_id)
    fecha_corte = fecha_corte or base.aggregate(f=Max("fecha_corte"))["f"]
    if not fecha_corte:
        return None, umbral, []

    consulta = (base.filter(fecha_corte=fecha_corte, dias_sin_conexion__gte=umbral)
                .select_related(campo, "curso", "curso__carrera", "curso__nivel"))
    if carreras_permitidas is not None:
        consulta = consulta.filter(curso__carrera_id__in=carreras_permitidas or [0])
    if carrera_id:
        consulta = consulta.filter(curso__carrera_id=carrera_id)
    if carreras_incluidas is not None:
        # Selección manual de carreras que entran al análisis (p. ej. excluir duales
        # cuyas materias son por módulo y generan falsos positivos de inactividad).
        consulta = consulta.filter(curso__carrera_id__in=carreras_incluidas or [0])

    agrupado = {}
    for registro in consulta:
        persona = getattr(registro, campo)
        fila = agrupado.setdefault(persona.pk, {
            "id": persona.pk,
            "nombre": f"{persona.apellidos} {persona.nombres}".strip(),
            "email": persona.email,
            "nombres_pila": persona.nombres,
            "telefono": getattr(persona, "telefono_movil", ""),
            "carreras": set(),
            "niveles": set(),
            "cursos": [],
            "dias_max": 0,
            "suma_dias": 0,
            "ultimo_acceso": None,
        })
        fila["carreras"].add(registro.curso.carrera.nombre)
        if registro.curso.nivel:
            fila["niveles"].add(registro.curso.nivel.nombre)
        fila["cursos"].append({"curso": registro.curso.materia,
                               "dias": registro.dias_sin_conexion})
        fila["dias_max"] = max(fila["dias_max"], registro.dias_sin_conexion)
        fila["suma_dias"] += registro.dias_sin_conexion
        if registro.ultimo_acceso and (fila["ultimo_acceso"] is None
                                       or registro.ultimo_acceso > fila["ultimo_acceso"]):
            fila["ultimo_acceso"] = registro.ultimo_acceso

    filas = []
    for fila in agrupado.values():
        clave = clasificar(fila["dias_max"], umbral)
        if nivel and clave != nivel:
            continue
        cursos = sorted(fila.pop("cursos"), key=lambda c: -c["dias"])
        suma_dias = fila.pop("suma_dias")
        filas.append({
            **fila,
            "carreras": ", ".join(sorted(fila["carreras"])),
            "niveles": ", ".join(sorted(fila["niveles"])),
            "cursos": cursos,
            "cursos_inactivos": len(cursos),
            "dias_promedio": round(suma_dias / len(cursos), 1),
            "nivel": clave,
            "nivel_texto": NIVELES[clave]["etiqueta"],
        })
    filas.sort(key=lambda f: (NIVELES[f["nivel"]]["orden"], -f["dias_max"],
                              -f["cursos_inactivos"], f["nombre"]))
    return fecha_corte, umbral, filas


def desde_request(request, ambito="estudiantes"):
    """Aplica los filtros del querystring (período, corte, carrera, nivel) y el rol."""
    from datetime import datetime

    from apps.core.models import PeriodoAcademico

    periodo_id = request.GET.get("periodo")
    if not periodo_id:
        vigente = PeriodoAcademico.vigente()
        periodo_id = vigente.id if vigente else None
    fecha_corte = None
    if request.GET.get("fecha_corte"):
        try:
            fecha_corte = datetime.strptime(request.GET["fecha_corte"], "%Y-%m-%d").date()
        except ValueError:
            fecha_corte = None
    nivel = request.GET.get("nivel")
    return personas_en_riesgo(
        ambito=ambito, periodo_id=periodo_id, fecha_corte=fecha_corte,
        carrera_id=request.GET.get("carrera") or None,
        carreras_permitidas=request.user.carreras_permitidas_ids(),
        nivel=nivel if nivel in NIVELES else None,
        carreras_incluidas=carreras_incluidas_desde_request(request),
    )


def carreras_incluidas_desde_request(request):
    """`carreras_incluidas=1,2,3` → [1, 2, 3]; ausente → None (todas); vacío → []."""
    if "carreras_incluidas" not in request.GET:
        return None
    return [int(valor) for valor in request.GET["carreras_incluidas"].split(",")
            if valor.strip().isdigit()]


def resumir(filas):
    resumen = {clave: 0 for clave in NIVELES}
    por_carrera = {}
    for fila in filas:
        resumen[fila["nivel"]] += 1
        for carrera in fila["carreras"].split(", "):
            conteo = por_carrera.setdefault(carrera, {clave: 0 for clave in NIVELES})
            conteo[fila["nivel"]] += 1
    carreras = sorted(por_carrera.items(),
                      key=lambda item: -(item[1]["CRITICO"] * 3 + item[1]["ALTO"] * 2
                                         + item[1]["MODERADO"]))[:12]
    return {
        "niveles": resumen,
        "total": len(filas),
        "por_carrera": {
            "etiquetas": [nombre[:45] for nombre, _ in carreras],
            **{clave: [conteo[clave] for _, conteo in carreras] for clave in NIVELES},
        },
    }
