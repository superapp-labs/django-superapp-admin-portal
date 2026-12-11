"""Subscriptions: who pays what every month or year."""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.contrib.admin import DateFieldListFilter
from django.db.models import Q
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.pages import QuickFilter

from ..models import Subscription, SubscriptionStatus
from .display import SUBSCRIPTION_LABELS, id_cell


@admin.register(Subscription, site=superapp_admin_site)
class SubscriptionAdmin(SuperAppModelAdmin):
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    ui_create_description = _("Bill a customer every month or year")  # the Create menu's line
    list_display = (
        "customer_cell",
        "status_badge",
        "product_cell",
        "price_cell",
        "current_period_end",
        "created",
        "public_id_cell",
    )
    default_hidden_columns = ("public_id_cell",)
    list_filter = ("status", "price__interval", ("created", DateFieldListFilter))
    search_fields = ("public_id", "customer__email", "customer__name", "price__product__name")
    list_select_related = ("customer", "price__product")

    ui_summary = _("Customers who pay you every month or year.")
    ui_add_label = _("Create subscription")
    ui_quick_filters = (
        QuickFilter("active", _("Active"), q=Q(status=SubscriptionStatus.ACTIVE)),
        QuickFilter("trialing", _("Trialing"), q=Q(status=SubscriptionStatus.TRIALING)),
        QuickFilter("past_due", _("Past due"), q=Q(status=SubscriptionStatus.PAST_DUE)),
        QuickFilter("canceled", _("Canceled"), q=Q(status=SubscriptionStatus.CANCELED)),
    )
    empty_state = _("No subscriptions yet.")

    readonly_fields = ("public_id", "created", "canceled_at")
    fieldsets = (
        (_("Subscription"), {"fields": ("customer", "price", "status", "current_period_end")}),
        (_("Details"), {"fields": ("public_id", "created", "canceled_at"), "classes": ("ui-aside",)}),
    )

    @display(description=_("Customer"), ordering="customer__name")
    def customer_cell(self, obj: Subscription) -> str:
        return str(obj.customer)

    @display(description=_("Status"), ordering="status", label=SUBSCRIPTION_LABELS)
    def status_badge(self, obj: Subscription) -> tuple[str, str]:
        return obj.status, obj.get_status_display()

    @display(description=_("Product"), ordering="price__product__name")
    def product_cell(self, obj: Subscription) -> str:
        return str(obj.price.product)

    @display(description=_("Price"), ordering="price__amount", formatting="price")
    def price_cell(self, obj: Subscription) -> str:
        return str(obj.price)

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Subscription) -> str:
        return id_cell(obj.public_id)

    def get_ui_detail_title(self, request: HttpRequest, obj: Subscription) -> str:
        return f"{obj.customer} · {obj.price.product}"

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("customer", "price__product")
