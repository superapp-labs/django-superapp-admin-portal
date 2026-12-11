"""The bell's tag (templates/ui/shell/notifications.html): its numbers, read with the shell's other values."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django import template

from ..ui.shell import held

if TYPE_CHECKING:
    from ..notifications.services import BellState

register = template.Library()


@register.simple_tag(takes_context=True)
def notification_bell(context: Any) -> BellState | None:
    """The signed-in person's bell (unread, the newest id), or None where the top bar draws no bell: nobody signed in
    or not let into the admin, or an account held to its own pages (ui/shell.py)."""
    request = context.get("request")
    user = getattr(request, "user", None)
    if request is None or user is None or not user.is_authenticated or not user.is_staff or held(request):
        return None
    from ..notifications.services import bell_state  # noqa: PLC0415 - models: imported once the apps are ready

    return bell_state(request)
