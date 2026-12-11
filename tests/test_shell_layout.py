"""The page's frame (frontend/css/components/shell.css, base.css; themes/stripe/DESIGN_SYSTEM.md §7): nothing that
opens moves the page.

Read from the built files (static/admin_portal/theme/), so it holds for what ships.
"""

import re
from pathlib import Path

from django.test import SimpleTestCase

THEME = Path(__file__).resolve().parent.parent / "static" / "admin_portal" / "theme"


def rules(css: str, selector: str) -> list[str]:
    """The bodies of every rule whose selector is exactly `selector`."""
    return re.findall(r"(?:^|[}\s])" + re.escape(selector) + r"\{([^}]*)\}", css)


class NothingMovesThePageTests(SimpleTestCase):
    """Opening a drawer, a dialog, a menu, the palette or the phone's sidebar, or switching the rail, leaves the page
    where it is: not a pixel to the side, no reflow of the table under an animation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.css = (THEME / "ui.css").read_text(encoding="utf-8")
        cls.js = (THEME / "ui.js").read_text(encoding="utf-8")

    def test_the_scrollbars_gutter_stays_while_the_page_cannot_scroll(self):
        self.assertIn("scrollbar-gutter:stable", "".join(rules(self.css, "html")))

    def test_the_scroll_lock_pads_only_where_the_gutter_is_gone(self):
        # lockScroll (drawer.js) reads scrollbar-gutter: padding on top of the kept gutter narrowed the page by 15 px.
        self.assertIn("scrollbarGutter", self.js)

    def test_the_sidebar_column_switches_at_once(self):
        self.assertIsNone(re.search(r"transition[\w-]*:[^;}]*grid-template-columns", self.css))
        self.assertNotIn("el-side-anim", self.css + self.js)
