"""Completa el celular (y la cédula) de los estudiantes desde el listado de usuarios del SGA.

El listado trae una fila por usuario/perfil/carrera; se cruza con los estudiantes ya
cargados del EVA por nombre completo normalizado (apellidos + nombres, sin tildes) y,
si el nombre no coincide o es ambiguo, por correo institucional.

Uso:
    python manage.py importar_telefonos listado_usuarios_activos.xlsx --dry-run
    python manage.py importar_telefonos listado_usuarios_activos.xlsx
    python manage.py importar_telefonos listado.xlsx --sobrescribir   # reemplaza los ya cargados
"""
from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core.utils import normalizar_celular, normalizar_nombre, normalizar_texto
from apps.estudiantes.models import Estudiante

COLUMNAS = {
    "paterno": "APELLIDO PATERNO",
    "materno": "APELLIDO MATERNO",
    "nombres": "NOMBRES",
    "cedula": "CEDULA",
    "email": "EMAIL INSTITUCIONAL",
    "movil": "TELEFONO MOVIL",
    "perfil": "PERFIL",
}


def leer_listado(ruta):
    """Devuelve una lista de dicts con las columnas de COLUMNAS (encabezados flexibles)."""
    try:
        import openpyxl
    except ImportError as error:  # pragma: no cover
        raise CommandError("Se requiere openpyxl para leer el Excel.") from error
    try:
        libro = openpyxl.load_workbook(ruta, read_only=False, data_only=True)
    except Exception as error:
        raise CommandError(f"No se pudo abrir {ruta}: {error}") from error
    filas = list(libro.worksheets[0].iter_rows(values_only=True))
    if not filas:
        raise CommandError("El archivo está vacío.")
    encabezados = [normalizar_nombre(c) for c in filas[0]]
    indices = {}
    for clave, titulo in COLUMNAS.items():
        if titulo not in encabezados:
            raise CommandError(f"Falta la columna '{titulo}' en el encabezado.")
        indices[clave] = encabezados.index(titulo)
    return [{clave: normalizar_texto(fila[i]) for clave, i in indices.items()}
            for fila in filas[1:] if any(fila)]


class Command(BaseCommand):
    help = "Carga el teléfono móvil de los estudiantes desde el listado de usuarios del SGA."

    def add_arguments(self, parser):
        parser.add_argument("archivo", help="Excel (.xlsx) exportado del SGA")
        parser.add_argument("--dry-run", action="store_true",
                            help="Muestra el resultado sin guardar cambios")
        parser.add_argument("--sobrescribir", action="store_true",
                            help="Reemplaza teléfonos ya registrados")

    def handle(self, archivo, dry_run=False, sobrescribir=False, **opciones):
        filas = leer_listado(archivo)

        # Una persona puede aparecer varias veces (perfiles/carreras); se agrupa por
        # nombre y por correo y se priorizan las filas con perfil ESTUDIANTE.
        por_nombre, por_email = defaultdict(list), defaultdict(list)
        for fila in filas:
            celular = normalizar_celular(fila["movil"])
            if not celular:
                continue
            registro = {"celular": celular, "cedula": fila["cedula"],
                        "estudiante": fila["perfil"].upper() == "ESTUDIANTE"}
            nombre = normalizar_nombre(f"{fila['paterno']} {fila['materno']} {fila['nombres']}")
            por_nombre[nombre].append(registro)
            if fila["email"]:
                por_email[fila["email"].lower()].append(registro)

        def elegir(registros):
            """Único celular para la persona o None si hay números distintos."""
            preferidos = [r for r in registros if r["estudiante"]] or registros
            if len({r["celular"] for r in preferidos}) == 1:
                return preferidos[0]
            return None

        resumen = defaultdict(int)
        sin_cruce, ambiguos = [], []
        with transaction.atomic():
            for estudiante in Estudiante.objects.all():
                if estudiante.telefono_movil and not sobrescribir:
                    resumen["ya_tenian"] += 1
                    continue
                nombre = normalizar_nombre(f"{estudiante.apellidos} {estudiante.nombres}")
                elegido, via = None, ""
                if por_nombre.get(nombre):
                    elegido, via = elegir(por_nombre[nombre]), "nombre"
                if elegido is None and por_email.get(estudiante.email.lower()):
                    elegido, via = elegir(por_email[estudiante.email.lower()]), "correo"
                if elegido is None:
                    if por_nombre.get(nombre) or por_email.get(estudiante.email.lower()):
                        ambiguos.append(str(estudiante))
                    else:
                        sin_cruce.append(str(estudiante))
                    continue
                estudiante.telefono_movil = elegido["celular"]
                campos = ["telefono_movil"]
                if not estudiante.cedula and elegido["cedula"]:
                    estudiante.cedula = elegido["cedula"][:20]
                    campos.append("cedula")
                estudiante.save(update_fields=campos)
                resumen[f"por_{via}"] += 1
            if dry_run:
                transaction.set_rollback(True)

        total = Estudiante.objects.count()
        self.stdout.write(f"Estudiantes en la base: {total}")
        self.stdout.write(self.style.SUCCESS(
            f"Con celular asignado: {resumen['por_nombre'] + resumen['por_correo']} "
            f"(por nombre: {resumen['por_nombre']}, por correo: {resumen['por_correo']})"))
        if resumen["ya_tenian"]:
            self.stdout.write(f"Ya tenían celular (sin cambios): {resumen['ya_tenian']}")
        if ambiguos:
            self.stdout.write(self.style.WARNING(
                f"Ambiguos (números distintos en el listado): {len(ambiguos)}"))
            for nombre in ambiguos:
                self.stdout.write(f"  - {nombre}")
        if sin_cruce:
            self.stdout.write(self.style.WARNING(
                f"Sin coincidencia o sin celular válido: {len(sin_cruce)}"))
            for nombre in sin_cruce:
                self.stdout.write(f"  - {nombre}")
        if dry_run:
            self.stdout.write(self.style.NOTICE("Simulación (--dry-run): no se guardó nada."))
