"""The record page's tags (`{% load ui_record %}`; themes/stripe/DESIGN_SYSTEM.md §8 Detail, §9).

- `{% object_actions_menu obj %}`: the record's "…" menu (ui/record_actions.py row_menu: Open, its actions, Copy ID,
  destructive last), for a list row or any table of records; nothing when its admin offers none.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django import template
from django.contrib.admin.sites import all_sites
from django.template.loader import render_to_string
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _

from superapp.apps.admin_portal.ui.record_actions import row_menu

if TYPE_CHECKING:
    from django.utils.safestring import SafeString

register = template.Library()


def model_admin_for(obj: Any, request: Any) -> Any:
    """The admin of the record's model on the site of the page being drawn (else the project's admin site)."""
    from superapp.apps.admin_portal.sites import superapp_admin_site  # noqa: PLC0415

    match = getattr(request, "resolver_match", None)
    namespace = getattr(match, "namespace", "") or ""
    site = next((site for site in all_sites if site.name == namespace), superapp_admin_site)
    return site._registry.get(type(obj)) or superapp_admin_site._registry.get(type(obj))


@register.simple_tag(takes_context=True)
def object_actions_menu(context: Any, obj: Any, size: str = "sm") -> SafeString | str:
    request = context.get("request")
    model_admin = model_admin_for(obj, request) if obj is not None and request is not None else None
    if model_admin is None:
        return ""
    sections = row_menu(model_admin, request, obj)
    if not sections:
        return ""
    title = _("Actions for %(name)s") % {"name": obj}
    menu = render_to_string(
        "ui/record/actions_menu.html",
        {"sections": sections, "title": title, "size": size, "ghost": True, "teleport": True},
        request=request,
    )
    return format_html('<span class="el-row-menu">{}</span>', mark_safe(menu))  # noqa: S308 - our template's HTML
