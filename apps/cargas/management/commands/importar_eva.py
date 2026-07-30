"""Importa los reportes del EVA desde archivos locales (bootstrap / carga por lotes).

Uso:
    python manage.py importar_eva --directorio data/muestras
    python manage.py importar_eva --archivo ruta.json --tipo retroalimentacion-tareas
"""
import re
from datetime import date, datetime
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from apps.authentication.models import Usuario
from apps.cargas.lectores import detectar_formato
from apps.cargas.models import CargaArchivo, TipoCarga
from apps.cargas.servicios import calcular_hash, procesar_carga
from apps.core.models import PeriodoAcademico

PATRONES = {
    "retroalimentacion-tareas": ("retroalimentaci", "tarea"),
    "inactividad-docentes": ("docente", "conexi"),
    "inactividad-estudiantes": ("estudiante", "conexi"),
}


def deducir_tipo(nombre):
    minuscula = nombre.lower()
    for codigo, claves in PATRONES.items():
        if all(clave in minuscula for clave in claves):
            return codigo
    return None


def deducir_fecha_corte(nombre):
    """Los reportes del EVA traen un timestamp Unix en el nombre del archivo."""
    coincidencia = re.search(r"_(\d{9,13})\.", nombre)
    if coincidencia:
        marca = int(coincidencia.group(1))
        marca = marca / 1000 if marca > 10_000_000_000 else marca
        try:
            return datetime.fromtimestamp(marca).date()
        except (OverflowError, OSError, ValueError):
            pass
    return date.today()


class Command(BaseCommand):
    help = "Importa archivos de reportes del EVA y recalcula los indicadores."

    def add_arguments(self, parser):
        parser.add_argument("--directorio", default="data/muestras")
        parser.add_argument("--archivo", default=None)
        parser.add_argument("--tipo", default=None)
        parser.add_argument("--fecha-corte", default=None,
                            help="YYYY-MM-DD; por defecto se deduce del nombre del archivo")
        parser.add_argument("--usuario", default="admin")

    def handle(self, *args, **opciones):
        usuario = Usuario.objects.filter(username=opciones["usuario"]).first()
        periodo = PeriodoAcademico.vigente()

        if opciones["archivo"]:
            rutas = [Path(opciones["archivo"])]
        else:
            directorio = Path(settings.BASE_DIR) / opciones["directorio"]
            if not directorio.exists():
                raise CommandError(f"No existe el directorio {directorio}")
            rutas = sorted(p for p in directorio.iterdir()
                           if p.suffix.lower() in (".json", ".csv", ".xlsx"))

        procesadas = 0
        for ruta in rutas:
            codigo = opciones["tipo"] or deducir_tipo(ruta.name)
            if not codigo:
                self.stdout.write(f"· {ruta.name}: sin tipo de carga reconocido, se omite.")
                continue
            tipo = TipoCarga.objects.filter(codigo=codigo).first()
            if tipo is None:
                self.stderr.write(f"Tipo de carga '{codigo}' no existe. Ejecute seed_bsc.")
                continue
            fecha_corte = (datetime.strptime(opciones["fecha_corte"], "%Y-%m-%d").date()
                           if opciones["fecha_corte"] else deducir_fecha_corte(ruta.name))
            with open(ruta, "rb") as descriptor:
                carga = CargaArchivo(
                    tipo_carga=tipo, formato=detectar_formato(ruta.name),
                    nombre_original=ruta.name, periodo=periodo, fecha_corte=fecha_corte,
                    creado_por=usuario, reemplazar_datos=True,
                    hash_archivo=calcular_hash(descriptor),
                )
                carga.archivo.save(ruta.name, File(descriptor), save=False)
                carga.save()
            procesar_carga(carga, recalcular=False)
            procesadas += 1
            estilo = self.style.SUCCESS if carga.estado == CargaArchivo.Estado.PROCESADO \
                else self.style.WARNING
            self.stdout.write(estilo(
                f"· {ruta.name} → {tipo.codigo} [{carga.fecha_corte}] "
                f"{carga.registros_ok}/{carga.total_registros} OK · {carga.estado}"
            ))

        if procesadas:
            from apps.indicadores.servicios import recalcular_indicadores
            fechas = set(CargaArchivo.objects.filter(vigente=True)
                         .values_list("fecha_corte", flat=True))
            for fecha in sorted(fechas):
                ejecucion = recalcular_indicadores(fecha_corte=fecha, periodo=periodo,
                                                   usuario=usuario)
                self.stdout.write(self.style.SUCCESS(
                    f"Recálculo {fecha}: {ejecucion.indicadores_procesados} indicadores, "
                    f"{ejecucion.valores_generados} valores ({ejecucion.duracion_segundos}s)"
                ))
        self.stdout.write(self.style.SUCCESS(f"Archivos procesados: {procesadas}"))
