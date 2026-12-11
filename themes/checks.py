"""admin_portal.E201 / E202: SUPERAPP_THEME names a theme, SUPERAPP_THEME_ACCENT is a #RRGGBB colour; W201: the
theme is set by a former name, which still works."""

from django.conf import settings
from django.core import checks

from . import ALIASES, THEMES, colors


@checks.register(checks.Tags.templates)
def check_theme_settings(app_configs=None, **kwargs) -> list[checks.CheckMessage]:
    errors = []
    name = getattr(settings, "SUPERAPP_THEME", None)
    if name in ALIASES:
        errors.append(
            checks.Warning(
                f"SUPERAPP_THEME is {name!r}, the former name of the {ALIASES[name]!r} theme.",
                hint=f'Set SUPERAPP_THEME = "{ALIASES[name]}"; the old name will stop working in a later version.',
                id="admin_portal.W201",
            )
        )
    elif name is not None and name not in THEMES:
        errors.append(
            checks.Error(
                f"SUPERAPP_THEME is {name!r}, which is no theme.",
                hint=f"Use one of: {', '.join(sorted(THEMES))} (themes/README.md).",
                id="admin_portal.E201",
            )
        )
    accent = getattr(settings, "SUPERAPP_THEME_ACCENT", "")
    if accent and not colors.is_hex(accent):
        errors.append(
            checks.Error(
                f"SUPERAPP_THEME_ACCENT is {accent!r}, which is no #RRGGBB colour.",
                hint='Write it as six hex digits, e.g. "#0072E9".',
                id="admin_portal.E202",
            )
        )
    return errors
