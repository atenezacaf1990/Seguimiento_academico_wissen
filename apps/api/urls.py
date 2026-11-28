from django.urls import include, path
from rest_framework.authtoken import views as token_views
from rest_framework.routers import DefaultRouter

from apps.api import views

app_name = "api"

router = DefaultRouter()
router.register("carreras", views.CarreraViewSet, basename="carrera")
router.register("cursos", views.CursoViewSet, basename="curso")
router.register("docentes", views.DocenteViewSet, basename="docente")
router.register("estudiantes", views.EstudianteViewSet, basename="estudiante")
router.register("dimensiones", views.DimensionViewSet, basename="dimension")
router.register("indicadores", views.IndicadorViewSet, basename="indicador")
router.register("valores", views.ValorIndicadorViewSet, basename="valor")
router.register("cargas", views.CargaArchivoViewSet, basename="carga")

urlpatterns = [
    path("", include(router.urls)),
    path("kpis/", views.kpis, name="kpis"),
    path("resumen/", views.resumen_general, name="resumen"),
    path("series/<slug:slug>/", views.serie, name="serie"),
    path("ranking/<slug:slug>/", views.ranking_indicador, name="ranking"),
    path("distribucion-inactividad/", views.distribucion_inactividad, name="distribucion"),
    path("distribucion-uso-plataforma/", views.distribucion_uso_plataforma,
         name="distribucion_uso_plataforma"),
    path("tablas/retroalimentacion/", views.tabla_retroalimentacion, name="tabla_retro"),
    path("tablas/uso-plataforma/", views.tabla_uso_plataforma, name="tabla_uso_plataforma"),
    path("riesgo-desercion/", views.riesgo_desercion, name="riesgo_desercion"),
    path("tablas/inactividad/<str:ambito>/", views.tabla_inactividad, name="tabla_inactividad"),
    path("auth/token/", token_views.obtain_auth_token, name="token"),
]
