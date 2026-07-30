"""Orquestación del proceso de carga: validar → persistir → historizar → recalcular."""
import hashlib
import logging
import time

from django.db import transaction
from django.utils import timezone

from apps.cargas.lectores import ErrorLectura, leer_archivo, validar_columnas
from apps.cargas.models import CargaArchivo, ErrorCarga
from apps.cargas.procesadores import obtener_procesador

logger = logging.getLogger(__name__)
LIMITE_ERRORES_REGISTRADOS = 500


def calcular_hash(archivo):
    digestor = hashlib.sha256()
    archivo.seek(0)
    for bloque in iter(lambda: archivo.read(8192), b""):
        digestor.update(bloque)
    archivo.seek(0)
    return digestor.hexdigest()


def _historizar(carga):
    """Marca como no vigentes las cargas previas del mismo tipo y fecha de corte.

    No se borra nada: el histórico queda disponible para auditoría y comparativos.
    """
    previas = (CargaArchivo.objects
               .filter(tipo_carga=carga.tipo_carga, fecha_corte=carga.fecha_corte, vigente=True)
               .exclude(pk=carga.pk))
    return previas.update(vigente=False)


def procesar_carga(carga, recalcular=True):
    """Procesa una `CargaArchivo`. Devuelve la carga actualizada."""
    inicio = time.perf_counter()
    carga.estado = CargaArchivo.Estado.VALIDANDO
    carga.save(update_fields=["estado"])
    carga.errores.all().delete()

    try:
        filas = leer_archivo(carga.archivo.path, carga.formato)
    except (ErrorLectura, ValueError, OSError) as excepcion:
        carga.estado = CargaArchivo.Estado.ERROR
        carga.mensaje = f"No se pudo leer el archivo: {excepcion}"
        carga.save(update_fields=["estado", "mensaje"])
        return carga

    faltantes = validar_columnas(filas, carga.tipo_carga.columnas_requeridas)
    if faltantes:
        carga.estado = CargaArchivo.Estado.ERROR
        carga.total_registros = len(filas)
        carga.mensaje = f"Faltan columnas obligatorias: {', '.join(faltantes)}"
        carga.save(update_fields=["estado", "total_registros", "mensaje"])
        ErrorCarga.objects.create(carga=carga, mensaje=carga.mensaje, columna=", ".join(faltantes))
        return carga

    procesador = obtener_procesador(carga.tipo_carga.procesador)(carga)
    errores = []
    correctos = 0

    with transaction.atomic():
        if carga.reemplazar_datos:
            _historizar(carga)
        for indice, fila in enumerate(filas, start=1):
            try:
                with transaction.atomic():
                    procesador.procesar_fila(fila, indice)
                correctos += 1
            except Exception as excepcion:  # noqa: BLE001 - se reporta al usuario
                if len(errores) < LIMITE_ERRORES_REGISTRADOS:
                    errores.append(ErrorCarga(
                        carga=carga, fila=indice, mensaje=str(excepcion)[:300],
                        valor=str(fila.get("email", ""))[:255],
                    ))
        if errores:
            ErrorCarga.objects.bulk_create(errores)

    carga.total_registros = len(filas)
    carga.registros_ok = correctos
    carga.registros_error = len(filas) - correctos
    carga.procesado_en = timezone.now()
    if carga.registros_error == 0:
        carga.estado = CargaArchivo.Estado.PROCESADO
        carga.mensaje = f"{correctos} registros procesados correctamente."
    elif correctos:
        carga.estado = CargaArchivo.Estado.PROCESADO_PARCIAL
        carga.mensaje = f"{correctos} procesados, {carga.registros_error} con error."
    else:
        carga.estado = CargaArchivo.Estado.ERROR
        carga.mensaje = "Ningún registro pudo procesarse."
    carga.save()

    if recalcular and carga.estado != CargaArchivo.Estado.ERROR:
        from apps.indicadores.servicios import recalcular_indicadores
        recalcular_indicadores(fecha_corte=carga.fecha_corte, periodo=carga.periodo,
                               usuario=carga.creado_por, carga=carga)

    logger.info("Carga %s procesada en %.2fs", carga.pk, time.perf_counter() - inicio)
    return carga
