"""Mixins de autorización reutilizables por vista."""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


class RolRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    roles_permitidos = ()

    def test_func(self):
        usuario = self.request.user
        if usuario.es_administrador:
            return True
        return usuario.rol in self.roles_permitidos

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied("No tiene permisos para acceder a este módulo.")
        return super().handle_no_permission()


class PuedeCargarDatosMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.puede_cargar_datos

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied("Solo Administrador y Coordinador pueden gestionar cargas.")
        return super().handle_no_permission()
