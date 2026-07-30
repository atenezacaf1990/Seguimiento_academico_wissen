"""Crea los usuarios iniciales del sistema (uno por rol). Idempotente."""
from django.core.management.base import BaseCommand

from apps.authentication.models import Rol, Usuario

USUARIOS = [
    ("admin", "Administrador", "WISSEN", Rol.ADMINISTRADOR, "Admin2026*", True),
    ("coordinador", "Coordinación", "Académica", Rol.COORDINADOR, "Wissen2026*", False),
    ("docente", "Docente", "Demo", Rol.DOCENTE, "Wissen2026*", False),
    ("consulta", "Usuario", "Consulta", Rol.CONSULTA, "Wissen2026*", False),
]


class Command(BaseCommand):
    help = "Crea usuarios iniciales por rol si no existen."

    def handle(self, *args, **opciones):
        creados = 0
        for username, nombres, apellidos, rol, clave, es_admin in USUARIOS:
            if Usuario.objects.filter(username=username).exists():
                continue
            usuario = Usuario(
                username=username, first_name=nombres, last_name=apellidos, rol=rol,
                email=f"{username}@wissen.edu.ec", is_staff=es_admin, is_superuser=es_admin,
            )
            usuario.set_password(clave)
            usuario.save()
            creados += 1
        self.stdout.write(self.style.SUCCESS(
            f"Usuarios creados: {creados}. Total: {Usuario.objects.count()}. "
            "Credenciales por defecto: admin/Admin2026* · coordinador|docente|consulta/Wissen2026*"
        ))
