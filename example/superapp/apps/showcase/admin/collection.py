"""Collections: products picked by hand, in an order. A collection's page lists its products as an ordered list
(`ui_related` with `order_field`, admin_portal's ui/related_lists.py): drag a row by its handle or move it with the
arrow keys, then "Save order"; "Add product" under the list opens the item's add form in a dialog (the collection
locked, only products not in it yet, the new one last); tick rows and "Remove" takes them out of the collection, the
products stay. CollectionItem's own admin draws the rows (its columns) and adds them."""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db.models import Count
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site

from ..models import Collection, CollectionItem
from .display import ACTIVE_LABELS


@admin.register(Collection, site=superapp_admin_site)
class CollectionAdmin(SuperAppModelAdmin):
    ui_create_description = _("Products picked by hand, in an order")
    list_display = ("name", "product_count", "created")
    search_fields = ("name", "description")
    fields = ("name", "description")
    ui_add_container = "dialog"
    ui_summary = _("Products picked by hand, in the order you choose.")
    empty_state = _("No collections yet.")
    ui_related = (
        ("items", {
            "title": _("Products"),
            "columns": ("product", "product_status", "product_unit"),
            "order_field": "position",
            "remove": True,
        }),
    )  # fmt: skip

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).annotate(items_count=Count("items"))

    @display(description=_("Products"), ordering="items_count")
    def product_count(self, obj: Collection) -> int:
        return getattr(obj, "items_count", 0)


@admin.register(CollectionItem, site=superapp_admin_site)
class CollectionItemAdmin(SuperAppModelAdmin):
    list_display = ("product", "collection", "position", "product_status")
    list_select_related = ("product", "collection")
    list_filter = ("collection",)
    fields = ("collection", "product", "position")
    ui_add_container = "dialog"
    ui_add_label = _("Add product to collection")

    @display(description=_("Status"), label=ACTIVE_LABELS)
    def product_status(self, obj: CollectionItem) -> tuple[bool, str]:
        return obj.product.active, _("Active") if obj.product.active else _("Archived")

    @display(description=_("Unit"))
    def product_unit(self, obj: CollectionItem) -> str:
        return obj.product.unit_label
