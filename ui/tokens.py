"""Unfold's colour scales, chosen so that Unfold's own markup lands on the
dashboard theme's tokens (themes/dashboard/tokens.css; the Unfold theme sets Unfold's own scales in
themes/unfold/tokens.css). Unfold doesn't swap its scale
in dark mode: its templates pick other steps (`bg-white dark:bg-base-900`,
`border-base-200 dark:border-base-800`), so the steps below are the
theme's light colours at the low end and its dark colours at the high
end. Text colours point straight at the semantic tokens, which switch with
the page's theme (Unfold passes `var()` through as it is)."""

from __future__ import annotations

from typing import Final

# Gray: the theme's zinc neutrals (light: 50-700, dark: 800-950).
BASE: Final[dict[str, str]] = {
    "50": "#F4F4F5",  # --bg-sub: panels, hover, the search field
    "100": "#ECECEE",  # hover on a panel
    "200": "#E4E4E7",  # --border
    "300": "#D4D4D8",  # --border-strong
    "400": "#A1A1AA",  # icons (--border-hover)
    "500": "#52525B",  # --text-3: subtle text
    "600": "#3F3F46",  # --text-2
    "700": "#27272A",  # --text-body
    "800": "#27272A",  # dark --border
    "900": "#111113",  # dark --bg
    "950": "#09090B",
}

# The accent (blue; themes/colors.py's steps of #2563EB). Unfold writes link text in primary-600 (light) and
# primary-500 (dark): both read at 4.5:1 on the theme's panels.
PRIMARY: Final[dict[str, str]] = {
    "50": "#F3F7FF",  # --primary-soft
    "100": "#E1ECFF",  # --brand-bg
    "200": "#C5D8FC",  # --brand-border
    "300": "#A9C7FF",
    "400": "#74A2FD",  # dark --primary-text (links on dark)
    "500": "#4480FE",  # Unfold's dark link colour
    "600": "#2563EB",  # --primary, --primary-text: Unfold's light link and accent colour
    "700": "#0745CC",  # --primary-pressed
    "800": "#023FC5",
    "900": "#0334A1",
    "950": "#132548",  # dark --primary-soft
}

FONT: Final[dict[str, str]] = {
    "subtle-light": "var(--text-3)",
    "subtle-dark": "var(--text-3)",
    "default-light": "var(--text-body)",
    "default-dark": "var(--text-body)",
    "important-light": "var(--text)",
    "important-dark": "var(--text)",
}

UNFOLD_COLORS: Final[dict[str, dict[str, str]]] = {"base": BASE, "primary": PRIMARY, "font": FONT}
# Buttons and inputs (rounded-default): the theme's 6 px.
BORDER_RADIUS: Final = "6px"
