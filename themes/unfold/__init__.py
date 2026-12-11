"""Unfold's own look: Tailwind's gray and purple, the Inter font, rounded cards. Its tokens are in tokens.css, its
look in DESIGN_SYSTEM.md, the rules for writing pages in CLAUDE.md."""

from django.utils.translation import gettext_lazy as _

from ..base import Theme

INTER = "unfold/fonts/inter/"

THEME = Theme(
    name="unfold",
    label=_("Unfold"),
    description=_("Unfold's default design: gray and purple, the Inter font, rounded cards."),
    accent="#9333EA",
    font_preloads=(f"{INTER}Inter-Regular.woff2", f"{INTER}Inter-SemiBold.woff2"),
    font_stylesheets=(f"{INTER}styles.css",),
)
