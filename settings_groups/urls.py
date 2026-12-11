"""The Settings pages' admin URLs, added by admin-portal's ``extend_superapp_admin_urlpatterns``.

``admin:settings_save`` is the group's page under its older name (the URL a group's form posted to before groups had
pages of their own): both names reverse to settings/<key>/.
"""

from __future__ import annotations

from typing import Any

from django.urls import URLPattern, path


def admin_urlpatterns(admin_site: Any) -> list[URLPattern]:
    from ..ui.views import ui_page  # noqa: PLC0415
    from .personal import PersonalSettingsPage  # noqa: PLC0415
    from .views import SettingsGroupPage, SettingsIndexPage, mail_test_view  # noqa: PLC0415

    group_page = admin_site.admin_view(SettingsGroupPage.as_view())
    return [
        ui_page(SettingsIndexPage, "settings/", "settings"),
        ui_page(PersonalSettingsPage, "settings/personal/", "settings_personal"),
        path("settings/mail/test/", mail_test_view(admin_site), name="settings_mail_test"),
        path("settings/<slug:key>/", group_page, name="settings_group"),
        path("settings/<slug:key>/", group_page, name="settings_save"),
    ]
