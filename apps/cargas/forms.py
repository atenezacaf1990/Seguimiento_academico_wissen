from django import forms

from apps.cargas.lectores import ErrorLectura, detectar_formato
from apps.cargas.models import CargaArchivo, TipoCarga
from apps.core.models import PeriodoAcademico

EXTENSIONES = (".json", ".csv", ".xlsx", ".xls", ".xlsm")
TAMANIO_MAXIMO_MB = 25


class CargaArchivoForm(forms.ModelForm):
    class Meta:
        model = CargaArchivo
        fields = ("tipo_carga", "archivo", "periodo", "fecha_corte", "reemplazar_datos")
        widgets = {
            "tipo_carga": forms.Select(attrs={"class": "form-select"}),
            "archivo": forms.ClearableFileInput(
                attrs={"class": "form-control", "accept": ",".join(EXTENSIONES)}
            ),
            "periodo": forms.Select(attrs={"class": "form-select"}),
            "fecha_corte": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "reemplazar_datos": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tipo_carga"].queryset = TipoCarga.objects.filter(activo=True)
        self.fields["periodo"].queryset = PeriodoAcademico.objects.all()
        self.fields["periodo"].initial = PeriodoAcademico.vigente()

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if archivo.size > TAMANIO_MAXIMO_MB * 1024 * 1024:
            raise forms.ValidationError(f"El archivo supera {TAMANIO_MAXIMO_MB} MB.")
        try:
            detectar_formato(archivo.name)
        except ErrorLectura as excepcion:
            raise forms.ValidationError(str(excepcion)) from excepcion
        return archivo
