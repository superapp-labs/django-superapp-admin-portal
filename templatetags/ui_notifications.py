"""The bell's tag (templates/ui/shell/notifications.html): its numbers, read with the shell's other values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from django import template
from django.urls import NoReverseMatch, reverse

from ..ui.shell import held

if TYPE_CHECKING:
    from ..notifications.services import BellState

register = template.Library()


@dataclass(frozen=True)
class Bell:
    state: BellState
    panel_url: str
    poll_url: str


@register.simple_tag(takes_context=True)
def notification_bell(context: Any) -> Bell | None:
    """The signed-in person's bell (its state and the URLs it asks), or None where the top bar draws no bell: nobody
    signed in or not let into the admin, an account held to its own pages (ui/shell.py), or an admin site without
    the notifications' URLs (another AdminSite drawn with this theme)."""
    request = context.get("request")
    user = getattr(request, "user", None)
    if request is None or user is None or not user.is_authenticated or not user.is_staff or held(request):
        return None
    current_app = getattr(request, "current_app", None)
    try:
        panel_url = reverse("admin:notifications_panel", current_app=current_app)
        poll_url = reverse("admin:notifications_poll", current_app=current_app)
    except NoReverseMatch:
        return None
    from ..notifications.services import bell_state  # noqa: PLC0415 - models: imported once the apps are ready

    return Bell(state=bell_state(request), panel_url=panel_url, poll_url=poll_url)
