"""The dashboard theme: slate neutrals (zinc in dark mode) with a cobalt accent, the system font, quiet surfaces and dense data.
Its tokens are in tokens.css, its look and copy rules in DESIGN_SYSTEM.md, the rules for writing pages in CLAUDE.md."""

from django.utils.translation import gettext_lazy as _

from ..base import Theme

THEME = Theme(
    name="dashboard",
    label=_("Dashboard"),
    description=_("Slate and cobalt, the system font, quiet surfaces and dense tables."),
    accent="#314EF4",
)
