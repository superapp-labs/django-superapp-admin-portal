"""Inlines with the cached relation selects; the tabular one adds CSV copy and paste."""

from unfold.admin import StackedInline, TabularInline

from ..autocomplete import CachedAutocompleteForeignKeyMixins


class SuperAppTabularInline(CachedAutocompleteForeignKeyMixins, TabularInline):
    # unfold's tabular inline (included unchanged) plus the CSV copy/paste buttons of inlines that set
    # display_copy_action / display_paste_action.
    template = "admin_portal/edit_inline/tabular.html"

    class Media:
        # After Django's jQuery and jquery.init.js (it uses django.jQuery): Media keeps this order when it merges.
        js = (
            "admin/js/vendor/jquery/jquery.js",
            "admin/js/jquery.init.js",
            "admin_portal/js/tabular_inline_import_export.js",
        )


class SuperAppStackedInline(CachedAutocompleteForeignKeyMixins, StackedInline):
    pass
