from django.urls import path

from apps.indicadores import views

app_name = "indicadores"

urlpatterns = [
    path("", views.IndicadorListView.as_view(), name="lista"),
    path("recalcular/", views.RecalcularView.as_view(), name="recalcular"),
    path("<slug:slug>/", views.IndicadorDetailView.as_view(), name="detalle"),
]
