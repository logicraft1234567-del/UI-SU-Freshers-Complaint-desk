from django.conf import settings
from django.contrib import admin
from django.urls import include, path

handler404 = "apps.core.views.not_found"
handler403 = "apps.core.views.forbidden"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("desk/", include("apps.executive.urls")),
    path("", include("apps.complaints.urls")),
    path("", include("apps.core.urls")),
]
