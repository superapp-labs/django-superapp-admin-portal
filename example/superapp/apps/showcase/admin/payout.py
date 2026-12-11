"""Payouts: money sent to the bank account, each with the payments it carried. The record page reads as Stripe's
payout: "PAYOUT" over "€13,672.76 EUR" and its status, the arrival date, bank account, method and type as key
facts, a breakdown (payments, refunds, fees, the payout amount), the payments it carried as a related table, the
timeline, and the details in the rail. Payouts come from the balance: nothing to edit in the header."""

from __future__ import annotations

from decimal import Decimal
from functools import partial
from typing import Any

from django.contrib import admin
from django.db.models import Count, Q, Sum
from django.http import HttpRequest
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from unfold.decorators import display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.pages import DetailRow, QuickFilter
from superapp.apps.admin_portal.ui.record import BreakdownRow, breakdown_card, time_html
from superapp.apps.admin_portal.ui.timeline import TimelineEntry

from ..models import Payout, PayoutStatus
from ..services.dates import short_date
from ..services.money import format_money
from .display import PAYOUT_LABELS, TRANSACTIONS, id_cell, money_cell
from .payment import statement_descriptor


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
    # The page shows these its own way (the key facts, the rail): in the edit form only.
    fieldsets = (
        (_("Payout"), {"fields": ("amount", "currency", "status", "arrival_date", "destination"),
                       "classes": ("ui-form-only",)}),
        (_("Details"), {"fields": ("public_id", "created"), "classes": ("ui-form-only",)}),
    )  # fmt: skip
    ui_related = (
        ("payments", {"title": _("Payments in this payout"), "add": False,
                      "columns": ("amount_cell", "status_badge", "description_cell", "customer_email", "created")}),
    )  # fmt: skip
    ui_edit_action = "menu"
    ui_activity_title = _("Timeline")
    ui_events = False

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

    # ---------------------------------------------------------------- record page
    def get_ui_detail_title(self, request: HttpRequest, obj: Payout) -> Any:
        return format_html('{} <span class="el-title-unit">{}</span>', format_money(obj.amount, obj.currency),
                           obj.currency)  # fmt: skip

    def get_ui_detail_facts(self, request: HttpRequest, obj: Payout) -> list[DetailRow]:
        return []  # the key facts strip says when and where

    def get_ui_key_facts(self, request: HttpRequest, obj: Payout) -> list[DetailRow]:
        return [
            DetailRow(_("Arrival date"), short_date(obj.arrival_date)),
            DetailRow(_("Bank account"), obj.destination),
            DetailRow(_("Method"), _("Standard")),
            DetailRow(_("Type"), _("Bank account")),
        ]

    def get_ui_details(self, request: HttpRequest, obj: Payout) -> list[DetailRow]:
        return [
            DetailRow(_("Payout ID"), obj.public_id, mono=True, copy=True, icon="arrowup"),
            DetailRow(_("Bank account"), obj.destination),
            DetailRow(_("Created"), time_html(obj.created)),
            DetailRow(_("Arrival date"), short_date(obj.arrival_date)),
            DetailRow(_("Statement descriptor"), statement_descriptor()),
        ]

    def get_ui_cards(self, request: HttpRequest, obj: Payout) -> list[Any]:
        return [breakdown_card(str(_("Payout breakdown")), payout_breakdown(obj))]

    def get_ui_timeline(self, request: HttpRequest, obj: Payout) -> list[TimelineEntry]:
        """The audit trail and notes, with the payout's own steps (seeded payouts have no entries): created, then
        in transit, paid or failed on its arrival date."""
        entries = [entry for entry in super().get_ui_timeline(request, obj) if entry.kind != "created"]
        entries += payout_lifecycle(obj)
        entries.sort(key=lambda entry: entry.at, reverse=True)
        return entries


def payout_breakdown(payout: Payout) -> list[BreakdownRow]:
    """What the payout carried: the payments (gross), less their refunds and fees: the payout amount."""
    totals = payout.payments.aggregate(
        count=Count("pk"), gross=Sum("amount"), refunded=Sum("amount_refunded"), fees=Sum("fee")
    )
    money = partial(format_money, currency=payout.currency, code=True)
    refunded, fees = totals["refunded"] or Decimal(0), totals["fees"] or Decimal(0)
    count = totals["count"]
    return [
        BreakdownRow(ngettext("%(n)d payment", "%(n)d payments", count) % {"n": count}, money(totals["gross"] or 0)),
        BreakdownRow(str(_("Refunds")), f"−{money(refunded)}" if refunded else money(refunded)),
        BreakdownRow(
            str(_("Fees")),
            f"−{money(fees)}" if fees else money(fees),
            info=str(_("What the payment provider kept for processing these payments.")),
        ),
        BreakdownRow(str(_("Payout amount")), money(payout.amount), total=True),
    ]


def payout_lifecycle(payout: Payout) -> list[TimelineEntry]:
    """A payout's steps from its own fields: created, then on its arrival date paid or failed (in transit or
    pending until then)."""
    from datetime import datetime, time  # noqa: PLC0415

    created = TimelineEntry(payout.created, str(_("Payout created")), "event", icon="arrowup")
    arrival = timezone.make_aware(datetime.combine(payout.arrival_date, time(9)))
    outcomes = {
        PayoutStatus.PAID: (_("Payout paid"), "neutral", _("The money reached %(account)s."), "check"),
        PayoutStatus.FAILED: (_("Payout failed"), "bad", _("The bank refused it; the money is back in the balance."),
                              "x"),
        PayoutStatus.IN_TRANSIT: (_("Payout in transit"), "info", _("Expected in %(account)s on its arrival date."),
                                  "clock"),
    }  # fmt: skip
    if payout.status not in outcomes:
        return [created]
    title, tone, body, icon = outcomes[payout.status]
    at = arrival if payout.status != PayoutStatus.IN_TRANSIT else payout.created
    words = str(body) % {"account": payout.destination} if "%(account)s" in str(body) else str(body)
    return [created, TimelineEntry(max(at, payout.created), str(title), "event", body=words, tone=tone, icon=icon)]
