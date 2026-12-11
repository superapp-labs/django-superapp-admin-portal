"""The notifications' admin URLs, added by admin-portal's ``extend_superapp_admin_urlpatterns``."""

from __future__ import annotations

from typing import Any

from django.urls import URLPattern, path


def admin_urlpatterns(admin_site: Any) -> list[URLPattern]:
    from ..ui.views import ui_page  # noqa: PLC0415
    from .views import NotificationsPage, panel_view, poll_view, read_all_view, read_view  # noqa: PLC0415

    signed_in = admin_site.admin_view
    return [
        ui_page(NotificationsPage, "notifications/", "notifications"),
        path("notifications/panel/", signed_in(panel_view), name="notifications_panel"),
        path("notifications/poll/", signed_in(poll_view), name="notifications_poll"),
        path("notifications/read/", signed_in(read_all_view), name="notifications_read_all"),
        path("notifications/<int:pk>/read/", signed_in(read_view), name="notifications_read"),
    ]
