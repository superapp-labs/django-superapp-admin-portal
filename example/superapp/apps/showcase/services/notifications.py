"""Tell the team in the admin's notification panel, when the project has it (admin_portal.notifications, being built
in parallel: without it nothing is sent and nothing fails)."""

from __future__ import annotations

from typing import Any

from django.contrib.auth import get_user_model

try:
    from superapp.apps.admin_portal.notifications import notify
except ImportError:  # an admin_portal without notifications
    notify = None


def payment_team() -> list[Any]:
    """Everyone who works with payments: active staff users (superusers included) who may see them."""
    users = get_user_model().objects.filter(is_active=True, is_staff=True)
    return [user for user in users if user.has_perm("showcase.view_payment")]


def tell_team(title: str, *, body: str = "", kind: str = "update", level: str = "info", link: str = "") -> bool:
    """Notify the payment team; False when the project has no notifications."""
    if notify is None:
        return False
    recipients = payment_team()
    if recipients:
        notify(recipients, title, body=body, kind=kind, level=level, link=link)
    return True
