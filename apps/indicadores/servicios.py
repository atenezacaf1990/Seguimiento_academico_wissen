"""Servicios de indicadores: recálculo, consulta de KPIs y series para gráficos."""
import logging
import time
from datetime import date

from django.db import transaction
from django.db.models import Max

from apps.core.models import ParametroSistema, PeriodoAcademico
from apps.indicadores.calculos import CALCULOS, ContextoCalculo
from apps.indicadores.models import (EjecucionCalculo, Indicador, NivelAgregacion,
                                     ValorIndicador)

logger = logging.getLogger(__name__)


def obtener_umbral_dias():
    from django.conf import settings
    return ParametroSistema.obtener(
        "DIAS_SIN_CONEXION", settings.UMBRALES["DIAS_SIN_CONEXION"], int
    )


def recalcular_indicadores(fecha_corte=None, periodo=None, usuario=None, carga=None,
                           slugs=None):
    """Recalcula y persiste los valores de los indicadores calculables.

    Se borran los valores previos del mismo indicador y fecha de corte (idempotencia);
    los cortes anteriores permanecen como histórico.
    """
    fecha_corte = fecha_corte or date.today()
    periodo = periodo or PeriodoAcademico.vigente()
    contexto = ContextoCalculo(fecha_corte=fecha_corte, periodo=periodo,
                               umbral_dias=obtener_umbral_dias())

    consulta = Indicador.objects.filter(activo=True, calculable=True)
    if slugs:
        consulta = consulta.filter(slug__in=slugs)

    ejecucion = EjecucionCalculo.objects.create(
        fecha_corte=fecha_corte, periodo=periodo, creado_por=usuario,
    )
    inicio = time.perf_counter()
    procesados = generados = 0
    mensajes = []

    for indicador in consulta:
        funcion = CALCULOS.get(indicador.slug)
        if funcion is None:
            mensajes.append(f"[{indicador.slug}] sin función de cálculo registrada")
            continue
        try:
            with transaction.atomic():
                resultados = funcion(contexto)
                ValorIndicador.objects.filter(indicador=indicador,
                                              fecha_corte=fecha_corte).delete()
                objetos = [
                    ValorIndicador(
                        indicador=indicador, periodo=periodo, fecha_corte=fecha_corte,
                        nivel_agregacion=resultado.nivel_agregacion, valor=resultado.valor,
                        numerador=resultado.numerador, denominador=resultado.denominador,
                        carrera_id=resultado.carrera_id, nivel_id=resultado.nivel_id,
                        curso_id=resultado.curso_id, docente_id=resultado.docente_id,
                        estudiante_id=resultado.estudiante_id, detalle=resultado.detalle,
                        meta_referencia=indicador.meta, carga=carga, creado_por=usuario,
                    )
                    for resultado in resultados
                ]
                ValorIndicador.objects.bulk_create(objetos, batch_size=1000)
                generados += len(objetos)
                procesados += 1
        except Exception as excepcion:  # noqa: BLE001
            logger.exception("Error calculando %s", indicador.slug)
            mensajes.append(f"[{indicador.slug}] {excepcion}")

    ejecucion.indicadores_procesados = procesados
    ejecucion.valores_generados = generados
    ejecucion.duracion_segundos = round(time.perf_counter() - inicio, 3)
    ejecucion.estado = EjecucionCalculo.Estado.ERROR if mensajes else EjecucionCalculo.Estado.OK
    ejecucion.mensaje = "\n".join(mensajes)
    ejecucion.save()
    return ejecucion


# ---------------------------------------------------------------------------
# Consultas para dashboards
# ---------------------------------------------------------------------------
def ultima_fecha_corte(periodo=None):
    consulta = ValorIndicador.objects.all()
    if periodo:
        consulta = consulta.filter(periodo_id=periodo)
    return consulta.aggregate(f=Max("fecha_corte"))["f"]


def valores_institucionales(fecha_corte=None, periodo=None, carrera=None, curso=None,
                            docente=None):
    """Devuelve un dict slug -> ValorIndicador según el filtro más específico."""
    fecha_corte = fecha_corte or ultima_fecha_corte(periodo=periodo)
    if fecha_corte is None:
        return {}
    consulta = ValorIndicador.objects.filter(fecha_corte=fecha_corte).select_related("indicador")
    if periodo:
        consulta = consulta.filter(periodo_id=periodo)
    if docente:
        consulta = consulta.filter(nivel_agregacion=NivelAgregacion.DOCENTE, docente=docente)
    elif curso:
        consulta = consulta.filter(nivel_agregacion=NivelAgregacion.CURSO, curso=curso)
    elif carrera:
        consulta = consulta.filter(nivel_agregacion=NivelAgregacion.CARRERA, carrera=carrera)
    else:
        consulta = consulta.filter(nivel_agregacion=NivelAgregacion.INSTITUCION)
    return {valor.indicador.slug: valor for valor in consulta}


def serie_historica(slug, nivel=NivelAgregacion.INSTITUCION, carrera=None, periodo=None,
                    limite=12):
    consulta = (ValorIndicador.objects
                .filter(indicador__slug=slug, nivel_agregacion=nivel)
                .order_by("fecha_corte"))
    if carrera:
        consulta = consulta.filter(carrera=carrera)
    if periodo:
        consulta = consulta.filter(periodo_id=periodo)
    registros = list(consulta.values("fecha_corte", "valor"))[-limite:]
    return {
        "etiquetas": [r["fecha_corte"].strftime("%d/%m/%Y") for r in registros],
        "valores": [float(r["valor"]) if r["valor"] is not None else None for r in registros],
    }


def ranking(slug, nivel=NivelAgregacion.CARRERA, fecha_corte=None, periodo=None, limite=10,
            ascendente=False, carreras_ids=None):
    fecha_corte = fecha_corte or ultima_fecha_corte(periodo=periodo)
    consulta = (ValorIndicador.objects
                .filter(indicador__slug=slug, nivel_agregacion=nivel,
                        fecha_corte=fecha_corte, valor__isnull=False)
                .select_related("carrera", "curso", "docente"))
    if periodo:
        consulta = consulta.filter(periodo_id=periodo)
    if carreras_ids is not None:
        consulta = consulta.filter(carrera_id__in=carreras_ids)
    consulta = consulta.order_by("valor" if ascendente else "-valor")[:limite]
    etiquetas, valores = [], []
    for valor in consulta:
        if nivel == NivelAgregacion.CARRERA and valor.carrera:
            etiquetas.append(valor.carrera.nombre[:45])
        elif nivel == NivelAgregacion.CURSO and valor.curso:
            etiquetas.append(valor.curso.materia[:45])
        elif nivel == NivelAgregacion.DOCENTE and valor.docente:
            etiquetas.append(str(valor.docente)[:45])
        else:
            etiquetas.append("Institución")
        valores.append(float(valor.valor))
    return {"etiquetas": etiquetas, "valores": valores}
