"""The product catalogue: products with their prices inline. In the drawer a product's prices are summary rows
("€29.00 EUR · Monthly"): "+ Add another price" and a row's Edit swap in the price's own form (Back / Next), all saved
with the product. A product that is in use can only be archived."""

from __future__ import annotations

from typing import Any

from django import forms
from django.contrib import admin
from django.db import models
from django.db.models import Count, Q
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin, SuperAppTabularInline
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.pages import DetailRow, QuickFilter

from .. import inputs
from ..models import Price, Product
from .display import ACTIVE_LABELS, id_cell


class PriceInline(SuperAppTabularInline):
    model = Price
    fields = ("amount", "currency", "interval", "nickname", "active")
    extra = 0
    # A row in the drawer: "29.00 Euro" over "Monthly · Team".
    ui_summary_fields = (("amount", "currency"), "interval", "nickname")


@admin.register(Product, site=superapp_admin_site)
class ProductAdmin(SuperAppModelAdmin):
    ui_create_description = _("Something you sell, with its prices")  # the Create menu's line
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    list_display = ("name", "active_badge", "price_count", "unit_label", "created", "public_id_cell")
    list_filter = ("active",)
    search_fields = ("name", "description", "public_id")
    inlines = (PriceInline,)
    formfield_overrides = {
        **SuperAppModelAdmin.formfield_overrides,
        models.TextField: {"widget": forms.Textarea(attrs={"rows": 3})},
    }

    ui_summary = _("What you sell, and at what prices.")
    ui_add_label = _("Add product")
    ui_archive_field = "active"
    ui_archive_text = _("An archived product can't be sold any more. Its subscriptions keep their prices, and you can "
                        "unarchive it at any time.")  # fmt: skip
    ui_quick_filters = (
        QuickFilter("active", _("Active"), q=Q(active=True)),
        QuickFilter("archived", _("Archived"), q=Q(active=False)),
    )
    empty_state = _("No products yet.")

    readonly_fields = ("public_id", "created")
    fieldsets = (
        (_("Product"), {"fields": ("name", "description", "active")}),
        (_("More options"), {"fields": ("unit_label", "label_color"), "classes": ("collapse",)}),
        # In the rail's own "Details" (get_ui_details, the timestamps), not a second "Details" module.
        (_("Details"), {"fields": ("public_id", "created"), "classes": ("ui-form-only",)}),
    )

    def get_ui_details(self, request: HttpRequest, obj: Product) -> list[DetailRow]:
        return [DetailRow(_("ID"), obj.public_id, mono=True, copy=True)]

    def formfield_for_dbfield(self, db_field: Any, request: HttpRequest, **kwargs: Any) -> Any:
        if db_field.name == "label_color":
            kwargs["widget"] = inputs.color()
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).annotate(prices_count=Count("prices"))

    @display(description=_("Status"), ordering="active", label=ACTIVE_LABELS)
    def active_badge(self, obj: Product) -> tuple[bool, str]:
        return obj.active, _("Active") if obj.active else _("Archived")

    @display(description=_("Prices"), ordering="prices_count")
    def price_count(self, obj: Product) -> int:
        return getattr(obj, "prices_count", 0)

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Product) -> str:
        return id_cell(obj.public_id)
