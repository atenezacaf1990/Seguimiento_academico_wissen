from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.dashboard.urls")),
    path("cuentas/", include("apps.authentication.urls")),
    path("cargas/", include("apps.cargas.urls")),
    path("indicadores/", include("apps.indicadores.urls")),
    path("reportes/", include("apps.reports.urls")),
    path("api/v1/", include("apps.api.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = "WISSEN · Seguimiento Académico"
admin.site.site_title = "WISSEN Admin"
admin.site.index_title = "Administración del sistema"
