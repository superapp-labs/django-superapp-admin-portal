"""Prices: every amount a product is sold at."""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db.models import Q
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.pages import QuickFilter

from .. import inputs
from ..models import Interval, Price
from .display import ACTIVE_LABELS, id_cell, money_cell


@admin.register(Price, site=superapp_admin_site)
class PriceAdmin(SuperAppModelAdmin):
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    ui_create_description = _("What a product costs, once or every interval")  # the Create menu's line
    list_display = ("amount_cell", "product", "interval", "nickname", "active_badge", "created", "public_id_cell")
    default_hidden_columns = ("public_id_cell",)
    list_filter = ("interval", "active", "currency")
    search_fields = ("product__name", "nickname", "public_id")
    ui_parent = "product"  # a price's page sits under its product: "Products › Pro plan"
    list_select_related = ("product",)

    ui_summary = _("The amounts your products sell at, once or on a schedule.")
    ui_add_label = _("Add price")
    ui_quick_filters = (
        QuickFilter("recurring", _("Recurring"), q=~Q(interval=Interval.ONE_TIME)),
        QuickFilter("one_time", _("One time"), q=Q(interval=Interval.ONE_TIME)),
    )
    empty_state = _("No prices yet.")

    readonly_fields = ("public_id", "created")
    fieldsets = (
        (_("Price"), {"fields": ("product", "amount", "currency", "interval", "nickname", "active")}),
        (_("Details"), {"fields": ("public_id", "created"), "classes": ("ui-aside",)}),
    )

    def formfield_for_dbfield(self, db_field: Any, request: HttpRequest, **kwargs: Any) -> Any:
        if db_field.name == "interval":
            kwargs["widget"] = inputs.radio_cards()
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    @display(description=_("Amount"), ordering="amount")
    def amount_cell(self, obj: Price) -> str:
        return money_cell(obj.amount, obj.currency)

    @display(description=_("Status"), ordering="active", label=ACTIVE_LABELS)
    def active_badge(self, obj: Price) -> tuple[bool, str]:
        return obj.active, _("Active") if obj.active else _("Archived")

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Price) -> str:
        return id_cell(obj.public_id)

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("product")
