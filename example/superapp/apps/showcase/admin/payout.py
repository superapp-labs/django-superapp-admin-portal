"""Payouts: money sent to the bank account, each with the payments it carried."""

from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db.models import Count, Q
from django.http import HttpRequest
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.pages import DetailCard, QuickFilter

from ..models import Payment, Payout, PayoutStatus
from ..services.money import format_money
from .display import PAYOUT_LABELS, TRANSACTIONS, id_cell, money_cell

SHOWN_PAYMENTS = 10


@admin.register(Payout, site=superapp_admin_site)
class PayoutAdmin(SuperAppModelAdmin):
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    list_display = ("amount_cell", "status_badge", "arrival_date", "destination", "payment_count", "public_id_cell")
    list_filter = ("status", "currency")
    search_fields = ("public_id", "destination")
    date_hierarchy = None

    ui_section = TRANSACTIONS
    ui_summary = _("Money sent from your balance to your bank account.")
    ui_quick_filters = (
        QuickFilter("paid", _("Paid"), q=Q(status=PayoutStatus.PAID)),
        QuickFilter("in_transit", _("In transit"), q=Q(status=PayoutStatus.IN_TRANSIT)),
        QuickFilter("pending", _("Pending"), q=Q(status=PayoutStatus.PENDING)),
        QuickFilter("failed", _("Failed"), q=Q(status=PayoutStatus.FAILED)),
    )
    empty_state = _("No payouts yet.")

    readonly_fields = ("public_id", "created")
    fieldsets = (
        (_("Payout"), {"fields": ("amount", "currency", "status", "arrival_date", "destination")}),
        (_("Details"), {"fields": ("public_id", "created"), "classes": ("ui-aside",)}),
    )

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).annotate(payments_carried=Count("payments"))

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False  # payouts come from the balance, never by hand

    @display(description=_("Amount"), ordering="amount")
    def amount_cell(self, obj: Payout) -> str:
        return money_cell(obj.amount, obj.currency)

    @display(description=_("Status"), ordering="status", label=PAYOUT_LABELS)
    def status_badge(self, obj: Payout) -> tuple[str, str]:
        return obj.status, obj.get_status_display()

    @display(description=_("Payments"), ordering="payments_carried")
    def payment_count(self, obj: Payout) -> int:
        return getattr(obj, "payments_carried", 0)

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Payout) -> str:
        return id_cell(obj.public_id)

    def get_ui_detail_title(self, request: HttpRequest, obj: Payout) -> str:
        return format_money(obj.amount, obj.currency, code=True)

    def get_ui_cards(self, request: HttpRequest, obj: Payout) -> list[DetailCard]:
        carried = list(
            Payment.objects.filter(payout=obj).select_related("customer").order_by("-created")[:SHOWN_PAYMENTS]
        )
        html = render_to_string(
            "showcase/admin/payout_payments.html", {"payments": carried, "payout": obj}, request=request
        )
        return [DetailCard(html)]
