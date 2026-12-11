"""The dashboard theme: neutral zinc greys with a blue accent, the system font, quiet surfaces and dense data.
Its tokens are in tokens.css, its look and copy rules in DESIGN_SYSTEM.md, the rules for writing pages in CLAUDE.md."""

from django.utils.translation import gettext_lazy as _

from ..base import Theme

THEME = Theme(
    name="stripe",
    label=_("Stripe"),
    description=_("Neutral greys and a blue accent, the system font, quiet surfaces and dense tables."),
    accent="#2563EB",
)
