from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from .analytics import analytics
from .dashboard import dashboard, health

admin.site.site_header = "BuildSense Administration"
admin.site.site_title = "BuildSense Admin"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/dashboard/", dashboard, name="dashboard"),
    path("api/admin/analytics/", analytics, name="analytics"),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.properties.urls")),
    path("api/", include("apps.construction.urls")),
    path("api/", include("apps.payments.urls")),
    path("api/", include("apps.communication.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
