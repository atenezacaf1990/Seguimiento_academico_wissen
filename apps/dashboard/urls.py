from django.urls import path

from apps.dashboard import views

app_name = "dashboard"

urlpatterns = [
    path("", views.DashboardPrincipalView.as_view(), name="principal"),
    path("carrera/", views.DashboardCarreraView.as_view(), name="carrera"),
    path("curso/", views.DashboardCursoView.as_view(), name="curso"),
    path("docente/", views.DashboardDocenteView.as_view(), name="docente"),
    path("estudiante/", views.DashboardEstudianteView.as_view(), name="estudiante"),
    path("riesgo-desercion/", views.DashboardRiesgoView.as_view(ambito="estudiantes"),
         name="riesgo_desercion"),
    path("docentes-sin-conexion/", views.DashboardRiesgoView.as_view(ambito="docentes"),
         name="docentes_sin_conexion"),
    path("uso-plataforma/", views.DashboardUsoPlataformaView.as_view(), name="uso_plataforma"),
]
