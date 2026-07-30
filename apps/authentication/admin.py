from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.authentication.models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "get_full_name", "email", "rol", "is_active")
    list_filter = ("rol", "is_active", "is_staff")
    filter_horizontal = ("carreras", "groups", "user_permissions")
    fieldsets = UserAdmin.fieldsets + (
        ("Perfil institucional", {
            "fields": ("rol", "cargo", "telefono", "tema_oscuro", "carreras", "docente_vinculado")
        }),
    )
