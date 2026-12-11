"""Unfold's colour scales, chosen so that Unfold's own markup lands on the
Stripe theme's tokens (themes/stripe/tokens.css; the Unfold theme sets Unfold's own scales in
themes/unfold/tokens.css). Unfold doesn't swap its scale
in dark mode: its templates pick other steps (`bg-white dark:bg-base-900`,
`border-base-200 dark:border-base-800`), so the steps below are the
theme's light colours at the low end and its dark colours at the high
end. Text colours point straight at the semantic tokens, which switch with
the page's theme (Unfold passes `var()` through as it is)."""

from __future__ import annotations

from typing import Final

# Gray: the theme's neutrals (light: 50-700, dark: 800-950).
BASE: Final[dict[str, str]] = {
    "50": "#F4F7FA",  # --bg-sub: panels, hover, the search field
    "100": "#ECF1F6",  # hover on a panel
    "200": "#E1EAF3",  # --border
    "300": "#D4DEE9",  # --border-strong
    "400": "#95A4BA",  # icons (--border-hover)
    "500": "#50617A",  # --text-3: subtle text
    "600": "#3C4F69",  # --text-2
    "700": "#273951",  # --text-body
    "800": "#22314A",  # dark --border
    "900": "#0E1726",  # dark --bg
    "950": "#081524",
}

# The brand (blurple). Unfold writes link text in primary-600 (light) and primary-500 (dark): both read at 4.5:1
# on the theme's panels.
PRIMARY: Final[dict[str, str]] = {
    "50": "#F4F2FD",  # --primary-soft
    "100": "#EFECFC",  # --brand-bg
    "200": "#E0D9FB",
    "300": "#C3B6FB",  # dark --brand-fg
    "400": "#A497FC",  # dark --primary-text (links on dark)
    "500": "#857AFE",  # Unfold's dark link colour
    "600": "#533AFD",  # --primary, --primary-text: Unfold's light link and accent colour
    "700": "#4E11E2",  # --primary-pressed
    "800": "#44139F",
    "900": "#2F0E63",
    "950": "#1F1A4D",  # dark --primary-soft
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
