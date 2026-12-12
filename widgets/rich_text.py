import re
from html import unescape

from django.utils.html import strip_tags
from unfold.contrib.forms.widgets import WysiwygWidget

BLOCK_END = re.compile(r"<br\s*/?>|</(?:div|p|h[1-6]|li|blockquote|pre|figure)\s*>", re.IGNORECASE)


class RichTextWidget(WysiwygWidget):
    """unfold.contrib.forms' rich-text editor (WysiwygWidget: its toolbar, template and trix.config.js) on the Trix
    this component vendors (vendor.json), never the Trix 2.1.1 unfold ships: that one is open to eight published XSS
    advisories, fixed by 2.1.18 (stored scripts through an attachment's data-trix-attachment, GHSA-g9jg-w8vm-g96v;
    attributes of pasted HTML, GHSA-53g2-mvcc-q9x3; ...).

    A field gets it only when asked for: a SuperAppModelAdmin's or inline's TextField is unfold's plain textarea unless
    the admin lists it in ``rich_text_fields`` (admin/rich_text.py) or sets this widget itself (``formfield_overrides``,
    a form's ``Meta.widgets``). Use it instead of WysiwygWidget, which loads unfold's Trix. The field keeps the HTML
    Trix writes, unchecked on the server: show it elsewhere escaped, or sanitized.

    Its template (admin/rich_text_widget.html) puts unfold's inside an element with ``x-ignore`` and ``hx-disable``:
    Trix draws the stored HTML there, and Alpine and htmx never read it as directives. ``extend = False`` keeps
    unfold's Trix off the page. In an inline, a row added in the browser gets an editor tied to its own field
    (admin_portal/js/rich_text.js), and Duplicate copies the value (container_inlines.js)."""

    template_name = "admin/rich_text_widget.html"

    class Media:
        extend = False
        css = {"all": ("admin_portal/vendor/trix/trix.css",)}
        js = (
            "admin_portal/vendor/trix/trix.umd.min.js",
            "unfold/forms/js/trix.config.js",
            "admin_portal/js/rich_text.js",
        )


def plain_text(html: str) -> str:
    """The words of the HTML a rich-text field stores, on one line: tags dropped (Django's strip_tags), entities read,
    one block apart from the next. Text for an escaped place, such as an inline's summary row (ui/containers.py)."""
    return " ".join(unescape(strip_tags(BLOCK_END.sub(" ", html))).split())
