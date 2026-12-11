"""What a theme is: a name, its tokens (themes/<name>/tokens.css, compiled into ui.css) and how the page loads it.

A theme changes how the admin looks, never what it does: every theme draws the same templates and components
(themes/base/), so a page written for one works in every other. Tokens (colours, type, shape, layout, motion) carry
the difference; a theme's own templates, css/index.css or js/index.js may change a component further, its CSS always
scoped to `:root[data-theme="<name>"]` (themes/README.md "Folders").
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Theme:
    name: str  # the value of <html data-theme>, the key in THEMES and the folder under themes/
    label: str  # shown in the theme pickers
    description: str
    accent: str  # the brand colour (#RRGGBB) when nobody chose one (themes/colors.py derives the rest)
    # Fonts the page preloads (static paths): only those its first paint uses. A theme on the system font has none.
    font_preloads: tuple[str, ...] = field(default=())
    # Stylesheets with @font-face rules the theme's font stack names (static paths); fonts download only when used.
    font_stylesheets: tuple[str, ...] = field(default=())
    # Its chart-1 ... chart-6, light and dark, as in its tokens.css (a test holds them equal): a brand colour's series
    # takes chart-1, and a series of these too close to it swaps to the theme's own chart-1 (colors.series_swap).
    chart_series: tuple[tuple[str, ...], tuple[str, ...]] = field(default=((), ()))

    def __str__(self) -> str:
        return str(self.label)
