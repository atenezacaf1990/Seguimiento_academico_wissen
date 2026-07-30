from django.conf import settings

from apps.core.models import PeriodoAcademico


def contexto_institucional(request):
    return {
        "INSTITUCION": settings.INSTITUCION,
        "PERIODO_VIGENTE": PeriodoAcademico.vigente() if request.user.is_authenticated else None,
    }
