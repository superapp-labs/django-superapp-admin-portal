"""The theme's data table tags (`{% load ui_table %}`, themes/stripe/DESIGN_SYSTEM.md §10).

- `{% ui_table_row_menu cl instance as items %}`: a row's "…" menu on Unfold's own list (ui/table.py row_menu);
  the theme's list builds its rows in Python (UIChangeList.ui_table).
"""

from __future__ import annotations

from typing import Any

from django import template

from superapp.apps.admin_portal.ui.table import row_menu

register = template.Library()


@register.simple_tag(takes_context=True)
def ui_table_row_menu(context: Any, cl: Any, instance: Any) -> list[Any]:
    # The result list's own context has no request: the change list keeps it.
    request = getattr(cl, "request", None) or context.get("request")
    return row_menu(cl, request, instance)
