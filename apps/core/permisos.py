"""Filtrado de datos según el alcance del rol del usuario."""


def carreras_permitidas(usuario):
    """None = acceso institucional; lista de ids = acceso restringido."""
    return usuario.carreras_permitidas_ids()


def filtrar_por_carrera(consulta, usuario, campo="carrera_id"):
    permitidas = carreras_permitidas(usuario)
    if permitidas is None:
        return consulta
    return consulta.filter(**{f"{campo}__in": permitidas or [0]})


def filtrar_valores(consulta, usuario):
    """Aplica alcance sobre `ValorIndicador`."""
    permitidas = carreras_permitidas(usuario)
    if permitidas is None:
        return consulta
    from django.db.models import Q

    filtro = Q(carrera_id__in=permitidas or [0]) | Q(curso__carrera_id__in=permitidas or [0])
    if usuario.es_docente and usuario.docente_vinculado_id:
        filtro |= Q(docente_id=usuario.docente_vinculado_id)
    return consulta.filter(filtro)
