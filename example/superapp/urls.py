"""The example project's URLs: every app adds its own (django_superapp)."""

from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from django_superapp.urls import extend_with_superapp_urlpatterns

urlpatterns = [path("__debug__/", include("debug_toolbar.urls"))] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

from . import apps as superapp_apps  # noqa: E402

extend_with_superapp_urlpatterns(main_urlpatterns=urlpatterns, superapp_apps=superapp_apps)
