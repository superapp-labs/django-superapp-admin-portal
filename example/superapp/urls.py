"""The example project's URLs: every app adds its own (django_superapp)."""

from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from django_superapp.urls import extend_with_superapp_urlpatterns

urlpatterns = [path("__debug__/", include("debug_toolbar.urls"))] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

from . import apps as superapp_apps  # noqa: E402

extend_with_superapp_urlpatterns(main_urlpatterns=urlpatterns, superapp_apps=superapp_apps)

# The admin's error pages (errors/pages.py), shown with DEBUG off.
handler400 = "superapp.apps.admin_portal.errors.bad_request"
handler403 = "superapp.apps.admin_portal.errors.permission_denied"
handler404 = "superapp.apps.admin_portal.errors.page_not_found"
handler500 = "superapp.apps.admin_portal.errors.server_error"
