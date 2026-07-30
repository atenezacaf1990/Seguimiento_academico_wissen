from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from apps.authentication.forms import LoginForm, UsuarioCrearForm, UsuarioForm
from apps.authentication.mixins import RolRequeridoMixin
from apps.authentication.models import Rol, Usuario


class LoginView(auth_views.LoginView):
    template_name = "authentication/login.html"
    form_class = LoginForm
    redirect_authenticated_user = True


class LogoutView(auth_views.LogoutView):
    http_method_names = ["get", "post", "options"]

    def get(self, request, *args, **kwargs):
        return self.post(request, *args, **kwargs)


class UsuarioListView(RolRequeridoMixin, ListView):
    model = Usuario
    template_name = "authentication/usuarios_lista.html"
    context_object_name = "usuarios"
    roles_permitidos = (Rol.ADMINISTRADOR,)


class UsuarioCreateView(RolRequeridoMixin, CreateView):
    model = Usuario
    form_class = UsuarioCrearForm
    template_name = "authentication/usuario_form.html"
    success_url = reverse_lazy("authentication:usuarios")
    roles_permitidos = (Rol.ADMINISTRADOR,)

    def form_valid(self, form):
        messages.success(self.request, "Usuario creado correctamente.")
        return super().form_valid(form)


class UsuarioUpdateView(RolRequeridoMixin, UpdateView):
    model = Usuario
    form_class = UsuarioForm
    template_name = "authentication/usuario_form.html"
    success_url = reverse_lazy("authentication:usuarios")
    roles_permitidos = (Rol.ADMINISTRADOR,)

    def form_valid(self, form):
        messages.success(self.request, "Usuario actualizado.")
        return super().form_valid(form)
