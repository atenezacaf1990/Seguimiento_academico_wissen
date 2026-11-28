from django.urls import path

from apps.reports import views

app_name = "reports"

urlpatterns = [
    path("", views.ReportesIndexView.as_view(), name="index"),
    path("excel/", views.ExportarExcelView.as_view(), name="excel"),
    path("pdf/", views.ExportarPDFView.as_view(), name="pdf"),
    path("riesgo/<str:ambito>/excel/", views.ExportarRiesgoExcelView.as_view(),
         name="riesgo_excel"),
]
