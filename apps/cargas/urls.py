from django.urls import path

from apps.cargas import views

app_name = "cargas"

urlpatterns = [
    path("", views.CargaListView.as_view(), name="historico"),
    path("nueva/", views.CargaCreateView.as_view(), name="nueva"),
    path("<int:pk>/", views.CargaDetailView.as_view(), name="detalle"),
    path("<int:pk>/reprocesar/", views.CargaReprocesarView.as_view(), name="reprocesar"),
]
