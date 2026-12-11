"""The product catalogue: products with their prices inline."""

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
from superapp.apps.admin_portal.ui.pages import QuickFilter

from .. import inputs
from ..models import Price, Product
from .display import ACTIVE_LABELS, id_cell


class PriceInline(SuperAppTabularInline):
    model = Price
    fields = ("amount", "currency", "interval", "nickname", "active")
    extra = 0


@admin.register(Product, site=superapp_admin_site)
class ProductAdmin(SuperAppModelAdmin):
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
    ui_add_fields = ("name", "description", "unit_label", "label_color", "active")
    ui_quick_filters = (
        QuickFilter("active", _("Active"), q=Q(active=True)),
        QuickFilter("archived", _("Archived"), q=Q(active=False)),
    )
    empty_state = _("No products yet.")

    readonly_fields = ("public_id", "created")
    fieldsets = (
        (_("Product"), {"fields": ("name", "description", "unit_label", "label_color", "active")}),
        (_("Details"), {"fields": ("public_id", "created"), "classes": ("ui-aside",)}),
    )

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
