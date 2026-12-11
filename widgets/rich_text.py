from unfold.contrib.forms.widgets import WysiwygWidget


class RichTextWidget(WysiwygWidget):
    """unfold.contrib.forms' rich-text editor (WysiwygWidget: its toolbar, template and trix.config.js) on the Trix
    this component vendors (vendor.json), never the Trix 2.1.1 unfold ships: that one is open to eight published XSS
    advisories, fixed by 2.1.18 (stored scripts through an attachment's data-trix-attachment, GHSA-g9jg-w8vm-g96v;
    attributes of pasted HTML, GHSA-53g2-mvcc-q9x3; ...).

    ``SuperAppModelAdmin`` gives it to every TextField; use it instead of WysiwygWidget wherever an admin or a form
    sets the editor itself. ``extend = False`` keeps unfold's Trix off the page."""

    class Media:
        extend = False
        css = {"all": ("admin_portal/vendor/trix/trix.css",)}
        js = ("admin_portal/vendor/trix/trix.umd.min.js", "unfold/forms/js/trix.config.js")
