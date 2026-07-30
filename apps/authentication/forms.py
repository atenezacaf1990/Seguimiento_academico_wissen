from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from apps.authentication.models import Usuario


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(
            attrs={"class": "form-control form-control-lg", "placeholder": "Usuario o correo",
                   "autofocus": True}
        )
    )
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={"class": "form-control form-control-lg", "placeholder": "Contraseña"}
        )
    )


class UsuarioForm(forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ("username", "first_name", "last_name", "email", "rol", "cargo",
                  "carreras", "docente_vinculado", "is_active")
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "rol": forms.Select(attrs={"class": "form-select"}),
            "cargo": forms.TextInput(attrs={"class": "form-control"}),
            "carreras": forms.SelectMultiple(attrs={"class": "form-select", "size": 6}),
            "docente_vinculado": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class UsuarioCrearForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = ("username", "first_name", "last_name", "email", "rol", "cargo")
