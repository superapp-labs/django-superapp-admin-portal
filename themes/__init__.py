"""The admin's themes (themes/README.md): how the whole admin looks, set once per project in its settings.

    SUPERAPP_THEME = "dashboard"         # or "unfold"; default "dashboard" ("stripe" is its old name, deprecated)
    SUPERAPP_THEME_ACCENT = "#0072E9"    # optional: the brand colour; default the theme's own

Nobody switches themes at runtime: the theme is part of the deployment. People still choose light, dark or system
mode for themselves (the account menu, ui/preferences.py).

    THEMES             every theme by name
    ALIASES            old names that still work (checks warn, admin_portal.W201)
    active()           the project's theme (an unknown name: the default; checks report it, admin_portal.E201)
    accent()           the project's brand colour (#RRGGBB)
    context(request)   {{ ui_theme }}, {{ ui_accent_css }} in every template (a context processor)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings

from . import colors
from .theme import Theme
from .dashboard import THEME as DASHBOARD
from .unfold import THEME as UNFOLD

if TYPE_CHECKING:
    from django.http import HttpRequest

THEMES: dict[str, Theme] = {theme.name: theme for theme in (DASHBOARD, UNFOLD)}
DEFAULT = DASHBOARD.name
# A theme's former name: still set in projects' settings, it means the theme it became.
ALIASES: dict[str, str] = {"stripe": DASHBOARD.name}

__all__ = ["ALIASES", "DEFAULT", "THEMES", "Theme", "accent", "active", "context"]


def active() -> Theme:
    name = getattr(settings, "SUPERAPP_THEME", DEFAULT)
    return THEMES.get(ALIASES.get(name, name), THEMES[DEFAULT])


def accent() -> str:
    value = getattr(settings, "SUPERAPP_THEME_ACCENT", "")
    return value.upper() if colors.is_hex(value) else active().accent


def context(request: HttpRequest) -> dict[str, object]:  # noqa: ARG001 - a context processor's signature
    theme, chosen = active(), accent()
    # Only a colour other than the theme's own needs CSS: the theme's tokens already carry that one.
    css = "" if chosen == theme.accent else colors.accent_css(chosen, theme.chart_series)
    return {"ui_theme": theme, "ui_accent_css": css}
